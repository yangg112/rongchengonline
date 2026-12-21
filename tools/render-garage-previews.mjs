// Run with Node 24. Set CHENGDU_BROWSER_CHANNEL=msedge for hardware rendering on Windows.
// The virtual origin serves only local model and engine files. No game server is needed.
import assert from 'node:assert/strict';
import { mkdir, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { chromium } from 'playwright-core';

const root=resolve(import.meta.dirname,'..');
const assets=join(root,'apps/client/public/assets');
const three=join(root,'apps/client/node_modules/three');
const models=['bicycle','gravel','cargo','scooter','touring'];
const output=join(assets,'garage');
const proof=join(root,'outputs/v9-vehicles-r7');
const channel=process.env.CHENGDU_BROWSER_CHANNEL;
const browser=await chromium.launch({channel,args:channel==='msedge' ?
  ['--use-angle=d3d11']:['--enable-unsafe-swiftshader']});
try {
  const page=await browser.newPage();
  const errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  page.on('console',message=>{ if (message.type()==='error') errors.push(message.text()); });
  await page.route('https://garage.invalid/**',route=>{
    const path=new URL(route.request().url()).pathname.slice(1);
    if (!path) return route.fulfill({contentType:'text/html',body:`<!doctype html>
      <link rel="icon" href="data:,"><script type="importmap">
      {"imports":{"three":"/build/three.module.js","three/addons/":"/examples/jsm/"}}
      </script>`});
    if (models.some(id=>path===id+'.glb')) return route.fulfill({
      path:join(assets,'models/v9',path),contentType:'model/gltf-binary'});
    if (/^(build|examples)\/[\w./]+\.js$/.test(path)) return route.fulfill({
      path:join(three,path),contentType:'application/javascript'});
    return route.fulfill({status:404});
  });
  await page.goto('https://garage.invalid/');
  const {renders,sheet}=await page.evaluate(async ids=>{
    const THREE=await import('three');
    const {GLTFLoader}=await import('three/addons/loaders/GLTFLoader.js');
    const {MeshoptDecoder}=await import('three/addons/libs/meshopt_decoder.module.js');
    const {RoomEnvironment}=await import('three/addons/environments/RoomEnvironment.js');
    const loader=new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
    const w=512,h=320,scale=3;
    const renderer=new THREE.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true});
    renderer.setSize(w*scale,h*scale);
    renderer.setClearColor(0,0);
    renderer.outputColorSpace=THREE.SRGBColorSpace;
    renderer.toneMapping=THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure=.92;
    const scene=new THREE.Scene();
    const camera=new THREE.OrthographicCamera(-1,1,h/w,-h/w,.1,20);
    camera.position.set(-6,1.93,3.1);
    camera.lookAt(0,.49,0);
    camera.updateMatrixWorld();
    const env=new THREE.PMREMGenerator(renderer);
    scene.environment=env.fromScene(new RoomEnvironment(),.08).texture;
    scene.environmentIntensity=.64;
    const key=new THREE.DirectionalLight(0xffedd7,2.05);
    key.position.set(-4,6,3);
    const edge=new THREE.DirectionalLight(0xbad8fe,1.45);
    edge.position.set(2,3,-3);
    scene.add(key,edge,new THREE.HemisphereLight(0xf6ffff,0xd2af90,1.02));
    const canvas=(width,height)=>{
      const c=document.createElement('canvas');
      c.width=width;
      c.height=height;
      return c.getContext('2d',{willReadFrequently:true});
    };
    const atlas=canvas(w*2,h*ids.length);
    const pixels=new Uint8Array(w*h*scale*scale*4);
    const gl=renderer.getContext();
    // Area-filter in premultiplied alpha. Canvas downsampling through WebGL
    // can otherwise skip subpixel spokes or darken edges on light cards.
    const resolveFrame=()=>{
      gl.readPixels(0,0,w*scale,h*scale,gl.RGBA,gl.UNSIGNED_BYTE,pixels);
      const frame=canvas(w,h), image=frame.createImageData(w,h);
      for (let y=0;y<h;y++) for (let x=0;x<w;x++) {
        let r=0,g=0,b=0,a=0;
        for (let u=0;u<scale;u++) for (let v=0;v<scale;v++) {
          const j=4*((y*scale+v)*w*scale+x*scale+u);
          r+=pixels[j];g+=pixels[j+1];b+=pixels[j+2];a+=pixels[j+3];
        }
        if (!a) continue;
        const i=4*((h-1-y)*w+x);
        image.data[i]=255*r/a;
        image.data[i+1]=255*g/a;
        image.data[i+2]=255*b/a;
        image.data[i+3]=a/(scale*scale);
      }
      frame.putImageData(image,0,0);
      return frame.canvas;
    };
    const renders=[];
    for (const [index,id] of ids.entries()) {
      const {scene:model}=await loader.loadAsync(id+'.glb');
      scene.add(model);
      model.updateMatrixWorld(true);
      // Fit the projected silhouette rather than an axis-aligned bounding box.
      const box=new THREE.Box3(), p=new THREE.Vector3();
      model.traverse(node=>{
        if (!node.isMesh) return;
        const points=node.geometry.attributes.position;
        for (let k=0;k<points.count;k++) box.expandByPoint(
          p.fromBufferAttribute(points,k).applyMatrix4(node.matrixWorld).applyMatrix4(camera.matrixWorldInverse));
      });
      const centre=box.getCenter(p);
      const width=Math.max((box.max.x-box.min.x)/.935,(box.max.y-box.min.y)*w/h/.885);
      camera.left=centre.x-width/2;
      camera.right=centre.x+width/2;
      camera.top=centre.y+width*h/w*.474;
      camera.bottom=centre.y-width*h/w*.526;
      camera.updateProjectionMatrix();
      renderer.render(scene,camera);
      const image=canvas(w,h);
      const pad=(x,y,rx,ry,opacity,angle)=>{
        image.save();
        image.translate(x,y);
        image.rotate(angle);
        image.scale(rx,ry);
        const gradient=image.createRadialGradient(0,0,0,0,0,1);
        gradient.addColorStop(0,'rgba(25,32,32,'+opacity+')');
        gradient.addColorStop(.5,'rgba(25,32,32,'+opacity*.35+')');
        gradient.addColorStop(1,'rgba(25,32,32,0)');
        image.fillStyle=gradient;
        image.fillRect(-1,-1,2,2);
        image.restore();
      };
      const [front,rear]=['frontWheel','rearWheel'].map(name=>{
        model.getObjectByName(name).getWorldPosition(p);
        p.y=0;
        p.project(camera);
        return {x:(1+p.x)*w/2,y:(1-p.y)*h/2};
      });
      const angle=Math.atan2(front.y-rear.y,front.x-rear.x);
      pad((front.x+rear.x)/2,(front.y+rear.y)/2,206,24,.19,angle);
      for (const {x,y} of [front,rear]) {
        pad(x,y,57,10,.28,angle);
        pad(x,y,27,4,.59,angle);
      }
      image.drawImage(resolveFrame(),0,0);
      const uri=image.canvas.toDataURL('image/webp',.965);
      const decoded=await createImageBitmap(await (await fetch(uri)).blob());
      const check=canvas(w,h);
      check.drawImage(decoded,0,0);
      const pixels=check.getImageData(0,0,w,h).data;
      let solid=0,margin=Infinity;
      for (let y=0;y<h;y++) for (let x=0;x<w;x++) {
        const alpha=pixels[(y*w+x)*4+3];
        if (alpha>180) solid++;
        if (alpha>8) margin=Math.min(margin,x,w-1-x,y,h-1-y);
      }
      renders.push({id,uri,margin,solid});
      for (const [i,color] of ['#f5f4ed','#173732'].entries()) {
        atlas.fillStyle=color;
        atlas.fillRect(i*w,index*h,w,h);
        atlas.drawImage(decoded,i*w,index*h);
      }
      decoded.close();
      scene.remove(model);
    }
    return {renders,sheet:atlas.canvas.toDataURL('image/png')};
  },models);
  assert.deepEqual(errors,[]);
  await mkdir(output,{recursive:true});
  await mkdir(proof,{recursive:true});
  for (const {id,uri,margin,solid} of renders) {
    assert.match(uri,/^data:image\/webp;base64,/);
    assert.ok(margin>=2 && margin<=28 && solid>8000,id+' clipped or too small');
    const bytes=Buffer.from(uri.split(',')[1],'base64');
    await writeFile(join(output,id+'.webp'),bytes);
    console.log({id,bytes:bytes.length,margin,solid});
  }
  await writeFile(join(proof,'garage-sheet.png'),Buffer.from(sheet.split(',')[1],'base64'));
} finally {
  await browser.close();
}
