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
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const errors = [];
  const resources = new Set();
  let assetReports = [];
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('response', (response) => {
    if (response.ok() && response.url().endsWith('.glb')) resources.add(response.url());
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
  await page.screenshot({ path: `${output}/scale.png` });

  for (const [file, query] of [
    ['a-tianfu-baseline', '?review=plaza'],
    ['b-chunxi-baseline', '?review=chunxi'],
    ['c-taikoo', '?review=taikoo'],
    ['c-taikoo-dusk', '?review=taikoo&light=dusk'],
  ]) {
    assetReports = [];
    resources.clear();
    await page.goto(new URL(query, base).href);
    await page.locator('#app[data-city-layout="chengdu-v8"]').waitFor({ timeout: 30_000 });
    const stats = page.locator('.performance-stats').filter({ hasText: /FPS \d+/ });
    await stats.waitFor({ timeout: 30_000 });
    assert.equal(await page.locator('.asset-error').count(), 0);
    assert.ok(assetReports.length >= 3, `GLB audit reports: ${assetReports.length}`);
    assert.ok(assetReports.every((report) => report.meshCount > 0 && report.materialSlots > 0), 'GLB audit has no meshes/materials');
    for (const report of assetReports.filter((item) => /\/(?:tianfu|shudu|chunxi|taikoo(?:-street)?)\.glb$/.test(item.url))) {
      assert.deepEqual(report.lodLevels, ['LOD0', 'LOD1', 'LOD2'], `${report.url} is missing a LOD level`);
    }
    if (file.startsWith('c-taikoo')) {
      const requests = [...resources];
      assert.ok(requests.some((url) => url.endsWith('/taikoo-street.glb')), requests.join(', '));
      assert.match(await page.locator('.objective-neighborhood').textContent(), /太古里/);
    }
    reports[file] = { hud: await stats.textContent(), glbs: [...resources], assetReports: [...assetReports] };
    await page.screenshot({ path: `${output}/${file}.png` });
  }
  assert.deepEqual(errors, []);
  await writeFile(`${output}/review.json`, JSON.stringify(reports, null, 2));
} finally {
  await browser.close();
}
