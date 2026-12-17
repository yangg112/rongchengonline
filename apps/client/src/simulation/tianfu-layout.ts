import type { CityMovementInput } from '@rongcheng/shared';

export const TIANFU_LIMIT = 56;
export const TIANFU_ORIGIN = { x: 0, z: 0 } as const;
export const TIANFU_DISTRICT_ID = 'tianfu-square';
export const TIANFU_NAME = '天府广场';

type Footprint = { x: number; z: number; width: number; depth: number };
export const TIANFU_PLAZA = { x: 0, z: 0, width: 64, depth: 62 };
export const TIANFU_BASIN = { x: 0, z: 0, width: 48, depth: 37 };
export const TIANFU_ROADS: readonly Footprint[] = [
  { x: 0, z: -35, width: 160, depth: 8 },
  { x: 0, z: 35, width: 160, depth: 8 },
  { x: -35.5, z: 0, width: 7, depth: 78 },
  { x: 35.5, z: 0, width: 7, depth: 78 },
  { x: 0, z: 68, width: 11, depth: 28 },
];

type RoadBranch = { width: number; points: readonly CityMovementInput[] };
export const TIANFU_ROAD_BRANCHES: readonly RoadBranch[] = [-1, 1].flatMap((side) => [
  // The northbound roads flank the museum forecourt. At the south end the
  // carriageways split around the pedestrian island on the city axis.
  { width: 5.4, points: [
    { x: side * 35.5, z: -32 }, { x: side * 35.5, z: -47 }, { x: side * 32, z: -60 },
    { x: side * 25, z: -74 }, { x: side * 19, z: -86 },
  ] },
  { width: 4.4, points: [
    { x: side * 8, z: 35 }, { x: side * 8.2, z: 43 }, { x: side * 6.3, z: 49 },
    { x: side * 3, z: 54 }, { x: side * 2.6, z: 61 },
  ] },
]);

export const TIANFU_FORECOURT = { x: 0, z: -49, width: 47, depth: 21, name: '科技馆前广场' };
export const TIANFU_MUSEUM = { x: 0, z: -68.3, width: 32, depth: 13, name: '四川科技馆' };

export const TIANFU_EXITS = [
  { x: 22.4, z: -50, name: '中轴向北', street: '沿科技馆东侧', arrow: '↗', yaw: 0 },
  { x: 24, z: -31.2, name: '春熙路方向', street: '蜀都大道 · 人民东路', arrow: '→', yaw: 0 },
  { x: 0, z: 46, name: '人民南路方向', street: '中轴向南', arrow: '↑', yaw: Math.PI },
  { x: -24, z: -31.2, name: '人民公园方向', street: '人民西路', arrow: '←', yaw: 0 },
] as const;

export const TIANFU_STOPS = {
  tea: { x: -17, z: -19, name: '北沿茶铺' },
  east: { x: 19, z: 19, name: '东环便民驿站' },
  west: { x: -14, z: 25, name: '南缘签收点' },
} as const;

export const TIANFU_ROUTES = [
  { pickup: TIANFU_STOPS.tea, delivery: TIANFU_STOPS.east, reward: 36 },
  { pickup: TIANFU_STOPS.east, delivery: TIANFU_STOPS.west, reward: 32 },
  { pickup: TIANFU_STOPS.west, delivery: TIANFU_STOPS.tea, reward: 34 },
] as const;

export const TIANFU_BUILDINGS = [
  { x: -42.8, z: -48, width: 16, depth: 13, height: 8, style: 'colonnade' },
  { x: 43.5, z: -48, width: 18, depth: 14, height: 8, style: 'terrace' },
  { x: -48, z: -17, width: 13, depth: 18, height: 13, style: 'tower' },
  { x: -48, z: 10, width: 15.5, depth: 30, height: 13.3, style: 'museum' },
  { x: 49.5, z: 3.5, width: 15.5, depth: 26, height: 9, style: 'glass' },
  { x: 49, z: 23, width: 13, depth: 9, height: 12, style: 'terrace' },
  { x: -18, z: 49, width: 16, depth: 12, height: 8, style: 'terrace' },
  { x: 26, z: 49, width: 19, depth: 12, height: 12, style: 'tower' },
  { x: 46, z: 48, width: 12, depth: 14, height: 7, style: 'colonnade' },
  { x: -40, z: 48, width: 15, depth: 13, height: 9, style: 'terrace' },
] as const;

