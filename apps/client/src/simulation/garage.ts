export const vehicles = {
  // metres per second. Gear 1 remains controllable in narrow streets while
  // cruise and fast gears are clearly quicker than walking.
  bicycle: { name: '城市自行车', kind: '自行车', price: 0, model: 'bicycle.glb', speeds: [6.2, 12.0, 16.0] },
  scooter: { name: '青釉电摩', kind: '电摩', price: 120, model: 'scooter.glb', speeds: [7.5, 14.0, 20.0] },
} as const;

export type VehicleId = keyof typeof vehicles;
export type RideGear = 0 | 1 | 2;
export type GarageState = { version: 1; owned: VehicleId[]; selected: VehicleId; gear: RideGear };
export const gears = ['慢行', '巡航', '快行'] as const;

export function isVehicleId(value: unknown): value is VehicleId {
  return typeof value==='string' && Object.hasOwn(vehicles,value);
}

export function restoreGarage(value: unknown, paidUpgrade: boolean): GarageState {
  const source = value && typeof value==='object' ? value as Partial<GarageState> : undefined;
  if (source?.version!==1 || paidUpgrade && !(Array.isArray(source.owned) && source.owned.includes('scooter'))) {
    return paidUpgrade
      ? {version:1,owned:['bicycle','scooter'],selected:'scooter',gear:1}
      : {version:1,owned:['bicycle'],selected:'bicycle',gear:1};
  }
  const owned: VehicleId[] = ['bicycle'];
  if (Array.isArray(source.owned) && source.owned.includes('scooter')) owned.push('scooter');
  return {version:1,owned,selected:isVehicleId(source.selected) && owned.includes(source.selected)?source.selected:'bicycle',
    gear:source.gear===0 || source.gear===2 ? source.gear : 1};
}

export function rideLimit(garage: GarageState): number {
  return vehicles[garage.selected].speeds[garage.gear];
}
