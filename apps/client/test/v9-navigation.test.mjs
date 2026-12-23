import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { decodeV9Navigation, districtForV9, v9MapBounds, v9StreetLandmarks } from '../src/simulation/v9-navigation.ts';
import { createLocalDelivery, LOCAL_SAVE_KEY } from '../src/simulation/local-delivery.ts';
import { createPlayerState } from '../src/simulation/player.ts';
import { createLocomotion } from '../src/simulation/v9-locomotion.ts';
import { currentStreet,findV9Route,followRoute,routeLength } from '../src/simulation/v9-route.ts';
import { createRouteGuidance } from '../src/ui/route-guidance.ts';

const load = file => readFileSync(new URL('../public/assets/models/v9/'+file,import.meta.url));
const meta=JSON.parse(load('runtime.json'));
const bytes=new Uint8Array(load('navigation.bin'));
const nav=decodeV9Navigation(meta,bytes.buffer);
const point=([x,z])=>({x:x/meta.scale,z:z/meta.scale});

test('v9 routes detour around the plaza fountain and keep every segment traversable',()=>{
  const a=point([-1.3,-.15]),b=point([1.2,.70]);
  assert.equal(nav.canTraverse(a,b),false);
  const route=findV9Route(nav,a,b);
  assert.ok(route?.length>2,JSON.stringify(route));
  assert.deepEqual(route.at(-1),b);
  assert.ok(route.slice(1).every((p,i)=>nav.canTraverse(route[i],p)));
  assert.equal(followRoute(route[1],route).next,2);
  assert.equal(findV9Route(nav,a,point([0,0])),undefined);
});

test('v9 RPhone can navigate from the spawn to each outdoor landmark entrance',()=>{
  const start=point(meta.start);
  const east=v9StreetLandmarks(meta);
  for(const coordinates of [[-.54,-20],meta.stadiumApproach,meta.museumApproach??[-17.8,4.9],[-23.8,-11.6],
    [-69.05,8.04],[-118.04,-65.98],...east.map(p=>p.coordinate)]) {
    const route=findV9Route(nav,start,point(coordinates));
    assert.ok(route?.length>=2,JSON.stringify(coordinates));
    assert.ok(route.slice(1).every((p,i)=>nav.canTraverse(route[i],p)));
  }
});

test('the east map publishes physical approaches together with the dedicated IFS model',()=>{
  const copy={...meta,chunks:{...meta.chunks}};
  delete copy.chunks['chunxi-ifs'];
  assert.throws(()=>v9StreetLandmarks(copy),/国金中心/);
  assert.deepEqual(v9StreetLandmarks({...copy,chunxiApproaches:undefined}),[]);
  const records=v9StreetLandmarks(meta);
  assert.equal(records.length,2+(meta.southeastApproaches?3:0)+(meta.downstreamApproaches?1:0));
  assert.equal(districtForV9(132.85,27.09,1).name,'春熙路');
  for (const {coordinate,name} of records) {
    const {x,z}=point(coordinate);
    assert.deepEqual(districtForV9(x,z,meta.scale),{id:'chunxi-taikoo',name});
  }
});

