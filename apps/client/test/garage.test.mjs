import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createLocalDelivery, LOCAL_SAVE_KEY } from '../src/simulation/local-delivery.ts';
import { createPlayerState } from '../src/simulation/player.ts';
import { restoreGarage, rideLimit, vehicles } from '../src/simulation/garage.ts';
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
  assert.equal(rideLimit(jobs.garage),12);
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

test('optional rides keep ownership, class, speeds and wallet across versions of the rendered map',()=>{
  for (const [id,balance] of [['cargo',24],['gravel',12]]) {
    const storage=createStorage(), jobs=session(createPlayerState(),storage);
    assert.equal(jobs.validateVehicleSelection(id,true,true),undefined);
    assert.equal(profile(jobs).balance,'60');
    assert.equal(jobs.selectVehicle(id,true,true),undefined);
    assert.equal(jobs.selectVehicle(id,true,true),undefined);
    assert.equal(profile(jobs).balance,String(balance));
    jobs.selectGear(2);
    for (const layout of ['tianfu','chengdu-v8','chengdu-v9']) {
      const loaded=createLocalDelivery(createPlayerState(),storage,()=>0,layout,()=>true);
      assert.deepEqual(loaded.garage.owned,['bicycle',id]);
      assert.equal(loaded.garage.selected,id);
      assert.equal(rideLimit(loaded.garage),vehicles[id].speeds[2]);
      assert.equal(profile(loaded).balance,String(balance));
    }
  }
  const restored=restoreGarage({version:1,owned:['gravel','bogus','gravel','touring'],
    selected:'touring',gear:2},true);
  assert.deepEqual(restored,{version:1,owned:['bicycle','gravel','touring','scooter'],selected:'touring',gear:2});
  assert.equal(rideLimit(restored),22);
  assert.equal(vehicles.touring.chassis,'scooter');
});

for (const layout of ['tianfu','chengdu-v8']) {
  test(`${layout} shares the bicycle, paid unlock and gear with v9`,()=>{
    const storage=createStorage();
    const open=id=>createLocalDelivery(createPlayerState(),storage,()=>0,id,()=>true);
    const fresh=open(layout);
    assert.equal(fresh.garage.selected,'bicycle');
    assert.equal(fresh.dispatch({action:'upgrade_vehicle'},true).error,'vehicle_unavailable');
    storage.value=JSON.stringify({layout,balance:14,orderCount:0,order:null,messages:[],
      player:{...createPlayerState(),vehicleUpgraded:true}});
    const legacy=open(layout);
    assert.equal(legacy.garage.selected,'scooter');
    legacy.selectGear(2);
    const v9=open('chengdu-v9');
    assert.equal(rideLimit(v9.garage),20);
    assert.equal(v9.selectVehicle('bicycle',false,true),undefined);
    const returning=open(layout);
    assert.equal(returning.garage.selected,'bicycle');
    assert.equal(rideLimit(returning.garage),16);
    assert.equal(profile(returning).balance,'14');
  });
}

test('v9 accelerates to the selected limit, brakes down on shift and stops on release',()=>{
  const player=createPlayerState(), jobs=session(player,createStorage());
  const motion=createLocomotion({groundHeight:()=>0,move:(p,x,z)=>{p.x+=x;p.z+=z;}},player,()=>rideLimit(jobs.garage));
  const forward={x:0,z:1};
  motion.advance(forward,.1);
  assert.ok(Math.abs(motion.speed-5.8)<1e-8);
  player.mounted=true;
  for (let i=0;i<10;i++) motion.advance(forward,.1);
  assert.ok(Math.abs(motion.speed-12)<1e-8);
  jobs.selectGear(2);
  motion.advance(forward,.05);
  assert.ok(motion.speed>12 && motion.speed<16);
  for (let i=0;i<5;i++) motion.advance(forward,.1);
  assert.ok(Math.abs(motion.speed-16)<1e-8);
  jobs.selectGear(0);
  for (let i=0;i<5;i++) motion.advance(forward,.1);
  assert.ok(Math.abs(motion.speed-6.2)<1e-8);
  const z=player.position.z;
  motion.advance({x:0,z:0},.1);
  assert.equal(player.position.z,z);
  assert.equal(motion.speed,0);
});

test('fast gears leave time to interact at a job stop without slowing down on a parallel street',()=>{
  for (const speed of [14.5,16,18,20,22]) {
    const player=createPlayerState();
    player.mounted=true;
    const motion=createLocomotion({groundHeight:()=>0,move:(p,x,z)=>{p.x+=x;p.z+=z;}},player,()=>speed);
    const input={x:0,z:1}, stop={x:0,z:35};
    let inside=0;
    for(let i=0;i<60;i++){
      motion.advance(input,.1,stop);
      if (Math.abs(player.position.z-stop.z)<2.4) inside++;
    }
    assert.ok(inside>=14 && inside<=16,`interaction window: ${inside/10}s`);
    assert.ok(Math.abs(motion.speed-speed)<1e-6);
    player.position={x:3,z:25};
    motion.advance(input,.5,stop);
    assert.ok(Math.abs(motion.speed-speed)<1e-6);
  }
});
