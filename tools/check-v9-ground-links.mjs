// Capture fixed views and exercise keyboard travel over the plaza and museum joins.
import assert from 'node:assert/strict';
import {mkdir,writeFile} from 'node:fs/promises';
import {chromium} from 'playwright-core';
import {waitForScene} from './v9-scene-ready.mjs';

const output=process.argv[2]??'outputs/v9-ground-r9/browser';
const baseline=process.argv.includes('--baseline');
const squareExitsOnly=process.argv.includes('--square-exits');
const northOnly=process.argv.includes('--north-corridor');
const northReference=process.argv.includes('--north-reference');
const url=new URL('?debug=runtime',process.env.CHENGDU_PREVIEW_URL??'http://127.0.0.1:5181/');
const channel=process.env.CHENGDU_BROWSER_CHANNEL;
const softwareCI=process.env.CI==='true' && !channel;
const viewport=softwareCI?{width:768,height:640}:{width:1440,height:960};
const sceneTimeout=softwareCI?180_000:60_000;
const walkTimeout=softwareCI?240_000:32_000;
const unit=.097335563;
await mkdir(output,{recursive:true});
const browser=await chromium.launch({channel,args:channel==='msedge'?
  ['--use-angle=d3d11']:['--enable-unsafe-swiftshader']});
const errors=[],report={baseline,views:{},walks:{}};
const current=page=>page.evaluate(()=>JSON.parse(document.querySelector('#app').dataset.runtime));

