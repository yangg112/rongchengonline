import * as THREE from 'three';
import { defaultOutfit, type Outfit, type Slot, slots, wardrobe } from '../simulation/outfit.js';
import type { Locomotion } from '../simulation/v9-locomotion.js';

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

export function createCourier(rider:THREE.Group) {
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
  const limbs=['left','right'].map(side=>({
    arm:joint(side+'Arm'), elbow:joint(side+'Elbow'), hip:joint(side+'Leg'),
    knee:joint(side+'Knee'), ankle:joint(side+'Ankle'),
  }));
  dressCourier(rider,defaultOutfit);
  const fittingModel = rider.clone(true);
  let stride=0, phase=0, time=0, seat=0, jump=0, settle=0;
  let worn={...defaultOutfit};
  return {
    fittingModel,
    get outfit() { return worn; },
    wear(outfit:Outfit) { worn={...outfit}; dressCourier(rider,worn); },
    pose(dt:number,distance:number,mounted:boolean,motion?:Locomotion,ridingLean=0) {
      const air=motion?.airborne ?? false;
      const landing=motion?.landing ?? 0;
      const step=motion?.stepLift ?? 0;
      const velocity=dt>0 ? distance/dt : 0;
      stride=damp(stride,mounted || air ? 0 : THREE.MathUtils.clamp(velocity/4.6,0,1),15,dt);
      seat=damp(seat,mounted?1:0,11,dt);
      jump=damp(jump,air?1:0,20,dt);
      settle=damp(settle,landing,18,dt);
      time+=dt;
      phase=(phase+dt*(.92+2.17*stride)*stride)%1;
      const strideWave=Math.sin(phase*tau)*stride;
      const bodyDrop=.094*stride+.047*settle;
      const bob=.007*(1-Math.cos(phase*tau*2))*stride;
      chest.rotation.set(.092*stride+.30*seat+.18*settle+.085*jump,
        -.105*strideWave,Math.sin(time*1.9)*.018*(1-stride)-.031*strideWave);
      chest.position.set(0,.545-bodyDrop+bob+.004*Math.sin(time*3.15)*(1-stride),.09*seat);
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
        const knee=kneeWalk*(1-seat)*(1-jump)+1.62*seat+(.97-.19*sign)*jump;
        const hip=hipWalk*(1-seat)*(1-jump)-1.43*seat-(.73-.29*sign)*jump;
        side.hip.rotation.set(hip,0,sign*(.025+.13*seat+.08*jump));
        side.knee.rotation.x=knee;
        side.ankle.rotation.x=-(hip+knee)+.24*jump+.14*seat;
        side.arm.rotation.set(.41*forward+.11*stride-1.27*seat+(.10+.37*sign)*jump,
          0,sign*(.055+.10*seat+.21*jump+.10*stride));
        side.elbow.rotation.x=-.10-.38*stride-.55*seat-.57*jump;
      }
      rider.position.set(0,.103*seat,-.125*seat);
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
    dispose() { stage.remove(model); renderer.dispose(); },
  };
}
