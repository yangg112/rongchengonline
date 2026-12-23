// Exercise the same decoded nav and worker route planner used by the browser.
import assert from 'node:assert/strict';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { chromium } from 'playwright-core';
import { waitForScene } from './v9-scene-ready.mjs';
import { decodeV9Navigation, districtForV9, v9StreetLandmarks } from '../apps/client/src/simulation/v9-navigation.ts';
import { findV9Route, routeLength } from '../apps/client/src/simulation/v9-route.ts';

const args=process.argv.slice(2);
const assets=resolve(args.find(a=>!a.startsWith('--'))??'apps/client/public/assets/models/v9');
const base=process.env.CHENGDU_PREVIEW_URL ?? 'http://127.0.0.1:5181/';
const output=process.env.CHENGDU_EAST_OUTPUT ?? 'outputs/v9-r10/runtime';
const meta=JSON.parse(await readFile(resolve(assets,'runtime.json'),'utf8'));
const bytes=await readFile(resolve(assets,'navigation.bin'));
const binary=bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength);
const nav=decodeV9Navigation(meta,binary);
const {scale,bounds,chunxiApproaches,museumApproach=[-17.8,4.9]}=meta;
const point=([x,z])=>({x:x/scale,z:z/scale});
assert.ok(bounds[2]>=168 && bounds[3]>=48,'Playable extent is truncated before Chunxi Road');
assert.ok(chunxiApproaches?.street && chunxiApproaches.ifs,'Missing Chunxi and IFS entrances');
assert.ok(meta.chunks['chunxi-ifs']?.triangles>0,'Missing IFS chunk geometry');
const stops=[
  ['成都博物馆',museumApproach],
  ...v9StreetLandmarks(meta).map(({name,coordinate})=>[name,coordinate]),
];
const from=point(meta.start);
const report={bounds,cells:meta.columns*meta.rows+meta.entry.columns*meta.entry.rows,routes:{},browser:{}};
for (const [name,approach] of stops) {
  const destination=point(approach);
  assert.ok(nav.canStand(destination.x,destination.z),`${name} entrance is blocked`);
  const then=performance.now();
  const route=findV9Route(nav,from,destination);
  assert.ok(route?.length>=2,`No path from Tianfu Square to ${name}`);
  assert.ok(route.slice(1).every((p,i)=>nav.canTraverse(route[i],p)),`A leg crosses a barrier: ${name}`);
  assert.deepEqual(route.at(-1),destination);
  assert.equal(districtForV9(destination.x,destination.z,scale).name,name);
  report.routes[name]={approach,destination,metres:Math.round(routeLength(route)),legs:route.length-1,
    height:nav.groundHeight(destination.x,destination.z),ms:Math.round(performance.now()-then)};
}
const bridgeFrom=point([-15.75,12.55]),bridgeTo=point([-15.75,19.39]);
const stairFrom=point([-17.8,4.90]),stairTo=point([-18.87,4.90]);
const street=point(chunxiApproaches.street),ifsEntry=point(chunxiApproaches.ifs);
assert.ok(nav.canTraverse(street,ifsEntry) && nav.canTraverse(ifsEntry,street),
  'The Chunxi sidewalk does not connect to the IFS forecourt');
