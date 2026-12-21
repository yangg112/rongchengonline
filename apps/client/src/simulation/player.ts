import { cityMovementSpeed, CITY_WORLD_LIMIT } from '@rongcheng/shared';
const TURN_RESPONSE = 16;
const FULL_TURN = Math.PI * 2;

export interface PlayerPosition {
  x: number;
  z: number;
}

export interface PlayerState {
  position: PlayerPosition;
  facing: number;
  mounted: boolean;
  vehicleUpgraded: boolean;
}

export interface MovementInput {
  x: number;
  z: number;
}

export function createPlayerState(): PlayerState {
  return {
    position: { x: 0, z: 0 },
    facing: Math.PI,
    mounted: false,
    vehicleUpgraded: false,
  };
}

export function wrapAngle(angle: number): number {
  const wrapped = (angle + Math.PI) % FULL_TURN;
  return (wrapped < 0 ? wrapped + FULL_TURN : wrapped) - Math.PI;
}

export function updatePlayer(
  player: PlayerState,
  input: MovementInput,
  deltaSeconds: number,
  move?: (position: PlayerPosition, dx: number, dz: number) => void,
  speed = cityMovementSpeed(player.mounted, player.vehicleUpgraded),
): void {
  const inputLength = Math.hypot(input.x, input.z);
  const scale = inputLength > 1 ? 1 / inputLength : 1;
  const elapsedSeconds = Math.max(0, deltaSeconds);
  const distance = speed * elapsedSeconds;

  const startX = player.position.x;
  const startZ = player.position.z;
  const dx = input.x * scale * distance;
  const dz = input.z * scale * distance;
  if (move) {
    if (dx !== 0 || dz !== 0) move(player.position, dx, dz);
  } else {
    player.position.x = Math.max(-CITY_WORLD_LIMIT, Math.min(CITY_WORLD_LIMIT, startX + dx));
    player.position.z = Math.max(-CITY_WORLD_LIMIT, Math.min(CITY_WORLD_LIMIT, startZ + dz));
  }

  const facingX = move ? player.position.x - startX : input.x;
  const facingZ = move ? player.position.z - startZ : input.z;
  if (facingX !== 0 || facingZ !== 0) {
    const targetFacing = Math.atan2(facingX, facingZ);
    const angleDifference = wrapAngle(targetFacing - player.facing);
    const turnAmount = 1 - Math.exp(-TURN_RESPONSE * elapsedSeconds);
    player.facing = wrapAngle(player.facing + angleDifference * turnAmount);
  }
}
