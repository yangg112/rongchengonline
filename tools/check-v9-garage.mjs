import assert from 'node:assert/strict';
import { mkdir, writeFile } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const url=new URL('?debug=runtime',process.env.CHENGDU_PREVIEW_URL ?? 'http://127.0.0.1:5181/');
const out=process.env.CHENGDU_GARAGE_OUTPUT ?? 'outputs/v9-garage-review';
const channel=process.env.CHENGDU_BROWSER_CHANNEL;
const timeout=90_000;
const saveKey='rongcheng.solo.v1';
const browser=await chromium.launch({channel,args:channel==='msedge'?
  ['--use-angle=d3d11']:['--enable-unsafe-swiftshader']});
const errors=[], report={};
await mkdir(out,{recursive:true});

async function open({touch=false,funded=false}={}) {
  const size=process.env.CI==='true'?{width:960,height:720}:{width:1440,height:960};
  const page=await browser.newPage({viewport:touch?{width:390,height:844}:size,hasTouch:touch,isMobile:touch});
  page.setDefaultTimeout(timeout);
  page.on('console',message=>{if (message.type()==='error') errors.push(message.text());});
  page.on('pageerror',error=>errors.push(error.message));
  page.on('response',response=>{if (response.status()>=400) errors.push([response.status(),response.url()]);});
  await page.addInitScript(({funded,saveKey})=>{
    window.assetAudit=[];
    window.addEventListener('chengdu-glb-audited',event=>window.assetAudit.push(event.detail));
    if (!funded || localStorage.getItem(saveKey)) return;
    localStorage.setItem(saveKey,JSON.stringify({layout:'chengdu-v9',balance:132,
      orderCount:0,messages:[],order:null,player:{position:{x:0,z:0},facing:Math.PI,mounted:false,vehicleUpgraded:false}}));
  },{funded,saveKey});
  await page.goto(url.href);
  await page.locator('#app[data-city-layout="chengdu-v9"][data-runtime]').waitFor();
  assert.equal(await page.locator('.asset-error').count(),0);
  return page;
}
const state=async page=>JSON.parse(await page.locator('#app').getAttribute('data-runtime'));
const saved=page=>page.evaluate(key=>JSON.parse(localStorage.getItem(key)),saveKey);
const tab=(page,name)=>page.getByRole('button',{name,exact:true});
const phone=page=>page.getByRole('dialog',{name:'RPhone'});
const waitState=(page, predicate, arg)=>page.waitForFunction(predicate,arg,{timeout});
async function shot(page,name) {
  const buffer=await page.screenshot({path:out+'/'+name+'.png',timeout});
  assert.ok(buffer.byteLength>40_000,name+' should contain rendered geometry');
}

try {
  const page=await open({funded:true});
  await page.keyboard.press('m');
  await tab(page,'车库').click();
  assert.match(await page.locator('.garage-current strong').textContent(),/城市自行车/);
  const audit=await page.evaluate(()=>window.assetAudit.find(a=>a.url.endsWith('bicycle.glb')));
  assert.ok(audit?.size[1]>.9 && audit?.size[1]<.92 && audit.textureSlots===1 && audit.meshCount===7,JSON.stringify(audit));
  report.bicycle=audit;
  const cards=page.locator('.garage-vehicle strong');
  assert.deepEqual(await cards.allTextContents(),['城市自行车','青釉电摩']);
  await tab(page,'价格 ↑').click();
  assert.deepEqual(await cards.allTextContents(),['青釉电摩','城市自行车']);
  await tab(page,'电摩').click();
  assert.deepEqual(await cards.allTextContents(),['青釉电摩']);
  await page.getByRole('button',{name:'购买并选用 · 青釉电摩'}).click();
  assert.match(await page.locator('.garage-balance').textContent(),/余额 12 蓉币/);
  assert.equal((await saved(page)).balance,12);
  await tab(page,'全部').click();
  await shot(page,'garage');
  await page.keyboard.press('m');
  await page.keyboard.press('v');
  await waitState(page,()=>JSON.parse(document.querySelector('#app').dataset.runtime).mounted);
  assert.equal((await state(page)).presentation.ride,'scooter');
  await page.keyboard.press('m');
  assert.equal(await page.getByRole('button',{name:'选用 · 城市自行车'}).isDisabled(),true);
  await page.keyboard.press('m');
  await page.keyboard.press('v');
  await page.keyboard.press('m');
  await page.getByRole('button',{name:'选用 · 城市自行车'}).click();
  assert.equal((await saved(page)).balance,12);
  await tab(page,'订单').click();
  await page.locator('dialog[open] .phone-action').click();
  assert.equal((await saved(page)).order.status,'heading_to_pickup');
  await page.keyboard.press('m');
  await page.keyboard.press('v');
  await page.getByRole('button',{name:'打开 RPhone 导航地图'}).waitFor();
  await waitState(page,()=>document.querySelector('.driving-map .trace').getAttribute('points')?.includes(' '));
  const proceed=page.locator('.drive-copy');
  assert.match(await proceed.textContent(),/中轴小食铺/);
  await page.keyboard.down('w');
  try {
    await page.keyboard.press('3');
    await waitState(page,()=>{
      const v=JSON.parse(document.querySelector('#app').dataset.runtime);
      return v.gear===2 && v.speed>9.5 && v.presentation.crankAngle>0 && v.presentation.seat>.97;
    });
    report.fast=(await state(page)).speed;
    await page.keyboard.press('1');
    await waitState(page,()=>{
      const v=JSON.parse(document.querySelector('#app').dataset.runtime);
      return v.gear===0 && Math.abs(v.speed-4.2)<.15;
    });
    report.slow=(await state(page)).speed;
  } finally { await page.keyboard.up('w'); }
  await shot(page,'ride-navigation');
  await page.getByRole('button',{name:'打开 RPhone 导航地图'}).click();
  await phone(page).locator('.rphone-streets').waitFor();
  await page.reload();
  await page.locator('#app[data-city-layout="chengdu-v9"][data-runtime]').waitFor();
  assert.equal((await state(page)).presentation.ride,'bicycle');
  assert.equal((await state(page)).gear,0);
  assert.equal((await saved(page)).balance,12);
  assert.equal((await saved(page)).order.status,'heading_to_pickup');
  await page.close();

  const touch=await open({touch:true});
  await tab(touch,'上下车').tap();
  await touch.locator('.drive-gears button').first().tap();
  await waitState(touch,()=>JSON.parse(document.querySelector('#app').dataset.runtime).gear===0);
  assert.equal((await state(touch)).presentation.ride,'bicycle');
  const control=await touch.locator('.playable-touch[aria-label="触屏移动"]').boundingBox();
  const speedometer=await touch.locator('.drive-speed').boundingBox();
  assert.ok(speedometer.y+speedometer.height<=control.y,'gears overlap with movement buttons');
  await shot(touch,'ride-touch');
  await tab(touch,'打开 RPhone').tap();
  await tab(touch,'车库').tap();
  assert.equal(await touch.getByRole('button',{name:'蓉币不足 · 青釉电摩'}).isDisabled(),true);
  await touch.close();
  assert.deepEqual(errors,[]);
  report.purchaseBalance=12;
  report.touch=true;
  await writeFile(out+'/report.json',JSON.stringify(report,null,2));
  console.log(JSON.stringify(report,null,2));
} finally { await browser.close(); }
