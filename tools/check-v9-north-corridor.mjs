// Sample the same grid used by keyboard movement and the RPhone worker.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {decodeV9Navigation} from '../apps/client/src/simulation/v9-navigation.ts';
import {findV9Route,routeLength} from '../apps/client/src/simulation/v9-route.ts';

const read=name=>readFileSync(new URL('../apps/client/public/assets/models/v9/'+name,import.meta.url));
const meta=JSON.parse(read('runtime.json'));
const nav=decodeV9Navigation(meta,new Uint8Array(read('navigation.bin')).buffer);
const point=([x,z])=>({x:x/meta.scale,z:z/meta.scale});
const segments=[...[-.91,-.45,0,.45,.91].map(x=>({
  name:`north access x=${x}`,from:[x,-6.78],to:[x,-9.18],limit:.06,
})),{name:'stadium walk',from:[9.81,-42.7],to:[9.81,-45.2],limit:.06}];
const profiles=segments.map(({name,from,to,limit})=>{
  const a=point(from),b=point(to);
  assert.ok(nav.canTraverse(a,b) && nav.canTraverse(b,a),`${name} cannot be walked both ways`);
  const samples=Math.ceil(Math.hypot(a.x-b.x,a.z-b.z)/.05);
  let previous=nav.groundHeight(a.x,a.z),maxStep=0;
  const start=previous;
  for(let i=1;i<=samples;i++){
    const x=a.x+(b.x-a.x)*i/samples,z=a.z+(b.z-a.z)*i/samples;
    assert.ok(nav.canStand(x,z),`${name} blocked at ${i}/${samples}`);
    const h=nav.groundHeight(x,z);
    maxStep=Math.max(maxStep,Math.abs(h-previous));
    previous=h;
  }
  assert.ok(maxStep<=limit,`${name} has a ${maxStep.toFixed(3)}m step`);
  return {name,samples,maxStep,start,end:previous};
});
assert.equal(nav.canStand(12.85/meta.scale,-53/meta.scale),false,'The closed stadium entrance lost collision');

const routes=[
  ['plaza north to science museum',[.45,-6.78],[-.54,-20]],
  ['science museum to sports centre',[-.54,-20],meta.stadiumApproach],
].map(([name,start,goal])=>{
  const from=point(start),to=point(goal);
  const route=findV9Route(nav,from,to);
  assert.ok(route?.length>=2,`${name} has no route`);
  assert.deepEqual(route.at(-1),to);
  assert.ok(route.slice(1).every((p,i)=>nav.canTraverse(route[i],p)),`${name} crosses a barrier`);
  return {name,legs:route.length-1,metres:Math.round(routeLength(route))};
});
console.log(JSON.stringify({profiles,routes},null,2));
