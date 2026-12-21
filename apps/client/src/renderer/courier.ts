import * as THREE from 'three';
import { defaultOutfit, type Outfit, type Slot, slots, wardrobe } from '../simulation/outfit.ts';
import type { Locomotion } from '../simulation/v9-locomotion.js';
import type { RideModel } from './ride-models.js';

export function dressCourier(rider:THREE.Object3D, outfit:Outfit) {
  rider.traverse(part=>{
    if (!(part instanceof THREE.Mesh)) return;
    const [slot,option]=part.name.split('_');
    if (slots.includes(slot as Slot)) part.visible=outfit[slot as Slot]===option;
  });
}

const tau=2*Math.PI;
const damp=(a:number,b:number,rate:number,dt:number)=>a+(b-a)*-Math.expm1(-rate*dt);

/** Continuous sole trajectory with separate ground contact and swing phases. */
export function walkFoot(cycle:number,stride:number) {
  const p=((cycle%1)+1)%1;
  const contact=.62-.27*stride;
  const swing=Math.max(0,(p-contact)/(1-contact));
  const ease=swing*swing*(3-2*swing);
  return { z:(p<contact ? 1-2*p/contact : 2*ease-1)*(.15+.113*stride)*stride,
    y:Math.sin(Math.PI*swing)**2*.115*stride };
}

// Solve the two bone lengths in chest space. The grip anchors are on the
// rotating handlebar, and the glove centre is relative to the elbow joint.
const palm=new THREE.Vector3(0,-.182,.02);
function armSolver(arm:THREE.Object3D,elbow:THREE.Object3D) {
  const a=elbow.position.length(), b=palm.length();
  const upper=elbow.position.clone().normalize(), lower=palm.clone().normalize();
  const axis=new THREE.Vector3(), bend=new THREE.Vector3(), reach=new THREE.Vector3();
  const shoulder=new THREE.Quaternion(), forearm=new THREE.Quaternion();
  return (grip:THREE.Object3D,blend:number)=>{
    grip.getWorldPosition(reach);
    arm.parent!.worldToLocal(reach).sub(arm.position);
    const d=THREE.MathUtils.clamp(reach.length(),Math.abs(a-b)+.00001,a+b-.00001);
    const along=(a*a-b*b+d*d)/(2*d);
    axis.copy(reach).normalize();
    bend.set(Math.sign(arm.position.x)*.42,-1,0);
    bend.addScaledVector(axis,-axis.dot(bend)).normalize()
      .multiplyScalar(Math.sqrt(Math.max(0,a*a-along*along))).addScaledVector(axis,along);
    reach.sub(bend).normalize();
    shoulder.setFromUnitVectors(upper,bend.normalize());
    forearm.copy(shoulder).invert();
    forearm.setFromUnitVectors(lower,reach.applyQuaternion(forearm));
    arm.quaternion.slerp(shoulder,blend);
    elbow.quaternion.slerp(forearm,blend);
  };
}

