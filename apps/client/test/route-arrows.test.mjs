import assert from 'node:assert/strict';
import test from 'node:test';
import {sampleArrows} from '../src/renderer/route-arrows.ts';

const flat={canStand:()=>true,groundHeight:()=>.42};
const route=[{x:0,z:0},{x:25,z:0},{x:25,z:-80}];
test('arrows remain anchored as the first leg shortens, and turn with the route',()=>{
  const marks=sampleArrows(route,flat);
  const moved=sampleArrows([{x:2,z:0},...route.slice(1)],flat);
  assert.ok(moved.some(m=>m.z<0) && moved.some(m=>m.z===0));
  for(const m of moved) {
    assert.ok(marks.some(a=>Math.hypot(m.x-a.x,m.z-a.z)<1e-7));
    assert.ok(m.x-m.z<44 && m.scale>0 && m.scale<=1);
    assert.ok(Math.abs(m.y-.434)<1e-6);
    assert.ok(Math.abs(m.yaw-(m.z<0?0:-Math.PI/2))<1e-6);
  }
});
test('arrows avoid a tread edge or wall even when their centres are clear',()=>{
  const base=sampleArrows(route,flat);
  const x=base[0].x;
  for(const terrain of [
    {...flat,groundHeight:u=>Math.abs(u-x-.68)<.1?.58:.42},
    {...flat,canStand:(u,v)=>Math.hypot(u-x+.68,v-.55)>.08},
  ]) assert.deepEqual(sampleArrows(route,terrain),base.slice(1));
  assert.deepEqual(sampleArrows([route[0],route[0]],flat),[]);
});
