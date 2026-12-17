
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Client } from '@colyseus/sdk';
import {
  CITY_MOVE_MESSAGE, CITY_PHONE_MESSAGE, CITY_ROOM_NAME,
  DELIVERY_COMMAND_MESSAGE, DELIVERY_ROUTE, DELIVERY_UPDATE_MESSAGE,
} from '@rongcheng/shared';
import { createGameServer } from '../src/game-server.ts';
import { DeliveryOrderService } from '../src/features/delivery/delivery-order-service.ts';
import { createDatabasePool } from '../src/persistence/pool.ts';
import { runMigrations } from '../src/persistence/migrate.ts';

const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
async function until(predicate, timeout = 3000) {
  const deadline = performance.now() + timeout;
  while (!predicate()) {
    if (performance.now() >= deadline) throw new Error('Timed out waiting for synchronized city state');
    await delay(20);
  }
}

function request(room, command, extra) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      unsubscribe();
      reject(new Error(`No response for ${command.action}`));
    }, 3500);
    const unsubscribe = room.onMessage(DELIVERY_UPDATE_MESSAGE, (message) => {
      clearTimeout(timer);
      unsubscribe();
      resolve(message);
    });
    room.send(DELIVERY_COMMAND_MESSAGE, command);
    if (extra) room.send(DELIVERY_COMMAND_MESSAGE, extra);
  });
}

