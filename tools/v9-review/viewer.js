import * as T from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

const views = {
  '四区总览': [-54,-31,205,136,-8,60],
  '天府广场': [0,0,38,24,-7,72],
  '四川科技馆': [-.65,-25,23,14,-13,40],
  '成都体育中心': [12.8,-64,33,25,24,46],
  '宽窄巷子': [-114,-68,48,27,-21,48],
  '人民公园': [-74,5,56,35,-22,51],
  '全域': [17.5,-37.5,1030,920,0,65],
};
const canvas = document.querySelector('canvas');
const output = document.querySelector('output');
const details = document.querySelector('aside');
const hint = matchMedia('(pointer: coarse)').matches ? '拖动旋转 · 双指平移与缩放 · 轻点屋面查高度' : details.textContent;
const nav = document.querySelector('nav');
const renderer = new T.WebGLRenderer({canvas, antialias:true});
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = T.PCFShadowMap;
renderer.toneMapping = T.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.06;
const scene = new T.Scene();
scene.background = new T.Color(0xe8e6de);
const camera = new T.OrthographicCamera(-1,1,1,-1,.1,3800);
const orbit = new OrbitControls(camera,canvas);
orbit.maxPolarAngle = Math.PI*.47;
orbit.minZoom = .045;
orbit.maxZoom = 10;
orbit.screenSpacePanning = false;
const sun = new T.DirectionalLight(0xffebd5,2.42);
sun.castShadow = true;
sun.shadow.mapSize.setScalar(Math.min(2048, renderer.capabilities.maxTextureSize));
sun.shadow.camera.far = 2800;
sun.shadow.bias = -.00002;
sun.shadow.normalBias = .016;
sun.shadow.radius = 3;
scene.add(sun,sun.target,new T.HemisphereLight(0xf3f8ff,0xddd1bf,1.85));

const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const data = async url => {
  const response = await fetch(url);
  if (!response.ok) throw Error(url+' 加载失败');
  return response.json();
};
const chunks = new Map();
let frame = 0;
function draw() {
  if (frame) return;
  frame=requestAnimationFrame(()=>{
    frame=0;
    const width = (camera.right-camera.left)/camera.zoom;
    const span = Math.max(width,(camera.top-camera.bottom)/camera.zoom);
    sun.target.position.copy(orbit.target);
    sun.position.copy(orbit.target).add(new T.Vector3(-790,1150,460));
    const half = span*.82;
    Object.assign(sun.shadow.camera,{left:-half,right:half,bottom:-half,top:half});
    sun.shadow.camera.updateProjectionMatrix();
    sun.shadow.normalBias = Math.min(.32,span*.00036);
    renderer.render(scene,camera);
    canvas.dataset.drawCalls=String(renderer.info.render.calls);
  });
}
let current = '四区总览';
function resize() {
  const w=canvas.clientWidth, h=canvas.clientHeight;
  if (!w || !h) return;
  renderer.setPixelRatio(Math.min(devicePixelRatio,1.8));
  renderer.setSize(w,h,false);
  const [,,width,height]=views[current];
  const span=Math.max(width,height*w/h);
  Object.assign(camera,{left:-span/2,right:span/2,top:span*h/w/2,bottom:-span*h/w/2});
  camera.updateProjectionMatrix();
  draw();
}
function focus(name) {
  current=name;
  const [x,z,,,az,el]=views[name];
  const elevation=T.MathUtils.degToRad(el);
  const azimuth=T.MathUtils.degToRad(az);
  orbit.target.set(x,0,z);
  camera.position.setFromSphericalCoords(1600, Math.PI/2-elevation,azimuth).add(orbit.target);
  camera.zoom=1;
  orbit.update();
  resize();
  for (const button of nav.children) button.setAttribute('aria-current',String(button.textContent===name));
  canvas.dataset.view=name;
  clearSelection();
}
function clearSelection() {
  details.textContent=hint;
  if (!selection) return;
  scene.remove(selection);
  selection.geometry.dispose();
  selection.material.dispose();
  selection=null;
  draw();
}

