import type { CityMovementInput } from '@rongcheng/shared';

type Point = readonly [number, number];
type Rectangle = readonly [number, number, number, number];
type SliceSign = [x: number, z: number, y: number, yaw: number, width: number, label: number, height?: number];
export type SlicePolygon = { outline: Point[]; holes: Point[][] };
export type SliceZone = {
  id: string;
  previewOnly?: boolean;
  bounds: Rectangle;
  origin: Point;
  buildings: SlicePolygon[];
  water: SlicePolygon[];
  roads: Point[][];
  signs: SliceSign[];
  street?: { file: string; origin: Point; bounds: Rectangle; centerline: Point[]; signs: SliceSign[] };
};
export type SliceData = {
  attribution: string;
  sourceCommit: string;
  labels: string[];
  signSubtitles?: Record<number, string>;
  zones: SliceZone[];
  route: Point[];
};

export const SLICE_ORIGIN = { x: 0, z: 4 };
export const SLICE_BOUNDS: Rectangle = [-30, -83, 203, 84];
export const SLICE_STOPS = [
  { x: 119, z: 18, name: '春熙小食铺' },
  { x: 134, z: 37, name: '南街签收点' },
  { x: 151, z: 35, name: '盖碗茶馆' },
] as const;
export const SLICE_ROUTES = SLICE_STOPS.map((pickup, index) => ({
  pickup, delivery: SLICE_STOPS[(index + 1) % SLICE_STOPS.length]!, reward: [36, 32, 34][index]!,
}));

const cellSize = 8;
const clearance = 0.30;
const key = (x: number, z: number) => Math.floor(x / cellSize) + ':' + Math.floor(z / cellSize);

function insideRect(x: number, z: number, bounds: Rectangle): boolean {
  return x >= bounds[0] && x <= bounds[2] && z >= bounds[1] && z <= bounds[3];
}

function insideRing(x: number, z: number, ring: Point[]): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [ax, az] = ring[i]!, [bx, bz] = ring[j]!;
    if ((az > z) !== (bz > z) && x < ax + (bx - ax) * (z - az) / (bz - az)) inside = !inside;
  }
  return inside;
}

function nearRing(x: number, z: number, ring: Point[]): boolean {
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [ax, az] = ring[i]!, [bx, bz] = ring[j]!;
    const dx = bx - ax, dz = bz - az, length = dx * dx + dz * dz;
    const along = length ? Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / length)) : 0;
    if ((x - ax - along * dx) ** 2 + (z - az - along * dz) ** 2 < clearance ** 2) return true;
  }
  return false;
}

export function createSliceCollision(zones: SliceZone[]) {
  const cells = new Map<string, SlicePolygon[]>();
  const buildings = new Set(zones.flatMap((zone) => zone.buildings));
  for (const zone of zones) {
    for (const polygon of [...zone.buildings, ...zone.water]) {
      const xs = polygon.outline.map(([x]) => x), zs = polygon.outline.map(([, z]) => z);
      for (let x = Math.floor((Math.min(...xs) - clearance) / cellSize);
        x <= Math.floor((Math.max(...xs) + clearance) / cellSize); x++) {
        for (let z = Math.floor((Math.min(...zs) - clearance) / cellSize);
          z <= Math.floor((Math.max(...zs) + clearance) / cellSize); z++) {
          const cell = x + ':' + z;
          if (!cells.has(cell)) cells.set(cell, []);
          cells.get(cell)!.push(polygon);
        }
      }
    }
  }
  const obstructed = (x: number, z: number, camera = false): boolean => {
    for (const shape of cells.get(key(x, z)) ?? []) {
      if (camera && !buildings.has(shape)) continue;
      if (nearRing(x, z, shape.outline) || shape.holes.some((hole) => nearRing(x, z, hole))) return true;
      if (insideRing(x, z, shape.outline) && !shape.holes.some((hole) => insideRing(x, z, hole))) return true;
    }
    return false;
  };
  const canStand = (x: number, z: number) =>
    zones.some((zone) => insideRect(x, z, zone.bounds)) && !obstructed(x, z);
  return {
    canStand,
    move(position: CityMovementInput, dx: number, dz: number): void {
      const count = Math.max(1, Math.ceil(Math.hypot(dx, dz) / .23));
      for (let index = 0; index < count; index++) {
        const x = position.x + dx / count, z = position.z + dz / count;
        if (canStand(x, z)) Object.assign(position, { x, z });
        else {
          if (canStand(x, position.z)) position.x = x;
          if (canStand(position.x, z)) position.z = z;
        }
      }
    },
    cameraClearance(x: number, z: number, awayX: number, awayZ: number, distance: number): number {
      for (let test = .35; test <= distance; test += .27) {
        if (obstructed(x + awayX * test, z + awayZ * test, true)) return Math.max(.18, test - .29);
      }
      return distance;
    },
  };
}
