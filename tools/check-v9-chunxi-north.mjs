// Capture the north approach and exercise continuous desktop movement on the exported mesh.
import assert from 'node:assert/strict';
import {mkdir, readFile, writeFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {chromium} from 'playwright-core';
import {waitForScene} from './v9-scene-ready.mjs';
import {decodeV9Navigation} from '../apps/client/src/simulation/v9-navigation.ts';
import {findV9Route, routeLength} from '../apps/client/src/simulation/v9-route.ts';

const assets='apps/client/public/assets/models/v9';
const meta=JSON.parse(await readFile(resolve(assets,'runtime.json'),'utf8'));
const bytes=await readFile(resolve(assets,'navigation.bin'));
const nav=decodeV9Navigation(meta,bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength));
const point=([x,z])=>({x:x/meta.scale,z:z/meta.scale});
const distance=(a,b)=>Math.hypot(a.x-b.x,a.z-b.z);
const heading=(a,b)=>Math.atan2(b.x-a.x,a.z-b.z);
const wrap=angle=>Math.atan2(Math.sin(angle),Math.cos(angle));
const before=process.argv.includes('--before');
const output=process.env.CHENGDU_NORTH_OUTPUT??(before?'outputs/v9-r13/before':'outputs/v9-r13/review');
const base=process.env.CHENGDU_PREVIEW_URL??'http://127.0.0.1:5181/';
const views=[
  {name:'north-street', position:[127.6,2.16], target:[123.01,10.73], chunks:['block-5-2'], tilt:159},
  {name:'north-side-lane', position:[113.8,2.99], target:[117.56,-4.06], chunks:['block-4-2'], tilt:162},
];
const start=point(views[0].position), end=point(meta.chunxiApproaches.street);
const route=findV9Route(nav,start,end);
assert.ok(route?.length>=2 && route.slice(1).every((p,i)=>nav.canTraverse(route[i],p)),
  'North Chunxi must connect to the southern walking street');

await mkdir(output,{recursive:true});
const channel=process.env.CHENGDU_BROWSER_CHANNEL??(process.platform==='win32' && process.env.CI!=='true'?'msedge':undefined);
const software=process.env.CI==='true' && !channel;
const viewport=software?{width:768,height:640}:{width:1440,height:960};
const timeout=software?180_000:45_000;
const browser=await chromium.launch({channel,args:channel==='msedge'?['--use-angle=d3d11']:['--enable-unsafe-swiftshader']});
const errors=[], report={views:{}, walkway:{plannedMetres:routeLength(route), waypoints:[]}, errors};
const state=page=>page.evaluate(()=>JSON.parse(document.querySelector('#app').dataset.runtime));

async function drag(page,dx,dy) {
  const x=viewport.width/2, y=250;
  await page.mouse.move(x,y);
  await page.mouse.down();
  await page.mouse.move(x+dx,y+dy,{steps:4});
  await page.mouse.up();
}

async function walkTo(page,target) {
  for (let j=0;j<22;j++) {
    const current=await state(page);
    if (distance(current.position,target)<.48) return;
    const next=findV9Route(nav,current.position,target)?.[1];
    assert.ok(next && nav.canTraverse(current.position,next),'Current position has no clear next leg');
    const yaw=heading(current.position,next), angle=wrap(yaw-current.cameraYaw);
    for (let part=0;part<2;part++) await drag(page,angle/.014,0);
    await page.waitForFunction(yaw=>{
      const delta=JSON.parse(document.querySelector('#app').dataset.runtime).cameraYaw-yaw;
      return Math.abs(Math.atan2(Math.sin(delta),Math.cos(delta)))<.007;
    },yaw,{timeout});
    const length=distance(current.position,next);
    await page.keyboard.down('w');
    try {
      await page.waitForFunction(({a,b,length})=>{
        const s=JSON.parse(document.querySelector('#app').dataset.runtime);
        const remaining=((b.x-s.position.x)*(b.x-a.x)+(b.z-s.position.z)*(b.z-a.z))/length;
        return !s.airborne && !s.mounted && remaining<Math.min(.24,length*.22);
      },{a:current.position,b:next,length},{timeout});
    } finally {await page.keyboard.up('w');}
    await page.waitForFunction(()=>JSON.parse(document.querySelector('#app').dataset.runtime).speed===0);
    const arrived=await state(page);
    assert.ok(distance(arrived.position,next)<1,'Player drifted off the sampled path');
    assert.ok(Math.abs(arrived.ground-arrived.height)<.10,'Player did not stay seated on the street');
    report.walkway.waypoints.push({position:arrived.position, ground:arrived.ground});
  }
  throw Error('Too many legs to reach the southern street');
}

