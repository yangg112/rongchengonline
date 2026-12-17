export const CITY_ROOM_NAME = 'city';
export const CITY_MOVE_MESSAGE = 'move';
export const CITY_SIMULATION_HZ = 20;
export const CITY_STEP_SECONDS = 1 / CITY_SIMULATION_HZ;
export const CITY_PLAYER_SPEED = 5;
export const CITY_VEHICLE_SPEED = 7;
export const CITY_VEHICLE_UPGRADED_SPEED = 9;
export const CITY_VEHICLE_UPGRADE_COST = 120;
export const CITY_VEHICLE_MESSAGE = 'vehicle';
export const CITY_VEHICLE_UPDATE_MESSAGE = 'vehicle:update';
export const CITY_WORLD_LIMIT = 20;
export const CITY_PLAYER_LIMIT = 50;

export interface CityMovementInput {
  x: number;
  z: number;
}

export interface CityMoveInputMessage extends CityMovementInput {
  sequence: number;
}

export interface CityPlayerSnapshot extends CityMovementInput {
  facing: number;
  lastProcessedInputSequence: number;
  mounted: boolean;
  vehicleUpgraded: boolean;
}

export interface CityRoomSnapshot {
  players: ReadonlyMap<string, CityPlayerSnapshot>;
}

export interface VehicleState {
  mounted: boolean;
  upgraded: boolean;
}

export function cityMovementSpeed(mounted = false, upgraded = false): number {
  if (!mounted) return CITY_PLAYER_SPEED;
  return upgraded ? CITY_VEHICLE_UPGRADED_SPEED : CITY_VEHICLE_SPEED;
}

export type VehicleCommand = { mounted: boolean };

export interface VehicleUpdate {
  error?: 'phone_open' | 'vehicle_unavailable';
}

export * from './delivery.js';
export * from './city-map.js';

