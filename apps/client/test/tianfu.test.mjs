import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
  canStandInTianfu, moveWithinTianfu, TIANFU_BUILDINGS, TIANFU_LIMIT, TIANFU_ORIGIN, TIANFU_RINGS, TIANFU_ROUTES,
  tianfuCameraClearance, tianfuGroundHeight,
} from '../src/simulation/tianfu-layout.ts';
import { createTianfuScene } from '../src/renderer/tianfu-scene.ts';
import { createLocalDelivery, LOCAL_SAVE_KEY } from '../src/simulation/local-delivery.ts';
import { createPlayerState } from '../src/simulation/player.ts';

test('the city origin connects to all delivery stops and road ends without crossing a collider', () => {
  const queue = [TIANFU_ORIGIN];
  const visited = new Set(['0,0']);
  for (let index = 0; index < queue.length; index++) {
    const point = queue[index];
    for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const next = { ...point };
      moveWithinTianfu(next, dx, dz);
      if (next.x !== point.x + dx || next.z !== point.z + dz) continue;
      const key = `${next.x},${next.z}`;
      if (visited.has(key)) continue;
      visited.add(key);
      queue.push(next);
    }
  }
  assert.ok(tianfuGroundHeight(0, 0) < 0);
  assert.equal(tianfuGroundHeight(0, 24), 0);
  for (const { pickup, delivery } of TIANFU_ROUTES) {
    for (const { x, z, name } of [pickup, delivery]) {
      assert.ok(visited.has(`${x},${z}`), `delivery stop is unreachable: ${name}`);
    }
  }
  for (const point of [[0, -56], [0, 56], [-56, -35], [56, -35]]) {
    assert.ok(visited.has(point.join(',')));
  }
  assert.equal(canStandInTianfu(TIANFU_LIMIT + 1, 0), false);
  for (const building of TIANFU_BUILDINGS) assert.equal(canStandInTianfu(building.x, building.z), false);
  const west = { x: -38, z: -17 };
  moveWithinTianfu(west, -20, 0);
  assert.ok(west.x >= -41.15 && west.x < -38);
  assert.equal(tianfuCameraClearance(0, 0, 0, 1, 7.2), 7.2);
  assert.ok(tianfuCameraClearance(-38, -17, -1, 0, 7.2) < 3.5);
});

test('the east court is recessed and rejectable by collision while its surrounding pavement stays walkable', () => {
  const [west, east] = TIANFU_RINGS;
  assert.ok(east.radius > west.radius && west.x < 0 && east.x > 0);
  assert.ok(tianfuGroundHeight(east.x, east.z) < -3);
  assert.ok(tianfuGroundHeight(west.x, west.z) > -0.5);
  assert.equal(canStandInTianfu(east.x, east.z), false);
  assert.equal(canStandInTianfu(east.x + east.radius + 0.5, east.z), true);
});

test('the player follows the ground and the rider blends from walking to the handlebar pose', () => {
  const city = createTianfuScene();
  try {
    city.setPlayerTransform(TIANFU_ORIGIN, Math.PI);
    assert.ok(Math.abs(city.player.position.y - tianfuGroundHeight(0, 0)) < 0.01);
    const foot = city.player.getObjectByName('sneaker');
    const hand = city.player.getObjectByName('hand');
    const scooter = city.player.getObjectByName('shared-scooter');
    assert.equal(scooter.visible, false);
    assert.ok(city.player.getObjectByName('face-and-helmet'));
    const restZ = foot.position.z;
    city.animatePlayer(0.1, 0.5, false);
    assert.ok(Math.abs(foot.position.z - restZ) > 0.05);
    for (let frame = 0; frame < 60; frame++) city.animatePlayer(1 / 60, 0, false);
    assert.ok(Math.abs(foot.position.z - restZ) < 0.001);
    for (let frame = 0; frame < 60; frame++) city.animatePlayer(1 / 60, 0, true);
    assert.equal(scooter.visible, true);
    assert.ok(Math.abs(hand.position.z - 0.60) < 0.001);
    assert.ok(Math.abs(hand.position.y - 1.11) < 0.001);
    for (let frame = 0; frame < 60; frame++) city.animatePlayer(1 / 60, 0, false);
    assert.equal(scooter.visible, false);
  } finally {
    city.dispose();
  }
});

test('a Chunxi save keeps the wallet and order through the relocation to Tianfu', () => {
  const values = new Map();
  const storage = { getItem: (key) => values.get(key), setItem: (key, value) => values.set(key, value) };
  const legacyPlayer = createPlayerState();
  const legacy = createLocalDelivery(legacyPlayer, storage, () => 0);
  const oldOrder = legacy.dispatch({ action: 'accept' }, true).profile.order;
  legacyPlayer.position = { ...oldOrder.pickup };
  legacy.dispatch({ action: 'pickup', orderId: oldOrder.id }, false);
  assert.equal(JSON.parse(values.get(LOCAL_SAVE_KEY)).layout, undefined);

  let player = createPlayerState();
  const local = createLocalDelivery(player, storage, () => 10, 'tianfu');
  assert.deepEqual(player.position, TIANFU_ORIGIN);
  const { balance, order } = local.dispatch({ action: 'sync' }, false).profile;
  assert.equal(balance, '60');
  assert.equal(order.id, oldOrder.id);
  assert.equal(order.status, 'heading_to_delivery');
  assert.deepEqual(order.delivery, TIANFU_ROUTES[0].delivery);
  const { x, z } = order.delivery;
  player.position = { x, z };
  const settled = local.dispatch({ action: 'deliver', orderId: order.id }, false).profile;
  assert.equal(settled.balance, '96');
  player = createPlayerState();
  const reloaded = createLocalDelivery(player, storage, () => 20, 'tianfu');
  assert.deepEqual(player.position, { x, z });
  assert.equal(reloaded.dispatch({ action: 'deliver', orderId: order.id }, false).profile.messages.length, 1);
});
