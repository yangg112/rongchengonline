// Offline comparison of road preference and wall clearance. All distances
// refer to the playable game grid, never to real-world navigation.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {decodeV9Navigation,v9StreetLandmarks} from '../apps/client/src/simulation/v9-navigation.ts';
import {findV9Route,routeLength} from '../apps/client/src/simulation/v9-route.ts';
import {namedRoads,lanes} from '../apps/client/src/simulation/v9-route-roads.ts';

const load=file=>readFileSync(new URL('../apps/client/public/assets/models/v9/'+file,import.meta.url));
const meta=JSON.parse(load('runtime.json'));
const nav=decodeV9Navigation(meta,new Uint8Array(load('navigation.bin')).buffer);
const stops=[
  ['天府广场',meta.start],['四川科技馆',[-.54,-20]],['成都体育中心',meta.stadiumApproach],
  ['成都博物馆',meta.museumApproach],['四川省图书馆',[-23.8,-11.6]],['人民公园',[-69.05,8.04]],
  ['宽窄巷子',[-118.04,-65.98]],...v9StreetLandmarks(meta).map(p=>[p.name,p.coordinate]),
].map(([name,[x,z]])=>({name,x:x/meta.scale,z:z/meta.scale}));

// Measure against the continuous corridors, independent of the coarser
// search grid and cost scores used by the planner.
const edges=[];
for (const [,radius,...points] of [...namedRoads,...lanes]) {
  for (let i=2;i<points.length;i+=2) {
    const x=points[i-2]/10,z=points[i-1]/10,dx=points[i]/10-x,dz=points[i+1]/10-z;
    const square=dx*dx+dz*dz;
    if (square) edges.push({x,z,dx,dz,square,limit:(radius/10)**2});
  }
}
function onStreet(x,z) {
  for (const edge of edges) {
    const ox=x-edge.x,oz=z-edge.z;
    const t=Math.max(0,Math.min(1,(ox*edge.dx+oz*edge.dz)/edge.square));
    if ((ox-edge.dx*t)**2+(oz-edge.dz*t)**2<=edge.limit) return true;
  }
  return false;
}
function inspect(route) {
  let samples=0,nearObstacle=0,onRoad=0;
  for (const [i,b] of route.slice(1).entries()) {
    const a=route[i],length=Math.hypot(b.x-a.x,b.z-a.z);
    for (let d=.5;d<length;d++) {
      const x=a.x+(b.x-a.x)*d/length,z=a.z+(b.z-a.z)*d/length;
      samples++;
      if (onStreet(x,z)) onRoad++;
      if (!nav.canStand(x-1,z)||!nav.canStand(x+1,z)||!nav.canStand(x,z-1)||!nav.canStand(x,z+1)) nearObstacle++;
    }
  }
  return {legs:route.length-1,metres:Math.round(routeLength(route)),samples,nearObstacle,onRoad,
    onRoadPercent:Math.round(100*onRoad/samples)};
}
const report={directedRoutes:0,worstSearchMs:0,fromSpawn:{}};
for (const start of stops) for (const goal of stops) {
  if (start===goal) continue;
  const now=performance.now();
  const route=findV9Route(nav,start,goal);
  report.worstSearchMs=Math.max(report.worstSearchMs,Math.round(performance.now()-now));
  const name=start.name+' → '+goal.name;
  assert.ok(route?.length>=2,name+' unavailable');
  assert.deepEqual(route.at(-1),goal,name+' has a different endpoint');
  assert.ok(route.slice(1).every((p,i)=>nav.canTraverse(route[i],p)),name+' crosses a barrier');
  if (start===stops[0]) report.fromSpawn[goal.name]=inspect(route);
  report.directedRoutes++;
}
console.log(JSON.stringify(report,null,2));
