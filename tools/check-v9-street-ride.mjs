// Same camera poses on the production preview before/after the street pass.
import assert from 'node:assert/strict';
import {mkdir,writeFile} from 'node:fs/promises';
import {chromium} from 'playwright-core';
import {waitForScene} from './v9-scene-ready.mjs';

const before=process.argv.includes('--before');
const output=process.env.CHENGDU_STREET_OUTPUT??'outputs/v9-r11/'+(before?'old-street':'street');
const url=new URL('?debug=runtime',process.env.CHENGDU_PREVIEW_URL??'http://127.0.0.1:5181/');
await mkdir(output,{recursive:true});
const channel=process.env.CHENGDU_BROWSER_CHANNEL??(process.platform==='win32'?'msedge':undefined);
const browser=await chromium.launch({channel,args:channel==='msedge'?['--use-angle=d3d11']:[]});
const errors=[],shots={};
const scale=.097335563;
try {
  for (const [name,x,z,yaw,chunk,goal] of [
    ['museum',-15.47,7.45,-.075,'block-2-2'],
    ['ifs',131.47,29.21,.57,'chunxi-ifs'],
    ['guide',1.2,6.2,2.02,'tianfu','成都国金中心'],
    ['crosswalk',-14.72,4.78,-Math.PI/2,'block-2-2','成都博物馆'],
  ]) {
    const page=await browser.newPage({viewport:{width:1440,height:960}});
    page.on('pageerror',error=>errors.push(error.message));
    page.on('console',m=>{if(m.type()==='error') errors.push(m.text());});
    page.on('response',r=>{if(r.status()>=400)errors.push(r.url());});
    await page.addInitScript(({x,z,yaw,scale})=>{
      localStorage.setItem('rongcheng.solo.v1',JSON.stringify({
        layout:'chengdu-v9',orderCount:0,balance:60,order:null,messages:[],
        player:{position:{x:x/scale,z:z/scale},facing:Math.PI-yaw,mounted:false,vehicleUpgraded:false},
      }));
    },{x,z,yaw,scale});
    await page.goto(url.href);
    await waitForScene(page,['ground',chunk],{output,errors,timeout:60_000});
    const state=()=>page.evaluate(()=>JSON.parse(document.querySelector('#app').dataset.runtime));
    const player=(await state()).position;
    assert.ok(Math.hypot(player.x*scale-x,player.z*scale-z)<.02,name+' invalid camera position');
    if(goal) {
      await page.locator('.driving-nav').click();
      await page.getByRole('button',{name:goal,exact:true}).click();
      await page.locator('.phone-nav-summary[data-status="ready"]').waitFor();
      await page.keyboard.press('m');
      if (!before) await page.waitForFunction(()=>JSON.parse(document.querySelector('#app').dataset.runtime).arrows>0);
    }
    await page.waitForTimeout(580);
    const image=await page.screenshot({path:output+'/'+name+'.jpg',quality:93});
    assert.ok(image.length>65_000);
    shots[name]={state:await state(),label:await page.locator('.drive-copy').innerText()};
    if (goal && !before) {
      await page.locator('.driving-nav').click();
      await page.getByRole('button',{name:'结束导航',exact:true}).click();
      await page.keyboard.press('m');
      await page.waitForFunction(()=>JSON.parse(document.querySelector('#app').dataset.runtime).arrows===0);
    }
    if (name==='crosswalk' && !before) {
      // Cross the museum zebra from the sidewalk, changing pace without
      // releasing W. Opening RPhone while walking must forget both keys.
      const moving=expected=>page.waitForFunction(v=>Math.abs(JSON.parse(document.querySelector('#app').dataset.runtime).speed-v)<.001,expected);
      await page.keyboard.down('ShiftLeft');
      await page.keyboard.down('KeyW');
      await moving(1.35);
      await page.waitForTimeout(670);
      shots[name].walking=await state();
      await page.keyboard.up('ShiftLeft');
      await moving(5.8);
      await page.waitForTimeout(350);
      shots[name].running=await state();
      await page.keyboard.down('ShiftRight');
      await moving(1.35);
      await page.keyboard.press('KeyM');
      await moving(0);
      const stopped=(await state()).position;
      await page.keyboard.press('KeyM');
      await page.waitForTimeout(250);
      assert.deepEqual((await state()).position,stopped);
      await page.keyboard.up('KeyW');
      await page.keyboard.up('ShiftRight');
      await page.keyboard.down('KeyW');
      await moving(5.8);
      await page.keyboard.up('KeyW');
      await moving(0);
      assert.ok(stopped.x<player.x-1,'no progress across the street');
      shots[name].stopped=stopped;
    }
    await page.close();
  }
  assert.deepEqual(errors,[]);
} finally {
  await writeFile(output+'/report.json',JSON.stringify({shots,errors},null,2));
  await browser.close();
}
