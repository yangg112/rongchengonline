import assert from 'node:assert/strict';
import { mkdir, writeFile } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const base = process.env.CHENGDU_PREVIEW_URL ?? 'http://127.0.0.1:5181/';
const output = process.env.CHENGDU_REVIEW_OUTPUT ?? 'outputs/geo-2026/runtime';
const channel = process.env.CHENGDU_BROWSER_CHANNEL ?? 'msedge';
await mkdir(output, { recursive: true });
const browser = await chromium.launch({ channel, args: ['--use-angle=d3d11'] });
const report = {};

try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1.25 });
  await page.addInitScript(() => {
    window.__chengduGlbAudits = [];
    window.addEventListener('chengdu-glb-audited', (event) => window.__chengduGlbAudits.push(event.detail));
  });
  const errors = [];
  const consoleErrors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('console', (message) => {
    if (message.type() === 'error') consoleErrors.push(message.text());
  });

  const reviews = [
    ['taikoo', '太古里', 'taikoo', 'taikoo-street.glb'],
    ['chunxi', '春熙路', 'chunxi', 'chunxi.glb'],
    ['tianfu', '天府广场', 'plaza', 'tianfu.glb'],
  ];
  for (const [id, title, query, asset] of reviews) {
    await page.goto(new URL(`?review=${query}`, base).href);
    await page.locator('#app[data-city-layout="chengdu-v8"]').waitFor({ timeout: 30_000 });
    await page.locator('.performance-stats').filter({ hasText: /FPS \d+/ }).waitFor({ timeout: 30_000 });
    await page.waitForFunction((filename) => window.__chengduGlbAudits.some((item) => item.url.endsWith(`/${filename}`)),
      asset, { timeout: 30_000 });
    // Let the fixed scene reach a stable render interval before recording
    // performance. page.screenshot() blocks RAF briefly, so sample FPS first.
    await page.waitForTimeout(1400);
    assert.equal(await page.locator('.asset-error').count(), 0, `${title}: GLB load error`);
    assert.doesNotMatch(await page.locator('.connection-status').textContent(), /存档不可用/, `${title}: save warning`);
    const target = await page.evaluate((filename) => window.__chengduGlbAudits.find((item) => item.url.endsWith(`/${filename}`)), asset);
    assert.ok(target?.meshCount > 0 && target?.materialSlots > 0, `${title}: chunk audit is empty`);
    assert.ok((target?.textureSampling ?? []).every((texture) => texture.anisotropy >= 4
      && (texture.compressed || texture.generateMipmaps)), `${title}: texture sampling setup is incomplete`);
    const runtime = await page.evaluate(() => ({
      pixelRatio: window.devicePixelRatio,
      canvas: { width: document.querySelector('canvas')?.width, height: document.querySelector('canvas')?.height },
      fps: document.querySelector('.performance-stats')?.textContent?.trim(),
      saveWarning: document.querySelector('.connection-status')?.textContent?.includes('存档不可用') ?? false,
    }));
    assert.equal(runtime.pixelRatio, 1.25, `${title}: unexpected device pixel ratio`);
    assert.deepEqual(runtime.canvas, { width: 1800, height: 1250 }, `${title}: screenshot canvas is not native render resolution`);
    const screenshotPath = `${output}/${id}-game-1800.png`;
    const bytes = await page.screenshot({ path: screenshotPath });
    assert.ok(bytes.byteLength > 80_000, `${title}: screenshot is empty`);
    report[id] = { title, screenshot: screenshotPath, screenshotBytes: bytes.byteLength, asset: target, runtime };
  }
  assert.deepEqual(errors, []);
  assert.deepEqual(consoleErrors, []);
  report.errors = errors;
  report.consoleErrors = consoleErrors;
  await writeFile(`${output}/geotiff-core-runtime-review.json`, JSON.stringify(report, null, 2));
} finally {
  await browser.close();
}