export function createCourier(rider:THREE.Group, scooter:THREE.Group, bicycle?:THREE.Group) {
  const joint=(name:string)=>{
    const part=rider.getObjectByName(name);
    if (!part) throw new Error('骑手缺少关节 '+name);
    return part;
  };
  for (const slot of slots) {
    for (const item of wardrobe[slot].pieces) {
      if (item.id==='none') continue;
      const prefix=slot+'_'+item.id;
      const parts: THREE.Mesh[]=[];
      rider.traverse(part=>{
        if (part instanceof THREE.Mesh && (part.name===prefix || part.name.startsWith(prefix+'_'))) parts.push(part);
      });
      const expected=slot==='shirt'?5:slot==='pants'?4:1;
      if (parts.length!==expected || parts.some(part=>!(part.material instanceof THREE.MeshStandardMaterial) || !part.material.map))
        throw new Error('骑手服饰缺少模型或纹理 '+prefix);
    }
  }
  const chest=joint('chest'), head=joint('head');
  const limbs=['left','right'].map(side=>{
    const arm=joint(side+'Arm'), elbow=joint(side+'Elbow');
    const grip=scooter.getObjectByName(side+'Grip');
    if (!grip) throw Error('电摩缺少握把 '+side);
    const bikeGrip=bicycle?.getObjectByName(side+'Grip'), pedal=bicycle?.getObjectByName(side+'Pedal');
    if (bicycle && (!bikeGrip || !pedal)) throw Error('自行车缺少骑姿锚点 '+side);
    return {arm,elbow,hip:joint(side+'Leg'),knee:joint(side+'Knee'),ankle:joint(side+'Ankle'),
      grip,bikeGrip,pedal,solve:armSolver(arm,elbow)};
  });
  dressCourier(rider,defaultOutfit);
  const fittingModel = rider.clone(true);
  const cheeks=joint('cheeks') as THREE.Mesh;
  const openUV=cheeks.geometry.getAttribute('uv');
  let eyesClosed=false;
  // Both expressions share the existing atlas. Keep the fitting copy smiling
  // even when the in-world courier blinks during a wardrobe change.
  cheeks.geometry=cheeks.geometry.clone();
  const liveUV=cheeks.geometry.getAttribute('uv');
  const contactPoint=new THREE.Vector3(),handle=new THREE.Vector3();
  const pedalPoint=new THREE.Vector3();
  let stride=0, phase=0, time=0, seat=0, jump=0, settle=0;
  let bikePose=false;
  let activeRide: RideModel | undefined;
  let worn={...defaultOutfit};
  return {
    fittingModel,
    gripError() {
      let error=0;
      for (const [i,{elbow,grip,bikeGrip}] of limbs.entries()) {
        elbow.localToWorld(contactPoint.copy(palm));
        const anchor=activeRide?.grips[i] ?? (bikePose ? bikeGrip ?? grip : grip);
        error=Math.max(error,contactPoint.distanceTo(anchor.getWorldPosition(handle)));
      }
      return error;
    },
    get outfit() { return worn; },
    wear(outfit:Outfit) { worn={...outfit}; dressCourier(rider,worn); },
    pose(dt:number,distance:number,mounted:boolean,motion?:Locomotion,ridingLean=0,onBicycle=false,ride?:RideModel) {
      bikePose=onBicycle;
      activeRide=ride;
      const air=motion?.airborne ?? false;
      const landing=motion?.landing ?? 0;
      const step=motion?.stepLift ?? 0;
      const velocity=dt>0 ? distance/dt : 0;
      stride=damp(stride,mounted || air ? 0 : THREE.MathUtils.clamp(velocity/4.6,0,1),15,dt);
      seat=damp(seat,mounted?1:0,11,dt);
      jump=damp(jump,air?1:0,20,dt);
      settle=damp(settle,landing,18,dt);
      time+=dt;
      const blink=time%4.7;
      const closed=(blink>2.55 && blink<2.68) || (blink>4.48 && blink<4.59);
      if (eyesClosed!==closed) {
        eyesClosed=closed;
        const offset=closed ? .75 : 0;
        for (let i=0;i<liveUV.count;i++) liveUV.setXY(i,openUV.getX(i)+offset,openUV.getY(i)+offset);
        liveUV.needsUpdate=true;
      }
      phase=(phase+dt*(.92+2.40*stride)*stride)%1;
      const strideWave=Math.sin(phase*tau)*stride;
      const bodyDrop=.094*stride+.047*settle;
      const bob=.007*(1-Math.cos(phase*tau*2))*stride;
      rider.position.set(0,(onBicycle?.229:.134)*seat,(onBicycle?-.205:-.158)*seat);
      chest.rotation.set(.092*stride+(onBicycle?.36:.22)*seat+.18*settle+.085*jump,
        -.105*strideWave,Math.sin(time*1.9)*.018*(1-stride)-.031*strideWave);
      chest.position.set(0,.545-bodyDrop+bob+.004*Math.sin(time*3.15)*(1-stride),(onBicycle?.063:.036)*seat);
      head.rotation.set(-.83*chest.rotation.x+.023*Math.sin(time*2.4),.07*strideWave,
        .036*Math.sin(time*1.52)*(1-stride)+.035*strideWave-.31*ridingLean);
      for (const [i,side] of limbs.entries()) {
        const sign=i===0?-1:1;
        const forward=sign*strideWave;
        const f=walkFoot(phase+i*.5,stride);
        side.hip.position.y=.533-bodyDrop+bob;
        const y=side.hip.position.y-.105-f.y*(1+step*.52);
        const z=f.z;
        const upper=.231, lower=.197;
        const extension=Math.min(Math.hypot(y,z),upper+lower-.00015);
        const kneeWalk=Math.acos(THREE.MathUtils.clamp((extension**2-upper**2-lower**2)/(2*upper*lower),-1,1));
        const hipWalk=-Math.atan2(z,y)-Math.atan2(lower*Math.sin(kneeWalk),upper+lower*Math.cos(kneeWalk));
        let kneeRide=1.215, hipRide=-1.215, toeAngle=0;
        const pedal=ride?.pedals[i] ?? side.pedal;
        if (onBicycle && pedal && seat>.001) {
          // Align the sole over the pedal in rider space. The ankle is
          // roughly 10 cm above and 4 cm behind the shoe's contact patch.
          rider.worldToLocal(pedal.getWorldPosition(pedalPoint));
          const down=side.hip.position.y-pedalPoint.y-.113;
          const ahead=pedalPoint.z-.04;
          const reach=Math.min(upper+lower-.00015,Math.hypot(down,ahead));
          kneeRide=Math.acos(THREE.MathUtils.clamp((reach**2-upper**2-lower**2)/(2*upper*lower),-1,1));
          hipRide=-Math.atan2(ahead,down)-Math.atan2(lower*Math.sin(kneeRide),upper+lower*Math.cos(kneeRide));
          toeAngle=.07*Math.sin(hipRide);
        }
        const knee=kneeWalk*(1-seat)*(1-jump)+kneeRide*seat+(.97-.19*sign)*jump;
        const hip=hipWalk*(1-seat)*(1-jump)+hipRide*seat-(.73-.29*sign)*jump;
        side.hip.rotation.set(hip,0,sign*(.025*(1-seat)+.08*jump));
        side.knee.rotation.x=knee;
        side.ankle.rotation.x=-(hip+knee)+.24*jump+toeAngle*seat;
        side.arm.rotation.set(.41*forward+.11*stride+(.10+.37*sign)*jump,
          0,sign*(.055+.10*seat+.21*jump+.10*stride));
        side.elbow.rotation.set(-.10-.38*stride-.57*jump,0,0);
        if (seat>.001) side.solve(ride?.grips[i] ?? (onBicycle ? side.bikeGrip ?? side.grip : side.grip),seat);
      }
      return seat;
    },
  };
}

