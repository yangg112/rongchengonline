import {
  cityMovementSpeed, CITY_WORLD_LIMIT,
  type CityMovementInput,
} from '@rongcheng/shared';

export type WorldMovementInput = CityMovementInput;

export interface WorldPlayerState {
  x: number;
  z: number;
  facing: number;
  mounted?: boolean;
  vehicleUpgraded?: boolean;
}

const TURN_SPEED = Math.PI * 8;

function clamp(value: number, minimum: number, maximum: number): number {
  return Math.min(maximum, Math.max(minimum, value));
}

function normalizeAngle(angle: number): number {
  const twoPi = Math.PI * 2;
  const normalized = ((angle + Math.PI) % twoPi + twoPi) % twoPi - Math.PI;
  return normalized === -Math.PI ? Math.PI : normalized;
}

function moveAngleTowards(current: number, target: number, maxDelta: number): number {
  const delta = normalizeAngle(target - current);
  if (Math.abs(delta) <= maxDelta) {
    return normalizeAngle(target);
  }

  return normalizeAngle(current + Math.sign(delta) * maxDelta);
}

export function parseWorldMovement(value: unknown): WorldMovementInput | null {
  if (!value || typeof value !== 'object') {
    return null;
  }

  const candidate = value as Partial<WorldMovementInput>;
  if (
    typeof candidate.x !== 'number'
    || typeof candidate.z !== 'number'
    || !Number.isFinite(candidate.x)
    || !Number.isFinite(candidate.z)
    || Math.abs(candidate.x) > 1
    || Math.abs(candidate.z) > 1
  ) {
    return null;
  }

  return { x: candidate.x, z: candidate.z };
}

export function advanceWorldPlayer(
  player: WorldPlayerState,
  input: WorldMovementInput,
  deltaSeconds: number,
): void {
  if (!Number.isFinite(deltaSeconds) || deltaSeconds <= 0) {
    return;
  }

  const inputLength = Math.hypot(input.x, input.z);
  if (inputLength === 0) {
    return;
  }

  const normalization = Math.max(1, inputLength);
  const directionX = input.x / normalization;
  const directionZ = input.z / normalization;
  const distance = cityMovementSpeed(player.mounted, player.vehicleUpgraded) * deltaSeconds;

  player.x = clamp(player.x + directionX * distance, -CITY_WORLD_LIMIT, CITY_WORLD_LIMIT);
  player.z = clamp(player.z + directionZ * distance, -CITY_WORLD_LIMIT, CITY_WORLD_LIMIT);

  const targetFacing = Math.atan2(directionX, directionZ);
  player.facing = moveAngleTowards(player.facing, targetFacing, TURN_SPEED * deltaSeconds);
}

