// Node 24. Run against the built desktop client. The browser context and its
// localStorage are disposable. All photos are from the game or its own GLB.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdir,writeFile } from 'node:fs/promises';
import { join,resolve } from 'node:path';
import { chromium } from 'playwright-core';
import { defaultOutfit, outfitKey, slots, wardrobe } from '../apps/client/src/simulation/outfit.ts';

const out=process.argv[2] ?? 'outputs/v9-courier-review';
const game=new URL('?debug=runtime',process.env.CHENGDU_PREVIEW_URL ?? 'http://127.0.0.1:5181/');
const channel=process.env.CHENGDU_BROWSER_CHANNEL ?? (process.platform==='win32'?'msedge':undefined);
const viewport={width:1600,height:960};
const looks={
  panda:defaultOutfit,
  maple:{hat:'maple',pack:'bear',shirt:'mint',pants:'sand'},
  jade:{hat:'jade',pack:'hike',shirt:'sailor',pants:'denim'},
};
const errors=[],report={viewport,gameViews:[],closet:{},errors};
await mkdir(out,{recursive:true});
const browser=await chromium.launch({channel,args:channel==='msedge'?['--use-angle=d3d11']:[]});
function monitor(page) {
  page.setDefaultTimeout(90_000);
  page.on('pageerror',e=>errors.push(e.message));
  page.on('console',m=>{if (m.type()==='error') errors.push(m.text());});
  page.on('response',r=>{if (r.status()>=400) errors.push([r.status(),r.url()]);});
}
try {
  const page=await browser.newPage({viewport,deviceScaleFactor:2});
  monitor(page);
  await page.addInitScript(()=>{
    window.audits=[];
    window.addEventListener('chengdu-glb-audited',e=>window.audits.push(e.detail));
    const key='rongcheng.solo.v1',unit=.097335563;
    if (!localStorage.getItem(key)) localStorage.setItem(key,JSON.stringify({
      layout:'chengdu-v9',balance:60,orderCount:0,order:null,messages:[],
      player:{position:{x:1.2/unit,z:2.1/unit},facing:Math.PI,mounted:false,vehicleUpgraded:false},
    }));
  });
  const state=()=>page.evaluate(()=>JSON.parse(document.querySelector('#app').dataset.runtime));
  const saved=()=>page.evaluate(key=>JSON.parse(localStorage.getItem(key)),outfitKey);
  async function ready() {
    await page.waitForFunction(()=>{
      const r=JSON.parse(document.querySelector('#app').dataset.runtime??'null');
      return r?.chunks.includes('museum') && r.chunks.includes('tianfu') && r.chunks.length>=6 && !r.pending.length;
    });
    await page.waitForLoadState('networkidle');
    assert.equal(await page.locator('.asset-error').count(),0);
    assert.doesNotMatch(await page.locator('.connection-status').textContent(),/存档不可用/);
  }
  const response=page.waitForResponse(r=>r.url().endsWith('/assets/models/v9/courier.glb'));
  await page.goto(game.href);
  const glb=await (await response).body();
  await ready();
  const audit=await page.evaluate(()=>window.audits.find(m=>m.url.endsWith('/v9/courier.glb')));
  assert.ok(audit?.textureSlots>=1 && audit.meshCount>=38 && Math.abs(audit.size[1]-1.4)<.015,JSON.stringify(audit));
  assert.ok(audit.size[0]<=.515 && Math.abs(audit.minimum[1])<.015);
  report.glb={...audit,bytes:glb.length,sha256:createHash('sha256').update(glb).digest('hex')};
  const initial=await state();
  assert.deepEqual(initial.outfit,looks.panda);
  assert.ok(Math.hypot(initial.position.x*.097335563-1.2,initial.position.z*.097335563-2.1)<.005);

  async function drag(x,y,dx,dy=0) {
    await page.mouse.move(x,y);
    await page.mouse.down();
    await page.mouse.move(x+dx,y+dy,{steps:8});
    await page.mouse.up();
  }
  let previous=0;
  for (const [name,distance] of [['back',0],['side',224],['front',449]]) {
    await drag(510,370,distance-previous,name==='back'?95:0);
    previous=distance;
    await page.waitForFunction(target=>{
      const r=JSON.parse(document.querySelector('#app').dataset.runtime);
      return Math.cos(r.cameraYaw-target)>.999999 && Math.abs(r.cameraTilt-.38)<.002 && r.speed===0;
    },distance*.007);
    const frame=await state();
    assert.deepEqual(frame.position,initial.position);
    const img=await page.screenshot({path:join(out,'game-'+name+'.jpg'),quality:95,scale:'css'});
    assert.ok(img.length>50000);
    report.gameViews.push({name,position:frame.position,yaw:frame.cameraYaw,tilt:frame.cameraTilt,chunks:frame.chunks});
  }
  await page.keyboard.press('v');
  await page.waitForFunction(()=>JSON.parse(document.querySelector('#app').dataset.runtime).presentation.seat>.999);
  const ride=(await state()).presentation;
  assert.ok(ride.ride==='bicycle' && Number.isFinite(ride.gripError) && ride.gripError<.007);
  report.bicycle={gripError:ride.gripError};
  await drag(510,370,-182);
  await page.waitForFunction(()=>Math.abs(JSON.parse(document.querySelector('#app').dataset.runtime).cameraYaw-1.869)<.002);
  await page.screenshot({path:join(out,'game-bicycle.jpg'),quality:95,scale:'css'});
  await page.keyboard.press('v');
  await page.waitForFunction(()=>JSON.parse(document.querySelector('#app').dataset.runtime).presentation.seat<.001);

  const dialog=page.locator('dialog.closet[open]');
  const canvas=dialog.locator('canvas');
  const button=name=>dialog.getByRole('button',{name,exact:true});
  async function pose(id,angle) {
    // The production fitting view starts at a small 3/4 angle. Correct it
    // with a real drag, as a player would, rather than overriding a camera.
    const box=await canvas.boundingBox();
    await drag(box.x+box.width/2,box.y+box.height/2,14);
    await page.mouse.move(60,540);
    const pixels=await canvas.evaluate(canvas=>{
      const gl=canvas.getContext('webgl2'),w=canvas.width,h=canvas.height;
      const rgba=new Uint8Array(w*h*4);
      gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,rgba);
      let count=0,min=h,max=0;
      for (let i=0;i<w*h;i++) if (rgba[i*4+3]>180) {
        count++;
        min=Math.min(min,Math.floor(i/w));
        max=Math.max(max,Math.floor(i/w));
      }
      return {w,h,fraction:count/(w*h),top:h-1-max,bottom:min};
    });
    assert.ok(pixels.fraction>.07 && pixels.fraction<.65 && pixels.top>0 && pixels.bottom>0,JSON.stringify(pixels));
    const filename='closet-'+id+'-'+angle+'.png';
    await canvas.screenshot({path:join(out,filename)});
    return pixels;
  }
  for (const [id,look] of Object.entries(looks)) {
    const before=await saved();
    await page.keyboard.press('c');
    await dialog.waitFor();
    for (const slot of slots) {
      const row=wardrobe[slot];
      await button(row.title).click();
      const piece=button(row.pieces.find(p=>p.id===look[slot]).name);
      if (id!=='panda') await piece.click();
      assert.equal(await piece.getAttribute('aria-pressed'),'true');
    }
    await button(wardrobe.hat.title).click();
    const front=await pose(id,'front');
    await dialog.screenshot({path:join(out,'wardrobe-'+id+'.png')});
    await button(wardrobe.pack.title).click();
    const back=await pose(id,'back');
    assert.deepEqual(await saved(),before,'Preview changed the persisted outfit');
    await button('保存穿搭').click();
    await dialog.waitFor({state:'hidden'});
    assert.deepEqual((await saved()).pieces,look);
    await page.reload();
    await ready();
    assert.deepEqual((await state()).outfit,look);
    report.closet[id]={pieces:look,front,back,restored:true};
  }
  await page.close();
  await inspectModel(glb);
  assert.deepEqual(errors,[]);
  console.log(JSON.stringify(report,null,2));
} finally {
  await browser.close();
  await writeFile(join(out,'report.json'),JSON.stringify(report,null,2)+'\n');
}

