import assert from 'node:assert/strict';
import { mkdir, writeFile } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const base=process.env.CHENGDU_PREVIEW_URL ?? 'http://127.0.0.1:5181/';
const out=process.env.CHENGDU_PLAYABLE_OUTPUT ?? 'outputs/chengdu-playable';
await mkdir(out,{recursive:true});
const url=new URL('?debug=runtime',base).href;
const softwareCI=process.env.CI==='true';
const channel=process.env.CHENGDU_BROWSER_CHANNEL ?? (process.platform==='win32'&&!softwareCI?'msedge':undefined);
const browser=await chromium.launch({
  channel,args:channel==='msedge'?['--use-angle=d3d11']:['--enable-unsafe-swiftshader'],
});
const errors=[];
const evidence={};
const saveKey='rongcheng.solo.v1';
// The hosted runner rasterizes WebGL on the CPU. Keep the desktop controls
// while limiting its pixels and allowing more wall time for real key travel.
const viewport=softwareCI?{width:960,height:720}:{width:1440,height:960};
// Hosted SwiftShader drives advance fewer simulation steps per wall second.
const driveTimeout=softwareCI?140_000:22_000;
function monitor(page) {
  page.on('pageerror',error=>errors.push(error.message));
  page.on('console',message=>{if (message.type()==='error') errors.push(message.text());});
  page.on('response',response=>{if (response.status()>=400) errors.push([response.status(),response.url()]);});
}
const app=page=>page.locator('#app');
const state=async page=>JSON.parse(await app(page).getAttribute('data-runtime'));
const save=async page=>page.evaluate(key=>JSON.parse(localStorage.getItem(key)),saveKey);
async function ready(page) {
  const app=page.locator('#app[data-city-layout="chengdu-v9"][data-runtime]');
  const blocker=page.locator('#app[data-city-layout="startup-error"], .asset-error').first();
  try {
    await app.or(blocker).first().waitFor({timeout:90_000});
  } catch (cause) {
    throw new Error('v9 failed to reach its first frame. Browser events: '+JSON.stringify(errors),{cause});
  }
  assert.equal(await app.count(),1,'v9 boot error: '+await blocker.allTextContents()+' '+JSON.stringify(errors));
  assert.equal(await page.locator('.asset-error').count(),0);
  assert.doesNotMatch(await page.locator('.connection-status').textContent(),/存档不可用/);
}
async function shot(page,name) {
  const buffer=await page.screenshot({path:`${out}/${name}.png`});
  assert(buffer.byteLength>40000,`${name} has no rendered scene`);
}
async function checkLabels(page,minimum) {
  const labels=await page.locator('.rphone-streets .phone-map').evaluate(map=>{
    const parent=map.getBoundingClientRect();
    const boxes=[...map.querySelectorAll('.street-label:not([hidden]), .phone-pin.you')].map(node=>node.getBoundingClientRect());
    const inside=boxes.every(r=>r.left>=parent.left && r.right<=parent.right && r.top>=parent.top && r.bottom<=parent.bottom);
    const overlap=boxes.some((a,i)=>boxes.slice(i+1).some(b=>
      a.left<b.right && a.right>b.left && a.top<b.bottom && a.bottom>b.top));
    return {inside,overlap,count:boxes.length};
  });
  assert.ok(labels.inside && !labels.overlap && labels.count>=minimum,JSON.stringify(labels));
}
async function waitForPosition(page,from,distance,axis,direction) {
  await page.waitForFunction(({from,distance,axis,direction})=>{
    const state=JSON.parse(document.querySelector('#app').dataset.runtime);
    return (state.position[axis]-from)*direction>=distance;
  },{from,distance,axis,direction},{timeout:15_000});
}
async function driveToTarget(page,hint) {
  // The check starts mounted for both delivery legs. Use the highest bicycle
  // gear so the browser test measures the route and interaction, rather than
  // timing out while crawling at the default cruise limit on SwiftShader.
  await page.keyboard.press('3');
  await page.keyboard.down('w');
  try {
    await page.locator('.objective-destination').getByText(hint,{exact:false}).waitFor({timeout:driveTimeout});
  } catch (error) {
    const runtime=await state(page);
    const objective=await page.locator('.objective-destination').textContent();
    throw new Error(`Did not reach "${hint}" from the keyboard. Objective: ${objective}; runtime: ${JSON.stringify(runtime)}`,{cause:error});
  } finally { await page.keyboard.up('w'); }
}
async function profile(page) {
  const samples=[];
  for (let i=0;i<4;i++) {
    await page.waitForTimeout(550);
    samples.push(await page.locator('.performance-stats').textContent());
  }
  const web=await page.evaluate(()=>{
    const mark=performance.getEntriesByName('chengdu-first-frame')[0].startTime;
    const resources=performance.getEntriesByType('resource').filter(item=>item.responseEnd<=mark);
    const canvas=document.querySelector('#app > canvas');
    const gl=canvas.getContext('webgl2');
    const vendor=gl.getExtension('WEBGL_debug_renderer_info');
    return {firstFrameMs:mark,transferBytes:resources.reduce((total,item)=>total+item.transferSize,0),
      renderer:gl.getParameter(vendor?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER),
      resolution:[canvas.width,canvas.height], viewport:[innerWidth,innerHeight],
      jsHeapUsed:performance.memory?.usedJSHeapSize ?? null};
  });
  return { ...web,samples,state:await state(page) };
}
try {
  const page=await browser.newPage({viewport});
  monitor(page);
  // The order lifecycle uses Date.now. Hold that clock across reloads on the
  // software runner while leaving frame timing, input and Playwright timeouts
  // real. Order expiry and its one-time penalty are covered by the unit suite.
  if (softwareCI) await page.addInitScript(epoch=>{ Date.now=()=>epoch; },Date.now());
  await page.goto(url);
  await ready(page);
  const manifest=await (await page.request.get(new URL('assets/models/v9/runtime.json',base).href)).json();
  evidence.desktop=await profile(page);
  assert(evidence.desktop.state.chunks.includes('tianfu'));
  assert(!evidence.desktop.state.chunks.includes('park') && !evidence.desktop.state.chunks.includes('kuanzhai'));
  await shot(page,'spawn');

  const initial=(await state(page)).position;
  for (const [key,direction] of [['w',-1],['s',1],['w',-1],['s',1]]) {
    const before=(await state(page)).position;
    await page.keyboard.down(key);
    try { await waitForPosition(page,before.z,.5,'z',direction); } finally { await page.keyboard.up(key); }
  }
  await page.keyboard.down('w');
  await page.evaluate(()=>window.dispatchEvent(new Event('blur')));
  try {
    await page.waitForTimeout(150);
    const stopped=(await state(page)).position;
    await page.waitForTimeout(200);
    assert.deepEqual((await state(page)).position,stopped);
  } finally { await page.keyboard.up('w'); }
  for (const [key,direction] of [['a',-1],['a',-1],['d',1],['d',1]]) {
    const before=(await state(page)).position;
    await page.keyboard.down(key);
    try { await waitForPosition(page,before.x,.7,'x',direction); } finally { await page.keyboard.up(key); }
  }
  // Restore the centre line using real movement and the same camera heading.
  const x=(await state(page)).position.x;
  if (Math.abs(x-initial.x)>.3) {
    await page.keyboard.down(x>initial.x?'a':'d');
    try { await waitForPosition(page,x,Math.abs(x-initial.x)-.05,'x',x>initial.x?-1:1); }
    finally { await page.keyboard.up(x>initial.x?'a':'d'); }
  }
  await page.keyboard.press('m');
  await page.getByRole('dialog',{name:'RPhone'}).waitFor();
  await page.locator('dialog[open] .phone-action').click();
  assert.equal((await save(page)).order.status,'heading_to_pickup');
  assert(await page.locator('dialog[open] .phone-action').isDisabled(),'pickup outside radius must be disabled');
  const atRest=(await state(page)).position;
  await page.keyboard.down('w');
  await page.waitForTimeout(350);
  await page.keyboard.up('w');
  assert.deepEqual((await state(page)).position,atRest);
  await page.locator('.phone-app').nth(1).click();
  await page.locator('.phone-map-location').getByText('当前位置 · 天府广场',{exact:false}).waitFor();
  await page.locator('img.phone-v9-map').evaluate(image=>image.decode());
  await page.locator('.phone-nav-summary[data-status="ready"]').waitFor();
  assert.match(await page.locator('.route-stroke').getAttribute('points'),/ /);
  await checkLabels(page,3);
  await page.getByRole('button',{name:'查看街区总览'}).click();
  assert.equal(await page.locator('img.phone-v9-map').getAttribute('style'),null);
  await checkLabels(page,7);
  await shot(page,'phone-overview');
  await page.getByRole('button',{name:'四川科技馆',exact:true}).click();
  await page.locator('.phone-nav-summary[data-status="ready"]').getByText('导航至 · 四川科技馆').waitFor();
  await checkLabels(page,2);
  assert.equal(await page.locator('.street-label.pickup').count(),0);
  assert.match(await page.locator('.route-stroke').getAttribute('points'),/ /);
  await shot(page,'phone-navigation');
  await page.getByRole('button',{name:'结束导航'}).click();
  await page.locator('.phone-nav-summary[data-status="ready"]').getByText('中轴小食铺',{exact:true}).waitFor();
  await page.getByRole('button',{name:'查看配送区域'}).click();
  assert.match(await page.locator('img.phone-v9-map').getAttribute('style'),/width:/);
  await shot(page,'phone-map');
  await page.keyboard.press('m');
  await page.keyboard.press('e');
  assert.equal((await save(page)).order.status,'heading_to_pickup');
  await page.keyboard.press('v');
  await driveToTarget(page,'按 E 取餐');
  await page.keyboard.press('e');
  assert.equal((await save(page)).order.status,'heading_to_delivery');
  await page.reload();
  await ready(page);
  assert.equal((await save(page)).order.status,'heading_to_delivery');
  assert.equal((await state(page)).mounted,true);
  // Camera yaw at reload follows the saved northbound heading.
  await driveToTarget(page,'按 E 送达');
  await shot(page,'delivery');
  await page.keyboard.press('e');
  await page.keyboard.press('e');
  await page.keyboard.press('v');
  let settled=await save(page);
  assert.equal(settled.balance,96);
  assert.equal(settled.messages.length,1);
  assert.equal(settled.order.status,'settled');
  assert.equal(settled.player.mounted,false);
  await page.reload();
  await ready(page);
  await page.keyboard.press('e');
  await page.keyboard.press('m');
  await page.locator('.phone-app').nth(2).click();
  assert.equal(await page.locator('.phone-wallet strong').textContent(),'96');
  await page.locator('.phone-app').nth(3).click();
  assert.equal(await page.locator('.phone-message').count(),1);
  await page.getByRole('button',{name:'标为已读'}).click();
  assert.equal((await save(page)).messages[0].unread,false);
  await shot(page,'settled');
  evidence.delivery={balance:(await save(page)).balance,order:(await save(page)).order.status,messages:(await save(page)).messages.length};
  await page.close();

  // Reopening a saved neighborhood independently verifies its GLB, camera and HUD.
  for (const fixture of [
    { id:'kuanzhai',name:'宽窄巷子', position:[-117.95,-66.02],facing:-2.04 },
    { id:'park',name:'人民公园', position:[-70.03,7.73],facing:1.24 },
  ]) {
    const visit=await browser.newPage({viewport});
    monitor(visit);
    await visit.addInitScript(({key,fixture,scale})=>{
      const [x,z]=fixture.position.map(p=>p/scale);
      localStorage.setItem(key,JSON.stringify({layout:'chengdu-v9', balance:60,orderCount:0,
        order:null,messages:[],player:{position:{x,z},facing:fixture.facing,mounted:false,vehicleUpgraded:false}}));
    },{key:saveKey,fixture,scale:manifest.scale});
    await visit.goto(url);
    await ready(visit);
    assert.match(await visit.locator('.objective-neighborhood').textContent(),new RegExp(fixture.name));
    assert((await state(visit)).chunks.includes(fixture.id));
    evidence[fixture.id]=await profile(visit);
    assert(!evidence[fixture.id].state.chunks.includes('tianfu'));
    await shot(visit,fixture.id);
    await visit.close();
  }

  const touch=await browser.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true});
  monitor(touch);
  await touch.goto(url);
  await ready(touch);
  const before=(await state(touch)).position.z;
  const forward=await touch.getByRole('button',{name:'向前'}).boundingBox();
  const cdp=await touch.context().newCDPSession(touch);
  await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:forward.x+forward.width/2,y:forward.y+forward.height/2}]});
  try { await waitForPosition(touch,before,.6,'z',-1); }
  finally { await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]}); }
  await touch.getByRole('button',{name:'上下车'}).tap();
  await touch.waitForFunction(()=>JSON.parse(document.querySelector('#app').dataset.runtime).mounted);
  evidence.mobileViewport=await profile(touch);
  assert(await touch.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await shot(touch,'touch');
  await touch.getByRole('button',{name:'打开 RPhone',exact:true}).tap();
  await touch.getByRole('button',{name:'地图',exact:true}).tap();
  await touch.locator('img.phone-v9-map').evaluate(image=>image.decode());
  const phoneBox=await touch.getByRole('dialog',{name:'RPhone'}).boundingBox();
  assert(phoneBox.x>=0 && phoneBox.x+phoneBox.width<=390 && phoneBox.y>=0 && phoneBox.y+phoneBox.height<=844);
  await checkLabels(touch,6);
  await shot(touch,'phone-touch');
  await touch.getByRole('button',{name:'查看我的附近'}).tap();
  assert.match(await touch.locator('img.phone-v9-map').getAttribute('style'),/width:/);
  await checkLabels(touch,2);
  await touch.getByRole('button',{name:'查看街区总览'}).tap();
  await touch.getByRole('button',{name:'导航至四川科技馆',exact:true}).tap();
  await touch.locator('.phone-nav-summary[data-status="ready"]').waitFor();
  await checkLabels(touch,2);
  await shot(touch,'phone-route-touch');
  await touch.close();

  const stream=await browser.newPage({viewport:{width:390,height:844}});
  monitor(stream);
  await stream.addInitScript(({key,scale})=>{
    localStorage.setItem(key,JSON.stringify({layout:'chengdu-v9',balance:60,orderCount:0,order:null,messages:[],
      player:{position:{x:-32.85/scale,z:-13.2/scale},facing:Math.PI,mounted:true,vehicleUpgraded:false}}));
  },{key:saveKey,scale:manifest.scale});
  await stream.goto(url);
  await ready(stream);
  const previous=await state(stream);
  assert(previous.chunks.includes('park') && !previous.chunks.includes('tianfu'));
  await stream.keyboard.down('d');
  try { await waitForPosition(stream,previous.position.x,1.4/manifest.scale,'x',1); }
  finally { await stream.keyboard.up('d'); }
  await stream.waitForFunction(()=>{
    const {chunks}=JSON.parse(document.querySelector('#app').dataset.runtime);
    return chunks.includes('tianfu') && !chunks.includes('park');
  },null,{timeout:25_000});
  evidence.streaming={ before:previous.chunks, after:(await state(stream)).chunks };
  await stream.close();
  assert.deepEqual(errors,[]);
  await writeFile(out+'/report.json',JSON.stringify({...evidence,errors},null,2));
  console.log(JSON.stringify(evidence,null,2));
} finally {
  await browser.close();
}
