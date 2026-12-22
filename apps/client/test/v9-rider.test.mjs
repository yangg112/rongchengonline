import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {MeshoptDecoder} from 'three/addons/libs/meshopt_decoder.module.js';
import {createCourier,gait,walkFoot} from '../src/renderer/courier.ts';
import {bindRide,spinRide} from '../src/renderer/ride-models.ts';

// Decode the actual compressed vertices and transforms. Image decoding and
// shader compilation are checked separately in the WebGL browser run.
async function actor(name) {
  const file=new URL('../public/assets/models/v9/'+name+'.glb',import.meta.url);
  const bytes=readFileSync(file);
  const loader=new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  loader.register(()=>({name:'test-image',loadTexture:async()=>new THREE.Texture()}));
  const {scene}=await loader.parseAsync(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),'');
  return scene;
}

test('planted feet stay put and the compressed shoes alternate contact at a walk',async()=>{
  const [rider,scooter]=await Promise.all([actor('courier'),actor('scooter')]);
  const courier=createCourier(rider,scooter);
  const shoes=['left','right'].map(s=>rider.getObjectByName(s+'Sneaker'));
  for (const speed of [1.35,5.8]) {
    const pace=gait(speed);
    const tracked=[.1,.5,.9].map(fraction=>{
      const cycle=pace.contact*fraction;
      return walkFoot(cycle,pace,speed/5.8).z+speed*cycle/pace.hz;
    });
    assert.ok(Math.max(...tracked)-Math.min(...tracked)<1e-6);
    const lifts=[0,0];
    let airborne=0;
    for (let frame=0;frame<480;frame++) {
      courier.pose(1/120,speed/120,false);
      if (frame<120) continue;
      rider.updateMatrixWorld(true);
      const soles=shoes.map(shoe=>new THREE.Box3().setFromObject(shoe,true).min.y);
      assert.ok(Math.min(...soles)>-.001,'shoe penetrated ground '+soles);
      if (Math.min(...soles)>.004) airborne++;
      for (const [i,y] of soles.entries()) lifts[i]=Math.max(lifts[i],y);
    }
    assert.ok(lifts.every(h=>h>(speed<2?.05:.10)));
    if (speed<2) assert.equal(airborne,0);
    else assert.ok(airborne>40 && airborne<200);
  }
});

test('ankles adapt independently to different tread heights',async()=>{
  const [rider,scooter]=await Promise.all([actor('courier'),actor('scooter')]);
  const courier=createCourier(rider,scooter,undefined,x=>x<0?.145:0);
  for(let i=0;i<90;i++) courier.pose(1/60,0,false);
  rider.updateMatrixWorld(true);
  for (const side of ['left','right']) {
    const y=new THREE.Box3().setFromObject(rider.getObjectByName(side+'Sneaker'),true).min.y;
    assert.ok(Math.abs(y-(side==='left'?.145:0))<.003,side+' sole '+y);
  }
});

test('wheel radius, contact and pivot stay consistent through one revolution',async()=>{
  const scooter=await actor('scooter');
  let triangles=0;
  scooter.traverse(part=>{
    if (part.isMesh) triangles+=part.geometry.index.count/3;
  });
  assert.ok(triangles>0 && triangles<=3000);
  for (const name of ['frontWheel','rearWheel']) {
    const wheel=scooter.getObjectByName(name);
    for (let j=0;j<128;j++) {
      wheel.rotation.x=Math.PI*j/64;
      scooter.updateMatrixWorld(true);
      const box=new THREE.Box3().setFromObject(wheel,true);
      assert.ok(Math.abs(box.min.y)<.0013,name+' ground gap '+box.min.y);
      assert.ok(Math.abs(box.max.y-.47)<.0013);
      assert.ok(Math.abs((box.max.z-box.min.z)-.47)<.0025);
    }
  }
});

test('animated courier holds both grips, stands on the floorboard and blinks independently of the wardrobe',async()=>{
  const [rider,scooter]=await Promise.all([actor('courier'),actor('scooter')]);
  const stage=new THREE.Group();
  stage.position.set(17,1.1,36);
  stage.rotation.y=1.7;
  stage.add(rider,scooter);
  const courier=createCourier(rider,scooter);
  const face=model=>model.getObjectByName('cheeks').geometry.getAttribute('uv').getX(0);
  const open=face(courier.fittingModel);
  let seenBlink=false, error=0;
  for (let frame=0;frame<360;frame++) {
    const lean=.19*Math.sin(frame*.05);
    stage.rotation.z=lean;
    scooter.getObjectByName('steering').rotation.y=-lean*1.65;
    courier.pose(1/60,7/60,true,undefined,lean);
    if (frame>80) error=Math.max(error,courier.gripError());
    seenBlink ||= face(rider)>open+.7;
    assert.equal(face(courier.fittingModel),open);
  }
  assert.ok(error<.007,'peak grip error '+error);
  assert.ok(seenBlink);
  assert.equal(face(rider),open);
  stage.rotation.set(0,0,0);
  stage.position.set(0,0,0);
  stage.updateMatrixWorld(true);
  for (const side of ['left','right']) {
    const bounds=new THREE.Box3().setFromObject(rider.getObjectByName(side+'Sneaker'),true);
    assert.ok(Math.abs(bounds.min.y-.29)<.005,'sole at '+bounds.min.y);
  }
});