// Draw only when the outfit or the viewing angle changes. The preview shares
// immutable GPU source data, but its transforms never feed back into gameplay.
export function createFittingView(model:THREE.Group, canvas:HTMLCanvasElement) {
  const renderer=new THREE.WebGLRenderer({canvas,alpha:true,antialias:true,preserveDrawingBuffer:true});
  renderer.setPixelRatio(Math.min(2,devicePixelRatio));
  renderer.toneMapping=THREE.ACESFilmicToneMapping;
  const stage=new THREE.Scene();
  const camera=new THREE.OrthographicCamera(-1,1,1,-1,.05,12);
  camera.position.set(0,1.05,4.6);
  camera.lookAt(0,.7,0);
  const key=new THREE.DirectionalLight(0xfff1de,2.05);
  key.position.set(3,5,4);
  const rim=new THREE.DirectionalLight(0xffe5c0,1.85);
  rim.position.set(-3,2,-4);
  stage.add(new THREE.HemisphereLight(0xfffaff,0xffe8d5,1.68),key,rim,model);
  let yaw=-.23;
  function draw() {
    const w=canvas.clientWidth,h=canvas.clientHeight;
    if (!w || !h) return;
    if (canvas.width!==Math.floor(w*renderer.getPixelRatio()) || canvas.height!==Math.floor(h*renderer.getPixelRatio()))
      renderer.setSize(w,h,false);
    const half=Math.max(.84,.45*h/w);
    camera.left=-half*w/h; camera.right=half*w/h; camera.top=half; camera.bottom=-half;
    camera.updateProjectionMatrix();
    model.rotation.y=yaw;
    renderer.render(stage,camera);
  }
  return {
    draw,
    turn(delta:number) { yaw+=delta; draw(); },
    face(back:boolean) { yaw=(back?Math.PI:0)-.23; draw(); },
    wear(outfit:Outfit) { dressCourier(model,outfit); draw(); },
    dispose() {
      (model.getObjectByName('cheeks') as THREE.Mesh).geometry.dispose();
      stage.remove(model);
      renderer.dispose();
    },
  };
}
