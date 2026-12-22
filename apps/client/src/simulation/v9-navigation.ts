import type { CityMovementInput } from '@rongcheng/shared';

type Bounds = readonly [number, number, number, number];
type PlanPoint = readonly [number, number];
type Grid = { bounds: Bounds; rows:number; columns:number; cell:number };
export type V9Stage = {
  revision: 2;
  entry: Grid;
  scale: number;
  bounds: Bounds;
  rows: number;
  columns: number;
  cell: number;
  start: readonly [number, number];
  stadiumApproach: readonly [number, number];
  stadiumSteps: Bounds;
  museumApproach?: PlanPoint;
  chunxiApproaches?: { street: PlanPoint; ifs: PlanPoint };
  stops: { position: readonly [number, number]; name: string }[];
  attribution: string;
  textureBytes: number;
  chunks: Record<string, { bounds: Bounds; bytes: number; meshes: number; triangles: number }>;
};

const blocked = -32768;
// The v9 east extension uses 12,432,300 samples at the original spacing.
const maxSamples = 14_000_000;

export function decodeV9Navigation(meta: V9Stage, binary: ArrayBuffer) {
  const { rows, columns, cell, scale, bounds: [west, north, east, south] } = meta;
  const entry=meta.entry;
  function valid(g:Grid) {
    if (!g || !g.bounds || g.bounds.length!==4) return false;
    const [a,b,c,d]=g.bounds;
    return [a,b,c,d,g.cell].every(Number.isFinite) && g.cell>0 && g.columns>0 && g.rows>0
      && g.columns===Math.ceil((c-a)/g.cell) && g.rows===Math.ceil((d-b)/g.cell);
  }
  if (meta.revision!==2 || !Number.isFinite(scale) || scale<=0 || !valid(meta) || !valid(entry)
    || rows*columns+entry.rows*entry.columns>maxSamples || binary.byteLength%4!==0)
    throw Error('成都地图导航资料不完整');
  const pixels = new Int16Array(rows*columns+entry.rows*entry.columns);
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
    const [left,top,right,bottom]=entry.bounds;
    if (x>=left && x<right && z>=top && z<bottom) {
      return pixels[rows*columns+Math.floor((z-top)/entry.cell)*entry.columns+Math.floor((x-left)/entry.cell)]!;
    }
    return pixels[Math.floor((z-north)/cell)*columns + Math.floor((x-west)/cell)]!;
  };
  const groundHeight = (x: number,z: number) => {
    const result = heightValue(x,z);
    return result===blocked ? 0 : result/(1000*scale);
  };
  const canStand = (x: number,z: number) => heightValue(x,z)!==blocked
    && heightValue(x-.28,z)!==blocked && heightValue(x+.28,z)!==blocked
    && heightValue(x,z-.28)!==blocked && heightValue(x,z+.28)!==blocked;
  function canStep(current:number,x:number,z:number,feet?:number) {
    if (!canStand(x,z)) return false;
    const next=heightValue(x,z);
    // Even mid-jump, the player cannot pass through a wall, a pit or an
    // abrupt drop. A raised surface is reachable only above its actual lip.
    if (feet!==undefined) return next<=feet*scale*1000+1 && current-next<=90;
    return Math.abs(current-next)<=55;
  }
  return {
    groundHeight, canStand,
    canTraverse(a: CityMovementInput,b: CityMovementInput) {
      const dx=b.x-a.x,dz=b.z-a.z;
      const samples=Math.max(1,Math.ceil(Math.hypot(dx,dz)/.105));
      let h=heightValue(a.x,a.z);
      if (!canStand(a.x,a.z)) return false;
      for (let i=1;i<=samples;i++) {
        const x=a.x+dx*i/samples,z=a.z+dz*i/samples;
        if (!canStep(h,x,z)) return false;
        h=heightValue(x,z);
      }
      return true;
    },
    move(position: CityMovementInput, dx: number, dz: number, feet?:number) {
      const steps=Math.max(1,Math.ceil(Math.hypot(dx,dz)/.105));
      for (let i=0;i<steps;i++) {
        const x=position.x+dx/steps, z=position.z+dz/steps;
        const current=heightValue(position.x,position.z);
        if (canStep(current,x,z,feet)) Object.assign(position,{x,z});
        else if (canStep(current,x,position.z,feet)) position.x=x;
        else if (canStep(current,position.x,z,feet)) position.z=z;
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

/** East landmarks are published with the navigation generated for the same asset revision. */
export function v9StreetLandmarks(meta: V9Stage) {
  const approaches=meta.chunxiApproaches;
  if (!approaches) return [];
  if (!meta.chunks['chunxi-ifs']) throw Error('成都国金中心地块缺失');
  return [
    { name:'春熙路', coordinate:approaches.street },
    { name:'成都国金中心', coordinate:approaches.ifs },
  ];
}

export function districtForV9(x: number,z: number,scale: number) {
  x*=scale; z*=scale;
  // Follow the diagonal western edge of the forecourt. The last stretch of
  // pedestrian street is still west of the crossing, even south of the podium.
  if (x>=132 && x<=156 && z>=11 && z<=42 && x+.64*z>=151)
    return { id:'chunxi-taikoo', name:'成都国金中心' };
  if (x>=107 && x<=145 && z>=-6 && z<=43) return { id:'chunxi-taikoo', name:'春熙路' };
  if (x>=31) return { id:'tianfu-square', name:'蜀都大道东段' };
  if (x < -92.65 && z < -47) return { id:'kuanzhai', name:'宽窄巷子' };
  if (x < -49.5 && x > -100 && z > -16) return { id:'renmin-park', name:'人民公园' };
  if (x > -23 && z < -46) return { id:'tianfu-square', name:'成都体育中心' };
  if (x>=-30 && x<=-18 && z>=-22 && z<=-10.5) return { id:'tianfu-square', name:'四川省图书馆' };
  if (x>=-25 && x<=-16.5 && z>=-6.5 && z<=11) return { id:'tianfu-square', name:'成都博物馆' };
  if (x > -18 && z < -15) return { id:'tianfu-square', name:'四川科技馆' };
  if (x < -24) return { id:'tianfu-square', name:'城西街区' };
  return { id:'tianfu-square', name:'天府广场' };
}