test('the southeast decoder stitches a shared edge while preserving main-grid water and entry priority',()=>{
  const grid=(bounds,cell)=>({bounds,cell,rows:(bounds[3]-bounds[1])/cell,columns:(bounds[2]-bounds[0])/cell});
  const fixture={...grid([0,0,4,4],.25),revision:2,scale:1,
    entry:grid([.5,.5,1,1],.25),southeast:grid([3,0,7,4],.25),downstream:grid([5,0,9,4],.25)};
  const start=fixture.rows*fixture.columns;
  const southeast=start+fixture.entry.rows*fixture.entry.columns;
  const heights=[...Array(start).fill(19),...Array(southeast-start).fill(100),
    ...Array(start).fill(26),...Array(start).fill(33)];
  for (let r=0;r<fixture.rows;r++) {
    heights[r*fixture.columns+12]=-32768;
    heights[southeast+r*fixture.southeast.columns+10]=-32768;
  }
  const encoded=new DataView(new ArrayBuffer(heights.length*4));
  heights.forEach((height,i)=>{ encoded.setUint16(i*4,1,true); encoded.setInt16(i*4+2,height,true); });
  const joined=decodeV9Navigation(fixture,encoded.buffer);
  assert.deepEqual(v9MapBounds(fixture),[0,0,9,4]);
  assert.equal(joined.groundHeight(.75,.75),.1,'entry override precedes the main grid');
  assert.equal(joined.groundHeight(3.75,2),.019,'overlap uses the existing main grid');
  assert.equal(joined.groundHeight(4.25,2),.026,'extension starts across the grid boundary');
  assert.equal(joined.canStand(3.125,2),false,'a blocked old sample must not fall through');
  assert.equal(joined.canStand(5.625,2),false,'new water samples must remain blocked');
  assert.equal(joined.groundHeight(6.625,2),.026,'the southeast owns downstream overlap');
  assert.equal(joined.groundHeight(7.125,2),.033,'downstream starts outside the southeast grid');
  const c={x:6.6,z:2},d={x:7.4,z:2};
  assert.ok(joined.canTraverse(c,d)&&joined.canTraverse(d,c),'avatar radius should cross the downstream seam');
  const a={x:3.6,z:2},b={x:4.4,z:2};
  assert.ok(joined.canTraverse(a,b)&&joined.canTraverse(b,a),'avatar radius should cross both grids');
  assert.equal(joined.canTraverse(b,{x:6.2,z:2}),false,'water blocks direct movement');
  assert.throws(()=>decodeV9Navigation(fixture,encoded.buffer.slice(0,4*southeast)),/导航资料缺失/);
});

test('the exported southeast partition exposes a connected route and keeps water blocked',
  {skip:!meta.southeast},()=>{
  const [west,north,east,south]=v9MapBounds(meta);
  assert.deepEqual([west,north],meta.bounds.slice(0,2));
  assert.equal(east,Math.max(meta.southeast.bounds[2],meta.downstream?.bounds[2] ?? -Infinity));
  assert.equal(south,Math.max(meta.southeast.bounds[3],meta.downstream?.bounds[3] ?? -Infinity));
  assert.ok(meta.southeastApproaches?.taikoo && meta.southeastApproaches?.dongmen
    && meta.southeastApproaches?.hejiangting,'missing southeast approach coordinates');
  const taikoo=point(meta.southeastApproaches.taikoo);
  const dongmen=point(meta.southeastApproaches.dongmen);
  const hejiang=point(meta.southeastApproaches.hejiangting);
  assert.ok(nav.canStand(taikoo.x,taikoo.z),'Taikoo approach is not walkable');
  assert.ok(nav.canStand(dongmen.x,dongmen.z),'Dongmen Bridge approach is not walkable');
  assert.ok(nav.canStand(hejiang.x,hejiang.z),'Hejiangting land approach is not walkable');
  const checkpoints=[point(meta.chunxiApproaches.ifs),taikoo,dongmen,hejiang];
  for (const [i,to] of checkpoints.slice(1).entries()) {
    const from=checkpoints[i];
    const route=findV9Route(nav,from,to);
    assert.ok(route?.length>=2,`no route between checkpoints ${i} and ${i+1}`);
    assert.ok(route.slice(1).every((p,j)=>nav.canTraverse(route[j],p)&&nav.canTraverse(p,route[j])),
      `an approach has a one-way high step between checkpoints ${i} and ${i+1}`);
  }
  // The registered confluence point is intentionally kept as a water marker,
  // while the navigation destination is the nearest public bank/deck point.
  const confluence=point([169.75,162.99]);
  assert.equal(nav.canStand(confluence.x,confluence.z),false,'river centre became walkable');
  const midRiver=point([179.75,106.39]);
  assert.equal(nav.canStand(midRiver.x,midRiver.z),false,'Fu river without a deck became walkable');
});

