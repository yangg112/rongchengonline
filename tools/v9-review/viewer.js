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
const topCamera = new T.OrthographicCamera(-1,1,1,-1,.1,3800);
const streetCamera = new T.PerspectiveCamera(55,1,.016,250);
let camera=topCamera;
const orbit = new OrbitControls(topCamera,canvas);
orbit.maxPolarAngle = Math.PI*.47;
orbit.minZoom = .045;
orbit.maxZoom = 10;
orbit.screenSpacePanning = false;
const nearNames={'广场下沉区':'sunken','科技馆柱廊':'portico','体育中心外环':'rim',
  '巷内':'lane','青砖拱门':'stone-gate','湖畔茶座':'lakeside','茶社门楼':'tea-gate'};
let near={};
const farSky=new T.Color(0xe8e6de);
// A small, locally generated daylight environment for the glass and metals.
// The horizon is kept neutral so it cannot be mistaken for observed geometry.
const skyCanvas=document.createElement('canvas');
skyCanvas.width=1024;
skyCanvas.height=512;
const ctx=skyCanvas.getContext('2d');
const grad=ctx.createLinearGradient(0,0,0,512);
for(const [stop,color] of [[0,'#5984b5'],[.31,'#9cbce0'],[.48,'#eff2ed'],[.5,'#ded9ce'],[.53,'#868585'],[1,'#746d63']]){
  grad.addColorStop(stop,color);
}
ctx.fillStyle=grad;
ctx.fillRect(0,0,1024,512);
const sky=new T.CanvasTexture(skyCanvas);
sky.colorSpace=T.SRGBColorSpace;
sky.mapping=T.EquirectangularReflectionMapping;
const haze=new T.FogExp2(0xcad9e2,.013);
const v=([x,z,y])=>new T.Vector3(x,y,z);
const sun = new T.DirectionalLight(0xffebd5,2.42);
sun.castShadow = true;
sun.shadow.mapSize.setScalar(Math.min(2048, renderer.capabilities.maxTextureSize));
sun.shadow.camera.far = 2800;
sun.shadow.bias = -.00002;
sun.shadow.normalBias = .016;
sun.shadow.radius = 3;
const fill=new T.HemisphereLight(0xf3f8ff,0xddd1bf,1.85);
scene.add(sun,sun.target,fill);