for (const [name,start,end] of [['bridge',bridgeFrom,bridgeTo],['museum steps',stairFrom,stairTo]]) {
  for (const [a,b] of [[start,end],[end,start]]) {
    assert.ok(nav.canTraverse(a,b),name+' blocks the underlying passage');
    const position={...a};
    nav.move(position,b.x-a.x,b.z-a.z);
    assert.ok(Math.hypot(position.x-b.x,position.z-b.z)<.05,'Movement stopped at the '+name);
  }
}
assert.ok(nav.groundHeight(stairTo.x,stairTo.z)-nav.groundHeight(stairFrom.x,stairFrom.z)>1.4,'Museum steps are level in the nav');
assert.ok(!nav.canTraverse(stairTo,point([-19.22,4.90])),'Museum doors must block pedestrians');
// Probe the decoded runtime grid independently of the Blender ray casts.
// The IFS shop line faces southwest, from the north corner towards the lobby.
const span=Math.hypot(9.35,14.65);
const local=(u,d)=>point([144.9+(-9.35*u+14.65*d)/span,15.79+(14.65*u+9.35*d)/span]);
for (const [u,d] of [[2.8,-.12],[6.8,-.12],[9.5,-.12],[11.8,-.12],[14.6,-.12],
  [15.916,-.411],[18.231,-.411],[19.79,-.411],[21.97,-.411]]) {
  const edge=local(u,d),outside=local(u,-.75);
  assert.ok(nav.canStand(outside.x,outside.z),'Blocked IFS shop approach at '+u);
  assert.ok(!nav.canStand(edge.x,edge.z),'Missing IFS wall or pillar at '+u);
}
for (const u of [16.5,16.9]) {
  const start=local(u,-1.6),top=local(u,-.06);
  assert.ok(nav.canTraverse(start,top) && nav.canTraverse(top,start),'IFS stairs blocked at '+u);
  assert.ok(nav.groundHeight(top.x,top.z)-nav.groundHeight(start.x,start.z)>4);
}
report.forecourt={solidShops:5,solidColumns:4,connectedFlights:2};
console.log(JSON.stringify({bounds,cells:report.cells,routes:report.routes,bridge:'both ways',stairs:'both ways'},null,2));

