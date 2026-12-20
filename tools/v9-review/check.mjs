import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { writeFile } from 'node:fs/promises';

const url = 'http://127.0.0.1:'+(process.env.V9_PORT || 5199)+'/';
const browser = await chromium.launch({channel:process.env.CHENGDU_BROWSER_CHANNEL || 'msedge'});
try {
  const page = await browser.newPage({viewport:{width:1536,height:960}});
  const manifest=await (await page.request.get(url+'models/manifest.json')).json();
  const out = manifest.detailRevision===2 ? 'outputs/chengdu-v9-detail-r2/' :
    manifest.nearViews ? 'outputs/chengdu-v9-detail/' : 'outputs/chengdu-v9-l1/';
  const errors = [];
  const models = [];
  const statuses = [];
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Performance.enable');
  const heapUsed = async () =>
    (await cdp.send('Performance.getMetrics')).metrics.find(metric=>metric.name==='JSHeapUsedSize').value;
  const motion = async viewport => {
    const runs = await page.evaluate(async ()=>{
      const canvas=document.querySelector('canvas');
      const start=performance.now();
      const first=Number(canvas.dataset.drawCount);
      let frames=0;
      const intervals=[];
      let previous;
      await new Promise(resolve=>{
        const step=now=>{
          if(previous!==undefined) intervals.push(now-previous);
          previous=now;
          if(performance.now()-start>=2400) return resolve();
          canvas.dispatchEvent(new WheelEvent('wheel',{deltaY:frames++%2===0?10:-10,cancelable:true}));
          requestAnimationFrame(step);
        };
        requestAnimationFrame(step);
      });
      const seconds=(performance.now()-start)/1000;
      const rendered=Number(canvas.dataset.drawCount)-first;
      intervals.sort((a,b)=>a-b);
      return {rendered,seconds,drawsPerSecond:rendered/seconds,p95FrameMs:intervals[Math.floor(intervals.length*.95)]};
    });
    assert(runs.rendered>0,'orbit did not redraw');
    return {viewport,...runs,jsHeapUsed:await heapUsed()};
  };
  page.on('console', msg=>{
    if (msg.type()==='error') errors.push(msg.text());
    if (msg.text().startsWith('[v9]')) models.push(msg.text());
  });
  page.on('pageerror',e=>errors.push(e.message));
  page.on('response',r=>{if (!r.ok()) errors.push([r.url(),r.status()]);});
  await page.goto(url+'?perf=1'+(process.env.V9_TEST_VIEW ? '#'+process.env.V9_TEST_VIEW : ''));
  for(const path of await page.locator('footer a[href^="/"]').evaluateAll(links=>links.map(a=>a.href))) {
    const response = await page.request.head(path);
    assert.equal(response.status(),200,path);
    assert.match(response.headers()['content-type'], /^image\//);
  }
  const canvas = page.locator('canvas');
  await page.waitForFunction(()=>document.querySelector('canvas').dataset.chunks || document.querySelector('output').dataset.failed,null,{timeout:60000})
    .catch(async error=>{console.log(errors,await page.locator('output').textContent());throw error;});
  assert.equal(await canvas.getAttribute('data-chunks'),'7',JSON.stringify(errors));
  assert.equal(models.length,7);
  const readyMs = await page.evaluate(()=>performance.now());
  const requested = process.env.V9_TEST_VIEW;
  if (requested) assert.equal(await page.locator('button[data-near="'+requested+'"]').getAttribute('aria-current'),'true');
  const textures=Number(await canvas.getAttribute('data-textures'));
  if(manifest.nearViews) assert(textures>=40,'missing texture groups '+textures);
  const buttons = page.locator('nav button');
  const shot = async name=>{
    await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
    const img = await page.screenshot({path:out+'web-'+name+'.png'});
    assert(img.byteLength>50000);
    statuses.push([name,img.byteLength,await canvas.getAttribute('data-draw-calls')]);
  };
  for (const [index,name] of ['overview','tianfu','museum','stadium','kuanzhai','park','city'].entries()){
    await buttons.nth(index).click();
    await shot(name);
    if(name==='museum') {
      await canvas.click();
      await page.waitForFunction(()=>document.querySelector('aside').textContent.includes('23 m'),null,{timeout:4000})
        .catch(async e=>{console.log(await page.locator('aside').innerText(),errors);throw e;});
      await shot('height');
    }
  }
  if(manifest.nearViews){
    for(const name of Object.keys(manifest.nearViews)){
      await page.locator('button[data-near="'+name+'"]').click();
      await shot(name);
    }
  }
  await buttons.nth(4).click();
  await page.mouse.move(620,470);
  await page.mouse.down();
  await page.mouse.move(760,530,{steps:6});
  await page.mouse.up();
  await page.mouse.wheel(0,-150);
  await shot('orbit');
  if(manifest.detailRevision===2) await page.locator('button[data-near="lane"]').click();
  const desktopMotion=await motion('1536x960');
  await page.setViewportSize({width:390,height:844});
  await buttons.nth(5).click();
  await shot('mobile');
  if(manifest.nearViews){
    await page.locator('button[data-near="lane"]').click();
    await shot('mobile-lane');
  }
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  const mobileViewportMotion=await motion('390x844');
  for (const path of ['orthographic-private.sat.jpg','references/private/v8-traces.private.json','data/raw/bbbike/chengdu-core.osm.pbf']){
    assert.equal((await page.request.get(url+path)).status(),404);
  }
  const renderer = await page.evaluate(()=>{
    const gl=document.querySelector('canvas').getContext('webgl2');
    const info=gl.getExtension('WEBGL_debug_renderer_info');
    return gl.getParameter(info?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER);
  });
  const measurements={renderer,readyMs,motionMethod:'GPU-synchronized draws during scripted zoom',
    desktopMotion,mobileViewportMotion};
  console.log({models,statuses,errors,measurements});
  assert.deepEqual(errors,[]);
  await writeFile(out+'browser-review.json',JSON.stringify({models,statuses,errors,textures,measurements},null,2));
} finally {
  await browser.close();
}
