import * as THREE from 'three';
import type { RouteView } from '../ui/route-guidance.js';
import type { decodeV9Navigation } from '../simulation/v9-navigation.js';

type Terrain=Pick<ReturnType<typeof decodeV9Navigation>,'groundHeight'|'canStand'>;

// Measure from each bend backwards to keep the marks fixed on the ground
// when the first leg shortens. Skip treads, curbs and wall edges.
export function sampleArrows(path:RouteView['points'],terrain:Terrain) {
  const marks:{x:number;y:number;z:number;yaw:number;scale:number}[]=[];
  const spacing=4.6, range=44;
  let traveled=0;
  for (let i=1;i<path.length && traveled<range;i++) {
    const a=path[i-1]!,b=path[i]!,dx=b.x-a.x,dz=b.z-a.z;
    const length=Math.hypot(dx,dz);
    if (!length) continue;
    const ux=dx/length,uz=dz/length;
    for (let s=(length-1.3)%spacing;s<=length-1.29 && traveled+s<range;s+=spacing) {
      if (s<.7 || traveled+s<1.9) continue;
      const x=a.x+s*ux,z=a.z+s*uz,y=terrain.groundHeight(x,z);
      const clear=(u:number,v:number)=>{
        const xx=x+ux*u+uz*v,zz=z+uz*u-ux*v;
        return terrain.canStand(xx,zz) && Math.abs(terrain.groundHeight(xx,zz)-y)<.012;
      };
      if (!clear(0,0) || !clear(.68,0) || !clear(-.68,.55) || !clear(-.68,-.55)) continue;
      marks.push({x,y:y+.014,z,yaw:Math.atan2(-ux,-uz),
        scale:Math.min(1,(traveled+s-1.9)/2,(range-traveled-s)/12)});
    }
    traveled+=length;
  }
  return marks;
}

export function createRouteArrows(scene:THREE.Scene,terrain:Terrain) {
  const canvas=document.createElement('canvas');
  canvas.width=canvas.height=128;
  const ctx=canvas.getContext('2d')!;
  ctx.lineCap='round';
  ctx.lineJoin='round';
  ctx.beginPath();
  ctx.moveTo(19,99);ctx.lineTo(64,27);ctx.lineTo(109,99);
  ctx.strokeStyle='#efffff';ctx.lineWidth=31;ctx.stroke();
  ctx.strokeStyle='#0784e5';ctx.lineWidth=20;ctx.stroke();
  const texture=new THREE.CanvasTexture(canvas);
  texture.anisotropy=8;
  texture.colorSpace=THREE.SRGBColorSpace;
  const material=new THREE.MeshBasicMaterial({map:texture,opacity:.90,transparent:true,depthWrite:false,
    polygonOffset:true,polygonOffsetFactor:-1,polygonOffsetUnits:-2,toneMapped:false});
  const geometry=new THREE.PlaneGeometry(1.28,1.84).rotateX(-Math.PI/2);
  const batch=new THREE.InstancedMesh(geometry,material,16);
  batch.name='v9:route-arrows';
  batch.count=0;
  batch.visible=false;
  batch.frustumCulled=false;
  batch.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  const transform=new THREE.Matrix4();
  const size=new THREE.Vector3();
  scene.add(batch);
  let previous:RouteView['points']|undefined;
  return {
    get count() { return batch.count; },
    update(guide?:RouteView) {
      const points=guide?.status==='ready'?guide.points:undefined;
      if (previous===points) return;
      previous=points;
      const marks=points?sampleArrows(points,terrain):[];
      batch.count=Math.min(batch.instanceMatrix.count,marks.length);
      batch.visible=batch.count>0;
      for (let i=0;i<batch.count;i++) {
        const mark=marks[i]!;
        transform.makeRotationY(mark.yaw);
        transform.scale(size.set(mark.scale,1,mark.scale));
        transform.setPosition(mark.x,mark.y,mark.z);
        batch.setMatrixAt(i,transform);
      }
      if (batch.visible) batch.instanceMatrix.needsUpdate=true;
    },
    dispose() {
      batch.removeFromParent();batch.dispose();geometry.dispose();material.dispose();texture.dispose();
    },
  };
}
