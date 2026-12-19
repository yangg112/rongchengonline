import assert from 'node:assert/strict';
import { writeFile } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const base = process.env.CHENGDU_REVIEW_PAGE ?? 'http://127.0.0.1:5182/';
const output = 'outputs/geo-2026';
const browser = await chromium.launch({ channel: 'msedge', args: ['--use-angle=d3d11'] });
const manifest = {};

try {
  const page = await browser.newPage({ viewport: { width: 1600, height: 1200 }, deviceScaleFactor: 1 });
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('console', (message) => { if (message.type() === 'error') errors.push(message.text()); });
  for (const [id, title] of [['taikoo', '太古里'], ['chunxi', '春熙路'], ['tianfu', '天府广场']]) {
    const capturePage = `<!doctype html><html lang="zh-CN"><meta charset="utf-8"><link rel="icon" href="data:,"><style>
      *{box-sizing:border-box}body{margin:0;background:#f5f4f0;color:#263635;font:16px/1.45 system-ui,"Microsoft YaHei",sans-serif}
      .sheet{display:flex;align-items:flex-start;gap:12px;width:max-content;padding:16px}
      figure{margin:0;background:white;border:1px solid #d4d8d2}
      figcaption{height:104px;padding:14px 16px;display:flex;flex-direction:column;justify-content:center;gap:5px}
      figcaption strong{font-size:17px}figcaption span{font-size:13px;color:#65716c}
      img{display:block;width:auto;height:auto;max-width:none}
    </style><main class="sheet">
      <figure><figcaption><strong>${title} · 当前游戏实机</strong><span>1800×1250 原生渲染截图，DPR 1.25；私有影像未进入场景材质</span></figcaption><img src="runtime/${id}-game-1800.png"></figure>
      <figure><figcaption><strong>${title} · GeoTIFF 与 v8 几何校准</strong><span>本机叠图；底图原有文字/黄线保留作校准参照，不作为游戏贴图</span></figcaption><img src="${id}/satellite-vector-overlay.jpg"></figure>
    </main></html>`;
    await writeFile(`${output}/comparison-capture.html`, capturePage, 'utf8');
    await page.goto(new URL(`comparison-capture.html?region=${id}`, base).href, { waitUntil: 'load' });
    const dimensions = await page.evaluate(async () => {
      await Promise.all([...document.images].map((image) => image.decode()));
      return [...document.images].map(({ naturalWidth, naturalHeight }) => [naturalWidth, naturalHeight]);
    });
    assert.deepEqual(dimensions[0], [1800, 1250], `${title}: game screenshot was resampled`);
    assert.ok(dimensions[1][0] >= 1200, `${title}: calibration image is not a native-resolution crop`);
    const width = Math.ceil(await page.locator('.sheet').evaluate((element) => element.getBoundingClientRect().width));
    const height = Math.ceil(await page.locator('.sheet').evaluate((element) => element.getBoundingClientRect().height));
    await page.setViewportSize({ width, height });
    await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    const path = `${output}/${id}/game-and-geotiff-review.png`;
    await page.screenshot({ path, fullPage: true });
    manifest[id] = { title, comparison: path, dimensions, compositePixels: [width, height], renderedAtNativePixels: true };
  }
  assert.deepEqual(errors, []);
  console.log(JSON.stringify({ regions: manifest, errors }));
} finally {
  await browser.close();
}
