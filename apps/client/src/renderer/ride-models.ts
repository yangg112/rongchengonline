import * as THREE from 'three';
import { vehicles, type VehicleId } from '../simulation/garage.ts';

const sides=['left','right'] as const;

export function bindRide(model: THREE.Group, bicycle: boolean) {
  function part(name: string) {
    const node=model.getObjectByName(name);
    if (!node) throw new Error('载具缺少关节 '+name);
    return node;
  }
  const rearWheel=part('rearWheel'), frontWheel=part('frontWheel'), steering=part('steering');
  const radius=frontWheel.position.y, wheelbase=frontWheel.position.z-rearWheel.position.z;
  if (Math.abs(radius-(bicycle ? .326 : .235))>.001 || Math.abs(rearWheel.position.y-radius)>.001
    || Math.abs(wheelbase-(bicycle ? 1.1 : 1.33))>.001) throw Error('载具轮轴尺寸不匹配');
  frontWheel.rotation.order='YXZ';
  model.visible=false;
  const grips=sides.map(side=>part(side+'Grip'));
  const pedals=bicycle ? sides.map(side=>part(side+'Pedal')) : [];
  return {model,bicycle,rearWheel,frontWheel,steering,radius,wheelbase,grips,pedals,
    crank:bicycle ? part('crank') : undefined};
}

export type RideModel=ReturnType<typeof bindRide>;

export function spinRide(ride: RideModel, wheelSpin: number, crankAngle: number) {
  ride.rearWheel.rotation.x=ride.frontWheel.rotation.x=wheelSpin;
  if (ride.crank) ride.crank.rotation.x=crankAngle;
  for (const pedal of ride.pedals) pedal.rotation.x=-crankAngle;
}

function disposeModel(model: THREE.Group) {
  const geometry=new Set<THREE.BufferGeometry>(), materials=new Set<THREE.Material>(), textures=new Set<THREE.Texture>();
  model.traverse(node=>{
    if (!(node instanceof THREE.Mesh)) return;
    geometry.add(node.geometry);
    for (const material of Array.isArray(node.material) ? node.material : [node.material]) {
      materials.add(material);
      for (const value of Object.values(material)) if (value instanceof THREE.Texture) textures.add(value);
    }
  });
  model.removeFromParent();
  geometry.forEach(value=>value.dispose());
  materials.forEach(value=>value.dispose());
  textures.forEach(value=>value.dispose());
}

/** One animation hierarchy per ride per scene. Defer optional rides until selected. */
export function createRideModels(parent: THREE.Group, load: (id: VehicleId)=>Promise<THREE.Group>) {
  const models=new Map<VehicleId,RideModel>(), pending=new Map<VehicleId,Promise<void>>();
  let disposed=false;
  return {
    prepare(id: VehicleId) {
      if (models.has(id)) return Promise.resolve();
      const existing=pending.get(id);
      if (existing) return existing;
      const ready=load(id).then(model=>{
        if (disposed) { disposeModel(model); return; }
        try {
          models.set(id,bindRide(model,vehicles[id].chassis==='bicycle'));
          parent.add(model);
        } catch (error) {
          disposeModel(model);
          throw error;
        }
      }).finally(()=>pending.delete(id));
      pending.set(id,ready);
      return ready;
    },
    get: (id: VehicleId)=>models.get(id),
    dispose() {
      disposed=true;
      for (const {model} of models.values()) disposeModel(model);
      models.clear();
    },
  };
}
