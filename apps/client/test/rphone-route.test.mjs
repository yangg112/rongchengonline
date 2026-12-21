import test from 'node:test';
import assert from 'node:assert/strict';
import { createRouteGuidance } from '../src/ui/route-guidance.ts';
import { followRoute, nextTurn } from '../src/simulation/v9-route.ts';
import { focusBounds } from '../src/ui/rphone-map.ts';

const start={x:0,z:30}, turn={x:0,z:10}, goal={x:20,z:10,name:'终点'};
const plan=(a,b,done)=>done([a,turn,b]);

test('directions use north-up world coordinates, trim completed legs and keep the original path while backtracking',()=>{
  const guide=createRouteGuidance(plan);
  guide.update(start,goal,false,0);
  const halfway=guide.update({x:0,z:22},goal,false,100);
  assert.deepEqual(halfway.points,[{x:0,z:22},turn,goal]);
  assert.deepEqual(halfway.turn,{meters:12,direction:'右转'});
  assert.equal(halfway.meters,32);
  const back=guide.update({x:0,z:27},goal,false,300);
  assert.equal(back.meters,37);
  assert.equal(back.points[0].z,27);
  const past=guide.update({x:3,z:10},goal,false,400);
  assert.deepEqual(past.points,[{x:3,z:10},goal]);
  assert.equal(past.turn,undefined);
  assert.equal(past.meters,17);
  assert.equal(guide.update({x:3,z:10},goal,false,2600),past);
  assert.deepEqual(nextTurn([goal,turn,start]),{meters:20,direction:'左转'});
});

test('an obstructed shortcut cannot skip a corner, and a standing player re-plans after a missed turn',()=>{
  assert.equal(followRoute({x:0,z:10.2},[start,turn,goal],1,()=>false).next,1);
  let count=0;
  const guide=createRouteGuidance((a,b,done)=>{count++;plan(a,b,done);});
  guide.update(start,goal,false,0);
  guide.update({x:8,z:25},goal,false,100);
  assert.equal(count,1);
  guide.update({x:8,z:25},goal,false,1200);
  assert.equal(count,2);
  assert.equal(guide.update(goal,goal,true,1400).status,'arrived');
  assert.equal(guide.update(start,goal,false,1500).status,'ready');
  assert.equal(count,3);
});

test('a stale landmark callback cannot replace the newly selected delivery',()=>{
  const requests=[];
  const guide=createRouteGuidance((a,b,done)=>requests.push(()=>done([a,b])));
  guide.select({...turn,name:'临时地标'});
  guide.update(start,goal,false);
  guide.select(undefined);
  guide.update(start,goal,false);
  requests[1]();
  requests[0]();
  const updated=guide.update(start,goal,false);
  assert.equal(updated.manual,false);
  assert.equal(updated.goal.name,goal.name);
  assert.deepEqual(updated.next,goal);
});

test('route fit includes detours, stays inside the atlas and preserves its aspect ratio',()=>{
  const bounds=[-500,-370,100,30];
  const points=[start,{x:-310,z:-115},goal];
  const [x,z,X,Z]=focusBounds(bounds,points);
  assert.ok(x>=-500 && z>=-370 && X<=100 && Z<=30);
  assert.ok(points.every(p=>p.x>=x && p.x<=X && p.z>=z && p.z<=Z));
  assert.ok(Math.abs((X-x)/(Z-z)-1.5)<1e-8);
});