if (!args.includes('--offline')) {
  await mkdir(output,{recursive:true});
  const softwareCI=process.env.CI==='true' && !process.env.CHENGDU_BROWSER_CHANNEL;
  const channel=process.env.CHENGDU_BROWSER_CHANNEL ?? (softwareCI?undefined:'msedge');
  const browser=await chromium.launch({channel,args:channel==='msedge'?['--use-angle=d3d11']:['--enable-unsafe-swiftshader']});
  const viewport=softwareCI?{width:768,height:640}:{width:1440,height:960};
  const sceneTimeout=softwareCI?180_000:90_000;
  const errors=[];
  const url=new URL('?debug=runtime',base).href;
  const state=page=>page.evaluate(()=>JSON.parse(document.querySelector('#app').dataset.runtime));
  async function open(position, yaw=0, required=[]) {
    const page=await browser.newPage({viewport});
    if (softwareCI) page.setDefaultTimeout(sceneTimeout);
    page.on('pageerror',error=>errors.push(error.message));
    page.on('console',message=>{if(message.type()==='error') errors.push(message.text());});
    page.on('response',response=>{if(response.status()>=400) errors.push(response.url());});
    if (position) await page.addInitScript(({position,yaw})=>{
      localStorage.setItem('rongcheng.solo.v1',JSON.stringify({
        layout:'chengdu-v9',orderCount:0,balance:60,order:null,messages:[],
        player:{position,facing:Math.PI-yaw,mounted:false,vehicleUpgraded:false},
      }));
    },{position,yaw});
    await page.goto(url);
    await waitForScene(page,['ground',...required],{output,errors,timeout:sceneTimeout});
    if (position) {
      const current=await state(page);
      assert.ok(Math.hypot(current.position.x-position.x,current.position.z-position.z)<.1,'The saved position did not restore');
    }
    return page;
  }
  // HUD samples are bounded by the game's simulation step. Measure browser
  // callback intervals independently on a loaded view, without screenshots.
  async function framePacing(page) {
    return page.evaluate(()=>new Promise(resolve=>{
      const intervals=[];
      let start,previous;
      const measure=time=>{
        if (start===undefined) start=time;
        else intervals.push(time-previous);
        previous=time;
        if (time-start<5000) return requestAnimationFrame(measure);
        intervals.sort((a,b)=>a-b);
        resolve({durationMs:time-start,frames:intervals.length,
          fps:1000*intervals.length/(time-start),p95Ms:intervals[Math.ceil(intervals.length*.95)-1],
          worstMs:intervals.at(-1),over33ms:intervals.filter(ms=>ms>33.4).length});
      };
      requestAnimationFrame(measure);
    }));
  }
  async function capture(page,name) {
    await page.waitForFunction(()=>/^FPS \d+/.test(document.querySelector('.performance-stats')?.textContent??''),undefined,{timeout:90_000});
    const samples=[];
    for (let i=0;i<3;i++) {
      if (i) await page.waitForTimeout(550);
      samples.push(await page.locator('.performance-stats').textContent());
    }
    const frames=args.includes('--frames') && ['chunxi-shops','chunxi-pedestrian','chunxi-corner'].includes(name)
      ? await framePacing(page) : undefined;
    const image=await page.screenshot({path:resolve(output,`${name}.jpg`),quality:92});
    assert.ok(image.length>25_000,`Screenshot ${name} looks empty`);
    return {
      frameMs:await page.evaluate(()=>Math.round(performance.getEntriesByName('chengdu-first-frame')[0].startTime)),
      firstFrameBytes:await page.evaluate(()=>{
        const first=performance.getEntriesByName('chengdu-first-frame')[0].startTime;
        return performance.getEntriesByType('resource').filter(r=>r.responseEnd<=first)
          .reduce((total,r)=>total+r.transferSize,0);
      }),
      samples,stats:samples.at(-1),frames,
      heapBytes:await page.evaluate(()=>performance.memory?.usedJSHeapSize),
      ...(await state(page)),
    };
  }
  async function tilt(page,drag) {
    const x=viewport.width/2;
    await page.mouse.move(x,310);
    await page.mouse.down();
    await page.mouse.move(x,310+drag,{steps:8});
    await page.mouse.up();
    await page.waitForFunction(target=>Math.abs(JSON.parse(document.querySelector('#app').dataset.runtime).cameraTilt-target)<.002,drag*.004);
  }
  const lookAt=(from,to)=>Math.atan2(to.x-from.x,from.z-to.z);
  async function walk(page,start,end,axis,key='w') {
    // A software frame advances the walk by at most 0.58 m. Check progress
    // every ~10 m so longer crossings don't time out or mask a stuck avatar.
    const legs=softwareCI?Math.ceil(Math.hypot(end.x-start.x,end.z-start.z)/10):1;
    await page.keyboard.down(key);
    try {
      for (let i=1;i<=legs;i++) {
        const target=start[axis]+(end[axis]-start[axis])*i/legs;
        await page.waitForFunction(({start,target,axis})=>{
          const {position,airborne,mounted}=JSON.parse(document.querySelector('#app').dataset.runtime);
          return !airborne && !mounted && Math.sign(target-start)*(position[axis]-target)>=-.15;
        },{start:start[axis],target,axis},{timeout:sceneTimeout});
      }
    } finally { await page.keyboard.up(key); }
  }
  try {
    const page=await open(undefined,0,['tianfu']);
    const displayedMeta=await (await page.request.get(new URL('assets/models/v9/runtime.json',base).href)).json();
    assert.deepEqual(displayedMeta,meta,'The browser is serving a different runtime');
    assert.ok(!(await state(page)).chunks.includes('chunxi-ifs'),'IFS should stream in away from spawn');
    assert.equal((await state(page)).glassProbe,undefined,'Local glass probes must stay off the spawn path');
    await page.keyboard.press('m');
    await page.getByRole('button',{name:'地图',exact:true}).click();
    for (const [name,coordinate] of stops) {
      await page.getByRole('button',{name,exact:true}).click();
      const summary=page.locator('.phone-nav-summary[data-status="ready"]');
      await summary.getByText('导航至 · '+name,{exact:true}).waitFor({timeout:90_000});
      const line=await page.locator('.route-stroke').getAttribute('points');
      assert.deepEqual(line.trim().split(' ').at(-1).split(',').map(Number),
        coordinate.map(value=>Number((value/scale).toFixed(2))));
    }
    report.browser.rphone=await capture(page,'ifs-rphone');
    await page.close();

    const bridge=await open(bridgeFrom,Math.PI,['block-2-2']);
    await walk(bridge,bridgeFrom,bridgeTo,'z');
    report.browser.bridge=await capture(bridge,'museum-underpass');
    assert.equal(report.browser.bridge.airborne,false);
    await walk(bridge,bridgeTo,bridgeFrom,'z','s');
    await bridge.close();

    const museumView=await open(stairFrom,-Math.PI/2,['block-2-2']);
    await museumView.locator('.objective-neighborhood').getByText('成都 · 成都博物馆',{exact:true}).waitFor();
    report.browser.museum=await capture(museumView,'museum-entry');
    await walk(museumView,stairFrom,stairTo,'x');
    report.browser.museumLanding=await capture(museumView,'museum-landing');
    assert.ok(report.browser.museumLanding.ground-report.browser.museum.ground>1.4);
    await walk(museumView,stairTo,stairFrom,'x','s');
    assert.ok(Math.abs((await state(museumView)).ground-report.browser.museum.ground)<.03);
    await museumView.close();

    for (const [name,position,target,drag,chunk] of [
      ['museum-facade',[-9.75,11.4],[-18.9,3.8],185,'block-2-2'],
      ['museum-neighbors',[-9.75,11.4],[-16.9,15.8],235,'block-2-2'],
      ['ifs-facade',[131.91,26.49],[138.5,26.5],227,'chunxi-ifs'],
      ['ifs-approach',[128.25,24.75],[137.44,26],229,'chunxi-ifs'],
      ['chunxi-corner',[131.91,26.49],[129.6,22.91],194,'chunxi-ifs'],
      ['chunxi-shops',[121.7,20.79],[122.33,22.12],116,'chunxi-ifs'],
      ...(args.includes('--shops')?[
        ['chunxi-west',[129.12,24.97],[118.35,18.89],184,'chunxi-ifs'],
        ['chunxi-window',[125.27,22.8],[128.12,25.47],151,'chunxi-ifs'],
        ['chunxi-gallery',[126.18,23.31],[125.15,20.95],198,'chunxi-ifs'],
        ['chunxi-lane',[119.79,19.70],[132.85,27.09],190,'chunxi-ifs'],
      ]:[]),
    ]) {
      const view=await open(point(position),lookAt(point(position),point(target)),[chunk]);
      await tilt(view,drag);
      report.browser[name]=await capture(view,name);
      await view.close();
    }
    const ifs=await open(ifsEntry,lookAt(ifsEntry,point([139,26])),['chunxi-ifs']);
    await ifs.locator('.objective-neighborhood').getByText('成都 · 成都国金中心',{exact:true}).waitFor();
    const delivered=await ifs.evaluate(()=>performance.getEntriesByType('resource')
      .find(e=>e.name.endsWith('/chunxi-ifs.glb'))?.decodedBodySize);
    assert.equal(delivered,meta.chunks['chunxi-ifs'].bytes,'IFS GLB was not fetched in the east district');
    await tilt(ifs,231);
    report.browser.ifs=await capture(ifs,'ifs-street');
    await ifs.close();
    const streetToIfs=await open(street,lookAt(street,ifsEntry),['block-5-2','chunxi-ifs']);
    await streetToIfs.locator('.objective-neighborhood').getByText('成都 · 春熙路',{exact:true}).waitFor();
    await tilt(streetToIfs,170);
    report.browser.chunxi=await capture(streetToIfs,'chunxi-pedestrian');
    await walk(streetToIfs,street,ifsEntry,'x');
    const arrival=(await state(streetToIfs)).position;
    assert.ok(Math.hypot(arrival.x-ifsEntry.x,arrival.z-ifsEntry.z)<1,'Missed the IFS entrance');
    await streetToIfs.locator('.objective-neighborhood').getByText('成都 · 成都国金中心',{exact:true}).waitFor();
    report.browser.streetToIfs=await capture(streetToIfs,'chunxi-ifs-walk');
    await streetToIfs.close();
    assert.deepEqual(errors,[]);
  } finally {
    await writeFile(resolve(output,'report.json'),JSON.stringify({...report,errors},null,2));
    await browser.close();
  }
}