async function fixture(x,z,yaw=0,chunks=['ground','museum','tianfu','block-3-1']){
  const page=await browser.newPage({viewport});
  if (softwareCI) page.setDefaultTimeout(sceneTimeout);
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
  await waitForScene(page,chunks,{output,errors,timeout:sceneTimeout});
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

async function walk(page,key,axis,target,direction,limited=false){
  await page.evaluate(()=>{
    const app=document.querySelector('#app');
    const samples={frames:0,airborneFrames:0,heightMin:Infinity,heightMax:-Infinity,
      maxGroundSeparation:0,maxGroundChange:0};
    let previousGround=JSON.parse(app.dataset.runtime).ground;
    window.plazaWalkSamples=samples;
    window.plazaWalkObserver=new MutationObserver(()=>{
      const {ground,height,airborne}=JSON.parse(app.dataset.runtime);
      samples.frames++;
      samples.airborneFrames+=Number(Boolean(airborne));
      samples.heightMin=Math.min(samples.heightMin,ground);
      samples.heightMax=Math.max(samples.heightMax,ground);
      samples.maxGroundChange=Math.max(samples.maxGroundChange,Math.abs(ground-previousGround));
      previousGround=ground;
      if (Number.isFinite(height)) {
        samples.maxGroundSeparation=Math.max(samples.maxGroundSeparation,Math.abs(height-ground));
      }
    });
    window.plazaWalkObserver.observe(app,{attributes:true,attributeFilter:['data-runtime']});
  });
  await page.keyboard.down(key);
  try{
    if(limited) await page.waitForTimeout(3000);
    else await page.waitForFunction(({unit,axis,target,direction})=>{
      const s=JSON.parse(document.querySelector('#app').dataset.runtime);
      return direction*(s.position[axis]*unit-target)>=0 && !s.airborne && !s.mounted;
    },{unit,axis,target,direction},{timeout:walkTimeout});
  }catch(error){
    const s=await current(page);
    throw new Error(`Failed to walk ${key} to ${axis}=${target}: ${JSON.stringify(s.position)}`,{cause:error});
  }finally{await page.keyboard.up(key);}
  const {state:s,samples}=await page.evaluate(()=>{
    window.plazaWalkObserver.disconnect();
    return {state:JSON.parse(document.querySelector('#app').dataset.runtime),
      samples:window.plazaWalkSamples};
  });
  assert.ok(samples.frames>0,'No movement samples collected');
  assert.equal(samples.airborneFrames,0,'Walking the connection unexpectedly left the ground');
  return {x:s.position.x*unit,z:s.position.z*unit,ground:s.ground,airborne:s.airborne,samples};
}

try{
  const northViews=[
    ['north-lip',.45,-6.86,0,-170,['ground','tianfu','museum']],
    ['science-paving',-.6,-20.18,0,-136,['ground','museum']],
    ['stadium-path',9.81,-42.7,0,-30,['ground','stadium']],
  ];
  const otherViews=[
    ['museum-pier',4.56,-22.42,-Math.PI/2,10],
    ['theatre',10.5,-6.05,.865,185],
  ];
  for(const [name,x,z,yaw,drag,chunks] of squareExitsOnly?[]:
    northOnly||northReference?northViews:[...otherViews,...northViews]){
    const page=await fixture(x,z,yaw,chunks);
    await page.mouse.move(518,410);
    await page.mouse.down();
    await page.mouse.move(518,410+drag,{steps:8});
    await page.mouse.up();
    await page.waitForFunction(tilt=>Math.abs(JSON.parse(document.querySelector('#app').dataset.runtime).cameraTilt-tilt)<.002,drag*.004);
    report.views[name]=await capture(page,name);
    await page.close();
  }
  for(const [name,from,to,knownBroken,chunks] of northReference?[]:[
    ['plaza-south',[.54,11.12],[.54,9.77],true],
    ['plaza-north',[.45,-6.78],[.45,-9.18],false],
    ['plaza-east',[14,7.65],[16.08,7.65],false],
    ['plaza-west',[-14,7.65],[-16.28,7.65],false],
    ['museum-upper-join',[-3.68,-17.36],[-3.68,-17.85],true],
    ['museum-west-road',[-4.74,-11.04],[-4.74,-13.17],false],
    ['museum-east-road',[3.55,-11.04],[3.55,-13.17],false],
    ['stadium-south-path',[9.81,-42.7],[9.81,-45.2],false,['ground','stadium']],
  ]){
    if(baseline&&!knownBroken) continue;
    if(squareExitsOnly&&!name.startsWith('plaza-')) continue;
    if(northOnly&&!['plaza-north','museum-west-road','museum-east-road','stadium-south-path'].includes(name)) continue;
    const dx=to[0]-from[0],dz=to[1]-from[1];
    const axis=dx?'x':'z', lateral=dx?'z':'x', index=dx?0:1;
    const start=from[index],end=to[index],direction=Math.sign(end-start);
    const page=await fixture(...from,Math.atan2(dx,-dz),chunks);
    const before=await capture(page,name+'-entry');
    const reached=await walk(page,'w',axis,end,direction,baseline);
    if(baseline) assert.ok(direction*(reached[axis]-end)<-.09,`${name} baseline no longer reproduces`);
    else assert.ok(direction*(reached[axis]-end)>=-.02&&!reached.airborne,`${name} failed to cross`);
    await capture(page,name+'-crossed');
    const returned=baseline?undefined:await walk(page,'s',axis,start,-direction);
    assert.ok(!returned || (direction*(returned[axis]-start)<=.025&&!returned.airborne),`${name} failed to return`);
    if ((name==='plaza-north'||name==='stadium-south-path') && returned) {
      const maxChange=Math.max(reached.samples.maxGroundChange,returned.samples.maxGroundChange);
      assert.ok(maxChange<=.13,`${name} surface jump ${maxChange.toFixed(3)}m`);
    }
    const lateralError=Math.max(...[reached,returned].filter(Boolean).map(s=>Math.abs(s[lateral]-from[1-index])))/unit;
    assert.ok(lateralError<.15,`${name} walked ${lateralError.toFixed(3)}m sideways`);
    report.walks[name]={axis,start,end,from,to,before:before.state.ground,reached,returned,lateralError,
      firstFrameMs:before.firstFrameMs,chunks:before.state.chunks,stats:before.stats};
    console.log(name,baseline?'blocked as expected':'crossed both ways');
    await page.close();
  }
  assert.deepEqual(errors,[]);
  await writeFile(`${output}/report.json`,JSON.stringify(report,null,2));
  console.log(JSON.stringify({baseline,walks:report.walks,views:Object.fromEntries(Object.entries(report.views)
    .map(([name,v])=>[name,{firstFrameMs:v.firstFrameMs,stats:v.stats}]))},null,2));
}finally{await browser.close();}
