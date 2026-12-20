import type { CityMovementInput } from '@rongcheng/shared';

type Bounds = readonly [number, number, number, number];
export type V9Stage = {
  revision: 1;
  scale: number;
  bounds: Bounds;
  rows: number;
  columns: number;
  cell: number;
  start: readonly [number, number];
  stops: { position: readonly [number, number]; name: string }[];
  attribution: string;
  textureBytes: number;
  chunks: Record<string, { bounds: Bounds; bytes: number; meshes: number; triangles: number }>;
};

const blocked = -32768;

export function decodeV9Navigation(meta: V9Stage, binary: ArrayBuffer) {
  const { rows, columns, cell, scale, bounds: [west, north, east, south] } = meta;
  if (meta.revision !== 1 || ![cell,scale,west,north,east,south].every(Number.isFinite)
    || cell <= 0 || scale <= 0 || rows !== Math.ceil((south-north)/cell)
    || columns !== Math.ceil((east-west)/cell) || rows <= 0 || columns <= 0
    || rows * columns > 10_000_000 || binary.byteLength % 4 !== 0) throw Error('成都地图导航资料不完整');
  const pixels = new Int16Array(rows*columns);
  const data = new DataView(binary);
  let written = 0;
  for (let i=0; i<data.byteLength; i+=4) {
    const run = data.getUint16(i,true), height = data.getInt16(i+2,true);
    if (!run || written + run > pixels.length) throw Error('成都地图导航长度无效');
    pixels.fill(height,written,written+run);
    written += run;
  }
  if (written !== pixels.length) throw Error('成都地图导航资料缺失');

  const heightValue = (x: number, z: number) => {
    x *= scale; z *= scale;
    if (!Number.isFinite(x) || !Number.isFinite(z) || x<west || x>=east || z<north || z>=south) return blocked;
    return pixels[Math.floor((z-north)/cell)*columns + Math.floor((x-west)/cell)]!;
  };
  const groundHeight = (x: number,z: number) => {
    const result = heightValue(x,z);
    return result===blocked ? 0 : result/(1000*scale);
  };
  const canStand = (x: number,z: number) => heightValue(x,z)!==blocked
    && heightValue(x-.28,z)!==blocked && heightValue(x+.28,z)!==blocked
    && heightValue(x,z-.28)!==blocked && heightValue(x,z+.28)!==blocked;
  const canStep = (current: number,x: number,z: number) =>
    canStand(x,z) && Math.abs(current-heightValue(x,z))<=55;
  return {
    groundHeight, canStand,
    move(position: CityMovementInput, dx: number, dz: number) {
      const steps=Math.max(1,Math.ceil(Math.hypot(dx,dz)/.22));
      for (let i=0;i<steps;i++) {
        const x=position.x+dx/steps, z=position.z+dz/steps;
        const current=heightValue(position.x,position.z);
        if (canStep(current,x,z)) Object.assign(position,{x,z});
        else if (canStep(current,x,position.z)) position.x=x;
        else if (canStep(current,position.x,z)) position.z=z;
      }
    },
    cameraClearance(x: number,z: number,dx: number,dz: number,distance: number) {
      for (let i=1.15;i<distance;i+=.35) {
        if (heightValue(x+dx*i,z+dz*i)===blocked) return Math.max(.75,i-.45);
      }
      return distance;
    },
  };
}

export function districtForV9(x: number,z: number,scale: number) {
  x*=scale; z*=scale;
  if (x < -92.65 && z < -47) return { id:'kuanzhai', name:'宽窄巷子' };
  if (x < -49.5 && x > -100 && z > -16) return { id:'renmin-park', name:'人民公园' };
  if (x > -23 && z < -46) return { id:'tianfu-square', name:'成都体育中心' };
  if (x > -18 && z < -15) return { id:'tianfu-square', name:'四川科技馆' };
  if (x < -24) return { id:'tianfu-square', name:'城西街区' };
  return { id:'tianfu-square', name:'天府广场' };
}
