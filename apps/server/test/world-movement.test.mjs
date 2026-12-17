import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
  advanceWorldPlayer,
  parseWorldMovement,
} from '../src/features/world/player-movement.ts';

test('accepts only finite, bounded movement vectors', () => {
  assert.deepEqual(parseWorldMovement({ x: 0.5, z: -1 }), { x: 0.5, z: -1 });
  assert.deepEqual(parseWorldMovement({ x: 1, z: 1 }), { x: 1, z: 1 });
  assert.equal(parseWorldMovement(null), null);
  assert.equal(parseWorldMovement({ x: Number.NaN, z: 0 }), null);
  assert.equal(parseWorldMovement({ x: 2, z: 0 }), null);
  assert.equal(parseWorldMovement({ x: 1, z: 1.1 }), null);
});

test('applies authoritative, frame-rate-independent movement and smooth facing', () => {
  const player = { x: 0, z: 0, facing: Math.PI };

  advanceWorldPlayer(player, { x: 0, z: -1 }, 0.1);
  assert.equal(player.z, -0.5);
  assert.ok(Math.abs(player.facing - Math.PI) < 1e-10);

  const thirtyFpsPlayer = { x: 0, z: 0, facing: 0 };
  const sixtyFpsPlayer = { x: 0, z: 0, facing: 0 };
  for (let frame = 0; frame < 30; frame += 1) {
    advanceWorldPlayer(thirtyFpsPlayer, { x: 1, z: -1 }, 1 / 30);
  }
  for (let frame = 0; frame < 60; frame += 1) {
    advanceWorldPlayer(sixtyFpsPlayer, { x: 1, z: -1 }, 1 / 60);
  }

  assert.ok(Math.abs(thirtyFpsPlayer.x - sixtyFpsPlayer.x) < 1e-10);
  assert.ok(Math.abs(thirtyFpsPlayer.z - sixtyFpsPlayer.z) < 1e-10);
  assert.ok(Math.abs(thirtyFpsPlayer.facing - sixtyFpsPlayer.facing) < 1e-10);
});

test('prevents movement outside the shared city boundaries', () => {
  const player = { x: 19.9, z: -19.9, facing: 0 };

  advanceWorldPlayer(player, { x: 1, z: -1 }, 1);

  assert.equal(player.x, 20);
  assert.equal(player.z, -20);
});
