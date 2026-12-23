// Browser re-run for the optional southeast route. It deliberately uses the
// production decoder and the same keyboard/camera controls as the game. With
// pre-r14 assets it prints a skip report instead of pretending the extension
// is playable. Pass --strict to make the missing extension fail CI.
import assert from 'node:assert/strict';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { chromium } from 'playwright-core';
import { decodeV9Navigation } from '../apps/client/src/simulation/v9-navigation.ts';
import { findV9Route, routeLength } from '../apps/client/src/simulation/v9-route.ts';
import { waitForScene } from './v9-scene-ready.mjs';

const root = resolve(import.meta.dirname, '..');
const assets = resolve(root, 'apps/client/public/assets/models/v9');
const args = process.argv.slice(2);
const strict = args.includes('--strict');
const downstreamOnly = args.includes('--downstream');
const output = resolve(root, process.env.CHENGDU_RIVERFRONT_OUTPUT ?? (downstreamOnly
  ? 'outputs/v9-r16/jiuyan-browser' : 'outputs/v9-r14/east-riverfront-ride'));
const base = process.env.CHENGDU_PREVIEW_URL ?? 'http://127.0.0.1:5181/';
const meta = JSON.parse(await readFile(resolve(assets, 'runtime.json'), 'utf8'));
const bytes = await readFile(resolve(assets, 'navigation.bin'));
const binary = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
const nav = decodeV9Navigation(meta, binary);
const point = ([x, z]) => ({ x: x / meta.scale, z: z / meta.scale });
const distance = (a, b) => Math.hypot(a.x - b.x, a.z - b.z);
const wrap = (angle) => Math.atan2(Math.sin(angle), Math.cos(angle));
const heading = (a, b) => Math.atan2(b.x - a.x, a.z - b.z);
const report = { status: 'ready', targets: [], errors: [] };

