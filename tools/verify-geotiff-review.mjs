import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

const browser = await chromium.launch({ channel: 'msedge', args: ['--use-angle=d3d11'] });
try {
  const page = await browser.newPage({ viewport: { width: 1600, height: 1200 }, deviceScaleFactor: 1 });
  const errors = [];
  const tileRequests = [];
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('console', (message) => { if (message.type() === 'error') errors.push(message.text()); });
  page.on('request', (request) => { if (/\/tiles\//.test(request.url())) tileRequests.push(request.url()); });
  await page.goto('http://127.0.0.1:5182/index.html');
  await page.locator('#map').waitFor();
  await page.waitForFunction(() => document.querySelector('#map').width === 1300);
  await page.waitForFunction(() => document.querySelector('#map').style.width === '1300px');
  const levels = [];
  for (const [distance, level, width] of [[18, 0, 1300], [80, 1, 650], [180, 2, 325]]) {
    await page.locator('#distance').evaluate((input, value) => {
      input.value = String(value);
      input.dispatchEvent(new Event('input', { bubbles: true }));
    }, distance);
    await page.waitForFunction(([expected, expectedWidth]) => {
      const label = document.querySelector('#lod').textContent;
      return label.includes(`LOD ${expected} ·`) && document.querySelector('#map').width === expectedWidth;
    }, [level, width]);
    await page.waitForFunction((expectedLevel) => document.querySelector('#map').dataset.tilesLoaded
      === `taikoo-${expectedLevel}-raster-vector`, level);
    levels.push(await page.locator('#lod').textContent());
  }
  const tileCountBeforeVectorMode = tileRequests.length;
  await page.getByRole('button', { name: '影像底图' }).click();
  await page.waitForFunction(() => document.querySelector('#map').dataset.tilesLoaded === 'taikoo-2-no-raster-vector');
  assert.equal(await page.locator('#map').getAttribute('data-tile-count'), '0');
  assert.equal(tileRequests.length, tileCountBeforeVectorMode, 'Vector-only mode must not request satellite tiles');
  await page.getByRole('button', { name: '矢量几何' }).click();
  await page.waitForFunction(() => document.querySelector('#map').dataset.tilesLoaded === 'taikoo-2-no-raster-no-vector');
  await page.getByRole('button', { name: '影像底图' }).click();
  await page.waitForFunction(() => document.querySelector('#map').dataset.tilesLoaded === 'taikoo-2-raster-no-vector');
  assert.ok(Number(await page.locator('#map').getAttribute('data-tile-count')) > 0, 'Raster-only mode should load imagery tiles');
  await page.getByRole('button', { name: '矢量几何' }).click();
  await page.waitForFunction(() => document.querySelector('#map').dataset.tilesLoaded === 'taikoo-2-raster-vector');
  await page.getByLabel('显示缩放').selectOption('1');
  await page.waitForFunction(() => document.querySelector('#map').style.width === '325px');
  await page.getByLabel('显示缩放').selectOption('fit');
  await page.getByRole('button', { name: '全城概览' }).click();
  await page.waitForFunction(() => document.querySelector('#map').dataset.tilesLoaded === 'overview');
  assert.ok(await page.locator('#map').evaluate((canvas) => canvas.width <= 2048), 'Overview should remain low resolution');
  await page.getByRole('button', { name: '春熙路' }).click();
  await page.locator('#distance').evaluate((input) => {
    input.value = '18';
    input.dispatchEvent(new Event('input', { bubbles: true }));
  });
  await page.waitForFunction(() => document.querySelector('#map').width === 1200);
  await page.waitForFunction(() => document.querySelector('#map').dataset.tilesLoaded === 'chunxi-0-raster-vector');
  await page.waitForFunction(() => document.querySelector('#game').naturalWidth === 1800);
  await page.getByRole('button', { name: '天府广场' }).click();
  await page.locator('#distance').evaluate((input) => {
    input.value = '18';
    input.dispatchEvent(new Event('input', { bubbles: true }));
  });
  await page.waitForFunction(() => document.querySelector('#map').width === 2840);
  await page.waitForFunction(() => document.querySelector('#map').dataset.tilesLoaded === 'tianfu-0-raster-vector');
  assert.deepEqual(errors, []);
  await page.screenshot({ path: 'outputs/geo-2026/review-page-verification.png', fullPage: true });
  console.log(JSON.stringify({ levels, regionsVerified: ['taikoo', 'chunxi', 'tianfu'], errors }));
} finally {
  await browser.close();
}
