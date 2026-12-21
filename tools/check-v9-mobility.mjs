import assert from 'node:assert/strict';
import { mkdir, writeFile } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const base=process.env.CHENGDU_PREVIEW_URL ?? 'http://127.0.0.1:5181/';
const out=process.env.CHENGDU_MOBILITY_OUTPUT ?? 'outputs/v9-mobility';
const channel=process.env.CHENGDU_BROWSER_CHANNEL;
const software=process.env.CI==='true';
const browser=await chromium.launch({channel,args:channel==='msedge'?
  ['--use-angle=d3d11']:['--enable-unsafe-swiftshader']});
const desktop=software?{width:768,height:640}:{width:1440,height:930};
const errors=[];
const report={};
const timeout=software?115_000:20_000;
const url=new URL('?debug=runtime',base).href;
const saveKey='rongcheng.solo.v1';
const outfitKey='rongcheng.outfit.v1';
await mkdir(out,{recursive:true});

function monitor(page) {
  page.on('console',msg=>{if (msg.type()==='error') errors.push(msg.text());});
  page.on('pageerror',err=>errors.push(err.message));
  page.on('response',resp=>{if (resp.status()>=400) errors.push(resp.status()+' '+resp.url());});
}
const state=async page=>JSON.parse(await page.locator('#app').getAttribute('data-runtime'));
const saved=(page,key)=>page.evaluate(k=>JSON.parse(localStorage.getItem(k)),key);
async function ready(page) {
  await page.goto(url);
  await page.locator('[data-city-layout="chengdu-v9"][data-runtime]').waitFor({timeout});
  assert.equal(await page.locator('.asset-error').count(),0);
}
async function shot(page,name) {
  const deadline=Date.now()+timeout;
  let data;
  let colors=0;
  // A draw can be queued while the compositor still shows the clear color.
  // Check the captured scene away from the HUD and allow it to finish painting.
  do {
    data=await page.screenshot({timeout:Math.max(1,deadline-Date.now())});
    colors=await page.evaluate(async base64=>{
      const blob=await fetch('data:image/png;base64,'+base64).then(r=>r.blob());
      const frame=await createImageBitmap(blob);
      const {width:w,height:h}=frame;
      const sample=new OffscreenCanvas(48,32).getContext('2d',{willReadFrequently:true});
      sample.drawImage(frame,w*.22,h*.22,w*.56,h*.56,0,0,48,32);
      frame.close();
      const rgba=sample.getImageData(0,0,48,32).data;
      const palette=new Set();
      for (let i=0;i<rgba.length;i+=4) {
        palette.add((rgba[i]>>5)*64+(rgba[i+1]>>5)*8+(rgba[i+2]>>5));
      }
      return palette.size;
    },data.toString('base64'));
  } while (colors<8 && Date.now()<deadline);
  await writeFile(`${out}/${name}.png`,data);
  assert.ok(colors>=8,`${name} has no rendered scene (${colors} color bins)`);
}
async function held(page,key,predicate,args) {
  await page.keyboard.down(key);
  try { await page.waitForFunction(predicate,args,{timeout}); }
  finally { await page.keyboard.up(key); }
}
async function fixture(x,z,yaw,viewport=desktop,hasTouch=false) {
  const page=await browser.newPage({viewport,hasTouch,isMobile:hasTouch});
  monitor(page);
  await page.addInitScript(({x,z,yaw,saveKey})=>{
    window.playerAudits=[];
    window.addEventListener('chengdu-glb-audited',e=>window.playerAudits.push(e.detail));
    if (x===null || localStorage.getItem(saveKey)) return;
    const scale=.097335563;
    localStorage.setItem(saveKey,JSON.stringify({layout:'chengdu-v9',orderCount:0,balance:60,order:null,
      messages:[],player:{position:{x:x/scale,z:z/scale},facing:Math.PI-yaw,mounted:false,vehicleUpgraded:false}}));
  },{x,z,yaw,saveKey});
  await ready(page);
  return page;
}
try {
  const page=await fixture(-.54,-20.6,0);
  const baseState=await state(page);
  const actor=await page.evaluate(()=>window.playerAudits.find(a=>a.url.endsWith('/v9/courier.glb')));
  assert.ok(actor?.textureSlots===1 && actor.meshCount>=38,JSON.stringify(actor));
  assert.ok(Math.abs(actor.size[1]-1.4)<.015);
  const scooter=await page.evaluate(()=>window.playerAudits.find(a=>a.url.endsWith('/v9/scooter.glb')));
  assert.ok(scooter?.textureSlots===1 && scooter.meshCount===4,JSON.stringify(scooter));
  assert.ok(Math.abs(scooter.size[1]-1)<.01 && Math.abs(scooter.size[2]-1.8)<.01);
  report.scooter=scooter;
  await shot(page,'stairs-before-walk');
  await held(page,'w',low=>{
    const v=JSON.parse(document.querySelector('#app').dataset.runtime);
    return !v.airborne && v.ground>low+1.23;
  },baseState.ground);
  const landing=await state(page);
  await shot(page,'stairs-landing');
  await held(page,'s',low=>{
    const v=JSON.parse(document.querySelector('#app').dataset.runtime);
    return !v.airborne && v.ground<low+.035;
  },baseState.ground);
  report.stairs={base:baseState.ground,landing:landing.ground,down:(await state(page)).ground};
  report.courier=actor;

  await page.evaluate(()=>{
    const el=document.querySelector('#app');
    window.jumpSamples=[];
    new MutationObserver(()=>{const s=JSON.parse(el.dataset.runtime);window.jumpSamples.push(s);})
      .observe(el,{attributes:true,attributeFilter:['data-runtime']});
  });
  await page.keyboard.down('Space');
  await page.waitForFunction(()=>JSON.parse(document.querySelector('#app').dataset.runtime).airborne,null,{timeout});
  await page.waitForFunction(()=>window.jumpSamples.some(s=>s.airborne)
    && !JSON.parse(document.querySelector('#app').dataset.runtime).airborne,null,{timeout});
  await page.waitForTimeout(190);
  await page.keyboard.up('Space');
  const samples=await page.evaluate(()=>window.jumpSamples);
  const apex=Math.max(...samples.map(s=>s.height-s.ground));
  assert.ok(apex>(software?.47:.65) && apex<.84,'Jump height out of range '+apex);
  const takeoffs=samples.filter((s,i)=>s.airborne && !samples[i-1]?.airborne).length;
  assert.equal(takeoffs,1);
  await page.keyboard.press('v');
  await page.waitForFunction(()=>JSON.parse(document.querySelector('#app').dataset.runtime).mounted);
  await page.keyboard.press('Space');
  await page.waitForFunction(()=>JSON.parse(document.querySelector('#app').dataset.runtime).presentation.seat>.999,null,{timeout});
  assert.equal((await state(page)).airborne,false);
  const seated=(await state(page)).presentation;
  await held(page,'d',previous=>{
    const {presentation}=JSON.parse(document.querySelector('#app').dataset.runtime);
    return presentation.wheelSpin!==previous && Math.abs(presentation.lean)>.018;
  },seated.wheelSpin);
  const turning=(await state(page)).presentation;
  assert.ok(turning.gripError!==null && turning.gripError<.007,JSON.stringify(turning));
  await page.waitForFunction(()=>Math.abs(JSON.parse(document.querySelector('#app').dataset.runtime).presentation.lean)<.015,null,{timeout});
  await page.keyboard.press('v');
  report.jump={apex,takeoffs,blockedWhileMounted:true};
  report.riding={wheelSpin:turning.wheelSpin,lean:turning.lean,gripError:turning.gripError,settlesAfterStopping:true};
  await page.close();

  const closet=await fixture(null,0,0);
  await closet.getByRole('button',{name:'打开衣橱'}).focus();
  await closet.keyboard.press('Space');
  await closet.getByRole('heading',{name:'我的衣橱'}).waitFor();
  const pixelSignal=await closet.locator('.closet canvas').evaluate(canvas=>{
    const gl=canvas.getContext('webgl2');
    const pixels=new Uint8Array(canvas.width*canvas.height*4);
    gl.readPixels(0,0,canvas.width,canvas.height,gl.RGBA,gl.UNSIGNED_BYTE,pixels);
    let opaque=0;
    for (let i=3;i<pixels.length;i+=4) if (pixels[i]>180) opaque++;
    return {fraction:opaque/(canvas.width*canvas.height),w:canvas.width,h:canvas.height};
  });
  assert.ok(pixelSignal.fraction>.07 && pixelSignal.fraction<.65,JSON.stringify(pixelSignal));
  await shot(closet,'closet-default');
  const still=(await state(closet)).position;
  await closet.keyboard.down('w');
  await closet.keyboard.press('m');
  // While focused on a button, Space must retain normal dialog activation.
  // Focus the non-interactive preview to verify the world jump is suppressed.
  await closet.locator('.closet canvas').evaluate(canvas=>{
    canvas.tabIndex=-1;
    canvas.focus();
  });
  await closet.keyboard.press('Space');
  await closet.waitForTimeout(260);
  await closet.keyboard.up('w');
  assert.deepEqual((await state(closet)).position,still);
  assert.equal((await state(closet)).airborne,false);
  assert.equal(await closet.locator('.city-phone[open]').count(),0);
  const mix={hat:'maple',pack:'bear',shirt:'mint',pants:'sand'};
  for (const [slot,name] of [['帽子','枫糖鸭舌帽'],['背包','糯米熊猫包'],
    ['上衣','薄荷连帽衫'],['裤子','麦色工装裤']]) {
    await closet.getByRole('button',{name:slot,exact:true}).click();
    await closet.getByRole('button',{name,exact:true}).click();
    assert.equal(await closet.getByRole('button',{name,exact:true}).getAttribute('aria-pressed'),'true');
  }
  await shot(closet,'closet-mix');
  assert.equal(await saved(closet,outfitKey),null,'Trying on an outfit should not save it');
  await closet.getByRole('button',{name:'保存穿搭'}).click();
  assert.deepEqual((await saved(closet,outfitKey)).pieces,mix);
  await ready(closet);
  assert.deepEqual((await state(closet)).outfit,mix);
  await closet.keyboard.press('c');
  await closet.getByRole('button',{name:'恢复初始'}).click();
  await closet.keyboard.press('Escape');
  assert.deepEqual((await saved(closet,outfitKey)).pieces,mix);
  await closet.keyboard.press('m');
  await closet.locator('.city-phone[open]').waitFor();
  await closet.keyboard.press('c');
  assert.equal(await closet.locator('.closet[open]').count(),0);
  report.outfit={...mix,preview:pixelSignal};
  await closet.close();

  const mobile=await fixture(null,0,0,{width:390,height:844},true);
  await mobile.getByRole('button',{name:'跳跃',exact:true}).tap();
  await mobile.waitForFunction(()=>JSON.parse(document.querySelector('#app').dataset.runtime).airborne,null,{timeout});
  await mobile.waitForFunction(()=>!JSON.parse(document.querySelector('#app').dataset.runtime).airborne,null,{timeout});
  await mobile.getByRole('button',{name:'打开衣橱'}).tap();
  const mobileCanvas=await mobile.locator('.closet canvas').evaluate(canvas=>{
    const gl=canvas.getContext('webgl2');
    const pixels=new Uint8Array(canvas.width*canvas.height*4);
    gl.readPixels(0,0,canvas.width,canvas.height,gl.RGBA,gl.UNSIGNED_BYTE,pixels);
    let opaque=0;
    for (let i=3;i<pixels.length;i+=4) if (pixels[i]>180) opaque++;
    return {fraction:opaque/(canvas.width*canvas.height),w:canvas.width,h:canvas.height};
  });
  assert.ok(mobileCanvas.h>150 && mobileCanvas.fraction>.07,JSON.stringify(mobileCanvas));
  await mobile.getByRole('button',{name:'背包',exact:true}).tap();
  await mobile.getByRole('button',{name:'不背包',exact:true}).tap();
  await shot(mobile,'closet-touch');
  await mobile.getByRole('button',{name:'保存穿搭'}).tap();
  assert.equal((await saved(mobile,outfitKey)).pieces.pack,'none');
  assert.equal(await mobile.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
  report.mobile={preview:mobileCanvas,jump:true};
  await mobile.close();

  // Approach the new exterior in the playable v9 scene. A fixture chooses
  // the start and heading. Every step through the forecourt uses a real key.
  const stadium=await fixture(13.065,-50.7,0);
  await stadium.waitForFunction(()=>JSON.parse(document.querySelector('#app').dataset.runtime)
    .chunks.includes('stadium'),null,{timeout});
  const manifest=await (await stadium.request.get(new URL('assets/models/v9/runtime.json',base).href)).json();
  const {scale,stadiumApproach}=manifest;
  const apron=await state(stadium);
  await stadium.keyboard.press('m');
  await stadium.getByRole('button',{name:'地图',exact:true}).click();
  await stadium.getByRole('button',{name:'成都体育中心',exact:true}).click();
  await stadium.locator('.phone-nav-summary[data-status="ready"]').getByText('导航至 · 成都体育中心').waitFor({timeout});
  const line=await stadium.locator('.route-stroke').getAttribute('points');
  const destination=line.trim().split(' ').at(-1).split(',').map(Number);
  assert.deepEqual(destination,stadiumApproach.map(value=>Number((value/scale).toFixed(2))));
  assert.equal(await stadium.locator('.driving-nav').isVisible(),false);
  await shot(stadium,'stadium-route');
  await stadium.keyboard.press('m');
  await held(stadium,'w',()=>document.querySelector('.objective-destination').textContent.includes('已抵达'));
  const arrived=await state(stadium);
  assert.ok(Math.abs(arrived.position.z-stadiumApproach[1]/scale)<2.5);
  assert.ok(Math.abs(arrived.ground-apron.ground)<.025);
  await shot(stadium,'stadium-approach');
  // Keep pressing into the door for at least four rendered frames. Wall
  // time alone might cover less than a single frame on a software runner.
  await stadium.keyboard.down('w');
  try {
    await stadium.waitForFunction(s=>JSON.parse(document.querySelector('#app').dataset.runtime)
      .position.z*s < -52.74,scale,{timeout});
    await stadium.evaluate(async()=>{
      for (let i=0;i<4;i++) await new Promise(resolve=>requestAnimationFrame(resolve));
    });
    await stadium.waitForTimeout(350);
  } finally { await stadium.keyboard.up('w'); }
  const entrance=await state(stadium);
  assert.ok(entrance.position.z*scale> -52.85,'walked through the glazed doors');
  assert.ok(Math.abs(entrance.ground-1.202)<.025);
  assert.equal(await stadium.locator('.driving-nav').isVisible(),true);
  assert.equal(await stadium.locator('.drive-copy strong').textContent(),'已抵达');
  assert.equal(await stadium.locator('.driving-map .trace').getAttribute('points'),'');
  await shot(stadium,'stadium-landing');
  await held(stadium,'s',low=>JSON.parse(document.querySelector('#app').dataset.runtime).ground<=low+.02,apron.ground);
  report.stadium={base:apron.ground,landing:entrance.ground,down:(await state(stadium)).ground,
    stoppedAtZ:entrance.position.z,closedDoors:true,destination,arrival:arrived.position};
  await stadium.close();

  // A saved position puts the player at each joint. The entire crossing
  // and return then take place through the normal keyboard/collision path.
  report.museumOuter=[];
  for (const [index,[from,to,z]] of [[-2.70,-3.80,-12.72],[1.80,2.75,-12.72],
                                     [-3.78,-2.84,-16.60],[2.68,1.63,-16.60]].entries()) {
    const stair=await fixture(from,z,0);
    await stair.waitForFunction(()=>JSON.parse(document.querySelector('#app').dataset.runtime)
      .chunks.includes('block-2-1'),null,{timeout});
    const across=to>from?'d':'a', back=to>from?'a':'d';
    const reach=([x,sign,s])=>{
      const v=JSON.parse(document.querySelector('#app').dataset.runtime);
      return sign*(v.position.x*s-x)>=0 && !v.airborne;
    };
    const start=await state(stair);
    await held(stair,across,reach,[to,Math.sign(to-from),scale]);
    const end=await state(stair);
    if (index===0 || index===3) await shot(stair,`museum-outer-${index===0?'west':'east'}`);
    await held(stair,back,reach,[from,Math.sign(from-to),scale]);
    const returned=await state(stair);
    assert.ok(Math.abs(returned.ground-start.ground)<.35);
    assert.ok(Math.abs(returned.position.z*scale-z)<.015);
    report.museumOuter.push({from,to,z,startMetres:start.ground,endMetres:end.ground,
      returnedMetres:returned.ground});
    await stair.close();
  }

  // Use the live PC controls and game assets. A saved camera alone would not
  // catch a regression in vertical mouse input or a missing streamed facade.
  report.plazaViews={};
  for (const [name,x,z,yaw,drag,chunk] of [
    ['science-forecourt',-3.30,-15.8,1.45,0,'block-2-1'],
    ['chengdu-museum',-10,12,-.94,187,'block-2-2'],
    ['sichuan-library',-20,-7,-.46,208,'block-2-1'],
  ]) {
    const view=await fixture(x,z,yaw);
    await view.waitForFunction(id=>JSON.parse(document.querySelector('#app').dataset.runtime)
      .chunks.includes(id),chunk,{timeout});
    const initial=await state(view);
    assert.ok(Math.hypot(initial.position.x*scale-x,initial.position.z*scale-z)<.01,name+' fixture moved');
    if (drag) {
      await view.mouse.move(350,250);
      await view.mouse.down();
      await view.mouse.move(350,250+drag,{steps:5});
      await view.mouse.up();
      await view.waitForFunction(delta=>Math.abs(JSON.parse(document.querySelector('#app').dataset.runtime)
        .cameraTilt-delta*.004)<.002,drag,{timeout});
    }
    const frame=await state(view);
    assert.ok(Math.abs(frame.cameraYaw-initial.cameraYaw)<.001);
    assert.deepEqual(frame.position,initial.position);
    await shot(view,name);
    report.plazaViews[name]={chunk,tilt:frame.cameraTilt};
    await view.close();
  }
  assert.deepEqual(errors,[]);
  await writeFile(out+'/report.json',JSON.stringify(report,null,2));
  console.log(JSON.stringify(report,null,2));
} finally {
  await browser.close();
}
