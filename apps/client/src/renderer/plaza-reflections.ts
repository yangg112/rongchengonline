import * as THREE from 'three';
import { Reflector } from 'three/addons/objects/Reflector.js';

// Only nearby architecture and the daylight rig participate in the water pass.
export const poolLayer=2;

// The exported mesh batches the sunken east pool with the higher west
// basin by material. Never size the reflecting plane to the combined AABB.
export function westPoolBounds(surface:THREE.Mesh) {
  const positions=surface.geometry.getAttribute('position');
  surface.updateWorldMatrix(true,false);
  const vertex=new THREE.Vector3();
  let top=-Infinity;
  for (let i=0;i<positions.count;i++) {
    vertex.fromBufferAttribute(positions,i).applyMatrix4(surface.matrixWorld);
    top=Math.max(top,vertex.y);
  }
  const bounds=new THREE.Box3();
  for (let i=0;i<positions.count;i++) {
    vertex.fromBufferAttribute(positions,i).applyMatrix4(surface.matrixWorld);
    if (top-vertex.y<.003) bounds.expandByPoint(vertex);
  }
  return bounds;
}

export function westPool(surface:THREE.Mesh) {
  const bounds=westPoolBounds(surface);
  const center=bounds.getCenter(new THREE.Vector3());
  const radius=(bounds.max.x-bounds.min.x)/2;
  if (center.x>=0 || radius<23 || radius>26 || Math.abs(bounds.max.z-center.z-radius)>.04)
    throw new Error('西侧水景边界与广场基座不匹配');
  const water=new Reflector(new THREE.CircleGeometry(radius,144),{
    textureWidth:768,textureHeight:432,multisample:0,
    shader:{
      name:'West basin',
      uniforms:{color:{value:null},tDiffuse:{value:null},textureMatrix:{value:null},seconds:{value:0}},
      vertexShader:`
        uniform mat4 textureMatrix;
        varying vec4 mirror;
        varying vec2 basin;
        void main(){
          basin=position.xy;
          mirror=textureMatrix*vec4(position,1.);
          gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
        }
      `,
      fragmentShader:`
        uniform sampler2D tDiffuse;
        uniform float seconds;
        varying vec4 mirror;
        varying vec2 basin;
        void main(){
          vec2 p=basin;
          float t=seconds;
          float wind=sin(dot(p,vec2(.66,2.5))+t*1.4)+.54*sin(p.y*5.7-t);
          float a=sin(p.y*12.+p.x*2.2+wind*2.7-t*2.3);
          float b=sin(p.x*8.4+p.y*19.+wind*3.+t*2.1);
          float wave=a*.53+b*.22+wind*.25;
          vec2 uv=mirror.xy/mirror.w+vec2(.0018*b,.010*wave);
          vec3 image=texture2D(tDiffuse,clamp(uv,.002,.998)).rgb;
          float fresnel=smoothstep(5.,45.,mirror.w);
          vec3 body=vec3(.046,.091,.079)*(1.+wave*.17);
          vec3 colour=mix(body,image*vec3(.77,.91,.91),.42+.36*fresnel);
          colour+=.05*smoothstep(.86,1.12,wave);
          gl_FragColor=vec4(colour,1.);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }
      `
    }
  });
  water.name='West fountain · reflection';
  water.rotation.x=-Math.PI/2;
  water.position.copy(center);
  water.position.y=bounds.max.y+.006;
  const reflect=water.onBeforeRender.bind(water);
  const last=new THREE.Matrix4();
  let lastFov=0, lastRefresh=-Infinity;
  water.onBeforeRender=(renderer,scene,camera,geometry,material,group)=>{
    const now=performance.now();
    (water.material as THREE.ShaderMaterial).uniforms.seconds!.value=now*.001;
    // The source geometry is static. Keep the projection between camera
    // changes and periodically refresh it as neighbouring tiles stream in.
    const fov=camera.projectionMatrix.elements[0];
    if (now-lastRefresh<800 && fov===lastFov && camera.matrixWorld.equals(last)) return;
    lastRefresh=now;
    last.copy(camera.matrixWorld);
    lastFov=fov;
    // Current Three.js has one reflection camera per source camera.
    const view=(water as Reflector & {getReflectionCamera(c:THREE.Camera):THREE.Camera}).getReflectionCamera(camera);
    view.layers.set(poolLayer);
    reflect(renderer,scene,camera,geometry,material,group);
  };
  return {
    water,
    update(x:number,z:number) {
      water.visible=Math.hypot(x-center.x,z-center.z)<radius+48;
    },
    dispose() {
      water.removeFromParent();
      water.dispose();
      water.geometry.dispose();
    }
  };
}
