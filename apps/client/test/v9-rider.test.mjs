import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {MeshoptDecoder} from 'three/addons/libs/meshopt_decoder.module.js';
import {createCourier} from '../src/renderer/courier.ts';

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
