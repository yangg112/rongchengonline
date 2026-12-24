// Desktop WebGL frames from saved positions in a disposable browser context.
import {chromium} from 'playwright-core';
import {mkdir,writeFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
import {waitForScene} from './v9-scene-ready.mjs';
const output=process.argv[2]??'outputs/v9-plaza-audit';
await mkdir(output,{recursive:true});
const base=process.env.CHENGDU_PREVIEW_URL??'http://127.0.0.1:5181/';
const errors=[], results=[], riding=[];
const shotFilter=process.env.CHENGDU_PLAZA_SHOT?.split(',');
const cameras=[
  ['axis',1.2,6.2,0,0],['west',-4.42,3.48,0,136],['east',4.4,2.92,0,80],
  ['east-overlook',4.4,2.60,0,-205],
  ['medallion',0,1.83,0,-50],['south',.25,-3.44,Math.PI,205],['portico',-.53,-18.55,0,172],
  ['museum-front',-.53,-18.55,0,195],['museum-wide',-.53,-12.5,0,157],
];
assert.ok(!shotFilter || shotFilter.every(shot=>cameras.some(([name])=>name===shot)),`Unknown camera ${shotFilter}`);
const channel=process.env.CHENGDU_BROWSER_CHANNEL;
const viewport=process.env.CI==='true' ? {width:960,height:720} : {width:1600,height:960};
const browser=await chromium.launch({channel,args:channel==='msedge'
  ? ['--use-angle=d3d11'] : ['--enable-unsafe-swiftshader']});
try {
  for(const [name,x,z,yaw,drag] of cameras) {
    if (shotFilter && !shotFilter.includes(name)) continue;
    const page=await browser.newPage({viewport});
    const modelResponses={};
    page.on('pageerror',e=>errors.push(e.message));
    page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
    page.on('response',r=>{
      if(r.status()>=400)errors.push(r.url());
      const file=new URL(r.url()).pathname.split('/').at(-1);
      if (['tianfu.glb','museum.glb','stadium.glb','ground.glb'].includes(file)) {
        modelResponses[file]={status:r.status(),bytes:Number(r.headers()['content-length'])};
      }
    });
    await page.addInitScript(({x,z,yaw})=>{
      const unit=.097335563;
      localStorage.setItem('rongcheng.solo.v1',JSON.stringify({layout:'chengdu-v9',orderCount:0,balance:60,order:null,
        messages:[],player:{position:{x:x/unit,z:z/unit},facing:Math.PI-yaw,mounted:false,vehicleUpgraded:false}}));
    },{x,z,yaw});
    await page.goto(new URL('?debug=runtime',base).href);
    await waitForScene(page,['ground','tianfu','museum'],{output,errors,timeout:120000});
    if (drag) {
      const cx=Math.round(viewport.width*.36), cy=Math.round(viewport.height*.45);
      await page.mouse.move(cx,cy);
      await page.mouse.down();
      await page.mouse.move(cx,cy+drag,{steps:7});
      await page.mouse.up();
      await page.waitForFunction(y=>Math.abs(JSON.parse(document.querySelector('#app').dataset.runtime).cameraTilt-y*.004)<.002,drag);
    }
    await page.waitForLoadState('networkidle');
    // Sample rendered frames from the game, not raw rAF callbacks which
    // can run faster than the actual frame pacer in headless browsers.
    await page.waitForTimeout(2700);
    const firstFrameMs=await page.evaluate(()=>Math.round(performance.getEntriesByName('chengdu-first-frame')[0].startTime));
    const state=await page.evaluate(()=>JSON.parse(document.querySelector('#app').dataset.runtime));
    const drift=Math.hypot(state.position.x*.097335563-x,state.position.z*.097335563-z);
    assert.ok(drift<.01,`${name} moved ${drift.toFixed(3)} game metres`);
    assert.equal(await page.locator('.asset-error').count(),0);
    const shot=await page.screenshot({path:output+'/'+name+'.jpg',quality:94});
    assert.ok(shot.length>35000);
    assert.equal(modelResponses['tianfu.glb']?.status,200);
    results.push({name,firstFrameMs,chunks:state.chunks,position:state.position,tilt:state.cameraTilt,
      modelResponses,stats:await page.locator('.performance-stats').textContent()});
    if(name==='axis' && !shotFilter){
      await page.keyboard.press('g');
      const previews=page.locator('.garage-vehicle img');
      await previews.last().waitFor();
      await previews.evaluateAll(list=>Promise.all(list.map(img=>img.decode())));
      await page.waitForTimeout(1500);
      results.at(-1).garageStats=await page.locator('.performance-stats').textContent();
      await page.screenshot({path:output+'/garage.jpg',quality:95});
    }
    await page.close();
    console.log(name,results.at(-1).stats);
  }
  // Isolated test saves exercise real keyboard acceleration on the same
  // straight stretch, leaving ample stopping distance before the next road.
  for(const [id,limit] of shotFilter?[]:[['cargo',14.5],['gravel',18],['touring',22]]) {
    const page=await browser.newPage({viewport:{width:1600,height:960}});
    page.on('pageerror',e=>errors.push(e.message));
    await page.addInitScript(id=>{
      localStorage.setItem('rongcheng.solo.v1',JSON.stringify({layout:'chengdu-v9',orderCount:0,balance:60,order:null,
        messages:[],garage:{version:1,owned:['bicycle',id],selected:id,gear:2},
        player:{position:{x:1.2/.097335563,z:6.2/.097335563},facing:Math.PI,mounted:false,vehicleUpgraded:false}}));
    },id);
    await page.goto(new URL('?debug=runtime',base).href);
    await page.waitForFunction(()=>JSON.parse(document.querySelector('#app').dataset.runtime??'null')?.chunks.length>=6);
    await page.keyboard.press('v');
    await page.keyboard.down('w');
    try {
      await page.waitForFunction(limit=>{
        const s=JSON.parse(document.querySelector('#app').dataset.runtime);
        return Math.abs(s.speed-limit)<.08 && s.position.z<28;
      },limit,{timeout:12000});
      const data=await page.evaluate(()=>JSON.parse(document.querySelector('#app').dataset.runtime));
      assert.equal(data.presentation.ride,id);
      assert.ok(data.mounted && data.presentation.gripError<.007);
      riding.push({id,metresPerSecond:data.speed,stats:await page.locator('.performance-stats').textContent()});
    }finally{ await page.keyboard.up('w'); }
    await page.close();
  }
  assert.deepEqual(errors,[]);
  await writeFile(output+'/report.json',JSON.stringify({viewport,channel:channel??'chromium',results,riding,errors},null,2));
}finally{await browser.close();}
