import assert from 'node:assert/strict';
import { setTimeout as delay } from 'node:timers/promises';
import { test } from 'node:test';
import { Client } from '@colyseus/sdk';
import {
  CITY_MOVE_MESSAGE, CITY_PHONE_MESSAGE, CITY_ROOM_NAME, CITY_STEP_SECONDS,
  CITY_VEHICLE_MESSAGE, CITY_VEHICLE_UPDATE_MESSAGE, DELIVERY_COMMAND_MESSAGE, DELIVERY_UPDATE_MESSAGE,
} from '@rongcheng/shared';
import { WalletService } from '../src/features/economy/wallet-service.ts';
import { GuestPlayerService } from '../src/features/players/guest-player-service.ts';
import { VehicleService } from '../src/features/vehicles/vehicle-service.ts';
import { createGameServer } from '../src/game-server.ts';
import { runMigrations } from '../src/persistence/migrate.ts';
import { createDatabasePool } from '../src/persistence/pool.ts';

async function waitFor(predicate) {
  const deadline = performance.now() + 3000;
  while (!predicate()) {
    if (performance.now() >= deadline) throw new Error('Timed out waiting for vehicle room state.');
    await delay(10);
  }
}

function request(room, commandType, replyType, message) {
  return new Promise((resolve, reject) => {
    const unsubscribe = room.onMessage(replyType, (response) => {
      clearTimeout(timeout);
      unsubscribe();
      resolve(response);
    });
    const timeout = setTimeout(() => {
      unsubscribe();
      reject(new Error(`Timed out waiting for ${replyType}`));
    }, 3000);
    room.send(commandType, message);
  });
}

test('mounts for free, gates phone input, charges once and restores the upgraded scooter on reconnect', {
  skip: !process.env.DATABASE_URL,
}, async (t) => {
  const pool = createDatabasePool();
  const server = createGameServer(pool);
  const guests = new GuestPlayerService(pool);
  const rooms = new Set();
  const ids = [];
  t.after(async () => {
    await Promise.allSettled([...rooms].map((room) => room.leave()));
    await server.close();
    try { await pool.query('DELETE FROM players WHERE id = ANY($1::uuid[])', [ids]); }
    finally { await pool.end(); }
  });

  await runMigrations(pool);
  const endpoint = await server.listen(0, '127.0.0.1');
  async function makeGuest() {
    const { playerId, token } = await guests.create();
    ids.push(playerId);
    return { playerId, token };
  }
  async function join(guest) {
    const room = await new Client(endpoint).joinOrCreate(CITY_ROOM_NAME, { guest });
    rooms.add(room);
    await waitFor(() => room.state?.players?.has(room.sessionId));
    return room;
  }

  const guest = await makeGuest();
  const observer = await join(await makeGuest());
  let room = await join(guest);
  const player = () => room.state.players.get(room.sessionId);
  const remote = () => observer.state.players.get(room.sessionId);
  const profile = (action) => request(room, DELIVERY_COMMAND_MESSAGE, DELIVERY_UPDATE_MESSAGE, { action });
  let sequence = 0;
  async function move(speed) {
    const starting = player().z;
    room.send(CITY_MOVE_MESSAGE, { sequence: ++sequence, x: 0, z: 1 });
    await waitFor(() => player().lastProcessedInputSequence === sequence);
    assert.ok(Math.abs(player().z - starting - speed * CITY_STEP_SECONDS) < 1e-6);
  }

  assert.equal(player().mounted, false);
  await move(5);
  room.send(CITY_VEHICLE_MESSAGE, { mounted: true });
  await waitFor(() => player().mounted && remote()?.mounted);
  await move(7);
  assert.equal((await profile('sync')).profile.balance, '1000');
  assert.equal((await profile('upgrade_vehicle')).error, 'phone_closed');

  room.send(CITY_PHONE_MESSAGE, true);
  const rejected = await request(room, CITY_VEHICLE_MESSAGE, CITY_VEHICLE_UPDATE_MESSAGE, { mounted: false });
  assert.deepEqual(rejected, { error: 'phone_open' });
  const beforePause = player().z;
  await move(0);
  assert.equal(player().z, beforePause);

  const upgrade = await profile('upgrade_vehicle');
  assert.equal(upgrade.vehicleUpgrade, true);
  assert.equal(upgrade.profile.balance, '880');
  assert.equal((await profile('upgrade_vehicle')).profile.balance, '880');
  await waitFor(() => player().vehicleUpgraded && remote()?.vehicleUpgraded);
  room.send(CITY_PHONE_MESSAGE, false);
  await move(9);

  await room.leave();
  rooms.delete(room);
  room = await join(guest);
  sequence = 0;
  assert.equal(player().mounted, true);
  assert.equal(player().vehicleUpgraded, true);
  assert.equal((await profile('sync')).profile.balance, '880');
  await move(9);
  room.send(CITY_VEHICLE_MESSAGE, { mounted: false });
  await waitFor(() => !player().mounted && remote()?.mounted === false);
  await move(5);
});

test('concurrent upgrade retries write one wallet debit and insufficient funds cannot create an upgrade', {
  skip: !process.env.DATABASE_URL,
}, async (t) => {
  const pool = createDatabasePool();
  const guests = new GuestPlayerService(pool);
  const vehicles = new VehicleService(pool);
  const wallets = new WalletService(pool);
  const ids = [];
  t.after(async () => {
    try { await pool.query('DELETE FROM players WHERE id = ANY($1::uuid[])', [ids]); }
    finally { await pool.end(); }
  });
  await runMigrations(pool);

  const { playerId } = await guests.create();
  ids.push(playerId);
  const [first, second] = await Promise.all([vehicles.upgrade(playerId), vehicles.upgrade(playerId)]);
  assert.equal(first.upgraded, true);
  assert.equal(second.upgraded, true);
  const charges = await pool.query(
    "SELECT delta, balance_after FROM wallet_ledger WHERE player_id = $1 AND reason = 'vehicle_purchase'", [playerId],
  );
  assert.deepEqual(charges.rows, [{ delta: '-120', balance_after: '880' }]);

  const poor = await guests.create();
  ids.push(poor.playerId);
  await wallets.changeBalance({
    playerId: poor.playerId, delta: -881n, reason: 'vehicle_repair', idempotencyKey: 'vehicle-progression-test',
  });
  await assert.rejects(vehicles.upgrade(poor.playerId), /insufficient_funds/);
  assert.deepEqual(await vehicles.get(poor.playerId), { mounted: false, upgraded: false });
  const poorState = await pool.query(
    `SELECT balance, EXISTS (SELECT 1 FROM player_vehicles WHERE player_id = $1) AS has_vehicle,
      (SELECT count(*)::integer FROM wallet_ledger WHERE player_id = $1 AND reason = 'vehicle_purchase') AS charges
     FROM wallets WHERE player_id = $1`, [poor.playerId],
  );
  assert.deepEqual(poorState.rows, [{ balance: '119', has_vehicle: false, charges: 0 }]);
});
