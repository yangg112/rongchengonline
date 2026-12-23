import { chengduSky, daylightFinish, finishBronze, plazaMetalGrain } from './chengdu-daylight.js';
import { poolLayer,westPool } from './plaza-reflections.js';
import { streetLayer, streetReflections } from './street-reflections.js';
import { rideShadow } from './ride-shadow.js';
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { createAssetLoader, loadRide, riderDimensions } from './chengdu-assets.js';
import { createRideModels, spinRide } from './ride-models.js';
import { chengduCamera } from './camera.js';
import type { SliceScene } from './chengdu-slice-scene.js';
import { decodeV9Navigation, districtForV9, v9MapBounds, v9StreetLandmarks, type V9Stage } from '../simulation/v9-navigation.js';
import type { Locomotion } from '../simulation/v9-locomotion.js';
import { createCourier } from './courier.js';
import type { CityMovementInput } from '@rongcheng/shared';
import type { VehicleId } from '../simulation/garage.js';

const root = import.meta.env.BASE_URL + 'assets/models/v9/';
type Point = { x: number; z: number; name: string };
export type PlayableMap = {
  bounds: readonly [number, number, number, number]; url: string; attribution: string;
  exits: (Point & { arrivalArea?: V9Stage['stadiumSteps'] })[];
  districtAt(x: number,z: number): { id: string; name: string };
  routes: { pickup: Point; delivery: Point; reward: number }[];
};

export async function loadPlayableStage() {
  const [declared, encoded] = await Promise.all(['runtime.json','navigation.bin'].map(async file=>{
    const response=await fetch(root+file);
    if (!response.ok) throw Error('无法载入成都地图：'+file);
    return response;
  }));
  const meta: V9Stage = await declared!.json();
  const binary=await encoded!.arrayBuffer();
  const navigation = decodeV9Navigation(meta,binary);
  const position = ([x, z]: readonly number[]) => ({ x:x!/meta.scale,z:z!/meta.scale });
  const stops = meta.stops.map(({ name, position: p })=>({ ...position(p),name }));
  const start = position(meta.start);
  const stadium = position(meta.stadiumApproach);
  const museum = position(meta.museumApproach ?? [-17.8,4.9]);
  const eastLandmarks=v9StreetLandmarks(meta).map(({name,coordinate})=>({...position(coordinate),name}));
  const [west,north,east,south]=meta.stadiumSteps;
  if (!navigation.canStand(stadium.x,stadium.z)) throw Error('体育中心南入口不可达');
  if (stops.length!==3 || ![start,...stops].every(p=>navigation.canStand(p.x,p.z))) throw Error('成都地图出生点或配送点不可达');
  if (meta.museumApproach && !navigation.canStand(museum.x,museum.z)) throw Error('成都博物馆入口不可达');
  for (const landmark of eastLandmarks) {
    if (!navigation.canStand(landmark.x,landmark.z)) throw Error(landmark.name+'入口不可达');
  }
  const map: PlayableMap = {
    bounds: v9MapBounds(meta).map(value=>value/meta.scale) as unknown as PlayableMap['bounds'],
    url:root+'map.svg', attribution:meta.attribution,
    exits: [
      { ...start,name:'天府广场' },
      { ...position([-.54,-20]),name:'四川科技馆' },
      { ...stadium,name:'成都体育中心',
        arrivalArea:[west/meta.scale,north/meta.scale,east/meta.scale,south/meta.scale] },
      { ...museum,name:'成都博物馆' },
      { ...position([-23.8,-11.6]),name:'四川省图书馆' },
      { ...position([-69.05,8.04]),name:'人民公园' },
      { ...position([-118.04,-65.98]),name:'宽窄巷子' },
      ...eastLandmarks,
    ],
    districtAt:(x,z)=>districtForV9(x,z,meta.scale),
    routes:stops.map((pickup,index)=>({pickup,delivery:stops[(index+1)%stops.length]!,reward:[36,32,34][index]!})),
  };
  function routing() {
    let worker:Worker|undefined;
    let id=0;
    const callbacks=new Map<number,(points:CityMovementInput[]|undefined)=>void>();
    return {
      request(start:CityMovementInput,goal:CityMovementInput,done:(points:CityMovementInput[]|undefined)=>void) {
        try {
          if (!worker) {
            worker=new Worker(new URL('../simulation/v9-route-worker.ts',import.meta.url),{type:'module'});
            worker.onmessage=({data}:{data:{id:number;points?:CityMovementInput[]}})=>{
              const cb=callbacks.get(data.id);
              callbacks.delete(data.id);
              cb?.(data.points);
            };
            worker.onerror=()=>{
              callbacks.forEach(cb=>cb(undefined));
              callbacks.clear();
              worker?.terminate();
              worker=undefined;
            };
            const copy=binary.slice(0);
            worker.postMessage({meta,binary:copy},[copy]);
          }
          callbacks.set(++id,done);
          worker.postMessage({id,start,goal});
        } catch {
          callbacks.delete(id);
          done(undefined);
        }
      },
      dispose() { callbacks.clear();worker?.terminate(); },
    };
  }
  return { meta, navigation, start, map, routing };
}

