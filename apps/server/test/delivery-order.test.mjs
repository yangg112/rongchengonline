import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createDatabasePool } from '../src/persistence/pool.ts';
import { runMigrations } from '../src/persistence/migrate.ts';
import { GuestPlayerService } from '../src/features/players/guest-player-service.ts';
import { DeliveryOrderService } from '../src/features/delivery/delivery-order-service.ts';

const databaseUrl = process.env.DATABASE_URL;

test('delivery order lifecycle is authoritative, resumable, isolated, and settles once', {
  skip: databaseUrl ? false : 'DATABASE_URL is not set',
}, async (t) => {
  const pool = createDatabasePool(databaseUrl);
  const guests = new GuestPlayerService(pool);
  const orders = new DeliveryOrderService(pool);

  const guestIds = [];
  t.after(async () => {
    try {
      await pool.query('DELETE FROM players WHERE id = ANY($1::uuid[])', [guestIds]);
    } finally {
      await pool.end();
    }
  });
  await runMigrations(pool);

  const first = await guests.create();
  const second = await guests.create();
  guestIds.push(first.playerId, second.playerId);

  await t.test('authenticates a persisted guest token and rejects a different token', async () => {
    const restored = await guests.authenticate(first.playerId, first.token);
    assert.equal(restored?.playerId, first.playerId);
    assert.equal(restored?.balance, 1000n);
    assert.equal(await guests.authenticate(first.playerId, second.token), null);
  });

  await t.test('accepts an order and keeps it owned by one player', async () => {
    const accepted = await orders.accept(first.playerId);
    assert.equal(accepted.status, 'heading_to_pickup');
    assert.equal(accepted.reward, 36n);

    const resumed = await orders.getCurrent(first.playerId);
    assert.equal(resumed?.id, accepted.id);
    assert.equal(resumed?.status, 'heading_to_pickup');
    assert.equal(await orders.getCurrent(second.playerId), null);

    await assert.rejects(
      orders.pickup(second.playerId, accepted.pickup.x, accepted.pickup.z),
      /order_not_found/,
    );
  });

  await t.test('rejects pickup and delivery intents outside the server distance threshold', async () => {
    const current = await orders.getCurrent(first.playerId);
    assert.ok(current);

    await assert.rejects(
      orders.pickup(first.playerId, current.pickup.x + 20, current.pickup.z + 20),
      /too_far_from_pickup/,
    );

    const pickedUp = await orders.pickup(first.playerId, current.pickup.x, current.pickup.z);
    assert.equal(pickedUp.status, 'heading_to_delivery');

    await assert.rejects(
      orders.deliver(first.playerId, pickedUp.delivery.x + 20, pickedUp.delivery.z + 20),
      /too_far_from_delivery/,
    );
  });

  await t.test('settles concurrently exactly once and restores the settled result after reconnect', async () => {
    const current = await orders.getCurrent(first.playerId);
    assert.ok(current);

    const [a, b] = await Promise.all([
      orders.deliver(first.playerId, current.delivery.x, current.delivery.z),
      orders.deliver(first.playerId, current.delivery.x, current.delivery.z),
    ]);

    assert.equal(a.status, 'settled');
    assert.equal(b.status, 'settled');
    assert.equal(a.balance, 1036n);
    assert.equal(b.balance, 1036n);

    const ledger = await pool.query(
      `SELECT count(*)::int AS count
       FROM wallet_ledger
       WHERE player_id = $1 AND reason = 'order_reward'`,
      [first.playerId],
    );
    assert.equal(ledger.rows[0].count, 1);

    const restored = await orders.getCurrent(first.playerId);
    assert.equal(restored?.status, 'settled');
    assert.equal(restored?.balance, 1036n);
  });
});
