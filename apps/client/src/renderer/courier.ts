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
  let stride=0, phase=0, time=0, seat=0, jump=0;
  let worn={...defaultOutfit};
  return {
    fittingModel,
    get outfit() { return worn; },
    wear(outfit:Outfit) { worn={...outfit}; dressCourier(rider,worn); },
    pose(dt:number,distance:number,mounted:boolean,motion?:Locomotion) {
      const response=1-Math.exp(-17*dt);
      const air=motion?.airborne ?? false;
      const landing=motion?.landing ?? 0;
      const step=motion?.stepLift ?? 0;
      stride+=((mounted || air ? 0 : Math.min(1,distance/Math.max(.001,dt*2)))-stride)*response;
      seat+=((mounted?1:0)-seat)*response;
      jump+=((air?1:0)-jump)*(1-Math.exp(-23*dt));
      time+=dt;
      if (!air && !mounted) phase+=distance*4.32;
      const strideWave=Math.sin(phase)*stride;
      const bob=.028*Math.abs(strideWave);
      chest.rotation.set(.081*stride+.16*seat+.16*landing+.085*jump,
        -.11*strideWave,Math.sin(time*1.9)*.012*(1-stride)-.03*strideWave);
      chest.position.y=.545+Math.sin(time*3.15)*.003*(1-stride);
      head.rotation.set(-.68*chest.rotation.x+.02*Math.sin(time*2.4),.055*strideWave,.022*Math.sin(time*1.52));
      for (const [i,side] of limbs.entries()) {
        const sign=i===0?-1:1;
        const forward=sign*strideWave;
        const bend=Math.max(0,Math.cos(phase)*sign)*stride;
        const knee=.025+(.87+.63*step)*bend+1.65*seat+(.88-.22*sign)*jump+.76*landing;
        const hip=-(.57*forward+.4*bend+.32*step*bend+1.31*seat+(.66-.34*sign)*jump+.39*landing);
        side.hip.rotation.set(hip,0,sign*(.05+.22*seat+.07*jump));
        side.knee.rotation.x=knee;
        side.ankle.rotation.x=-(hip+knee)*.74+.28*jump;
        side.arm.rotation.set(.53*forward+.16*stride-.65*seat+(.17+.45*sign)*jump,
          0,sign*(.06+.21*seat+.27*jump+.12*stride));
        side.elbow.rotation.x=-.07-.68*stride-.92*seat-.61*jump;
      }
      rider.position.set(0,bob+.044*seat-.039*landing,-.17*seat);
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