export const TIANFU_RINGS = [
  { x: -10.6, z: 1.6, radius: 4.65, name: '西侧金色喷泉' },
  { x: 10.7, z: -0.7, radius: 6.15, name: '东侧下沉广场' },
] as const;
const sideGardens = [-1, 1].flatMap((side) => [
  { x: side * 28, z: -11.5, width: 5.4, depth: 21 },
  { x: side * 28, z: 11.5, width: 5.4, depth: 21 },
]);
export const TIANFU_GARDENS = [
  ...sideGardens,
  ...[-1, 1].flatMap((side) => [
    { x: side * 15, z: -27.5, width: 13, depth: 2.2 },
    { x: side * 7.5, z: 28.7, width: 6.5, depth: 2.1 },
    { x: side * 13.3, z: -45, width: 5.5, depth: 11.5 },
    { x: side * 21, z: -16, width: 7, depth: 9 },
    { x: side * 21, z: 13.2, width: 7, depth: 8 },
  ]),
  { x: 48, z: -19, width: 14, depth: 10.8 },
];

export const TIANFU_KIOSKS = [
  { x: -17, z: -23, width: 4, depth: 2.5, label: TIANFU_STOPS.tea.name, yaw: 0 },
  { x: 22, z: 18, width: 3.8, depth: 2.5, label: TIANFU_STOPS.east.name, yaw: -Math.PI / 2 },
  { x: -14, z: 29, width: 3.8, depth: 2.5, label: TIANFU_STOPS.west.name, yaw: 0 },
] as const;

export const TIANFU_NORTH_PEDESTAL = { x: 4.3, z: -27, width: 3.8, depth: 2.8 };
const blockedFootprints = [...TIANFU_BUILDINGS, ...TIANFU_GARDENS, ...TIANFU_KIOSKS,
  ...TIANFU_EXITS.map(({ x, z }) => ({ x, z, width: 0.55, depth: 0.55 })), TIANFU_NORTH_PEDESTAL];

// The accessible paving is almost level. Inside the east ring the surface drops
// to the lower court, which is separated from the player route by the railing.
export function tianfuGroundHeight(x: number, z: number): number {
  const radius = Math.hypot(x / (TIANFU_BASIN.width / 2), z / (TIANFU_BASIN.depth / 2));
  const falloff = Math.max(0, Math.min(1, (radius - 0.65) / 0.35));
  const bowl = falloff >= 1 ? 0 : -0.36 * (1 - falloff * falloff * (3 - 2 * falloff));
  const east = TIANFU_RINGS[1];
  const setback = east.radius - Math.hypot(x - east.x, z - east.z);
  const well = Math.max(0, Math.min(1, (setback - 0.34) / 1.03));
  return bowl - 3.18 * (well * well * (3 - 2 * well));
}

export function canStandInTianfu(x: number, z: number): boolean {
  const clearance = 0.38;
  if (!Number.isFinite(x) || !Number.isFinite(z) || Math.max(Math.abs(x), Math.abs(z)) > TIANFU_LIMIT) return false;
  if (blockedFootprints.some((box) => Math.abs(x - box.x) < box.width * 0.5 + clearance
    && Math.abs(z - box.z) < box.depth * 0.5 + clearance)) return false;
  return TIANFU_RINGS.every((ring) => Math.hypot(x - ring.x, z - ring.z) >= ring.radius + clearance);
}

export function moveWithinTianfu(position: CityMovementInput, dx: number, dz: number): void {
  // Substeps keep a long frame at riding speed from skipping thin obstacles.
  const steps = Math.max(1, Math.ceil(Math.hypot(dx, dz) / 0.25));
  for (let index = 0; index < steps; index++) {
    const x = Math.max(-TIANFU_LIMIT, Math.min(TIANFU_LIMIT, position.x + dx / steps));
    const z = Math.max(-TIANFU_LIMIT, Math.min(TIANFU_LIMIT, position.z + dz / steps));
    if (canStandInTianfu(x, z)) {
      position.x = x;
      position.z = z;
    } else {
      if (canStandInTianfu(x, position.z)) position.x = x;
      if (canStandInTianfu(position.x, z)) position.z = z;
    }
  }
}

export function tianfuCameraClearance(x: number, z: number, awayX: number, awayZ: number, distance: number): number {
  const stepDistance = 0.25;
  for (let offset = stepDistance; offset <= distance + stepDistance; offset += stepDistance) {
    const testedOffset = Math.min(offset, distance);
    const cameraX = x + awayX * testedOffset;
    const cameraZ = z + awayZ * testedOffset;
    if (TIANFU_BUILDINGS.some((box) => Math.abs(cameraX - box.x) < box.width / 2 + 0.22
      && Math.abs(cameraZ - box.z) < box.depth / 2 + 0.22)) return Math.max(0.16, offset - stepDistance);
  }
  return distance;
}
