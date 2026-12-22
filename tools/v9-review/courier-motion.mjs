// Orthographic animation check. Use the production rig, texture and pose
// function; keep the camera and root still to compare footfalls side by side.
import { mkdir,readFile,writeFile } from 'node:fs/promises';
import { stripTypeScriptTypes } from 'node:module';
import { join,resolve } from 'node:path';
import { chromium } from 'playwright-core';

const out=process.argv[2]??'outputs/v9-r11/motion';
await mkdir(out,{recursive:true});
const client=resolve(import.meta.dirname,'../../apps/client');
const channel=process.env.CHENGDU_BROWSER_CHANNEL??(process.platform==='win32'?'msedge':undefined);
const browser=await chromium.launch({channel});
try {
  const page=await browser.newPage();
  await page.route('https://motion.invalid/**',async route=>{
    const path=new URL(route.request().url()).pathname.slice(1);
    if (!path) return route.fulfill({contentType:'text/html',body:`<!doctype html><meta charset="utf-8">
      <script type="importmap">{"imports":{"three":"/build/three.module.js","three/addons/":"/examples/jsm/"}}</script>`});
    if (['renderer/courier.ts','simulation/outfit.ts'].includes(path)) {
      const source=await readFile(join(client,'src',path),'utf8');
      return route.fulfill({contentType:'application/javascript',body:stripTypeScriptTypes(source)});
    }
    if (['courier.glb','scooter.glb'].includes(path))
      return route.fulfill({path:join(client,'public/assets/models/v9',path),contentType:'model/gltf-binary'});
    if (/^(build|examples)\/[\w./]+\.js$/.test(path))
      return route.fulfill({path:join(client,'node_modules/three',path),contentType:'application/javascript'});
    return route.abort();
  });
  await page.goto('https://motion.invalid/');
  await page.exposeFunction('capture',async (i,data)=>writeFile(join(out,String(i).padStart(3,'0')+'.png'),Buffer.from(data,'base64')));
  await page.evaluate(async()=>{
    const T=await import('three');
    const {GLTFLoader}=await import('three/addons/loaders/GLTFLoader.js');
    const {MeshoptDecoder}=await import('three/addons/libs/meshopt_decoder.module.js');
    const {createCourier}=await import('/renderer/courier.ts');
    const loader=new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
    const [{scene:rider},{scene:scooter}]=await Promise.all(['courier.glb','scooter.glb'].map(file=>loader.loadAsync(file)));
    const width=312,height=440;
    const render=new T.WebGLRenderer({alpha:true,antialias:true,preserveDrawingBuffer:true});
    render.setSize(width*2,height*2);
    render.toneMapping=T.ACESFilmicToneMapping;
    const scene=new T.Scene(),root=new T.Group();
    const camera=new T.OrthographicCamera(-.8*width/height,.8*width/height,.8,-.8,.05,12);
    camera.position.set(0,.78,4);
    camera.lookAt(0,.7,0);
    const key=new T.DirectionalLight(0xfff1de,2.05);
    key.position.set(3,5,4);
    const rim=new T.DirectionalLight(0xffe5c0,1.85);
    rim.position.set(-3,2,-4);
    scene.add(root,key,rim,new T.HemisphereLight(0xfffaff,0xffe8d5,1.68));
    const sheet=document.createElement('canvas');
    sheet.width=3*width; sheet.height=height+48;
    const c=sheet.getContext('2d');
    c.textAlign='center';c.imageSmoothingQuality='high';
    const shots=[['待机',0,.25],['慢走',1.35,.94],['跑步',5.8,1.37]].map(([label,speed,yaw])=>{
      const model=rider.clone(true);
      return {model,actor:createCourier(model,scooter),label,speed,yaw};
    });
    const advance=({actor,speed})=>actor.pose(1/120,speed/120,false);
    for(let i=0;i<120;i++) shots.forEach(advance);
    for(let frame=0;frame<112;frame++) {
      c.fillStyle='#f6f4ef';c.fillRect(0,0,sheet.width,sheet.height);
      for(const [i,shot] of shots.entries()) {
        const cx=(i+.5)*width;
        c.fillStyle='#1c4741';c.font='bold 21px "Microsoft YaHei",sans-serif';
        c.fillText(shot.label,cx,32);
        c.fillStyle='#e6e2d9';c.beginPath();c.ellipse(cx,height+12,103,9,0,0,Math.PI*2);c.fill();
        root.rotation.y=shot.yaw;
        root.add(shot.model);
        for(let j=0;j<5;j++) advance(shot);
        render.render(scene,camera);
        c.drawImage(render.domElement,i*width,40,width,height);
        root.remove(shot.model);
      }
      await window.capture(frame,sheet.toDataURL('image/png').split(',')[1]);
    }
    render.dispose();
  });
} finally { await browser.close(); }