test('city sessions keep orders private, enforce position and pause, and restore the same guest after reconnect', {
  skip: !process.env.DATABASE_URL,
  timeout: 30000,
}, async (t) => {
  const pool = createDatabasePool();
  const server = createGameServer(pool);
  const rooms = new Set();
  const ids = new Set();
  t.after(async () => {
    await Promise.allSettled([...rooms].map((room) => room.leave()));
    await server.close();
    try { await pool.query('DELETE FROM players WHERE id = ANY($1::uuid[])', [[...ids]]); }
    finally { await pool.end(); }
  });
  await runMigrations(pool);
  const endpoint = await server.listen(0, '127.0.0.1');

  async function join(guest) {
    const room = await new Client(endpoint).joinOrCreate(CITY_ROOM_NAME, guest ? { guest } : {});
    room.reconnection.enabled = false;
    rooms.add(room);
    await until(() => room.state?.players?.has(room.sessionId));
    return room;
  }

  let a = await join();
  const b = await join();
  const initial = await request(a, { action: 'sync' });
  const other = await request(b, { action: 'sync' });
  ids.add(initial.credentials.playerId);
  ids.add(other.credentials.playerId);
  assert.notEqual(initial.credentials.playerId, other.credentials.playerId);
  assert.equal(initial.profile.balance, '1000');
  const guest = initial.credentials;
  await Promise.all([a, b].map((room) => until(() => room.state.players.size === 2)));
  let order;
  let sequence = 0;

  async function walkTo(target) {
    const local = () => a.state.players.get(a.sessionId);
    const lane = local();
    while (Math.hypot(lane.x - target.x, lane.z - target.z) > 0.8) {
      const x = target.x - lane.x;
      const z = target.z - lane.z;
      const length = Math.hypot(x, z);
      for (let count = 0; count < Math.min(12, Math.floor(length * 4)); count += 1) {
        a.send(CITY_MOVE_MESSAGE, { sequence: ++sequence, x: x / length, z: z / length });
        await delay(50);
      }
      await until(() => local().lastProcessedInputSequence === sequence);
    }
  }

  const snapshot = a.state.players.get(a.sessionId);
  a.send(CITY_PHONE_MESSAGE, true);
  a.send(CITY_MOVE_MESSAGE, { sequence: ++sequence, x: 0, z: -1 });
  await until(() => snapshot.lastProcessedInputSequence === sequence);
  assert.equal(snapshot.z, 0);
  a.send(CITY_PHONE_MESSAGE, false);

  order = (await request(a, { action: 'accept' })).profile.order;
  assert.equal(order.status, 'heading_to_pickup');
  const early = await request(a, { action: 'deliver', orderId: order.id });
  assert.equal(early.error, 'order_not_ready');
  const distant = await request(a, { action: 'pickup', orderId: order.id });
  assert.equal(distant.error, 'too_far_from_pickup');
  assert.equal((await request(b, { action: 'pickup', orderId: order.id })).error, 'order_not_found');

  await walkTo(DELIVERY_ROUTE.pickup);
  assert.ok(b.state.players.get(a.sessionId).z < -10);
  assert.equal((await request(a, { action: 'pickup', orderId: order.id })).profile.order.status, 'heading_to_delivery');
  await a.leave();
  rooms.delete(a);
  a = await join(guest);
  sequence = 0;
  const resumed = await request(a, { action: 'sync' });
  assert.equal(resumed.profile.order.id, order.id);
  assert.equal(resumed.profile.order.status, 'heading_to_delivery');

  await walkTo(DELIVERY_ROUTE.delivery);
  const completion = { action: 'deliver', orderId: order.id };
  const settled = (await request(a, completion, completion)).profile;
  assert.equal(settled.order.status, 'settled');
  assert.equal(settled.balance, '1036');
  assert.deepEqual(settled.messages, [{ orderId: order.id, status: 'settled', amount: '36', unread: true }]);
  assert.equal((await request(a, completion)).profile.balance, '1036');
  assert.equal((await request(a, { action: 'read', orderId: order.id })).profile.messages[0].unread, false);
  assert.equal((await request(b, { action: 'sync' })).profile.balance, '1000');

  const successor = (await request(a, { action: 'accept' })).profile.order;
  assert.notEqual(successor.id, order.id);
  assert.equal((await request(a, completion)).error, 'order_not_found');
  assert.equal((await request(a, { action: 'sync' })).profile.order.id, successor.id);

  const orders = new DeliveryOrderService(pool);
  await pool.query("UPDATE delivery_orders SET expires_at = now() - interval '1 second' WHERE id = $1", [successor.id]);
  await Promise.all([orders.getCurrent(guest.playerId), orders.getCurrent(guest.playerId)]);
  const timeout = (await request(a, { action: 'sync' })).profile;
  assert.equal(timeout.order.status, 'timeout');
  assert.equal(timeout.balance, '1034');
  assert.equal(timeout.messages.find((message) => message.orderId === successor.id).amount, '-2');

  const cancellable = (await request(a, { action: 'accept' })).profile.order;
  assert.equal((await request(b, { action: 'cancel', orderId: cancellable.id })).error, 'order_not_found');
  const cancelled = (await request(a, { action: 'cancel', orderId: cancellable.id })).profile;
  assert.equal(cancelled.order.status, 'cancelled');
  assert.equal(cancelled.balance, '1034');
  assert.ok(cancelled.messages.some((message) => message.orderId === cancellable.id && message.amount === '0'));

  const crashOrder = await orders.accept(guest.playerId);
  await Promise.all([
    orders.failOrder(guest.playerId, crashOrder.id, 'crashed'),
    orders.failOrder(guest.playerId, crashOrder.id, 'crashed'),
  ]);
  const crashed = await orders.getProfile(guest.playerId);
  assert.equal(crashed.order.status, 'crashed');
  assert.equal(crashed.balance, '1032');
  assert.equal(crashed.messages.find((message) => message.orderId === crashOrder.id).amount, '-2');

  const failing = await orders.accept(guest.playerId);
  await orders.failOrder(guest.playerId, failing.id, 'failed');
  const failed = await orders.getProfile(guest.playerId);
  assert.equal(failed.order.status, 'failed');
  assert.equal(failed.balance, '1032');
  assert.equal(failed.messages.find((message) => message.orderId === failing.id).amount, '0');
});