let selection=null;
let pointer;
let buildings;
let requestId=0;
const ray = new T.Raycaster();
const inside=(ring,p)=>{
  let within=false;
  for(let i=0,j=ring.length-1;i<ring.length;j=i++){
    const [x,z]=ring[i], [u,v]=ring[j];
    if((z>p.z)!==(v>p.z) && p.x<(u-x)*(p.z-z)/(v-z)+x) within=!within;
  }
  return within;
};
const evidence = {
  'estimated':'轮廓与片区估算',
  'tagged-height':'OSM 高度标注，未经实测核验',
  'tagged-levels':'按 OSM 层数换算',
};
async function inspect(e) {
  if(!pointer || e.button!==0 || Math.hypot(e.clientX-pointer.x,e.clientY-pointer.y)>4) return;
  const id=++requestId;
  const rect=canvas.getBoundingClientRect();
  ray.setFromCamera(new T.Vector2((e.clientX-rect.left)/rect.width*2-1,1-(e.clientY-rect.top)/rect.height*2),camera);
  const hit=ray.intersectObjects([...chunks.values()],true)[0];
  clearSelection();
  if(!hit) return;
  const view=current;
  details.textContent='正在读取 v9 高度记录…';
  buildings ??= data('/data/manifest.json').then(async manifest=>
    (await Promise.all(manifest.layers.buildings.files.map(f=>data('/data/'+f)))).flat());
  const items=await buildings;
  if(view!==current || id!==requestId) return;
  const p=hit.point;
  const candidates=items.filter(b=>!b.representedByParts && inside(b.outline,p) && !b.holes.some(h=>inside(h,p)));
  const item=candidates.sort((a,b)=>b.height.renderHeightM-a.height.renderHeightM)[0];
  if(!item) {
    details.textContent='此处没有单体高度记录，点选建筑屋面可查看来源。';
    return;
  }
  const h=item.height, tags=item.osmMatch?.tags;
  const label=item.name ? item.name+' · '+item.id : item.id;
  const tier={low:'低层', mid:'中层', high:'高层'}[h.tier];
  const tag=h.evidence==='tagged-levels'?' · '+tags['building:levels']+' 层':'';
  const desc=h.method==='landmark-estimate'?'地标体量估算':evidence[h.evidence];
  details.textContent=label+'　'+h.renderHeightM+' m · '+tier+tag+'　'+desc;
  const outline=[...item.outline,item.outline[0]].map(([x,z])=>new T.Vector3(x,p.y+.07,z));
  const line=new T.BufferGeometry().setFromPoints(outline);
  selection=new T.Line(line,new T.LineBasicMaterial({color:0x963516,depthTest:false}));
  selection.renderOrder=10;
  scene.add(selection);
  draw();
}

function fail(error){
  output.hidden=false;
  output.textContent='沙盘审阅失败 · '+error.message;
  console.error(error);
}
async function start(){
  orbit.addEventListener('change',draw);
  new ResizeObserver(resize).observe(canvas.parentElement);
  canvas.addEventListener('webglcontextlost',()=>{output.hidden=false;output.textContent='正在恢复 WebGL…';});
  canvas.addEventListener('webglcontextrestored',()=>{output.hidden=true;draw();});
  for(const name of Object.keys(views)){
    const button=document.createElement('button');
    button.textContent=name;
    button.onclick=()=>focus(name);
    nav.append(button);
  }
  focus(current);
  const {chunks:assets}=await data('/models/manifest.json');
  await Promise.all(Object.entries(assets).map(async ([name,expected])=>{
    const url='/models/'+name+'.glb';
    const {scene:chunk}=await loader.loadAsync(url);
    const box=new T.Box3().setFromObject(chunk);
    let meshes=0, triangles=0;
    chunk.traverse(child=>{
      if(!child.isMesh) return;
      meshes++;
      triangles+=(child.geometry.index?.count ?? child.geometry.attributes.position.count)/3;
      child.castShadow=name!=='terrain';
      child.receiveShadow=true;
      if(!child.material?.isMaterial || !child.geometry.attributes.position.count) throw Error('缺少材质或网格 '+url);
    });
    if(meshes!==expected.meshes || triangles!==expected.triangles || box.isEmpty() ||
        ![...box.min.toArray(),...box.max.toArray()].every(Number.isFinite)) throw Error('模型不完整 '+url);
    console.info('[v9]',url,meshes,box.min.toArray(),box.max.toArray());
    chunks.set(name,chunk);
    scene.add(chunk);
    output.textContent='正在载入模型　'+chunks.size+' / '+Object.keys(assets).length;
    draw();
  }));
  canvas.dataset.chunks=String(chunks.size);
  output.hidden=true;
  canvas.addEventListener('pointerdown',e=>{pointer={x:e.clientX,y:e.clientY};});
  canvas.addEventListener('pointerup',e=>inspect(e).catch(fail));
  draw();
}
start().catch(fail);