test('bicycle wheels keep contact and the courier follows the real grips and spinning pedals',async()=>{
  const [rider,scooter,bicycle]=await Promise.all(['courier','scooter','bicycle'].map(actor));
  const stage=new THREE.Group();
  stage.add(rider,scooter,bicycle);
  const courier=createCourier(rider,scooter,bicycle);
  const crank=bicycle.getObjectByName('crank'), bars=bicycle.getObjectByName('steering');
  const wheels=['frontWheel','rearWheel'].map(name=>bicycle.getObjectByName(name));
  const pedals=['left','right'].map(s=>bicycle.getObjectByName(s+'Pedal'));
  const sneakers=['left','right'].map(s=>rider.getObjectByName(s+'Sneaker'));
  const localOffsets=sneakers.map(mesh=>{
    mesh.geometry.computeBoundingBox();
    const box=mesh.geometry.boundingBox;
    return new THREE.Vector3((box.min.x+box.max.x)/2,box.min.y,(box.min.z+box.max.z)/2);
  });
  let triangles=0,gripError=0,footGap=0,footOffset=0;
  bicycle.traverse(mesh=>{if(mesh.isMesh) triangles+=mesh.geometry.index.count/3;});
  assert.ok(triangles>0 && triangles<=3000);
  for (let i=0;i<192;i++) {
    const angle=i*Math.PI/64;
    crank.rotation.x=angle;
    wheels.forEach(w=>{w.rotation.x=angle;});
    pedals.forEach(p=>{p.rotation.x=-angle;});
    bars.rotation.y=.26*Math.sin(angle);
    courier.pose(1/60,8/60,true,undefined,0,true);
    stage.updateMatrixWorld(true);
    assert.ok(wheels.every(w=>Math.abs(new THREE.Box3().setFromObject(w,true).min.y)<.002));
    if (i<80) continue;
    gripError=Math.max(gripError,courier.gripError());
    for (const [j,pedal] of pedals.entries()) {
      const shoe=sneakers[j].localToWorld(localOffsets[j].clone());
      const target=pedal.getWorldPosition(new THREE.Vector3());
      const pedalTop=new THREE.Box3().setFromObject(pedal,true).max.y;
      footGap=Math.max(footGap,Math.abs(shoe.y-pedalTop));
      footOffset=Math.max(footOffset,Math.hypot(shoe.x-target.x,shoe.z-target.z));
    }
  }
  assert.ok(gripError<.007,'peak grip error '+gripError);
  assert.ok(footGap<.025 && footOffset<.045,JSON.stringify({footGap,footOffset}));
});

for (const [id, bicycle] of [['cargo',true],['gravel',true],['touring',false]]) {
  test(`${id} decodes to its own metre-scale geometry and holds the live ride anchors`,async()=>{
    const [rider,scooter,model]=await Promise.all(['courier','scooter',id].map(actor));
    const stage=new THREE.Group();
    stage.add(rider,scooter,model);
    const ride=bindRide(model,bicycle);
    const courier=createCourier(rider,scooter);
    const bbox=new THREE.Box3().setFromObject(model,true);
    const expected=bicycle ? [.49,.91,1.752] : [.622,1,1.8];
    assert.ok(Math.abs(bbox.min.y)<.001);
    for (const [i,side] of bbox.getSize(new THREE.Vector3()).toArray().entries()) {
      assert.ok(Math.abs(side-expected[i])<.003,id+' dimensions');
    }
    let tris=0, error=0;
    model.traverse(part=>{
      if (!part.isMesh) return;
      if (part.material.name==='Smoked windscreen') assert.ok(part.material.transparent);
      else assert.ok(part.material.map && part.material.roughnessMap && part.material.metalnessMap);
      tris+=part.geometry.index.count/3;
    });
    assert.ok(tris>2400 && tris<8000);
    for (let i=0;i<145;i++) {
      const angle=i*Math.PI/64;
      ride.steering.rotation.y=.26*Math.sin(angle);
      spinRide(ride,angle,angle);
      courier.pose(1/60,8/60,true,undefined,0,bicycle,ride);
      if (i>80) error=Math.max(error,courier.gripError());
      for (const wheel of [ride.frontWheel,ride.rearWheel]) {
        assert.ok(Math.abs(new THREE.Box3().setFromObject(wheel,true).min.y)<.002,id+' wheel contact');
      }
    }
    assert.ok(error<.007,id+' peak grip error '+error);
  });
}
