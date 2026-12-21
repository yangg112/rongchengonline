import * as THREE from 'three';
import type { PlayerPosition } from '../simulation/player.js';

const FOLLOW_DISTANCE = 6;
const FOLLOW_HEIGHT = 5.2;
const LOOK_HEIGHT = 1.9;
const FOLLOW_RESPONSE = 18;
const CAMERA_TURN_RESPONSE = 8;
const FULL_TURN = Math.PI * 2;

export const chengduCamera = { distance: 12, height: 5.4, lookHeight: 1.65, lookAhead: 3.2, fov: 49 };

interface FollowCameraProfile {
  distance: number;
  height: number;
  lookHeight: number;
  lookAhead: number;
  frameFeet?: boolean;
  clearance?(x: number, z: number, awayX: number, awayZ: number, distance: number): number;
}

export interface FollowCameraState {
  yaw: number;
  targetX: number;
  targetZ: number;
  targetHeight: number;
  distance?: number;
}

export function createFollowCameraState(initialYaw = 0): FollowCameraState {
  return { yaw: initialYaw, targetX: 0, targetZ: 0, targetHeight: 0 };
}

function wrapAngle(angle: number): number {
  const wrapped = (angle + Math.PI) % FULL_TURN;
  return (wrapped < 0 ? wrapped + FULL_TURN : wrapped) - Math.PI;
}

export function updateFollowCamera(
  camera: THREE.PerspectiveCamera,
  target: PlayerPosition,
  targetYaw: number,
  deltaSeconds: number,
  state: FollowCameraState,
  groundHeight = 0,
  profile?: FollowCameraProfile,
): void {
  const elapsedSeconds = Math.max(0, deltaSeconds);
  const positionResponse = 1 - Math.exp(-FOLLOW_RESPONSE * elapsedSeconds);
  const angleDifference = wrapAngle(targetYaw - state.yaw);
  const turnResponse = 1 - Math.exp(-CAMERA_TURN_RESPONSE * elapsedSeconds);
  state.yaw = wrapAngle(state.yaw + angleDifference * turnResponse);
  state.targetX += (target.x - state.targetX) * positionResponse;
  state.targetZ += (target.z - state.targetZ) * positionResponse;
  state.targetHeight += (groundHeight - state.targetHeight) * positionResponse;
  const sine = Math.sin(state.yaw);
  const cosine = Math.cos(state.yaw);
  const preferredDistance = profile?.distance ?? FOLLOW_DISTANCE;
  const available = profile?.clearance?.(state.targetX, state.targetZ, -sine, cosine, preferredDistance) ?? preferredDistance;
  const smoothed = state.distance === undefined || elapsedSeconds === 0
    ? available
    : state.distance + (available - state.distance) * (1 - Math.exp(-elapsedSeconds * 10));
  const distance = Math.min(available, smoothed);
  state.distance = distance;
  const lookAhead = profile?.lookAhead ?? 0;
  const lookHeight = profile?.lookHeight ?? LOOK_HEIGHT;
  const height = profile?.height ?? FOLLOW_HEIGHT;

  camera.position.set(
    state.targetX - sine * distance,
    state.targetHeight + lookHeight + (height - lookHeight) * Math.max(0.55, distance / preferredDistance),
    state.targetZ + cosine * distance,
  );
  // An orbit near a wall can shorten the camera boom drastically. Cap the
  // upward angle so the feet stay above the bottom of the desktop viewport.
  const eye = camera.position.y - state.targetHeight;
  const minDown = Math.atan2(eye,distance) - THREE.MathUtils.degToRad(camera.fov*.46);
  const aim = profile?.frameFeet ? Math.min(lookHeight,eye-Math.tan(minDown)*(distance+lookAhead)) : lookHeight;
  camera.lookAt(state.targetX + sine * lookAhead, aim + state.targetHeight, state.targetZ - cosine * lookAhead);
}
