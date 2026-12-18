import assert from 'node:assert/strict';
import { mkdir, writeFile } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const base = process.env.CHENGDU_PREVIEW_URL ?? 'http://127.0.0.1:5181/';
const output = process.env.CHENGDU_REVIEW_OUTPUT ?? 'outputs/chengdu-review';
const channel = process.env.CHENGDU_BROWSER_CHANNEL;
const browser = await chromium.launch({
  channel,
  args: channel === 'msedge' ? ['--use-angle=d3d11'] : ['--enable-unsafe-swiftshader'],
});
await mkdir(output, { recursive: true });
const reports = {};

try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1 });
  await page.addInitScript(() => {
    window.__chengduGlbAudits = [];
    window.addEventListener('chengdu-glb-audited', (event) => window.__chengduGlbAudits.push(event.detail));
  });
  const errors = [];
  const consoleErrors = [];
  const resources = new Map();
  let assetReports = [];
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('console', (message) => {
    if (message.type() === 'error') consoleErrors.push(message.text());
  });
  page.on('response', async (response) => {
    if (response.ok() && response.url().endsWith('.glb')) {
      const body = await response.body().catch(() => undefined);
      resources.set(response.url(), body?.byteLength ?? Number(response.headers()['content-length'] ?? 0));
    }
  });
  page.on('console', async (message) => {
    if (!message.text().startsWith('[蓉城Online GLB]')) return;
    const payload = await message.args()[1]?.jsonValue().catch(() => undefined);
    if (payload) assetReports.push(payload);
  });
  await page.goto(new URL('?debug=scale', base).href);
  await page.locator('#app[data-city-layout="scale-review"]').waitFor({ timeout: 30_000 });
  const report = JSON.parse(await page.locator('#app').getAttribute('data-scale-report'));
  assert.equal(report.assets.length, 6);
  assert.ok(report.screenRatio >= .10 && report.screenRatio <= .125, report.screenRatio);
  reports.scale = report;
  const scaleImage = await page.screenshot({ path: `${output}/scale.png` });
  assert.ok(scaleImage.byteLength > 20_000, 'Scale sandbox screenshot is empty');

  for (const [file, query, requiredAsset] of [
    ['a-tianfu-baseline', '?review=plaza', 'tianfu.glb'],
    ['b-chunxi-baseline', '?review=chunxi', 'chunxi.glb'],
    ['c-taikoo', '?review=taikoo', 'taikoo-street.glb'],
    ['c-taikoo-dusk', '?review=taikoo&light=dusk', 'taikoo-street.glb'],
  ]) {
    assetReports = [];
    resources.clear();
    const startedAt = Date.now();
    await page.goto(new URL(query, base).href);
    await page.locator('#app[data-city-layout="chengdu-v8"]').waitFor({ timeout: 30_000 });
    const stats = page.locator('.performance-stats').filter({ hasText: /FPS \d+/ });
    await stats.waitFor({ timeout: 30_000 });
    await page.waitForTimeout(1_200);
    assert.equal(await page.locator('.asset-error').count(), 0);
    try {
      await page.waitForFunction((filename) => window.__chengduGlbAudits.some((audit) => audit.url.endsWith(`/${filename}`)),
        requiredAsset, { timeout: 10_000 });
    } catch (error) {
      const audits = await page.evaluate(() => window.__chengduGlbAudits ?? []);
      throw new Error(`${file} did not audit ${requiredAsset}; current document audits: ${audits.map(({url}) => url).join(', ')}`, { cause: error });
    }
    assetReports = await page.evaluate(() => window.__chengduGlbAudits);
    assert.doesNotMatch(await page.locator('.connection-status').textContent(), /存档不可用/,
      `${file} review mode reported unavailable local storage`);
    assert.ok(assetReports.length >= 3, `GLB audit reports: ${assetReports.length}`);
    assert.ok(assetReports.every((report) => report.meshCount > 0 && report.materialSlots > 0), 'GLB audit has no meshes/materials');
    const targetReport = assetReports.find((report) => report.url.endsWith(`/${requiredAsset}`));
    assert.ok(targetReport, `Required chunk ${requiredAsset} has not completed runtime validation`);
    assert.ok(targetReport.meshCount > 0 && targetReport.materialSlots > 0, `${requiredAsset} is empty`);
    assert.deepEqual(targetReport.lodLevels, ['LOD0', 'LOD1', 'LOD2'], `${requiredAsset} is missing a LOD level`);
    for (const report of assetReports.filter((item) => /\/(?:tianfu|shudu|chunxi|taikoo(?:-street)?)\.glb$/.test(item.url))) {
      assert.deepEqual(report.lodLevels, ['LOD0', 'LOD1', 'LOD2'], `${report.url} is missing a LOD level`);
    }
    const startupMs = Date.now() - startedAt;
    if (file.startsWith('c-taikoo')) {
      assert.deepEqual(assetReports.filter((item) => /\/(?:tianfu|shudu|chunxi|taikoo)\.glb$/.test(item.url)), [],
        'Taikoo prototype review must isolate one traced building before street replication');
      assert.ok(targetReport.textureSlots >= 10, 'Taikoo L2 materials do not contain the expected baked textures');
      assert.ok(targetReport.size[0] >= 18 && targetReport.size[0] <= 24, `Taikoo review envelope width ${targetReport.size[0]}m`);
      assert.ok(targetReport.size[1] >= 9 && targetReport.size[1] <= 13, `Taikoo module height ${targetReport.size[1]}m`);
      assert.ok(targetReport.size[2] >= 18 && targetReport.size[2] <= 25, `Taikoo review envelope depth ${targetReport.size[2]}m`);
      assert.ok(resources.has([...resources.keys()].find((url) => url.endsWith('/taikoo-street.glb'))), 'Taikoo L2 GLB request is absent');
      assert.ok(await page.evaluate(() => document.fonts.check(
        '500 27px "Rongcheng Noto Sans SC"', '春熙小食铺南街签收点山岚竹影咖啡拾光艺廊',
      )), 'Chinese sign font did not load before screenshot');
      assert.match(await page.locator('.objective-neighborhood').textContent(), /太古里/);
    }
    const canvas = await page.locator('canvas').first().evaluate((item) => ({ width: item.width, height: item.height }));
    assert.ok(canvas.width > 0 && canvas.height > 0, 'WebGL canvas is blank');
    const runtime = await page.evaluate(() => ({
      heapBytes: performance.memory?.usedJSHeapSize ?? null,
      fontReady: document.fonts.check('500 27px "Rongcheng Noto Sans SC"', '春熙太古里'),
    }));
    const screenshot = await page.screenshot({ path: `${output}/${file}.png` });
    assert.ok(screenshot.byteLength > 100_000, `${file} screenshot is unexpectedly small`);
    reports[file] = {
      hud: await stats.textContent(), startupMs, canvas, runtime, screenshotBytes: screenshot.byteLength,
      glbs: [...resources].map(([url, bytes]) => ({ url, bytes })), assetReports: [...assetReports],
    };
  }
  const mobilePage = await browser.newPage({
    viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, isMobile: true, hasTouch: true,
  });
  await mobilePage.addInitScript(() => {
    window.__chengduGlbAudits = [];
    window.addEventListener('chengdu-glb-audited', (event) => window.__chengduGlbAudits.push(event.detail));
  });
  const mobileErrors = [];
  let mobileAssets = [];
  mobilePage.on('pageerror', (error) => mobileErrors.push(error.message));
  mobilePage.on('console', async (message) => {
    if (!message.text().startsWith('[蓉城Online GLB]')) return;
    const payload = await message.args()[1]?.jsonValue().catch(() => undefined);
    if (payload) mobileAssets.push(payload);
  });
  const mobileStartedAt = Date.now();
  await mobilePage.goto(new URL('?review=taikoo', base).href);
  await mobilePage.locator('#app[data-city-layout="chengdu-v8"]').waitFor({ timeout: 30_000 });
  const mobileStats = mobilePage.locator('.performance-stats').filter({ hasText: /FPS \d+/ });
  await mobileStats.waitFor({ timeout: 30_000 });
  const mobileStartupMs = Date.now() - mobileStartedAt;
  await mobilePage.waitForTimeout(1_200);
  await mobilePage.waitForFunction(() => window.__chengduGlbAudits.some((audit) => audit.url.endsWith('/taikoo-street.glb')),
    undefined, { timeout: 30_000 });
  mobileAssets = await mobilePage.evaluate(() => window.__chengduGlbAudits);
  assert.equal(await mobilePage.locator('.asset-error').count(), 0);
  const mobileTaikoo = mobileAssets.find((report) => report.url.endsWith('/taikoo-street.glb'));
  assert.ok(mobileTaikoo, 'Mobile Taikoo chunk did not finish loading');
  assert.deepEqual(mobileTaikoo.lodLevels, ['LOD0', 'LOD1', 'LOD2']);
  assert.ok(mobileTaikoo.textureSlots >= 10);
  assert.ok(await mobilePage.evaluate(() => document.fonts.check(
    '500 27px "Rongcheng Noto Sans SC"', '春熙小食铺南街签收点山岚竹影咖啡拾光艺廊',
  )), 'Mobile Chinese sign font did not load before screenshot');
  const mobileRuntime = await mobilePage.evaluate(() => ({
    heapBytes: performance.memory?.usedJSHeapSize ?? null,
    fontReady: document.fonts.check('500 27px "Rongcheng Noto Sans SC"', '春熙太古里'),
  }));
  const mobileScreenshot = await mobilePage.screenshot({ path: `${output}/c-taikoo-mobile.png` });
  assert.ok(mobileScreenshot.byteLength > 20_000, 'Mobile Taikoo screenshot is empty');
  reports.mobile = {
    hud: await mobileStats.textContent(), startupMs: mobileStartupMs, runtime: mobileRuntime,
    screenshotBytes: mobileScreenshot.byteLength, assetReports: mobileAssets,
  };
  await mobilePage.close();
  assert.deepEqual(errors, []);
  assert.deepEqual(mobileErrors, []);
  assert.deepEqual(consoleErrors, []);
  await writeFile(`${output}/review.json`, JSON.stringify(reports, null, 2));
} finally {
  await browser.close();
}