try {
  for (const view of views) {
    const position=point(view.position);
    const yaw=heading(position,point(view.target));
    const page=await browser.newPage({viewport});
    page.on('pageerror',e=>errors.push(e.message));
    page.on('console',message=>{if(message.type()==='error')errors.push(message.text());});
    page.on('response',response=>{if(response.status()>=400)errors.push(response.url());});
    await page.addInitScript(({position,yaw})=>{
      localStorage.setItem('rongcheng.solo.v1',JSON.stringify({
        layout:'chengdu-v9',orderCount:0,balance:60,order:null,messages:[],
        player:{position,facing:Math.PI-yaw,mounted:false,vehicleUpgraded:false},
      }));
    },{position,yaw});
    await page.goto(new URL('?debug=runtime',base).href);
    await waitForScene(page,['ground',...view.chunks],{output,errors,timeout});
    const current=await state(page);
    assert.ok(distance(current.position,position)<.09,'Fixed view save restored to the wrong point');
    const loaded=await page.evaluate(ids=>Object.fromEntries(performance.getEntriesByType('resource')
      .flatMap(entry=>{
        const id=entry.name.split('/').at(-1)?.replace(/\.glb$/,'');
        return entry.name.endsWith('.glb') && ids.includes(id)?[[id,entry.decodedBodySize]]:[];
      })),['ground',...view.chunks]);
    for (const id of ['ground',...view.chunks]) {
      assert.ok(loaded[id]>0,'The fixed view did not fetch '+id);
      if (!before) assert.equal(loaded[id],meta.chunks[id].bytes,'Wrong build for '+id);
    }
    await drag(page,0,view.tilt);
    await page.waitForFunction(want=>Math.abs(JSON.parse(document.querySelector('#app').dataset.runtime).cameraTilt-want)<.002,
      view.tilt*.004,{timeout});
    const stats=page.locator('.performance-stats');
    await stats.filter({hasText:/^FPS \d+/}).waitFor({state:'attached',timeout});
    const samples=[];
    for(let i=0;i<3;i++){
      if(i) await page.waitForTimeout(650);
      samples.push(await stats.textContent());
    }
    const shot=await page.screenshot({path:resolve(output,view.name+'.jpg'),quality:92,timeout});
    assert.ok(shot.length>25_000,'Fixed view looks empty');
    report.views[view.name]={loaded,samples,...await page.evaluate(()=>{
      const first=performance.getEntriesByName('chengdu-first-frame')[0].startTime;
      return {firstFrameMs:first,bytesBeforeFirstFrame:performance.getEntriesByType('resource')
        .filter(e=>e.responseEnd<=first).reduce((a,e)=>a+e.transferSize,0),
      jsHeapBytes:performance.memory?.usedJSHeapSize};
    })};
    if (!before && view.name==='north-street') {
      const started=Date.now();
      await walkTo(page,end);
      await waitForScene(page,['ground','chunxi-ifs'],{output,errors,timeout});
      const arrived=await state(page);
      report.walkway.missMetres=distance(arrived.position,end);
      report.walkway.elapsedMs=Date.now()-started;
      await page.screenshot({path:resolve(output,'north-to-south.jpg'),quality:92,timeout});
    }
    await page.close();
  }
  assert.deepEqual(errors,[]);
} finally {
  await writeFile(resolve(output,'report.json'),JSON.stringify(report,null,2));
  await browser.close();
}
