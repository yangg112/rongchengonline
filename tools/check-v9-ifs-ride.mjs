// Optional local Edge ride. Start with an empty browser profile and use keyboard and mouse input only.
import {readFileSync} from 'node:fs';
import {decodeV9Navigation} from '../apps/client/src/simulation/v9-navigation.ts';
import {findV9Route} from '../apps/client/src/simulation/v9-route.ts';
const f='apps/client/public/assets/models/v9/';
const m=JSON.parse(readFileSync(f+'runtime.json'));
const b=readFileSync(f+'navigation.bin');const nav=decodeV9Navigation(m,b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength));
const p=([x,z])=>({x:x/m.scale,z:z/m.scale});
import {chromium} from 'playwright-core';
import {writeFileSync,mkdirSync} from 'node:fs';
import assert from 'node:assert/strict';
const goal=p(m.chunxiApproaches.ifs);
const out=process.env.CHENGDU_RIDE_OUTPUT??'outputs/v9-r11/ride';
mkdirSync(out,{recursive:true});
const browser=await chromium.launch({channel:'msedge',args:['--use-angle=d3d11']});
const page=await browser.newPage({viewport:{width:1440,height:960}});
const state=()=>page.evaluate(()=>JSON.parse(document.querySelector('#app').dataset.runtime));
const snap=async n=>page.screenshot({path:out+'/'+n+'.jpg',quality:91});
const dist=(a,b)=>Math.hypot(a.x-b.x,a.z-b.z);
const report={points:[],errors:[],samples:[],assets:[]};
page.on('pageerror',e=>report.errors.push(e.message));
page.on('console',e=>{if(e.type()==='error')report.errors.push(e.text());});
page.on('response',r=>{if(r.status()>=400) report.errors.push(r.url());if(r.url().endsWith('.glb'))report.assets.push(r.url().split('/').at(-1));});
try {
 await page.goto(new URL('?debug=runtime',process.env.CHENGDU_PREVIEW_URL??'http://127.0.0.1:5181/').href);
 await page.locator('#app[data-runtime]').waitFor();
 await page.keyboard.press('m');
 await page.getByRole('button',{name:'地图',exact:true}).click();
 await page.getByRole('button',{name:'成都国金中心',exact:true}).click();
 await page.locator('.phone-nav-summary[data-status="ready"]').waitFor();
 await snap('start-route');
 await page.keyboard.press('m');
 await page.keyboard.press('v');
 await page.waitForFunction(()=>JSON.parse(document.querySelector('#app').dataset.runtime).mounted);
 const startTime=Date.now();
 report.start=await state();
 let next=findV9Route(nav,report.start.position,goal).slice(1);
 await page.evaluate(()=>{window.checks=[];setInterval(()=>{
   const s=JSON.parse(document.querySelector('#app').dataset.runtime);
   window.checks.push([Date.now(),s.position,s.speed,s.chunks.length,s.glassProbe,
     performance.memory.usedJSHeapSize,document.querySelector('.performance-stats').textContent,
     document.querySelector('.driving-nav').dataset.guidance,s.arrows]);
 },500)});
 for(let j=1;j<=65;j++){
   const entry=await state();
   if(dist(entry.position,goal)<1.25)break;
   // A nearby turn may be essential for clearing a facade. Match the route
   // guide: drop it only if the next segment is still traversable.
   while(next.length>1 && dist(entry.position,next[0])<1.25 && nav.canTraverse(entry.position,next[1]))next.shift();
   if(!next.length||!nav.canTraverse(entry.position,next[0])) next=findV9Route(nav,entry.position,goal)?.slice(1);
   if(!next?.length)throw Error('route unavailable');
   const target=next[0],len=dist(entry.position,target);
   const direction=Math.atan2(target.x-entry.position.x,entry.position.z-target.z);
   const angle=Math.atan2(Math.sin(direction-entry.cameraYaw),Math.cos(direction-entry.cameraYaw));
   await page.mouse.move(710,338);
   await page.mouse.down();
   await page.mouse.move(710+angle/.007,338,{steps:3});
   await page.mouse.up();
   await page.waitForTimeout(1000);
   const reading=await state();
   const offset=Math.atan2(Math.sin(direction-reading.cameraYaw),Math.cos(direction-reading.cameraYaw));
   assert.ok(Math.abs(offset)<.01,'camera error '+offset);
   if(j%2===1)await snap('turn-'+j);
   await page.keyboard.press(len>11?'3':'1');
   await page.keyboard.down('w');
   try {
    await page.waitForFunction(({p,t,len})=>{
     const s=JSON.parse(document.querySelector('#app').dataset.runtime);
     const d=((t.x-s.position.x)*(t.x-p.x)+(t.z-s.position.z)*(t.z-p.z))/len;
     // Replanning at a tight bend can give us a correction shorter than
     // the usual brake margin. Still ride it rather than releasing at t=0.
     return d<Math.min(len*.2,len>11?.57:.24);
    },{p:entry.position,t:target,len},{timeout:Math.max(2500,Math.round(len*65+1850))});
   }catch(e){console.log('recheck',j,e.message.split('\n')[0]);}
   finally { await page.keyboard.up('w');}
   await page.waitForTimeout(170);
   const at=await state();
   report.points.push({j,position:at.position,target,offset,remaining:dist(at.position,goal),chunks:at.chunks});
   console.log(j,at.position,'remaining',Math.round(dist(at.position,goal)),'miss',dist(at.position,target).toFixed(2),at.glassProbe);
   if(dist(at.position,entry.position)<Math.min(.025,len*.5))throw Error('blocked on leg '+j);
 }
 report.duration=(Date.now()-startTime)/1000;
 report.end=await state();
 report.remaining=dist(report.end.position,goal);
 report.samples=await page.evaluate(()=>window.checks);
 assert.ok(report.samples.some(s=>s[2]>0 && s[7]==='ready' && s[8]>0),'Missing road guidance while riding');
 await page.locator('.driving-nav[data-guidance="arrived"]').waitFor({timeout:3000});
 await page.waitForFunction(()=>JSON.parse(document.querySelector('#app').dataset.runtime).arrows===0);
 await snap('arrival');
 assert.ok(report.remaining<1.25 && report.end.mounted && report.end.chunks.includes('chunxi-ifs'));
 assert.ok(!report.end.chunks.includes('tianfu'));
 await page.waitForTimeout(1400);await page.reload();await page.locator('#app[data-runtime]').waitFor();
 await page.waitForTimeout(1200);
 report.after=await state();await snap('after-reload');
 report.restoreError=dist(report.after.position,report.end.position);
 assert.ok(report.restoreError<.1);
 assert.deepEqual(report.errors,[]);
 console.log('ARRIVED',report.duration,report.remaining,report.restoreError);
}finally{
 await snap('last-view').catch(()=>{});
 writeFileSync(out+'/report.json',JSON.stringify(report,null,2));
 await browser.close();
}