if (!meta.southeast || !meta.southeastApproaches || (downstreamOnly && !meta.downstreamApproaches?.jiuyanqiao)) {
  report.status = 'skipped';
  report.reason = 'runtime.json has no requested riverfront partition or approaches';
  await mkdir(output, { recursive: true });
  await writeFile(resolve(output, 'report.json'), JSON.stringify(report, null, 2), 'utf8');
  console.log(JSON.stringify(report, null, 2));
  if (strict) process.exitCode = 1;
} else {
  const targets = downstreamOnly ? [['九眼桥', point(meta.downstreamApproaches.jiuyanqiao)]] : [
    ['太古里', point(meta.southeastApproaches.taikoo)],
    ['东门大桥', point(meta.southeastApproaches.dongmen)],
    ['合江亭', point(meta.southeastApproaches.hejiangting)],
  ];
  const channel = process.env.CHENGDU_BROWSER_CHANNEL ?? (process.platform === 'win32' ? 'msedge' : undefined);
  const browser = await chromium.launch({channel,
    args: channel==='msedge' ? ['--use-angle=d3d11'] : ['--enable-unsafe-swiftshader']});
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 } });
  const state = () => page.evaluate(() => JSON.parse(document.querySelector('#app').dataset.runtime));
  const chunkIds = target => Object.entries(meta.chunks).filter(([id,{bounds:[w,n,e,s]}])=>id.startsWith('block-')
    && target.x*meta.scale>=w && target.x*meta.scale<=e && target.z*meta.scale>=n && target.z*meta.scale<=s)
    .map(([id])=>id);
  const capture = async (name) => {
    const image=await page.screenshot({path:resolve(output,`${name}.jpg`),quality:92});
    assert.ok(image.length>25_000,`Screenshot ${name} looks empty`);
  };
  page.on('pageerror', (error) => report.errors.push(error.message));
  page.on('console', (message) => { if (message.type() === 'error') report.errors.push(message.text()); });
  page.on('response', (response) => { if (response.status() >= 400) report.errors.push(response.url()); });

  async function pointCamera(from, to) {
    const current = await state();
    const wanted = heading(from, to);
    const delta = wrap(wanted - current.cameraYaw);
    // Match the verified north-Chunxi control path. Two shorter drags keep
    // the browser camera stable at a turn instead of crossing its clamp.
    for (let part = 0; part < 2; part++) {
      await page.mouse.move(710, 338);
      await page.mouse.down();
      await page.mouse.move(710 + delta / .014, 338, { steps: 4 });
      await page.mouse.up();
    }
    await page.waitForFunction((wantedYaw) => {
      const value = JSON.parse(document.querySelector('#app').dataset.runtime).cameraYaw;
      return Math.abs(Math.atan2(Math.sin(value - wantedYaw), Math.cos(value - wantedYaw))) < .015;
    }, wanted, { timeout: 12_000 });
  }

  async function rideTo(name, target) {
    let current = await state();
    const route = findV9Route(nav, current.position, target);
    assert.ok(route?.length >= 2, `no route to ${name}`);
    const started = Date.now();
    for (let i = 1; i < route.length; i++) {
      const from = { ...current.position };
      const next = route[i];
      await pointCamera(from, next);
      const length=Math.hypot(next.x-from.x,next.z-from.z);
      await page.keyboard.press(length<6 ? '1' : '3');
      await page.keyboard.down('w');
      try {
        await page.waitForFunction(({ to, length }) => {
          const value = JSON.parse(document.querySelector('#app').dataset.runtime);
          return Math.hypot(value.position.x-to.x,value.position.z-to.z)
            < Math.min(.78,Math.max(.24,length*.20)) || value.failed?.length;
        }, { to: next, length }, { timeout: 45_000 });
      } catch (error) {
        throw new Error(`${name} stalled on leg ${i}, runtime ${JSON.stringify(await state())}`,{cause:error});
      } finally { await page.keyboard.up('w'); }
      await page.waitForFunction(() => JSON.parse(document.querySelector('#app').dataset.runtime).speed === 0,
        undefined, { timeout: 8_000 });
      current = await state();
      assert.ok(distance(current.position, next) < 1.4, `${name} missed route leg ${i}`);
      assert.ok(Math.abs(current.height - current.ground) < .18, `${name} left ground at leg ${i}`);
    }
    const chunks=chunkIds(target);
    assert.ok(chunks.length,`${name} has no model chunk at its approach`);
    await waitForScene(page,['ground',...chunks],{output,errors:report.errors,timeout:90_000});
    const end = await state();
    const result = {
      name,
      legs: route.length - 1,
      plannedMetres: routeLength(route),
      remainingMetres: distance(end.position, target),
      elapsedMs: Date.now() - started,
      position: end.position,
      chunks: end.chunks,
      stats: await page.locator('.performance-stats').textContent(),
      heapBytes: await page.evaluate(()=>performance.memory?.usedJSHeapSize ?? null),
    };
    report.targets.push(result);
    await capture(name);
    assert.ok(result.remainingMetres < 1.4, `${name} arrival miss ${result.remainingMetres}`);
  }

  async function selectJiuyan() {
    await page.getByRole('button',{name:'打开 RPhone 导航地图',exact:true}).click();
    await page.locator('.phone-places').getByRole('button',{name:'九眼桥',exact:true}).click();
    await page.locator('.phone-nav-summary[data-status="ready"]').getByText('导航至 · 九眼桥',{exact:true})
      .waitFor({timeout:45_000});
    const line=await page.locator('.route-stroke').getAttribute('points');
    report.rphoneRouteVertices=line?.trim().split(/\s+/).length ?? 0;
    assert.ok(report.rphoneRouteVertices>2,'RPhone is missing its riverfront route line');
    await page.locator('img.phone-v9-map').evaluate(image=>image.decode());
    await capture('rphone-jiuyan');
    await page.getByRole('button',{name:'收起手机',exact:true}).click();
  }

  async function checkDownstreamWater() {
    const water=point([220,194]);
    assert.equal(nav.canStand(water.x,water.z),false,'downstream river must block standing');
    // Aim into the open water from the live bridge position. The rider has to
    // move first, then stop at the edge while the key is still held.
    const start=(await state()).position;
    await pointCamera(start,water);
    await page.keyboard.press('1');
    await page.keyboard.down('w');
    let stopped;
    try {
      const handle=await page.waitForFunction(start=>{
        const value=JSON.parse(document.querySelector('#app').dataset.runtime);
        if (Math.hypot(value.position.x-start.x,value.position.z-start.z)<4 || value.speed!==0) return false;
        return value;
      },start,{timeout:30_000});
      stopped=await handle.jsonValue();
      await page.waitForTimeout(700);
      assert.ok(distance(stopped.position,(await state()).position)<.35,'rider moved after reaching the water boundary');
    } finally { await page.keyboard.up('w'); }
    assert.ok(nav.canStand(stopped.position.x,stopped.position.z),'live rider entered a blocked sample');
    assert.ok(distance(stopped.position,water)>25 && Math.abs(stopped.height-stopped.ground)<.18,
      'rider reached water or fell through the bridge deck');
    report.water={walkable:false,travelledMetres:distance(start,stopped.position),
      remainingMetres:distance(stopped.position,water),deckHeightMetres:stopped.ground};
    await capture('jiuyan-water-edge');
  }

  try {
    await mkdir(output, { recursive: true });
    const spawn = point(downstreamOnly ? meta.southeastApproaches.hejiangting : meta.chunxiApproaches.ifs);
    const saveKey='rongcheng.solo.v1';
    await page.addInitScript(({ position,saveKey }) => {
      if (localStorage.getItem(saveKey)) return;
      localStorage.setItem(saveKey, JSON.stringify({
        layout: 'chengdu-v9', orderCount: 0, balance: 60, order: null, messages: [],
        player: { position, facing: 0, mounted: false, vehicleUpgraded: false },
      }));
    }, { position: spawn,saveKey });
    await page.goto(new URL('?debug=runtime', base).href);
    await waitForScene(page, ['ground'], { output, errors: report.errors, timeout: 90_000 });
    // The game intentionally restores a dismounted save. Mount explicitly so
    // this audit exercises the same V-key path as a player.
    await page.keyboard.press('v');
    await page.waitForFunction(() => JSON.parse(document.querySelector('#app').dataset.runtime).mounted,
      undefined,{timeout:12_000});
    await capture(downstreamOnly?'start-hejiangting':'start-ifs');
    if (downstreamOnly) await selectJiuyan();
    for (const [name, target] of targets) await rideTo(name, target);
    if (downstreamOnly) {
      const target=targets[0][1];
      await page.locator('.driving-nav[data-guidance="arrived"] .drive-copy strong').getByText('已抵达',{exact:true})
        .waitFor({timeout:10_000});
      const arrival=(await state()).position;
      await page.waitForFunction(({saveKey,arrival})=>{
        const p=JSON.parse(localStorage.getItem(saveKey)).player.position;
        return Math.hypot(p.x-arrival.x,p.z-arrival.z)<.01;
      },{saveKey,arrival},{timeout:12_000});
      await page.reload();
      await waitForScene(page,['ground',...chunkIds(target)],{output,errors:report.errors,timeout:90_000});
      const restored=await state();
      report.refreshPositionError=distance(restored.position,arrival);
      assert.ok(report.refreshPositionError<.01 && restored.mounted,'rider did not restore on the bridge');
      assert.doesNotMatch(await page.locator('.connection-status').textContent(),/存档不可用/);
      await capture('jiuyan-after-refresh');
      await checkDownstreamWater();
    }
    assert.deepEqual(report.errors, []);
    console.log(JSON.stringify(report, null, 2));
  } catch (error) {
    report.status = 'failed';
    report.error = error.message;
    console.error(JSON.stringify(report, null, 2));
    process.exitCode = 1;
  } finally {
    await writeFile(resolve(output, 'report.json'), JSON.stringify(report, null, 2), 'utf8');
    await browser.close();
  }
}