test('the optional downstream partition publishes Jiuyan Bridge without changing old grids',
  {skip:!meta.downstream},()=>{
  assert.ok(meta.southeast,'downstream requires the southeast partition');
  assert.ok(meta.downstreamApproaches?.jiuyanqiao,'missing Jiuyan Bridge approach');
  const [w,n,e,s]=meta.downstream.bounds;
  const [x,z]=meta.downstreamApproaches.jiuyanqiao;
  assert.ok(x>=w && x<e && z>=n && z<s,'Jiuyan approach outside downstream bounds');
  const target=point([x,z]);
  assert.ok(nav.canStand(target.x,target.z),'Jiuyan approach is not walkable');
  const hejiang=point(meta.southeastApproaches.hejiangting);
  for (const [from,to] of [[hejiang,target],[target,hejiang]]) {
    const route=findV9Route(nav,from,to);
    assert.ok(route?.length>=2,'no route between Hejiangting and Jiuyan Bridge');
    assert.ok(route.slice(1).every((p,i)=>nav.canTraverse(route[i],p)),'Jiuyan route crosses a barrier');
  }
  const water=point([220,194]);
  assert.equal(nav.canStand(water.x,water.z),false,'the downstream river is not a road');
  const records=v9StreetLandmarks(meta);
  assert.ok(records.some(({name,coordinate})=>name==='九眼桥' && coordinate[0]===x && coordinate[1]===z));
  const copy={...meta,downstreamApproaches:undefined};
  assert.equal(v9StreetLandmarks(copy).some(({name})=>name==='九眼桥'),false);
});

test('Chunxi windows and corners stop the player at the sill and leave the sidewalk open',()=>{
  // Ground-level control edges in the v9 plan. A two-storey shop projects
  // in front of the last two structural bays of the longer west facade.
  for (const [x,z,u,v,bays,exposed=bays] of [
    [120.75,20.59,119.05,19.64,2],[124.45,23.44,118.75,20.19,7,5],
    [129.15,26.04,124.45,23.44,6],[121.25,18.89,129.8,23.64,10],
    [120.95,17.94,121.25,18.89,1],[129.8,23.64,130.9,22.99,1],
    [130.9,22.99,131.4,23.79,1],[131.4,23.79,133.65,19.84,5],
    [129.45,26.89,129.15,26.04,1],[127.3,30.74,129.45,26.89,4],
  ]) {
    const length=Math.hypot(u-x,v-z),dx=(u-x)/length,dz=(v-z)/length;
    for(let i=0;i<exposed;i++) {
      const along=length*i/bays+.15;
      const at=d=>point([x+dx*along-dz*d,z+dz*along+dx*d]);
      const sill=at(.073),street=at(.28);
      assert.ok(nav.canStand(street.x,street.z),'blocked approach '+JSON.stringify(street));
      assert.ok(!nav.canStand(sill.x,sill.z),'missing glass boundary '+JSON.stringify(sill));
    }
  }
});

test('Chunxi lamp bases block movement without cutting off the walk to IFS',()=>{
  for (const pos of [[120.24409,19.0145],[122.5946,21.90731],[125.64565,22.07837],
                     [128.49641,25.22421],[130.56912,24.85004],[131.39762,27.22448]]) {
    const {x,z}=point(pos);
    assert.ok(!nav.canStand(x,z),'missing pole at '+pos);
  }
  const a=point([119.79,19.70]),b=point(meta.chunxiApproaches.ifs);
  assert.ok(nav.canTraverse(a,b)&&nav.canTraverse(b,a));
});

test('the east route stays on street corridors with clearance instead of grazing the backs of buildings',()=>{
  const start=point(meta.start), destination=point(meta.chunxiApproaches.ifs);
  const route=findV9Route(nav,start,destination);
  const streets=new Set();
  let nearWalls=0;
  for (const [i,b] of route.slice(1).entries()) {
    const a=route[i], length=Math.hypot(b.x-a.x,b.z-a.z);
    for (let d=.5;d<length;d++) {
      const x=a.x+(b.x-a.x)*d/length,z=a.z+(b.z-a.z)*d/length;
      streets.add(currentStreet({x,z}));
      if (!nav.canStand(x-1,z) || !nav.canStand(x+1,z) || !nav.canStand(x,z-1) || !nav.canStand(x,z+1)) nearWalls++;
    }
  }
  assert.ok(streets.has('东御街') && streets.has('东大街上东大街段'));
  assert.ok(nearWalls<20,`${nearWalls} samples too close to obstructions`);
  assert.ok(routeLength(route)<1700,'Excessive detour to prefer roads');
});

test('the street preference does not cut off routes from the western alleys to IFS',()=>{
  const start=point([-118.04,-65.98]), goal=point(meta.chunxiApproaches.ifs);
  const route=findV9Route(nav,start,goal);
  assert.ok(route?.length>2);
  assert.ok(route.slice(1).every((p,i)=>nav.canTraverse(route[i],p)));
  assert.deepEqual(route.at(-1),goal);
});

