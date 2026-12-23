import test from 'node:test';
import assert from 'node:assert/strict';
import { createRouteGuidance } from '../src/ui/route-guidance.ts';
import { currentStreet, followRoute, nextTurn, turnPreview } from '../src/simulation/v9-route.ts';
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

test('the second turn is measured from the first and distant turns wait their turn',()=>{
  const north={x:20,z:-80}, east={x:80,z:-80};
  assert.deepEqual(turnPreview([start,turn,goal,north,east]),{
    turn:{meters:20,direction:'右转'},turnPoint:turn,followingTurn:{meters:20,direction:'左转'},
  });
  assert.deepEqual(turnPreview([turn,goal,north,east]),{
    turn:{meters:20,direction:'左转'},turnPoint:goal,
  });
  // Two mild bends on one street corner should produce one instruction.
  const curve=[start,turn,{x:2,z:5},{x:6,z:1}];
  assert.deepEqual(turnPreview(curve),{turn:{meters:20,direction:'右转'},turnPoint:turn});
});

test('backtracking around a corner rejoins the previous leg only from its open side',()=>{
  const p={x:0,z:14};
  assert.equal(followRoute(p,[start,turn,goal],2,()=>true).next,1);
  assert.equal(followRoute(p,[start,turn,goal],2,()=>false).next,2);
});

test('a blocked connector triggers one replan even when the rider is close to the route',()=>{
  const requests=[];
  const guide=createRouteGuidance((a,b,done)=>requests.push({a,b,done}),
    (a,b)=>!(a.x===1 && b===turn));
  guide.update(start,goal,false,0);
  requests[0].done([start,turn,goal]);
  assert.equal(guide.update(start,goal,false,100).status,'ready');
  const side={x:1,z:21};
  const lost=guide.update(side,goal,false,200);
  assert.equal(lost.rerouting,true);
  assert.deepEqual(lost.points,[]);
  assert.equal(lost.next,undefined);
  assert.equal(requests.length,1);
  guide.update(side,goal,false,1200);
  guide.update(side,goal,false,1600);
  assert.equal(requests.length,2);
  assert.deepEqual(requests[1].a,side);
  requests[1].done([side,goal]);
  const again=guide.update(side,goal,false,1700);
  assert.equal(again.rerouting,undefined);
  assert.equal(again.status,'ready');
  assert.deepEqual(again.points,[side,goal]);
});

test('manual destinations require an open approach and have a small exit buffer',()=>{
  const guide=createRouteGuidance(plan,a=>a.x<=goal.x);
  guide.select(goal);
  const from=x=>guide.update({x,z:goal.z},undefined,false);
  assert.notEqual(from(21).status,'arrived');
  assert.equal(from(18).status,'arrived');
  assert.equal(from(17).status,'arrived');
  assert.equal(from(15).status,'ready');
});

test('only nearby named surface roads appear in route guidance, even when idle',()=>{
  const guide=createRouteGuidance(plan);
  const here={x:275,z:109};
  assert.equal(currentStreet(here),'东御街');
  assert.equal(guide.update(here,undefined,false).currentStreet,'东御街');
  assert.equal(guide.update({x:12,z:64},undefined,false).currentStreet,undefined);
});

test('a delayed route can attach to a fast rider once without weakening subsequent drift detection',()=>{
  const requests=[];
  const guide=createRouteGuidance((a,b,done)=>requests.push({a,b,done}),()=>true);
  const destination={x:150,z:0,name:'东侧地标'};
  guide.select(destination);
  const update=(x,z,t)=>guide.update({x,z},undefined,false,t);
  // Move perpendicular to the outgoing leg at 16 m/s while the worker
  // takes 300 ms. Each fresh response must be useful, even on a detour.
  for (let i=0;i<4;i++) {
    const t=i*900, z=i*14.4;
    const search=update(0,z,t);
    assert.equal(search.status,'searching');
    assert.equal(requests.length,i+1);
    const {a,b,done}=requests[i];
    done([a,b]);
    const live=update(0,z+4.8,t+300);
    assert.equal(live.status,'ready');
    assert.deepEqual(live.points,[{x:0,z:z+4.8},destination]);
    assert.equal(live.meters,Math.hypot(150,z+4.8));
    assert.equal(update(0,z+6,t+375).status,'ready');
    assert.equal(update(0,z+10.8,t+675).rerouting,true);
  }
});

test('a delayed response cannot bridge a wall or snap a distant player to the path',()=>{
  for (const [offset,clear] of [[4.8,false],[12,true]]) {
    let finish;
    const guide=createRouteGuidance((a,b,done)=>{finish=()=>done([a,b]);},()=>clear);
    guide.select({x:150,z:0,name:'东侧地标'});
    guide.update({x:0,z:0},undefined,false,0);
    finish();
    const view=guide.update({x:0,z:offset},undefined,false,300);
    assert.equal(view.rerouting,true);
    assert.equal(view.next,undefined);
    assert.deepEqual(view.points,[]);
  }
});

test('cross-district routing can rejoin a rider who kept moving during the search',()=>{
  for (const [displacement,clear,status] of [[21,true,'ready'],[21,false,'searching'],[36,true,'searching']]) {
    const requests=[];
    const first={x:0,z:0}, next={x:120,z:0}, goal={x:200,z:0,name:'滨江入口'};
    const guide=createRouteGuidance((a,b,done)=>requests.push(()=>done([a,next,b])),
      (a)=>clear || a.z===0);
    guide.select(goal);
    guide.update(first,undefined,false,0);
    guide.update({x:0,z:8},undefined,false,500);
    assert.equal(requests.length,1,'the pending calculation should not be duplicated');
    requests[0]();
    const rider={x:0,z:displacement};
    const view=guide.update(rider,undefined,false,1450);
    assert.equal(view.status,status);
    if (status==='ready') {
      assert.deepEqual(view.points,[rider,next,goal]);
      assert.equal(requests.length,1);
      assert.equal(guide.update({x:0,z:displacement+7},undefined,false,1850).rerouting,true,
        'the widened catch-up window applies only once');
    } else {
      assert.deepEqual(view.points,[]);
      assert.equal(requests.length,2,'unreachable connectors must start a new calculation');
    }
  }
});

test('a delayed route can rejoin via a side street if the diagonal to the next turn is blocked',()=>{
  const origin={x:0,z:0}, rider={x:8,z:12}, street={x:8,z:0}, turn={x:60,z:0};
  const goal={x:60,z:100,name:'滨江入口'};
  let finish;
  const guide=createRouteGuidance((a,b,done)=>{finish=()=>done([a,turn,b]);},
    (a,b)=>a.x===b.x || a.z===b.z);
  guide.select(goal);
  guide.update(origin,undefined,false,0);
  finish();
  const route=guide.update(rider,undefined,false,1100);
  assert.equal(route.status,'ready');
  assert.deepEqual(route.points,[rider,street,turn,goal]);
});
