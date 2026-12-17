import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createPlayerState, updatePlayer, wrapAngle } from '../src/simulation/player.ts';

test('keeps the player stationary without movement input', () => {
  const player = createPlayerState();

  updatePlayer(player, { x: 0, z: 0 }, 1);

  assert.deepEqual(player.position, { x: 0, z: 0 });
  assert.equal(player.facing, Math.PI);
});

test('faces the last movement direction and keeps facing while idle', () => {
  const player = createPlayerState();

  updatePlayer(player, { x: 1, z: 0 }, 0.5);
  assert.ok(Math.abs(player.facing - Math.PI / 2) < 1e-3);

  const facingWhileMoving = player.facing;
  updatePlayer(player, { x: 0, z: 0 }, 0.5);
  assert.equal(player.facing, facingWhileMoving);
});

test('moves forward again after moving backward without using the old facing angle', () => {
  const player = createPlayerState();

  updatePlayer(player, { x: 0, z: 1 }, 0.25);
  const afterBackward = { ...player.position };
  updatePlayer(player, { x: 0, z: -1 }, 0.25);

  assert.ok(afterBackward.z > 0);
  assert.ok(Math.abs(player.position.z) < 1e-10);
});

test('smooths visual facing along the shortest path across the angle boundary', () => {
  const player = createPlayerState();
  player.facing = 3.1;

  updatePlayer(player, { x: 0.03, z: -1 }, 1 / 60);

  assert.ok(player.facing > 3.1);
  assert.ok(player.facing <= Math.PI);
  assert.ok(player.facing >= -Math.PI);
});

test('keeps displacement and turn response consistent at different frame rates', () => {
  const atThirtyFps = createPlayerState();
  const atSixtyFps = createPlayerState();

  for (let frame = 0; frame < 30; frame += 1) {
    updatePlayer(atThirtyFps, { x: 1, z: -1 }, 1 / 30);
  }
  for (let frame = 0; frame < 60; frame += 1) {
    updatePlayer(atSixtyFps, { x: 1, z: -1 }, 1 / 60);
  }

  assert.ok(Math.abs(atThirtyFps.position.x - atSixtyFps.position.x) < 1e-10);
  assert.ok(Math.abs(atThirtyFps.position.z - atSixtyFps.position.z) < 1e-10);
  assert.ok(Math.abs(atThirtyFps.facing - atSixtyFps.facing) < 1e-10);
});

test('wraps large positive and negative angles into one full turn', () => {
  assert.ok(Math.abs(wrapAngle(8 * Math.PI + 0.4) - 0.4) < 1e-10);
  assert.ok(Math.abs(wrapAngle(-8 * Math.PI - 0.4) + 0.4) < 1e-10);
});

test('moves the player in each WASD direction', async (t) => {
  const directions = [
    { key: 'W', input: { x: 0, z: -1 }, expected: { x: 0, z: -5 } },
    { key: 'A', input: { x: -1, z: 0 }, expected: { x: -5, z: 0 } },
    { key: 'S', input: { x: 0, z: 1 }, expected: { x: 0, z: 5 } },
    { key: 'D', input: { x: 1, z: 0 }, expected: { x: 5, z: 0 } },
  ];

  for (const direction of directions) {
    await t.test(direction.key, () => {
      const player = createPlayerState();

      updatePlayer(player, direction.input, 1);

      assert.deepEqual(player.position, direction.expected);
    });
  }
});

test('normalizes diagonal input to the same speed as cardinal movement', () => {
  const player = createPlayerState();

  updatePlayer(player, { x: 1, z: -1 }, 1);

  assert.ok(Math.abs(Math.hypot(player.position.x, player.position.z) - 5) < 1e-10);
  assert.ok(Math.abs(player.position.x - 5 / Math.sqrt(2)) < 1e-10);
  assert.ok(Math.abs(player.position.z + 5 / Math.sqrt(2)) < 1e-10);
});

test('keeps the player inside all four scene boundaries', async (t) => {
  const edges = [
    { position: { x: 20, z: 0 }, input: { x: 1, z: 0 } },
    { position: { x: -20, z: 0 }, input: { x: -1, z: 0 } },
    { position: { x: 0, z: 20 }, input: { x: 0, z: 1 } },
    { position: { x: 0, z: -20 }, input: { x: 0, z: -1 } },
  ];

  for (const edge of edges) {
    await t.test(JSON.stringify(edge.position), () => {
      const player = createPlayerState();
      player.position = { ...edge.position };

      updatePlayer(player, edge.input, 1);

      assert.deepEqual(player.position, edge.position);
    });
  }
});
