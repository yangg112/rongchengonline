import assert from 'node:assert/strict';
import { test } from 'node:test';
import { CITY_PLAYER_SPEED, CITY_STEP_SECONDS } from '@rongcheng/shared';
import { createMovementSync } from '../src/simulation/movement-sync.ts';
import { createPlayerState, updatePlayer } from '../src/simulation/player.ts';

const idle = { x: 0, z: 0 };
const forward = { x: 0, z: -1 };

test('sends short taps at their actual duration and skips idle packets', () => {
  const sent = [];
  const sync = createMovementSync((command) => sent.push(command));
  const player = createPlayerState();
  sync.receiveSnapshot(player, { x: 0, z: 0, facing: Math.PI, lastProcessedInputSequence: 0 });

  sync.update(player, forward, CITY_STEP_SECONDS / 2);
  sync.update(player, idle, CITY_STEP_SECONDS / 2);
  sync.update(player, idle, CITY_STEP_SECONDS);
  assert.deepEqual(sent, [{ sequence: 1, x: 0, z: -0.5 }]);
});

test('replays only unacknowledged steps and smoothly corrects prediction errors', () => {
  const sync = createMovementSync(() => {});
  const player = createPlayerState();
  const stepDistance = CITY_STEP_SECONDS * CITY_PLAYER_SPEED;
  sync.receiveSnapshot(player, { x: 0, z: 0, facing: Math.PI, lastProcessedInputSequence: 0 });
  for (let step = 0; step < 2; step++) {
    updatePlayer(player, forward, CITY_STEP_SECONDS);
    sync.update(player, forward, CITY_STEP_SECONDS);
  }

  sync.receiveSnapshot(player, { x: 0, z: -stepDistance, facing: Math.PI, lastProcessedInputSequence: 1 });
  sync.update(player, idle, CITY_STEP_SECONDS);
  assert.equal(player.position.z, -2 * stepDistance);

  sync.receiveSnapshot(player, { x: 0, z: 0, facing: Math.PI, lastProcessedInputSequence: 2 });
  sync.update(player, idle, CITY_STEP_SECONDS);
  assert.ok(player.position.z > -2 * stepDistance && player.position.z < 0);
  for (let step = 0; step < 30; step++) {
    sync.update(player, idle, CITY_STEP_SECONDS);
  }
  assert.ok(Math.abs(player.position.z) < 0.002);
});

test('switches between riding speeds on authoritative snapshots without replaying the old input', () => {
  const sent = [];
  const sync = createMovementSync((command) => sent.push(command));
  const player = createPlayerState();
  const start = { x: 0, z: 0, facing: Math.PI, lastProcessedInputSequence: 0 };
  sync.receiveSnapshot(player, { ...start, mounted: false, vehicleUpgraded: false });
  sync.update(player, forward, CITY_STEP_SECONDS);
  sync.update(player, forward, CITY_STEP_SECONDS / 2);

  // The server acknowledges the walking input and publishes the change in driving state.
  sync.receiveSnapshot(player, { ...start, lastProcessedInputSequence: 1, mounted: true, vehicleUpgraded: false });
  player.position.z = 0;
  updatePlayer(player, forward, CITY_STEP_SECONDS);
  sync.update(player, forward, CITY_STEP_SECONDS);
  assert.ok(Math.abs(player.position.z + 7 * CITY_STEP_SECONDS) < 1e-10);
  assert.deepEqual(sent, [
    { sequence: 1, x: 0, z: -1 },
    { sequence: 2, x: 0, z: -1 },
  ]);

  const z = player.position.z;
  sync.receiveSnapshot(player, { ...start, z, lastProcessedInputSequence: 2, mounted: true, vehicleUpgraded: true });
  updatePlayer(player, forward, CITY_STEP_SECONDS);
  sync.update(player, forward, CITY_STEP_SECONDS);
  assert.ok(Math.abs(player.position.z - z + 9 * CITY_STEP_SECONDS) < 1e-10);
});