const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const data = async url => {
  const response = await fetch(url);
  if (!response.ok) throw Error(url+' 加载失败');
  return response.json();
};
const chunks = new Map();
const measureDraws = new URLSearchParams(location.search).has('perf');
let draws = 0;
let frame = 0;
function draw() {
  if (frame) return;
  frame=requestAnimationFrame(()=>{
    frame=0;
    const street=camera===streetCamera;
    const span = street ? Math.max(9,orbit.getDistance()*3) :
      Math.max(camera.right-camera.left,camera.top-camera.bottom)/camera.zoom;
    sun.target.position.copy(orbit.target);
    sun.position.copy(orbit.target).add(new T.Vector3(-790,1150,460).multiplyScalar(street ? .025 : 1));
    const half = span*.82;
    Object.assign(sun.shadow.camera,{left:-half,right:half,bottom:-half,top:half});
    sun.shadow.camera.far=street?120:2800;
    sun.shadow.camera.updateProjectionMatrix();
    sun.shadow.normalBias = Math.min(.32,span*.00032);
    renderer.render(scene,camera);
    canvas.dataset.drawCalls=String(renderer.info.render.calls);
    if (measureDraws) {
      // Headless rAF can outrun the display and GPU queue. Measure completed
      // draws only in the diagnostic URL, with an explicit GPU synchronization.
      renderer.getContext().finish();
      canvas.dataset.drawCount=String(++draws);
    }
  });
}
let current = '四区总览';
function resize() {
  const w=canvas.clientWidth, h=canvas.clientHeight;
  if (!w || !h) return;
  renderer.setPixelRatio(Math.min(devicePixelRatio,1.8));
  renderer.setSize(w,h,false);
  if(camera===topCamera){
    const [,,width,height]=views[current];
    const span=Math.max(width,height*w/h);
    Object.assign(camera,{left:-span/2,right:span/2,top:span*h/w/2,bottom:-span*h/w/2});
  }else{
    camera.aspect=w/h;
    const {lens,pixels}=near[nearNames[current]];
    const ratio=Math.max(1.14,Math.min(camera.aspect,pixels[0]/pixels[1]));
    camera.fov=T.MathUtils.radToDeg(2*Math.atan(18/(ratio*lens)));
  }
  camera.updateProjectionMatrix();
  draw();
}
function focus(name) {
  current=name;
  const street=near[nearNames[name]];
  camera=street?streetCamera:topCamera;
  orbit.object=camera;
  orbit.maxPolarAngle=street?Math.PI*.64:Math.PI*.47;
  orbit.minDistance=street ? .2 : 0;
  orbit.maxDistance=street?24:Infinity;
  scene.background=street?sky:farSky;
  scene.environment=street?sky:null;
  scene.environmentIntensity=.58;
  fill.intensity=street?1.05:1.85;
  sun.intensity=street?2.98:2.42;
  scene.fog=street?haze:null;
  if(street){
    orbit.target.copy(v(street.look));
    camera.position.copy(v(street.eye));
  }else{
    const [x,z,,,az,el]=views[name];
    const elevation=T.MathUtils.degToRad(el);
    const azimuth=T.MathUtils.degToRad(az);
    orbit.target.set(x,0,z);
    camera.position.setFromSphericalCoords(1600, Math.PI/2-elevation,azimuth).add(orbit.target);
  }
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
  output.dataset.failed='true';
  output.hidden=false;
  output.textContent='沙盘审阅失败 · '+error.message;
  console.error(error);
}
async function start(){
  orbit.addEventListener('change',draw);
  new ResizeObserver(resize).observe(canvas.parentElement);
  canvas.addEventListener('webglcontextlost',()=>{output.hidden=false;output.textContent='正在恢复 WebGL…';});
  canvas.addEventListener('webglcontextrestored',()=>{output.hidden=true;draw();});
  const {chunks:assets,nearViews,detailRevision}=await data('/models/manifest.json');
  if(nearViews){
    near=nearViews;
    document.querySelector('small').textContent=detailRevision===2 ? '蓉城 Online　V9 · 街景细化' : '蓉城 Online　V9 · 建筑细化';
    const pairs=document.createElement('a');
    pairs.href='/v9-pairs.jpg';
    pairs.target='_blank';
    pairs.textContent='同机位对比';
    document.querySelector('footer div').prepend(pairs);
    if(detailRevision===2){
      pairs.href='/v9-street-corrections.jpg';
      pairs.textContent='街景前后对比';
    }
  }
  for(const name of [...Object.keys(views),...Object.keys(nearNames).filter(label=>near[nearNames[label]])]){
    const button=document.createElement('button');
    button.textContent=name;
    if(nearNames[name]) button.dataset.near=nearNames[name];
    button.onclick=()=>focus(name);
    nav.append(button);
  }
  const fragment=location.hash.slice(1);
  const requested=Object.keys(nearNames).find(key=>nearNames[key]===fragment);
  focus(requested && near[nearNames[requested]]?requested:current);
  const textures=new Map();
  await Promise.all(Object.entries(assets).map(async ([name,expected])=>{
    const url='/models/'+name+'.glb';
    const {scene:chunk}=await loader.loadAsync(url);
    const box=new T.Box3().setFromObject(chunk);
    let meshes=0, triangles=0;
    const mapped=new Set();
    chunk.traverse(child=>{
      if(!child.isMesh) return;
      meshes++;
      triangles+=(child.geometry.index?.count ?? child.geometry.attributes.position.count)/3;
      child.castShadow=name!=='terrain';
      child.receiveShadow=true;
      if(!child.material?.isMaterial || !child.geometry.attributes.position.count) throw Error('缺少材质或网格 '+url);
      const mat=child.material;
      if(mat.normalMap){
        if(!mat.map || !mat.roughnessMap || !child.geometry.attributes.uv) throw Error('材质缺少贴图或 UV '+url);
        mapped.add(mat.name);
      }
      for(const slot of ['map','normalMap','roughnessMap','metalnessMap']){
        const tex=mat[slot];
        if(!tex) continue;
        if(!tex.image?.width || !tex.image?.height) throw Error('贴图为空 '+url);
        const key=tex.name+'|'+tex.colorSpace;
        if(tex.name && textures.has(key)){
          mat[slot]=textures.get(key);
        }else{
          tex.anisotropy=Math.min(8,renderer.capabilities.getMaxAnisotropy());
          if(tex.name) textures.set(key,tex);
        }
      }
    });
    if(expected.normalMappedMaterials && mapped.size!==expected.normalMappedMaterials) {
      throw Error('法线材质数量不符 '+url+' '+mapped.size+'/'+expected.normalMappedMaterials);
    }
    if(meshes!==expected.meshes || triangles!==expected.triangles || box.isEmpty() ||
        ![...box.min.toArray(),...box.max.toArray()].every(Number.isFinite)) throw Error('模型不完整 '+url);
    console.info('[v9]',url,meshes,box.min.toArray(),box.max.toArray());
    chunks.set(name,chunk);
    scene.add(chunk);
    if (!output.dataset.failed) output.textContent='正在载入模型　'+chunks.size+' / '+Object.keys(assets).length;
    draw();
  }));
  canvas.dataset.chunks=String(chunks.size);
  canvas.dataset.textures=String(textures.size);
  output.hidden=true;
  canvas.addEventListener('pointerdown',e=>{pointer={x:e.clientX,y:e.clientY};});
  canvas.addEventListener('pointerup',e=>inspect(e).catch(fail));
  draw();
}
start().catch(fail);
