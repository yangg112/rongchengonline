import * as THREE from 'three';

// Capture the actual opposite buildings once per visit. A separate layer
// keeps the rider, navigation marker and planar fountain out of the probe.
export const streetLayer = 3;
const glass = new Set(['smoke','mirror','atrium','canopy','ifs-pane','ifs-deep','ifs-blue','ifs-opal','ifs-warm','chunxi-green','chunxi-display']);
const fronts = [
  { name:'chunxi', x:131.91, z:26.49, radius:23, owners:['chunxi-ifs'] },
  // Keep the six-face capture off the initial Tianfu Square render path.
  { name:'museum', x:-15.5, z:4.89, radius:12, owners:['block-2-2','block-2-1'] },
];

export function streetReflections(scene:THREE.Scene, scale:number) {
  let active:typeof fronts[number]|undefined;
  let target:THREE.WebGLCubeRenderTarget|undefined;
  const attached=new Map<THREE.Group,Set<THREE.MeshStandardMaterial>>();

  function detach(model:THREE.Group) {
    for (const mat of attached.get(model)??[]) mat.envMap=null;
    attached.delete(model);
  }
  function dispose() {
    for (const model of attached.keys()) detach(model);
    target?.dispose();
    target=undefined;
    active=undefined;
  }
  return {
    dispose, detach,
    get name() { return active?.name; },
    update(renderer:THREE.WebGLRenderer,chunks:Map<string,THREE.Group>,x:number,z:number) {
      const front=fronts.find(f=>Math.hypot(x*scale-f.x,z*scale-f.z)<f.radius+(f===active?3:0)
        && f.owners.some(id=>chunks.has(id)));
      if (active!==front) dispose();
      if (!front) return;
      if (!target) {
        target=new THREE.WebGLCubeRenderTarget(256,{type:THREE.HalfFloatType});
        const camera=new THREE.CubeCamera(.35,600,target);
        camera.layers.set(streetLayer);
        camera.position.set(front.x/scale,4.2,front.z/scale);
        camera.update(renderer,scene);
        active=front;
      }
      for (const id of front.owners) {
        const owner=chunks.get(id);
        if (!owner || attached.has(owner)) continue;
        const materials=new Set<THREE.MeshStandardMaterial>();
        owner.traverse(obj=>{
          if (!(obj instanceof THREE.Mesh)) return;
          for (const mat of Array.isArray(obj.material)?obj.material:[obj.material]) {
            if (mat instanceof THREE.MeshStandardMaterial && glass.has(mat.name)) materials.add(mat);
          }
        });
        for (const mat of materials) mat.envMap=target.texture;
        attached.set(owner,materials);
      }
    },
  };
}