test('v9 has registered stop positions, continuous plaza paving and solid fountain and well',()=>{
  const start=point(meta.start);
  const actor={...start};
  for (const {position} of meta.stops) {
    const next=point(position);
    assert.ok(nav.canStand(next.x,next.z));
    nav.move(actor,next.x-actor.x,next.z-actor.z);
    assert.ok(Math.hypot(actor.x-next.x,actor.z-next.z)<.05);
    assert.ok(nav.groundHeight(actor.x,actor.z)>.64 && nav.groundHeight(actor.x,actor.z)<.88);
  }
  for (const block of [[0,0],[4.42,-.18],[-4.42,.18],[-142,0]]) {
    const {x,z}=point(block);
    assert.equal(nav.canStand(x,z),false);
  }
  const approach=point([1.2,.26]);
  nav.move(approach,-30,0);
  assert.ok(approach.x>6 && approach.x<12);
  const outside=point([-68.93172,8.04457]), inside=point([-68.70859,8.10035]);
  nav.move(outside,inside.x-outside.x,inside.z-outside.z);
  assert.ok(Math.hypot(outside.x-inside.x,outside.z-inside.z)<.05,'tea gate passage');
});

test('v9 rejects malformed navigation and maps approved west district positions',()=>{
  assert.throws(()=>decodeV9Navigation(meta,bytes.buffer.slice(0,8)));
  assert.throws(()=>decodeV9Navigation(meta,new ArrayBuffer(3)));
  assert.throws(()=>decodeV9Navigation({...meta,scale:0},bytes.buffer));
  assert.throws(()=>decodeV9Navigation({...meta,entry:{...meta.entry,cell:0}},bytes.buffer));
  for (const [p,id] of [[[0,0],'tianfu-square'],[[-118,-66],'kuanzhai'],[[-74,8],'renmin-park']]) {
    const {x,z}=point(p);
    assert.equal(districtForV9(x,z,meta.scale).id,id);
  }
});

test('museum treads and the two side paths are walkable, while the doors and wells remain solid',()=>{
  const steps=point([-.54,-20.6]);
  const low=nav.groundHeight(steps.x,steps.z);
  nav.move(steps,0,-25);
  assert.ok(steps.z*meta.scale < -22.51 && steps.z*meta.scale > -22.82);
  assert.ok(Math.abs(nav.groundHeight(steps.x,steps.z)-.178/meta.scale)<.021);
  nav.move(steps,0,25);
  assert.ok(Math.abs(nav.groundHeight(steps.x,steps.z)-low)<.025);
  for (const x of [3.55,-4.75]) {
    const side=point([x,-16.7]);
    nav.move(side,0,-48);
    assert.ok(side.z*meta.scale< -21.24);
    assert.ok(nav.canStand(side.x,side.z));
  }
  const outer=point([-.54,-11.68]);
  nav.move(outer,0,-15.8);
  const height=nav.groundHeight(outer.x,outer.z);
  assert.ok(height>1 && height<1.85,`outer stair apron height out of range: ${height}`);
});

test('the four museum outer stair joints allow crossing both ways without a jump',()=>{
  for (const [a,b,z] of [[-2.70,-3.80,-12.72],[1.80,2.75,-12.72],
                        [-3.78,-2.84,-16.60],[2.68,1.63,-16.60]]) {
    const start=point([a,z]), end=point([b,z]);
    assert.ok(nav.canTraverse(start,end),`Crossing ${a} to ${b} at ${z}`);
    assert.ok(nav.canTraverse(end,start),`Return ${b} to ${a} at ${z}`);
  }
  const core=point([-.54,-14.4]);
  assert.equal(nav.canStand(core.x,core.z),false,'central structure remains solid');
});

test('the plaza deck connects to the carriageway at seven previously blocked approaches',()=>{
  const crossings=[... [.54,1.44,4.14,6.84,8.64,11.34].map(x=>[[x,9.75],[x,11.12]]),
    [[13.28,-7.76],[13.66,-8.24]]];
  for(const [a,b] of crossings){
    assert.ok(nav.canTraverse(point(a),point(b)),`Exit from ${a} to ${b}`);
    assert.ok(nav.canTraverse(point(b),point(a)),`Return from ${b} to ${a}`);
  }
});

