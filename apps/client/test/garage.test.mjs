import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createLocalDelivery, LOCAL_SAVE_KEY } from '../src/simulation/local-delivery.ts';
import { createPlayerState } from '../src/simulation/player.ts';
import { rideLimit, vehicles } from '../src/simulation/garage.ts';
import { createLocomotion } from '../src/simulation/v9-locomotion.ts';

const routes=[{pickup:{x:0,z:0,name:'取餐'},delivery:{x:2,z:2,name:'送达'},reward:36}];
const createStorage=(initial=null)=>({
  value:initial, getItem(){return this.value;}, setItem(_,value){this.value=value;},
});
const session=(player,storage)=>createLocalDelivery(player,storage,()=>0,'chengdu-v9',()=>true,routes);
const profile=jobs=>jobs.dispatch({action:'sync'},false).profile;

test('v9 starts in bicycle cruise and the garage blocks unavailable or unaffordable choices',()=>{
  const storage=createStorage(), player=createPlayerState(), jobs=session(player,storage);
  assert.deepEqual(jobs.garage,{version:1,owned:['bicycle'],selected:'bicycle',gear:1});
  assert.equal(rideLimit(jobs.garage),8.2);
  assert.equal(vehicles.bicycle.price,0);
  assert.equal(jobs.selectVehicle('unknown',true,true),'vehicle_unavailable');
  assert.equal(jobs.selectVehicle('scooter',true,false),'phone_closed');
  assert.equal(jobs.selectVehicle('scooter',false,true),'vehicle_unavailable');
  assert.equal(jobs.selectVehicle('scooter',true,true),'insufficient_funds');
  assert.equal(jobs.dispatch({action:'upgrade_vehicle'},true).error,'vehicle_unavailable');
  assert.equal(profile(jobs).balance,'60');
});

test('two deliveries fund a scooter once, with selection, orders and gear preserved after reload',()=>{
  const storage=createStorage(), player=createPlayerState(), jobs=session(player,storage);
  for (let i=0;i<2;i++) {
    const order=jobs.dispatch({action:'accept'},true).profile.order;
    player.position={...order.pickup};
    assert.equal(jobs.dispatch({action:'pickup',orderId:order.id},false).profile.order.status,'heading_to_delivery');
    player.position={...order.delivery};
    const result=jobs.dispatch({action:'deliver',orderId:order.id},false).profile;
    assert.equal(jobs.dispatch({action:'deliver',orderId:order.id},false).profile.balance,result.balance);
  }
  const active=jobs.dispatch({action:'accept'},true).profile;
  assert.equal(jobs.selectVehicle('scooter',true,true),undefined);
  assert.equal(jobs.selectVehicle('scooter',true,true),undefined);
  assert.equal(profile(jobs).balance,'12');
  player.mounted=true;
  assert.equal(jobs.selectVehicle('bicycle',false,true),'vehicle_mounted');
  jobs.selectGear(2);
  const restored=session(createPlayerState(),storage);
  assert.deepEqual(restored.garage,{version:1,owned:['bicycle','scooter'],selected:'scooter',gear:2});
  assert.deepEqual(profile(restored),{...active,balance:'12'});
  assert.ok(storage.getItem(LOCAL_SAVE_KEY).includes('garage'));
});

test('paid legacy upgrades migrate without charging and a later selection survives migration',()=>{
  const storage=createStorage(JSON.stringify({
    layout:'chengdu-v9',orderCount:0,balance:7,order:null,messages:[],
    player:{position:{x:0,z:0},facing:0,mounted:false,vehicleUpgraded:true},
  }));
  let jobs=session(createPlayerState(),storage);
  assert.deepEqual(jobs.garage.owned,['bicycle','scooter']);
  assert.equal(jobs.garage.selected,'scooter');
  assert.equal(jobs.selectVehicle('bicycle',false,true),undefined);
  jobs=session(createPlayerState(),storage);
  assert.equal(jobs.garage.selected,'bicycle');
  assert.equal(profile(jobs).balance,'7');
});

test('v9 accelerates to the selected limit, brakes down on shift and stops on release',()=>{
  const player=createPlayerState(), jobs=session(player,createStorage());
  const motion=createLocomotion({groundHeight:()=>0,move:(p,x,z)=>{p.x+=x;p.z+=z;}},player,()=>rideLimit(jobs.garage));
  const forward={x:0,z:1};
  motion.advance(forward,.1);
  assert.ok(Math.abs(motion.speed-5.8)<1e-8);
  player.mounted=true;
  for (let i=0;i<10;i++) motion.advance(forward,.1);
  assert.ok(Math.abs(motion.speed-8.2)<1e-8);
  jobs.selectGear(2);
  motion.advance(forward,.05);
  assert.ok(motion.speed>8.2 && motion.speed<10.4);
  for (let i=0;i<5;i++) motion.advance(forward,.1);
  assert.ok(Math.abs(motion.speed-10.4)<1e-8);
  jobs.selectGear(0);
  for (let i=0;i<5;i++) motion.advance(forward,.1);
  assert.ok(Math.abs(motion.speed-4.2)<1e-8);
  const z=player.position.z;
  motion.advance({x:0,z:0},.1);
  assert.equal(player.position.z,z);
  assert.equal(motion.speed,0);
});
