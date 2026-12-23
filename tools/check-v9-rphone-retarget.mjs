import assert from 'node:assert/strict';
import { mkdir, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { chromium } from 'playwright-core';
import { waitForScene } from './v9-scene-ready.mjs';

const output=resolve(process.env.CHENGDU_RETARGET_OUTPUT ?? 'outputs/chengdu-review/v9-rphone-retarget');
const base=process.env.CHENGDU_PREVIEW_URL ?? 'http://127.0.0.1:5181/';
const channel=process.env.CHENGDU_BROWSER_CHANNEL ?? (process.platform==='win32'?'msedge':undefined);
const browser=await chromium.launch({channel,args:channel==='msedge'?['--use-angle=d3d11']:['--enable-unsafe-swiftshader']});
await mkdir(output,{recursive:true});
const page=await browser.newPage({viewport:channel==='msedge'?{width:1440,height:960}:{width:960,height:720}});
const errors=[];
page.on('pageerror',error=>errors.push(error.message));
page.on('console',message=>{ if (message.type()==='error') errors.push(message.text()); });
const report={status:'failed',errors};
try {
  // Hold the first real worker request long enough to queue two actual RPhone
  // selections. After release the unmodified worker computes both routes.
  await page.addInitScript(()=>{
    const original=Worker.prototype.postMessage;
    window.routeWorkerAudit={sent:[],release:null};
    Worker.prototype.postMessage=function(message,...transfer) {
      if (!message?.start || !message.goal) return original.call(this,message,...transfer);
      const log=window.routeWorkerAudit;
      log.sent.push(message.goal.name);
      if (log.sent.length===1) {
        log.release=()=>original.call(this,message,...transfer);
        return;
      }
      return original.call(this,message,...transfer);
    };
  });
  await page.goto(new URL('?debug=runtime',base).href);
  await waitForScene(page,['ground','tianfu'],{output,errors,timeout:90_000});
  await page.getByRole('button',{name:'打开 RPhone 导航地图',exact:true}).click();
  const places=page.locator('.phone-places'), summary=page.locator('.phone-nav-summary');
  for (const name of ['太古里','东门大桥','合江亭']) {
    await places.getByRole('button',{name,exact:true}).click();
    await summary.getByText('导航至 · '+name,{exact:true}).waitFor();
    assert.equal(await summary.getAttribute('data-status'),'searching');
  }
  assert.deepEqual(await page.evaluate(()=>window.routeWorkerAudit.sent),['太古里']);
  const started=performance.now();
  await page.evaluate(()=>window.routeWorkerAudit.release());
  await page.locator('.phone-nav-summary[data-status=ready]').getByText('导航至 · 合江亭',{exact:true})
    .waitFor({timeout:45_000});
  report.readyMs=Math.round(performance.now()-started);
  report.dispatched=await page.evaluate(()=>window.routeWorkerAudit.sent);
  assert.deepEqual(report.dispatched,['太古里','合江亭']);
  report.routeVertices=(await page.locator('.route-stroke').getAttribute('points')).split(' ').length;
  assert.ok(report.routeVertices>2,'cross-district route is missing from the map');
  await page.screenshot({path:resolve(output,'hejiang-route.jpg'),quality:91});
  await summary.getByRole('button',{name:'结束导航',exact:true}).click();
  await page.locator('.phone-nav-summary[data-status=idle]').getByText('探索成都核心街区',{exact:true}).waitFor();
  assert.deepEqual(errors,[]);
  report.status='passed';
} catch (error) {
  report.error=error.message;
  throw error;
} finally {
  await writeFile(resolve(output,'report.json'),JSON.stringify(report,null,2));
  console.log(JSON.stringify(report,null,2));
  await browser.close();
}