test('museum street ramps and the upper stair connection work without jumping',()=>{
  const crossings=[[-4.74,-11.04,-21.25],[3.55,-11.04,-21.25],[-3.68,-17.85,-17.36],[-1.32,-17.78,-17.03]];
  for(const [x,lo,hi] of crossings){
    const a=point([x,lo]),b=point([x,hi]);
    assert.ok(nav.canTraverse(a,b),`Crossing x=${x}, z=${lo} to ${hi}`);
    assert.ok(nav.canTraverse(b,a),`Return x=${x}`);
  }
  const stairs=point([-3.68,-17.36]);
  assert.ok(nav.groundHeight(stairs.x,stairs.z)> .57);
  const poster=point([-.54,-14.4]);
  assert.equal(nav.canStand(poster.x,poster.z),false);
});

test('stadium forecourt connects to every exterior tread and stops at the closed doors',()=>{
  const start=point([10.3,-44]);
  const turn=point([10.3,-51.2]);
  const foot=point([12.85,-50.7]);
  const landing=point([12.85,-52.74]);
  assert.ok(nav.canTraverse(start,turn));
  assert.ok(nav.canTraverse(turn,foot));
  const approach=point(meta.stadiumApproach);
  assert.ok(nav.canTraverse(foot,approach));
  assert.ok(nav.canTraverse(approach,landing));
  assert.ok(Math.abs(approach.x-point([13.065,-52.74]).x)<.3,'align with the central pair of doors');
  const toStep=approach.z-point([12.85,-51.91]).z;
  assert.ok(toStep>=1.5 && toStep<=2.5,'place arrival directly before the first tread');
  const surface=({x,z})=>nav.groundHeight(x,z)*meta.scale;
  for(let tread=0;tread<7;tread++){
    const z=-51.91-(tread+.5)*.095;
    assert.ok(Math.abs(surface(point([12.85,z]))-(.026+(tread+1)*.013))<.002);
  }
  const player={...foot};
  nav.move(player,0,-32);
  assert.ok(player.z<=landing.z && player.z>point([12.85,-52.85]).z);
  assert.ok(Math.abs(surface(player)-.117)<.002);
  assert.ok(!nav.canTraverse(player,point([12.85,-53.04])));
  assert.ok(nav.canTraverse(player,foot));
});

test('RPhone keeps arrival on the stadium steps and landing, then resumes outside the entrance',()=>{
  const guide=createRouteGuidance((a,b,done)=>done(findV9Route(nav,a,b)));
  const entrance={...point(meta.stadiumApproach),name:'成都体育中心',
    arrivalArea:meta.stadiumSteps.map(v=>v/meta.scale)};
  guide.select(entrance);
  const outside=point([13.065,-50.7]);
  assert.equal(guide.update(outside,undefined,false).status,'ready');
  for (const p of [entrance,point([13.065,-52.34]),point([13.065,-52.74]),point([11.5,-52.70])]) {
    assert.ok(nav.canStand(p.x,p.z));
    assert.equal(guide.update(p,undefined,false).status,'arrived');
  }
  assert.equal(guide.update(outside,undefined,false).status,'ready');
  guide.select(undefined);
  assert.notEqual(guide.update(point([13.065,-52.74]),entrance,false).status,'arrived');
});

test('jump has a bounded apex, returns to the surface, and excludes repeated and mounted jumps',()=>{
  for (const dt of [1/60,1/30,.10]) {
    const actor=createPlayerState();
    actor.position=point(meta.start);
    const motion=createLocomotion(nav,actor);
    assert.equal(motion.jump(),true);
    assert.equal(motion.jump(),false);
    let apex=0;
    for (let time=0;time<1.2;time+=dt) {
      motion.advance({x:0,z:0},dt);
      apex=Math.max(apex,motion.height-motion.ground);
    }
    assert.ok(apex>.76 && apex<.83);
    assert.ok(!motion.airborne);
    assert.equal(motion.height,motion.ground);
    actor.mounted=true;
    assert.equal(motion.jump(),false);
  }
});

