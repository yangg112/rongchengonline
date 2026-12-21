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
    localStorage.setItem(saveKey,JSON.stringify({layout:'chengdu-v9',balance:typeof funded==='number'?funded:132,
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
const readSelection=(page,name)=>phone(page).locator('.garage-current').getByText(name,{exact:true}).waitFor();
async function shot(page,name) {
  const buffer=await page.screenshot({path:out+'/'+name+'.png',timeout});
  assert.ok(buffer.byteLength>40_000,name+' should contain rendered geometry');
}

try {
  const page=await open({funded:true});
  const mini=page.locator('.driving-nav');
  const garage=tab(page,'打开 RPhone 车库');
  await mini.waitFor();
  await page.locator('.driving-map[viewBox] .trace-player[transform]').waitFor();
  assert.equal(await page.locator('.performance-stats').isVisible(),false);
  assert.equal(await page.locator('.trace-goal').getAttribute('visibility'),'hidden');
  assert.match(await mini.locator('strong').textContent(),/天府广场/);
  const marker=page.locator('.trace-player');
  const initial=await marker.getAttribute('transform');
  const initialView=await page.locator('.driving-map').getAttribute('viewBox');
  await page.keyboard.down('d');
  try {
    await waitState(page,({initial,initialView})=>
      document.querySelector('.trace-player').getAttribute('transform')!==initial &&
      document.querySelector('.driving-map').getAttribute('viewBox')!==initialView,{initial,initialView});
  } finally { await page.keyboard.up('d'); }
  assert.notEqual((await marker.getAttribute('transform')).split('rotate(')[1],initial.split('rotate(')[1]);
  await mini.click();
  await phone(page).locator('.rphone-streets').waitFor();
  assert.equal(await mini.isVisible(),false);
  for (const name of ['成都博物馆','四川省图书馆']) {
    await tab(page,name).click();
    await page.locator('.phone-nav-summary[data-status="ready"]').getByText('导航至 · '+name).waitFor();
    if (name==='成都博物馆') {
      await page.keyboard.press('m');
      await mini.waitFor();
      await waitState(page,()=>{
        const rotation=document.querySelector('.drive-turn').style.transform;
        const view=document.querySelector('.driving-map').viewBox.baseVal;
        const goal=document.querySelector('.trace-goal');
        return rotation && rotation===document.querySelector('.objective-arrow').style.transform &&
          goal.cx.baseVal.value>view.x && goal.cx.baseVal.value<view.x+view.width &&
          goal.cy.baseVal.value>view.y && goal.cy.baseVal.value<view.y+view.height;
      });
      await shot(page,'museum-route');
      await mini.click();
    }
    await tab(page,'结束导航').click();
  }
  await page.keyboard.press('m');
  await page.keyboard.press('g');
  await phone(page).locator('.garage-current').waitFor();
  assert.equal(await garage.isVisible(),false);
  await page.keyboard.press('m');
  await garage.click();
  assert.match(await page.locator('.garage-current strong').textContent(),/城市自行车/);
  await shot(page,'garage-bicycle');
  const audit=await page.evaluate(()=>window.assetAudit.find(a=>a.url.endsWith('bicycle.glb')));
  assert.ok(audit?.size[1]>.9 && audit?.size[1]<.92 && audit.textureSlots===1 && audit.meshCount===7,JSON.stringify(audit));
  report.bicycle=audit;
  const cards=page.locator('.garage-vehicle strong');
  await page.waitForFunction(()=>{
    const items=[...document.querySelectorAll('.garage-vehicle img')];
    return items.length===5 && items.every(i=>i.complete && i.naturalWidth===512 && i.naturalHeight===320);
  });
  assert.deepEqual(await cards.allTextContents(),['城市自行车','松柏货运车','砾石公路车','青釉电摩','远行旅行电摩']);
  await tab(page,'价格 ↑').click();
  assert.deepEqual(await cards.allTextContents(),['远行旅行电摩','青釉电摩','砾石公路车','松柏货运车','城市自行车']);
  await tab(page,'电摩').click();
  assert.deepEqual(await cards.allTextContents(),['远行旅行电摩','青釉电摩']);
  await page.getByRole('button',{name:'购买并选用 · 青釉电摩'}).click();
  await readSelection(page,'青釉电摩');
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
  await readSelection(page,'城市自行车');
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
      return v.gear===2 && Math.abs(v.speed-16)<.15 && v.presentation.crankAngle>0 && v.presentation.seat>.97;
    });
    report.fast=(await state(page)).speed;
    await page.keyboard.press('1');
    await waitState(page,()=>{
      const v=JSON.parse(document.querySelector('#app').dataset.runtime);
      return v.gear===0 && Math.abs(v.speed-6.2)<.15;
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
  for (const layout of ['classic','v8']) {
    await page.goto(new URL('?map='+layout,url).href);
    await garage.waitFor();
    assert.ok(await page.evaluate(()=>window.assetAudit.some(a=>a.url.endsWith('bicycle.glb'))));
    assert.match(await page.locator('.vehicle-hint').textContent(),/城市自行车/);
    await mini.waitFor();
    await page.keyboard.press('v');
    await garage.click();
    await tab(page,'钱包').click();
    assert.doesNotMatch(await phone(page).innerText(),/共享电摩|提速升级/);
    await tab(page,'前往车库').click();
    await page.getByRole('button',{name:'选用 · 青釉电摩'}).click();
    await readSelection(page,'青釉电摩');
    assert.equal((await saved(page)).garage.selected,'scooter');
    await page.getByRole('button',{name:'选用 · 城市自行车'}).click();
    await readSelection(page,'城市自行车');
    await page.keyboard.press('m');
    await page.keyboard.press('v');
    await page.locator('.drive-speed').waitFor();
    await shot(page,'bicycle-'+layout);
  }
  await page.goto(url.href);
  await page.locator('#app[data-runtime]').waitFor();
  assert.equal((await state(page)).presentation.ride,'bicycle');
  assert.equal((await saved(page)).balance,12);
  assert.equal((await saved(page)).order.status,'heading_to_pickup');
  report.localMaps=['classic','v8','v9'];
  await page.close();

  const fleet=await open({funded:300});
  // Real pointer orbit, showing the chain line, cargo rack and fairings.
  await fleet.mouse.move(340,290);
  await fleet.mouse.down();
  await fleet.mouse.move(610,410,{steps:10});
  await fleet.mouse.up();
  await waitState(fleet,()=>Math.abs(JSON.parse(document.querySelector('#app').dataset.runtime).cameraYaw-1.89)<.01);
  const rides=[['cargo','松柏货运车',36,14.5],['gravel','砾石公路车',48,18],['touring','远行旅行电摩',188,22]];
  // Startup must never load the optional riding geometry for a fresh player.
  for (const [id] of rides) assert.equal(await fleet.evaluate(id=>window.assetAudit.some(a=>a.url.endsWith('/'+id+'.glb')),id),false);
  await fleet.route('**/v9/cargo.glb',route=>route.fulfill({status:200,contentType:'model/gltf-binary',body:'broken GLB'}),{times:1});
  await fleet.keyboard.press('g');
  await tab(fleet,'购买并选用 · 松柏货运车').click();
  await phone(fleet).getByText('车模载入失败，请重试 · 松柏货运车',{exact:true}).waitFor();
  assert.equal((await saved(fleet)).balance,300);
  assert.deepEqual((await saved(fleet)).garage.owned,['bicycle']);
  await fleet.keyboard.press('m');
  report.invalidModelKeptWallet=true;
  let balance=300;
  report.optionalRides={};
  for (const [id,name,price,speed] of rides) {
    await fleet.keyboard.press('g');
    await tab(fleet,'购买并选用 · '+name).click();
    await readSelection(fleet,name);
    balance-=price;
    assert.equal((await saved(fleet)).balance,balance);
    await fleet.keyboard.press('m');
    await fleet.keyboard.press('v');
    await fleet.keyboard.press('3');
    const armed=await waitState(fleet,({id,speed})=>{
      const v=JSON.parse(document.querySelector('#app').dataset.runtime);
      return v.mounted && v.presentation.ride===id && v.gear===2 && v.presentation.seat>.995 &&
        document.querySelector('.drive-speed output').textContent.includes('限 '+Math.round(speed*3.6));
    },{id,speed});
    await armed.dispose();
    const checked=await fleet.evaluate(id=>window.assetAudit.find(a=>a.url.endsWith('/'+id+'.glb')),id);
    const {presentation}=await state(fleet);
    assert.ok(checked?.meshCount>=4 && checked?.textureSlots>=2,JSON.stringify(checked));
    assert.ok(presentation.gripError<.007,JSON.stringify(presentation));
    await shot(fleet,'ride-'+id);
    report.optionalRides[id]={ price, speedLimit:speed, balance, gripError:presentation.gripError, asset:checked };
    await fleet.keyboard.press('v');
  }
  await fleet.reload();
  await fleet.locator('#app[data-runtime]').waitFor();
  assert.equal((await state(fleet)).presentation.ride,'touring');
  assert.deepEqual((await saved(fleet)).garage.owned,['bicycle','cargo','gravel','touring']);
  assert.equal((await saved(fleet)).balance,28);
  await fleet.close();

  const touch=await open({touch:true});
  await tab(touch,'上下车').tap();
  await touch.locator('.drive-gears button').first().tap();
  await waitState(touch,()=>JSON.parse(document.querySelector('#app').dataset.runtime).gear===0);
  assert.equal((await state(touch)).presentation.ride,'bicycle');
  const control=await touch.locator('.playable-touch[aria-label="触屏移动"]').boundingBox();
  const speedometer=await touch.locator('.drive-speed').boundingBox();
  assert.ok(speedometer.y+speedometer.height<=control.y,'gears overlap with movement buttons');
  await shot(touch,'ride-touch');
  await tab(touch,'打开 RPhone 车库').tap();
  assert.equal(await touch.getByRole('button',{name:'蓉币不足 · 青釉电摩'}).isDisabled(),true);
  await touch.close();
  assert.deepEqual(errors,[]);
  report.purchaseBalance=12;
  report.touch=true;
  await writeFile(out+'/report.json',JSON.stringify(report,null,2));
  console.log(JSON.stringify(report,null,2));
} finally { await browser.close(); }
