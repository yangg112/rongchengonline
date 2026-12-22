// Capture fixed views and exercise real keyboard travel over the r9 joins.
import assert from 'node:assert/strict';
import {mkdir,writeFile} from 'node:fs/promises';
import {chromium} from 'playwright-core';

const output=process.argv[2]??'outputs/v9-ground-r9/browser';
const baseline=process.argv.includes('--baseline');
const url=new URL('?debug=runtime',process.env.CHENGDU_PREVIEW_URL??'http://127.0.0.1:5181/');
const channel=process.env.CHENGDU_BROWSER_CHANNEL;
const softwareCI=process.env.CI==='true' && !channel;
const viewport=softwareCI?{width:960,height:720}:{width:1440,height:960};
const walkTimeout=softwareCI?90_000:32_000;
const unit=.097335563;
await mkdir(output,{recursive:true});
const browser=await chromium.launch({channel,args:channel==='msedge'?
  ['--use-angle=d3d11']:['--enable-unsafe-swiftshader']});
const errors=[],report={baseline,views:{},walks:{}};
const current=page=>page.evaluate(()=>JSON.parse(document.querySelector('#app').dataset.runtime));

async function fixture(x,z,yaw=0){
  const page=await browser.newPage({viewport});
  page.on('pageerror',error=>errors.push(error.message));
  page.on('console',message=>{if(message.type()==='error')errors.push(message.text());});
  page.on('response',response=>{if(response.status()>=400)errors.push(response.url());});
  await page.addInitScript(({x,z,yaw,unit})=>{
    localStorage.setItem('rongcheng.solo.v1',JSON.stringify({
      layout:'chengdu-v9',orderCount:0,balance:60,order:null,messages:[],
      player:{position:{x:x/unit,z:z/unit},facing:Math.PI-yaw,mounted:false,vehicleUpgraded:false},
    }));
    localStorage.setItem('rongcheng.outfit.v1',JSON.stringify({version:1,
      pieces:{hat:'panda',shirt:'sailor',pack:'none',pants:'ink'}}));
  },{x,z,yaw,unit});
  await page.goto(url.href);
  await page.waitForFunction(()=>{
    const s=JSON.parse(document.querySelector('#app')?.dataset.runtime??'null');
    return s?.chunks.includes('museum') && s.chunks.includes('tianfu') && s.chunks.includes('block-3-1') && !s.pending.length;
  },undefined,{timeout:60000});
  const s=await current(page);
  assert.ok(Math.hypot(s.position.x*unit-x,s.position.z*unit-z)<.015,`Invalid fixture ${x},${z}`);
  return page;
}

async function capture(page,name){
  const image=await page.screenshot({path:`${output}/${name}.jpg`,quality:94});
  assert.ok(image.length>35000,`Blank view ${name}`);
  return {firstFrameMs:await page.evaluate(()=>Math.round(performance.getEntriesByName('chengdu-first-frame')[0].startTime)),
    stats:await page.locator('.performance-stats').textContent(),state:await current(page)};
}

async function walk(page,key,z,direction,limited=false){
  await page.keyboard.down(key);
  try{
    if(limited) await page.waitForTimeout(3000);
    else await page.waitForFunction(({unit,z,direction})=>{
      const s=JSON.parse(document.querySelector('#app').dataset.runtime);
      return direction*(s.position.z*unit-z)>=0 && !s.airborne && !s.mounted;
    },{unit,z,direction},{timeout:walkTimeout});
  }finally{await page.keyboard.up(key);}
  const s=await current(page);
  return {x:s.position.x*unit,z:s.position.z*unit,ground:s.ground,airborne:s.airborne};
}

try{
  for(const [name,x,z,yaw,drag] of [
    ['museum-pier',4.56,-22.42,-Math.PI/2,10],
    ['theatre',10.5,-6.05,.865,185],
  ]){
    const page=await fixture(x,z,yaw);
    await page.mouse.move(518,410);
    await page.mouse.down();
    await page.mouse.move(518,410+drag,{steps:8});
    await page.mouse.up();
    await page.waitForFunction(tilt=>Math.abs(JSON.parse(document.querySelector('#app').dataset.runtime).cameraTilt-tilt)<.002,drag*.004);
    report.views[name]=await capture(page,name);
    await page.close();
  }
  for(const [name,x,start,end,knownBroken] of [
    ['plaza-south',.54,11.12,9.77,true],
    ['museum-upper-join',-3.68,-17.36,-17.85,true],
    ['museum-west-road',-4.74,-11.04,-13.17,false],
    ['museum-east-road',3.55,-11.04,-13.17,false],
  ]){
    if(baseline&&!knownBroken) continue;
    const page=await fixture(x,start);
    const before=await capture(page,name+'-entry');
    const reached=await walk(page,'w',end,-1,baseline);
    if(baseline) assert.ok(reached.z>end+.09,`${name} baseline no longer reproduces`);
    else assert.ok(reached.z<end+.02&&!reached.airborne,`${name} failed to cross`);
    await capture(page,name+'-crossed');
    const returned=baseline?undefined:await walk(page,'s',start,1);
    assert.ok(!returned || returned.z>start-.025,`${name} failed to return`);
    report.walks[name]={start,end,before:before.state.ground,reached,returned};
    await page.close();
  }
  assert.deepEqual(errors,[]);
  await writeFile(`${output}/report.json`,JSON.stringify(report,null,2));
  console.log(JSON.stringify({baseline,walks:report.walks,views:Object.fromEntries(Object.entries(report.views)
    .map(([name,v])=>[name,{firstFrameMs:v.firstFrameMs,stats:v.stats}]))},null,2));
}finally{await browser.close();}