type LoadedStage = Awaited<ReturnType<typeof loadPlayableStage>>;

export const playableCamera = { ...chengduCamera, distance:9.6,height:4.0,lookHeight:1.27,lookAhead:1.9 };

export async function createPlayableScene(stage: LoadedStage, mobile: boolean, onAssetError: (error:unknown)=>void):
  Promise<SliceScene & { diagnostics(): { chunks:string[]; pending:string[] };
    configureDaylight(hardware:boolean,renderer:THREE.WebGLRenderer):void;
    drawShadow(renderer:THREE.WebGLRenderer,camera:THREE.Camera):void;
    bindMotion(value:Locomotion):void; selectRide(value:VehicleId):void; prepareRide(value:VehicleId):Promise<void>; courier: ReturnType<typeof createCourier> }> {
  const { meta, navigation }=stage;
  const scene=new THREE.Scene();
  const sky=chengduSky();
  scene.background=sky;
  scene.environment=sky;
  scene.environmentIntensity=.50;
  scene.fog=new THREE.FogExp2('#d6e1e5',mobile?.0039:.0021);
  const fill=new THREE.HemisphereLight('#e1edff','#c8b29c',.88);
  fill.layers.enable(poolLayer);
  fill.layers.enable(streetLayer);
  scene.add(fill);
  const sun=new THREE.DirectionalLight('#fff0dd',3.25);
  sun.layers.enable(poolLayer);
  sun.layers.enable(streetLayer);
  const sunOffset=new THREE.Vector3(-182,252,106);
  sun.castShadow=!mobile;
  sun.shadow.autoUpdate=false;
  sun.shadow.mapSize.set(3072,3072);
  sun.shadow.normalBias=.085;
  sun.shadow.intensity=.76;
  sun.shadow.radius=1.7;
  sun.shadow.bias=-.00010;
  Object.assign(sun.shadow.camera,{left:-152,right:152,top:152,bottom:-152,near:8,far:580});
  sun.shadow.camera.updateProjectionMatrix();
  scene.add(sun,sun.target);

  const player=new THREE.Group();
  let shadow:ReturnType<typeof rideShadow>|undefined;
  let basin:ReturnType<typeof westPool>|undefined;
  let reflections:ReturnType<typeof streetReflections>|undefined;
  let enableWater=false;
  scene.add(player);
  const loadPlayer=createAssetLoader(root);
  const vehicleRig=new THREE.Group();
  player.add(vehicleRig);
  const rides=createRideModels(vehicleRig,loadRide);
  const [rider]=await Promise.all([
    loadPlayer('courier.glb',[0,0,0],riderDimensions).then(v=>v.scene),
    rides.prepare('scooter'),
    rides.prepare('bicycle'),
  ]);
  vehicleRig.add(rider);
  let selectedRide:VehicleId='bicycle', crankAngle=0;
  const courier=createCourier(rider,rides.get('scooter')!.model,rides.get('bicycle')!.model,(side,forward)=>{
    const sin=Math.sin(player.rotation.y),cos=Math.cos(player.rotation.y);
    const x=px+side*cos+forward*sin,z=pz-side*sin+forward*cos;
    return navigation.canStand(x,z) ? navigation.groundHeight(x,z)-player.position.y : 0;
  });
  let motion:Locomotion|undefined;
  const falloff=document.createElement('canvas');
  falloff.width=falloff.height=96;
  const brush=falloff.getContext('2d')!;
  const gradient=brush.createRadialGradient(48,48,0,48,48,48);
  gradient.addColorStop(0,'#231d1ae6');
  gradient.addColorStop(.47,'#2c252384');
  gradient.addColorStop(1,'#30292300');
  brush.fillStyle=gradient; brush.fillRect(0,0,96,96);
  const contact=new THREE.Mesh(new THREE.PlaneGeometry(1.08,.8),
    new THREE.MeshBasicMaterial({map:new THREE.CanvasTexture(falloff),color:0x08090c,toneMapped:false,opacity:.6,transparent:true,
      depthWrite:false,polygonOffset:true,polygonOffsetFactor:-2}));
  contact.rotation.x=-Math.PI/2;
  const tireContacts=[contact.clone(),contact.clone()];
  for (const shadow of tireContacts) {
    shadow.scale.set(.38,.72,1);
    shadow.visible=false;
  }
  scene.add(contact,...tireContacts);

  const chunks=new Map<string,THREE.Group>();
  const pending=new Map<string,Promise<void>>();
  const failed=new Set<string>();
  let wanted=new Set<string>();
  let disposed=false;
  // GLTFLoader can resolve with untextured meshes when a shared image fails.
  const surfaces=new THREE.LoadingManager();
  surfaces.onError=url=>{
    if (!disposed && url.includes('/surfaces/')) onAssetError(new Error('街区材质未能加载，请刷新页面重试 · '+url.split('/').pop()));
  };
  const loader=new GLTFLoader(surfaces).setMeshoptDecoder(MeshoptDecoder);
  let lastShadowX=Infinity,lastShadowZ=Infinity;
  const landmark=new Set(['tianfu','museum','stadium','park','kuanzhai','chunxi-ifs']);
  function nearest(x:number,z:number) {
    x*=meta.scale; z*=meta.scale;
    return Object.entries(meta.chunks).filter(([id])=>id!=='ground').map(([id,node])=>{
      const [a,b,c,d]=node.bounds;
      return {id,distance:Math.hypot(Math.max(a-x,0,x-c),Math.max(b-z,0,z-d))};
    }).sort((a,b)=>(a.distance-(chunks.has(a.id)?1.5:0))-(b.distance-(chunks.has(b.id)?1.5:0))
      || Number(landmark.has(b.id))-Number(landmark.has(a.id)));
  }

  function release(model:THREE.Object3D) {
    if (model instanceof THREE.Group) reflections?.detach(model);
    if (model===scene || model.name==='v9:tianfu') {
      basin?.dispose();
      basin=undefined;
    }
    const geometries=new Set<THREE.BufferGeometry>(), materials=new Set<THREE.Material>(), textures=new Set<THREE.Texture>();
    model.traverse(item=>{
      if (!(item instanceof THREE.Mesh)) return;
      geometries.add(item.geometry);
      for (const material of Array.isArray(item.material)?item.material:[item.material]) {
        materials.add(material);
        for (const value of Object.values(material)) if (value instanceof THREE.Texture) textures.add(value);
      }
    });
    geometries.forEach(item=>item.dispose());
    materials.forEach(item=>item.dispose());
    textures.forEach(item=>item.dispose());
    model.removeFromParent();
  }

  function read(id:string) {
    const shared=pending.get(id);
    if (shared) return shared;
    if (chunks.has(id)) return Promise.resolve();
    const url=root+id+'.glb';
    const task=loader.loadAsync(url).then(({scene:model})=>{
      const prepared=new Set<THREE.Material>();
      let pool:THREE.Mesh|undefined;
      let grain:THREE.Texture|undefined;
      let meshes=0, triangles=0;
      try {
        model.scale.setScalar(1/meta.scale);
        model.traverse(object=>{
          if (!(object instanceof THREE.Mesh)) return;
          const position=object.geometry.getAttribute('position');
          if (!position || !object.material) throw Error('地块缺少几何或材质');
          meshes++;
          triangles+=(object.geometry.index?.count ?? position.count)/3;
          object.receiveShadow=!mobile;
          object.layers.enable(streetLayer);
          if (id==='tianfu' || id==='museum') object.layers.enable(poolLayer);
          const materials=Array.isArray(object.material)?object.material:[object.material];
          object.castShadow=!mobile && id!=='ground';
          for (const mat of materials) {
            if (mat.name==='pool' && id==='tianfu') pool=object;
            if (mat.name==='chunxi-contact' || mat.name==='chunxi-display') object.castShadow=false;
            if (id==='tianfu' && ['patina','brass','gilt','verdigris'].includes(mat.name))
              finishBronze(object.geometry,mat,grain??=plazaMetalGrain());
            if (prepared.has(mat)) continue;
            prepared.add(mat);
            daylightFinish(mat,id);
            if (mat.name==='roadpaint') {
              mat.polygonOffset=true;
              mat.polygonOffsetFactor=-1;
              mat.polygonOffsetUnits=-1;
            }
            for (const texture of Object.values(mat)) if (texture instanceof THREE.Texture) texture.anisotropy=4;
            // Keep the alpha cutout on vegetation. Skip double-sided shadow
            // passes on planar tiles, which otherwise amplify thin edges.
            mat.shadowSide=THREE.FrontSide;
          }
        });
        const expected=meta.chunks[id]!;
        const box=new THREE.Box3().setFromObject(model);
        if (meshes!==expected.meshes || triangles!==expected.triangles || box.isEmpty()
          || ![...box.min.toArray(),...box.max.toArray()].every(Number.isFinite)) throw Error('地块几何未通过校验');
        if (disposed || !wanted.has(id)) { release(model); return; }
        model.name='v9:'+id;
        if (enableWater && pool) {
          basin=westPool(pool);
          basin.update(px,pz);
          scene.add(basin.water);
        }
        chunks.set(id,model);
        scene.add(model);
        sun.shadow.needsUpdate=true;
        window.dispatchEvent(new CustomEvent('chengdu-world-chunk',{detail:{id,url,meshes,triangles}}));
      } catch (error) { release(model); throw error; }
    }).catch(cause=>{
      throw new Error('无法载入成都地块 '+id,{cause});
    }).finally(()=>pending.delete(id));
    pending.set(id,task);
    return task;
  }

  function select(x:number,z:number) {
    const sorted=nearest(x,z);
    const choose=(models:typeof sorted,max:number,range:number)=>models.filter(v=>v.distance<range).slice(0,max);
    const landmarks=sorted.filter(v=>landmark.has(v.id));
    // The two ends of the plaza are visible together, including at spawn.
    // Keep both modest landmark chunks here, without pairing the heavy park
    // or alley chunks on touch devices. The extra views stream after boot.
    const axis=landmarks.filter(v=>(v.id==='tianfu'||v.id==='museum') && v.distance<22);
    const plaza=axis.length===2;
    const close=mobile && plaza ? axis : choose(landmarks,mobile?1:2,mobile?17:24);
    // Inside the gap between the park and square use physical distance,
    // not the resident-chunk tie break, to hand over to the next landmark.
    if (mobile && !close.length) {
      const nearest=landmarks.sort((a,b)=>a.distance-b.distance)[0];
      if (nearest && nearest.distance<18.5) close.push(nearest);
    }
    const context=choose(sorted.filter(v=>!landmark.has(v.id)),mobile&&!plaza?2:4,mobile?13:22);
    wanted=new Set(['ground',...close.map(v=>v.id),...context.map(v=>v.id)]);
    for (const [id,model] of chunks) {
      // Keep a small hysteresis band for adjacent boundary tiles, then evict.
      if (!wanted.has(id)) { release(model); chunks.delete(id); sun.shadow.needsUpdate=true; }
    }
    return { close, context };
  }

  // On cold hardware WebGL, avoid overlapping the initial shadow, water and
  // shader work with four large context uploads. This is separate from the
  // essential ground and spawn models, which prepareAt has already awaited.
  let warmingUp=false;
  function streamNearby() {
    if (disposed) return;
    if (chunks.size===wanted.size || failed.size) warmingUp=false;
    for (const id of wanted) {
      if (pending.size>=(warmingUp?1:2)) break;
      if (chunks.has(id) || pending.has(id) || failed.has(id)) continue;
      void read(id).catch(error=>{
        if (!disposed) { failed.add(id); onAssetError(error); }
      }).finally(()=>{
        // On the road and on slow software WebGL, don't wait for another
        // 0.34 simulation seconds before filling a vacant download slot.
        if (!warmingUp) streamNearby();
      });
    }
  }

  let timer=0, seat=0, lean=0, wheelSpin=0;
  let deltaYaw=0, heading:number|undefined, renderY:number|undefined;
  let px=stage.start.x,pz=stage.start.z;
  return {
    scene, player, courier,
    configureDaylight(hardware,renderer) {
      warmingUp=hardware;
      if (!hardware) {
        sun.shadow.mapSize.set(1024,1024);
        return;
      }
      enableWater=renderer.extensions.has('EXT_color_buffer_float');
      if (enableWater) reflections=streetReflections(scene,meta.scale);
      shadow=rideShadow(player,sunOffset);
      scene.add(shadow.group,shadow.plane);
    },
    drawShadow(renderer,camera) {
      if (!pending.size && chunks.size>=wanted.size) reflections?.update(renderer,chunks,px,pz);
      shadow?.draw(renderer,camera,navigation.groundHeight(px,pz));
    },
    bindMotion(value) { motion=value; },
    prepareRide: rides.prepare,
    selectRide(value) {
      if (value===selectedRide) return;
      const next=rides.get(value);
      if (!next) throw Error('载具尚未加载');
      rides.get(selectedRide)!.model.visible=false;
      selectedRide=value;
      wheelSpin=crankAngle=0;
      spinRide(next,0,0);
    },
    async prepareAt(x,z) {
      const {close,context}=select(x,z);
      await Promise.all(['ground',...close.slice(0,1).map(v=>v.id),...context.slice(0,1).map(v=>v.id)].map(read));
    },
    setPlayerTransform({x,z},facing,mounted=false) {
      px=x; pz=z;
      basin?.update(x,z);
      const ground=navigation.groundHeight(x,z);
      if (heading!==undefined) deltaYaw=Math.atan2(Math.sin(facing-heading),Math.cos(facing-heading));
      heading=facing;
      renderY??=motion?.height ?? ground;
      player.position.set(x,renderY,z);
      player.rotation.y=facing;
      const lift=Math.max(0,player.position.y-ground);
      contact.position.set(x,ground+.013,z);
      contact.material.opacity=.63/(1+lift*2);
      contact.scale.set(1+lift*.16,mounted?2.1:1+lift*.14,1);
      contact.rotation.z=facing;
      if (Math.hypot(x-lastShadowX,z-lastShadowZ)>30) {
        lastShadowX=x; lastShadowZ=z;
        sun.target.position.set(x,ground,z);
        sun.position.copy(sun.target.position).add(sunOffset);
        sun.shadow.needsUpdate=true;
      }
    },
    animatePlayer(delta,distance,mounted) {
      const ground=navigation.groundHeight(px,pz);
      const height=motion?.height ?? ground;
      const eased=renderY!+(height-renderY!)*-Math.expm1(-delta*32);
      // Follow the short nav-grid step transitions while preventing soles
      // from sinking into higher treads or hovering after a drop.
      renderY=motion?.airborne ? height : THREE.MathUtils.clamp(eased,height-.025,height+.095);
      player.position.y=renderY;
      const targetLean=mounted && distance>.0001 ? THREE.MathUtils.clamp(-deltaYaw/Math.max(delta,.001)*.033,-.19,.19) : 0;
      lean+=(targetLean-lean)*-Math.expm1(-delta*9);
      vehicleRig.rotation.z=lean;
      const ride=rides.get(selectedRide)!;
      const {model,frontWheel,steering,radius,wheelbase,bicycle}=ride;
      steering.rotation.y=frontWheel.rotation.y=-lean*1.65;
      if (mounted) {
        wheelSpin=(wheelSpin+distance/radius)%(Math.PI*2);
        // Higher gears turn the wheel further per pedal revolution. Cap
        // cadence at 102 rpm without reducing travel or wheel speed.
        if (bicycle) crankAngle=(crankAngle+Math.min(distance*1.37,delta*Math.PI*3.4))%(Math.PI*2);
        spinRide(ride,wheelSpin,crankAngle);
      }
      seat=courier.pose(delta,distance,mounted,motion,lean,bicycle,ride,deltaYaw/Math.max(delta,.001));
      model.visible=mounted || seat>.15;
      for (const shadow of tireContacts) shadow.visible=model.visible;
      // Sample each wheel separately at curbs and stair treads. Missing or
      // discontinuous ground beside a pit must not pitch the rig over a wall.
      if (model.visible) {
        const dx=Math.sin(player.rotation.y)*wheelbase/2, dz=Math.cos(player.rotation.y)*wheelbase/2;
        const axleFloor=(x:number,z:number)=>{
          const h=navigation.groundHeight(x,z);
          return Math.abs(h-ground)<.55 && navigation.canStand(x,z) ? h : ground;
        };
        const front=axleFloor(px+dx,pz+dz), rear=axleFloor(px-dx,pz-dz);
        tireContacts[0]!.position.set(px+dx,front+.009,pz+dz);
        tireContacts[1]!.position.set(px-dx,rear+.009,pz-dz);
        tireContacts[0]!.rotation.z=player.rotation.y+steering.rotation.y;
        tireContacts[1]!.rotation.z=player.rotation.y;
        const pitch=THREE.MathUtils.clamp(Math.atan2(rear-front,wheelbase),-.32,.32);
        const response=-Math.expm1(-delta*39);
        vehicleRig.rotation.x+=(pitch-vehicleRig.rotation.x)*response;
        vehicleRig.position.y+=((front+rear)/2-renderY-vehicleRig.position.y)*response;
      } else {
        vehicleRig.rotation.x=vehicleRig.position.y=0;
      }
      if (distance>0) warmingUp=false;
      timer-=delta;
      if (timer<=0) {
        timer=warmingUp ? .22 : .34;
        select(px,pz);
        streamNearby();
      }
    },
    syncRemotePlayers() {},
    updateRemotePlayers() {},
    withVehicleWarmup(draw) { draw(); },
    diagnostics() { return { chunks:[...chunks.keys()],pending:[...pending.keys()],wanted:[...wanted],failed:[...failed],glassProbe:reflections?.name,
      presentation:{height:renderY,seat,lean,wheelSpin,ride:selectedRide,crankAngle,
        pitch:vehicleRig.rotation.x,gripError:seat>.99?courier.gripError():null} }; },
    dispose() { disposed=true; rides.dispose(); shadow?.dispose(); reflections?.dispose(); release(scene); chunks.clear(); sky.dispose(); sun.shadow.dispose(); },
  };
}