// A labelled orthographic reference, separate from all game screenshots.
// Decode the exact bytes observed on the game request including Meshopt.
async function inspectModel(glb) {
  const page=await browser.newPage();
  monitor(page);
  const three=resolve(import.meta.dirname,'../apps/client/node_modules/three');
  await page.route('https://courier.invalid/**',r=>{
    const path=new URL(r.request().url()).pathname.slice(1);
    if (!path) return r.fulfill({contentType:'text/html',body:`<!doctype html><meta charset="utf-8">
      <link rel="icon" href="data:,"><script type="importmap">
      {"imports":{"three":"/build/three.module.js","three/addons/":"/examples/jsm/"}}</script>`});
    if (path==='courier.glb') return r.fulfill({contentType:'model/gltf-binary',body:glb});
    if (/^(build|examples)\/[\w./]+\.js$/.test(path))
      return r.fulfill({path:join(three,path),contentType:'application/javascript'});
    return r.fulfill({status:404});
  });
  await page.goto('https://courier.invalid/');
  const {image,triangles}=await page.evaluate(async look=>{
    const T=await import('three');
    const {GLTFLoader}=await import('three/addons/loaders/GLTFLoader.js');
    const {MeshoptDecoder}=await import('three/addons/libs/meshopt_decoder.module.js');
    const {scene:model}=await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync('courier.glb');
    let triangles=0;
    model.traverse(part=>{
      if (!part.isMesh) return;
      const [slot,id]=part.name.split('_');
      if (Object.hasOwn(look,slot)) part.visible=look[slot]===id;
      if (part.visible) triangles+=(part.geometry.index?.count??part.geometry.attributes.position.count)/3;
    });
    const width=530,height=1000;
    const render=new T.WebGLRenderer({alpha:true,antialias:true,preserveDrawingBuffer:true});
    render.setSize(width*2,height*2);
    render.toneMapping=T.ACESFilmicToneMapping;
    const scene=new T.Scene();
    const camera=new T.OrthographicCamera(-.8*width/height,.8*width/height,.8,-.8,.1,14);
    camera.position.set(0,.7,4);
    camera.lookAt(0,.7,0);
    const key=new T.DirectionalLight(0xfff1de,2.05);
    key.position.set(3,5,4);
    const rim=new T.DirectionalLight(0xffe5c0,1.85);
    rim.position.set(-3,2,-4);
    scene.add(model,key,rim,new T.HemisphereLight(0xfffaff,0xffe8d5,1.68));
    const sheet=document.createElement('canvas');
    sheet.width=3*width;
    sheet.height=height+136;
    const c=sheet.getContext('2d');
    c.fillStyle='#f6f4ef';
    c.fillRect(0,0,sheet.width,sheet.height);
    c.fillStyle='#1b443d';
    c.font='bold 30px "Microsoft YaHei",sans-serif';
    c.fillText('骑手模型查看   /   正交三视图',40,56);
    c.textAlign='center';
    c.font='23px "Microsoft YaHei",sans-serif';
    c.imageSmoothingQuality='high';
    for(const [i,label] of ['正面','侧面','背面'].entries()) {
      model.rotation.y=i*Math.PI/2;
      render.render(scene,camera);
      c.drawImage(render.domElement,i*width,78,width,height);
      c.fillText(label,(i+.5)*width,height+88);
    }
    render.dispose();
    return {image:sheet.toDataURL('image/png').split(',')[1],triangles};
  },looks.panda);
  await writeFile(join(out,'model-views.png'),Buffer.from(image,'base64'));
  report.modelViews={file:'model-views.png',defaultVisibleTriangles:triangles};
  await page.close();
}
