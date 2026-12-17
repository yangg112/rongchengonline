import {
  cityMovementSpeed,
  CITY_STEP_SECONDS,
  CITY_WORLD_LIMIT,
  type CityMoveInputMessage,
  type CityMovementInput,
  type CityPlayerSnapshot,
} from '@rongcheng/shared';
import type { PlayerState } from './player.js';

const MAX_PENDING_STEPS = 40;
const POSITION_RESPONSE = 12;
const POSITION_EPSILON = 0.001;

function clampPosition(value: number): number {
  return Math.max(-CITY_WORLD_LIMIT, Math.min(CITY_WORLD_LIMIT, value));
}

export function createMovementSync(send: (command: CityMoveInputMessage) => void) {
  const pending: CityMoveInputMessage[] = [];
  let snapshot: CityPlayerSnapshot | undefined;
  let sequence = 0;
  let accumulatedTime = 0;
  let accumulatedX = 0;
  let accumulatedZ = 0;

  return {
    receiveSnapshot(player: PlayerState, next: CityPlayerSnapshot): boolean {
      const first = snapshot === undefined;
      const speedChanged = cityMovementSpeed(snapshot?.mounted, snapshot?.vehicleUpgraded)
        !== cityMovementSpeed(next.mounted, next.vehicleUpgraded);
      snapshot = {
        x: next.x,
        z: next.z,
        facing: next.facing,
        lastProcessedInputSequence: next.lastProcessedInputSequence,
        mounted: next.mounted,
        vehicleUpgraded: next.vehicleUpgraded,
      };
      player.mounted = next.mounted;
      player.vehicleUpgraded = next.vehicleUpgraded;
      if (speedChanged) {
        accumulatedTime = 0;
        accumulatedX = 0;
        accumulatedZ = 0;
      }

      if (first) {
        player.position.x = next.x;
        player.position.z = next.z;
        player.facing = next.facing;
        sequence = next.lastProcessedInputSequence;
      }
      while (pending[0] && pending[0].sequence <= next.lastProcessedInputSequence) {
        pending.shift();
      }
      return first;
    },

    update(player: PlayerState, movement: CityMovementInput, deltaSeconds: number): void {
      if (!snapshot || deltaSeconds <= 0) {
        return;
      }

      let remaining = deltaSeconds;
      while (remaining > 1e-8) {
        const duration = Math.min(remaining, CITY_STEP_SECONDS - accumulatedTime);
        accumulatedX += movement.x * duration;
        accumulatedZ += movement.z * duration;
        accumulatedTime += duration;
        remaining -= duration;

        if (accumulatedTime < CITY_STEP_SECONDS - 1e-8) {
          break;
        }

        if (accumulatedX !== 0 || accumulatedZ !== 0) {
          const command = {
            sequence: ++sequence,
            x: Math.max(-1, Math.min(1, accumulatedX / CITY_STEP_SECONDS)),
            z: Math.max(-1, Math.min(1, accumulatedZ / CITY_STEP_SECONDS)),
          };
          if (pending.length >= MAX_PENDING_STEPS) {
            pending.shift();
          }
          pending.push(command);
          send(command);
        }
        accumulatedTime = 0;
        accumulatedX = 0;
        accumulatedZ = 0;
      }

      const speed = cityMovementSpeed(snapshot.mounted, snapshot.vehicleUpgraded);
      const distancePerStep = speed * CITY_STEP_SECONDS;
      let expectedX = snapshot.x;
      let expectedZ = snapshot.z;
      for (const command of pending) {
        expectedX = clampPosition(expectedX + command.x * distancePerStep);
        expectedZ = clampPosition(expectedZ + command.z * distancePerStep);
      }
      expectedX = clampPosition(expectedX + accumulatedX * speed);
      expectedZ = clampPosition(expectedZ + accumulatedZ * speed);

      const errorX = expectedX - player.position.x;
      const errorZ = expectedZ - player.position.z;
      const response = Math.hypot(errorX, errorZ) < POSITION_EPSILON
        ? 1
        : 1 - Math.exp(-POSITION_RESPONSE * deltaSeconds);
      player.position.x += errorX * response;
      player.position.z += errorZ * response;
    },

    discardPartialInput(): void {
      accumulatedTime = 0;
      accumulatedX = 0;
      accumulatedZ = 0;
    },

    reset(): void {
      snapshot = undefined;
      sequence = 0;
      pending.length = 0;
      accumulatedTime = 0;
      accumulatedX = 0;
      accumulatedZ = 0;
    },
  };
}