test('a moving jump can land on a museum step without crossing steel doors or the sunken court',()=>{
  const actor=createPlayerState();
  actor.position=point([-.54,-21.48]);
  const motion=createLocomotion(nav,actor);
  const initial=motion.ground;
  assert.ok(motion.jump());
  for (let i=0;i<67;i++) motion.advance({x:0,z:-1},1/60);
  assert.ok(motion.ground>initial+.3);
  assert.equal(motion.height,motion.ground);
  for (let i=0;i<180;i++) {
    if (i%40===0) motion.jump();
    motion.advance({x:0,z:-1},1/60);
  }
  assert.ok(actor.position.z*meta.scale > -22.86);
  const nearPit=point([1.2,.26]);
  nav.move(nearPit,-30,0,5);
  assert.ok(nearPit.x>6 && nearPit.x<12);
});

test('v9 street stops in all five loaded landmark areas belong to the traversable city',()=>{
  const [west,north,east,south]=meta.bounds;
  const spacing=.2;
  const columns=Math.ceil((east-west)/spacing), rows=Math.ceil((south-north)/spacing);
  const key=([x,z])=>Math.floor((x-west)/spacing)+Math.floor((z-north)/spacing)*columns;
  const world=id=>[(west+(id%columns+.5)*spacing)/meta.scale,
    (north+(Math.floor(id/columns)+.5)*spacing)/meta.scale];
  const targets=new Set([[-118.04,-65.98],[-69.05,8.04],[1,-19],meta.stadiumApproach].map(key));
  const queue=[key(meta.start)], visited=new Uint8Array(rows*columns);
  visited[queue[0]]=1;
  for (let i=0;i<queue.length && targets.size;i++) {
    const at=queue[i], height=nav.groundHeight(...world(at));
    targets.delete(at);
    for (const next of [at-columns,at+columns,at%columns?at-1:-1,(at+1)%columns?at+1:-1]) {
      if (next<0 || next>=visited.length || visited[next]) continue;
      const p=world(next);
      if (!nav.canStand(...p) || Math.abs(height-nav.groundHeight(...p))>.55) continue;
      visited[next]=1;
      queue.push(next);
    }
  }
  assert.equal(targets.size,0,'Some approved landmarks are disconnected from the spawn');
});

test('v8 player migrates to the v9 spawn with the active order, balance and rider state intact',()=>{
  let raw;
  const storage={getItem:()=>raw,setItem:(key,value)=>{assert.equal(key,LOCAL_SAVE_KEY);raw=value;}};
  const old=createPlayerState();
  const legacy=createLocalDelivery(old,storage,()=>0,'chengdu-v8',()=>true);
  const job=legacy.dispatch({action:'accept'},true).profile.order;
  old.position={x:job.pickup.x,z:job.pickup.z};
  old.mounted=true;
  legacy.dispatch({action:'pickup',orderId:job.id},false);
  const player=createPlayerState();
  player.position=point(meta.start);
  const stops=meta.stops.map(stop=>({...point(stop.position),name:stop.name}));
  const routes=stops.map((pickup,i)=>({pickup,delivery:stops[(i+1)%3],reward:[36,32,34][i]}));
  const jobs=createLocalDelivery(player,storage,()=>1000,'chengdu-v9',nav.canStand,routes);
  const {order,balance}=jobs.dispatch({action:'sync'},false).profile;
  assert.equal(balance,'60');
  assert.equal(order.id,job.id);
  assert.equal(order.status,'heading_to_delivery');
  assert.equal(order.reward,job.reward);
  assert.equal(player.mounted,true);
  assert.deepEqual(player.position,point(meta.start));
  assert.equal(jobs.dispatch({action:'deliver',orderId:job.id},false).error,'too_far_from_delivery');
  player.position=order.delivery;
  assert.equal(jobs.dispatch({action:'deliver',orderId:job.id},false).profile.balance,'96');
  const returning=createPlayerState();
  const replay=createLocalDelivery(returning,storage,()=>2000,'chengdu-v9',nav.canStand,routes);
  assert.equal(replay.dispatch({action:'deliver',orderId:job.id},false).profile.balance,'96');
  assert.equal(replay.dispatch({action:'sync'},false).profile.messages.length,1);
  const revisit=createPlayerState();
  createLocalDelivery(revisit,storage,()=>3000,'chengdu-v8',()=>true);
  assert.deepEqual(revisit.position,{x:old.position.x,z:old.position.z});
});
