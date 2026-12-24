// Fixed-camera browser audit for the r17 and r18 street updates.
// The audit only captures registered game-space coordinates. It does not infer
// a 1:1 survey result from the screenshots.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdir, readFile, stat, writeFile } from 'node:fs/promises';
import { isAbsolute, relative, resolve, sep } from 'node:path';
import { chromium } from 'playwright-core';
import { waitForScene } from './v9-scene-ready.mjs';

const root = resolve(import.meta.dirname, '..');
const dir = 'apps/client/public/assets/models/v9';
const assets = resolve(root, dir);
const revision = process.argv.includes('--r18') ? 'r18' : 'r17';
const prefix = `CHENGDU_${revision.toUpperCase()}`;
const output = resolve(root, process.env[`${prefix}_OUTPUT`] ?? `outputs/v9-${revision}/streets`);
const base = process.env.CHENGDU_PREVIEW_URL ?? 'http://127.0.0.1:5181/';
const baselineRef = process.env.CHENGDU_BASELINE_REF;
// Point this at a complete staged v9 asset directory to audit a candidate
// before copying it into public.  When set, every v9 request is served from
// this directory and missing files return 404.  We deliberately never fall
// back to the currently published assets, which would hide an incomplete
// candidate.
const candidateRoot = process.env[`${prefix}_ASSETS_DIR`]
  ? resolve(process.env[`${prefix}_ASSETS_DIR`]) : null;
assert.ok(!(baselineRef && candidateRoot),
  `CHENGDU_BASELINE_REF and ${prefix}_ASSETS_DIR are mutually exclusive`);
const viewport = process.env.CI === 'true' ? { width: 960, height: 720 } : { width: 1440, height: 960 };

const readJson = file => JSON.parse(file.toString('utf8'));
const listed = baselineRef
  ? new Set(execFileSync('git', ['ls-tree', '-r', '--name-only', baselineRef, '--', dir],
    { cwd: root, encoding: 'utf8' }).trim().split(/\r?\n/).filter(Boolean)
      .map(path => path.slice(dir.length + 1))) : null;
const baselineBytes = new Map();
function baselineAsset(file) {
  assert.ok(listed?.has(file), `baseline ${baselineRef} is missing ${file}`);
  if (!baselineBytes.has(file)) baselineBytes.set(file,
    execFileSync('git', ['show', `${baselineRef}:${dir}/${file}`],
      { cwd: root, maxBuffer: 70_000_000 }));
  return baselineBytes.get(file);
}
const meta = readJson(baselineRef ? baselineAsset('runtime.json')
  : await readFile(resolve(candidateRoot ?? assets, 'runtime.json')));
const outputLabel = baselineRef ? `baseline-${baselineRef.replaceAll(/[^a-z0-9._-]/ig, '_')}`
  : candidateRoot ? 'candidate' : 'after';
const point = ([x, z]) => ({ x: x / meta.scale, z: z / meta.scale });
const heading = (from, to) => Math.atan2(to[0] - from[0], from[1] - to[1]);
const wrap = angle => Math.atan2(Math.sin(angle), Math.cos(angle));
const bytes = value => value == null ? null : Math.round(value);
const mimeType = file => {
  if (file.endsWith('.json')) return 'application/json';
  if (file.endsWith('.svg')) return 'image/svg+xml';
  if (file.endsWith('.png')) return 'image/png';
  if (file.endsWith('.jpg') || file.endsWith('.jpeg')) return 'image/jpeg';
  if (file.endsWith('.bin')) return 'application/octet-stream';
  if (file.endsWith('.glb')) return 'model/gltf-binary';
  return 'application/octet-stream';
};
const v9FileFromUrl = url => {
  const marker = '/assets/models/v9/';
  const pathname = new URL(url).pathname;
  return pathname.startsWith(marker) ? decodeURIComponent(pathname.slice(marker.length)) : null;
};

function assetPath(rootDir, file) {
  const resolved = resolve(rootDir, file);
  const subpath = relative(rootDir, resolved);
  assert.ok(subpath && !isAbsolute(subpath) && subpath !== '..' && !subpath.startsWith(`..${sep}`),
    `Invalid v9 asset path ${file}`);
  return resolved;
}

// Every runtime chunk has a byte count generated at export time.  Check the
// complete staged candidate up front, so a browser run cannot accidentally
// pass with a stale or partial public directory.
async function inspectCandidate(rootDir) {
  const files = new Set(['runtime.json', 'navigation.bin', 'map.svg',
    'courier.glb', 'scooter.glb', 'bicycle.glb']);
  for (const id of Object.keys(meta.chunks ?? {})) files.add(`${id}.glb`);
  const entries = [];
  for (const file of [...files].sort()) {
    const expected = meta.chunks?.[file.slice(0, -4)]?.bytes ?? null;
    try {
      const info = await stat(assetPath(rootDir, file));
      assert.ok(info.isFile() && info.size > 0, `Empty or invalid file ${file}`);
      const actual = info.size;
      entries.push({ file, expectedBytes: expected, actualBytes: actual,
        status: expected == null || expected === actual ? 'ok' : 'size-mismatch' });
    } catch (error) {
      entries.push({ file, expectedBytes: expected, actualBytes: null, status: 'missing',
        error: error.code ?? error.message });
    }
  }
  return { root: rootDir, status: entries.every(entry => entry.status === 'ok') ? 'ok' : 'failed', entries };
}

const candidateManifest = candidateRoot ? await inspectCandidate(candidateRoot) : null;
const report = { revision, status: 'ready', baseline: baselineRef ?? null,
  candidateRoot, candidateManifest, viewport, views: [], errors: [] };

// These are fixed game-space cameras. The first coordinate is the rider start
// and the second is the point the camera faces. No real-world coordinate is
// exposed in this report.
const scenes = revision === 'r18' ? [
  { id: 'north-lane', position: [-31.43, -55.914], target: [-29.75, -57.81],
    chunks: ['ground', 'block-2-0', 'block-2-1'], note: '体育中心西北侧住区临街面' },
  { id: 'north-retail', position: [-7.42, -74.38], target: [-6.45, -76.99],
    chunks: ['ground', 'block-2-0'], note: '人民中路方向商用建筑底层' },
  { id: 'north-east-lane', position: [32.475, -52.66], target: [32.5, -56.16],
    chunks: ['ground', 'block-3-0', 'block-3-1'], note: '顺城大街东侧支路住宅' },
  { id: 'riverfront-west', position: [185.43, 146.774], target: [186.05, 149.49],
    chunks: ['ground', 'block-6-4', 'block-6-5'], note: '合江亭附近建筑街角' },
  { id: 'riverfront-east', position: [207.871, 162.49], target: [210.65, 162.29],
    chunks: ['ground', 'block-6-5'], note: '合江亭与九眼桥之间的滨河近景' },
] : [
  { id: 'jiuyan-carriageway', position: [214.0, 190.0], target: [205.15, 196.29],
    chunks: ['ground', 'block-6-5'],
    note: '九眼桥桥面顺桥方向' },
  { id: 'jiuyan-river-rail', position: [214.0, 190.0], target: [220.0, 194.0],
    chunks: ['ground', 'block-6-5'],
    note: '九眼桥护栏与下游水面' },
  { id: 'taikoo-backstreet', position: [169.27, 43.43], target: [171.92, 37.55],
    chunks: ['ground', 'block-5-2', 'block-6-2'],
    note: '太古里样街背街尽端' },
  { id: 'taikoo-backstreet-west', position: [169.27, 43.43], target: [166.75, 41.91],
    chunks: ['ground', 'block-5-2', 'block-6-2'],
    note: '太古里背街西视角' },
];

if (revision === 'r18' && process.argv.includes('--riverbank')) {
  scenes.push(
    { id: 'riverbank-shore', position: [191.75, 167.5], target: [189.8, 167.6],
      chunks: ['ground', 'block-6-5'], note: '合江亭下游岸边铺装、栏杆与树池' },
    { id: 'riverbank-bend', position: [209.8, 174.6], target: [207.3, 174.35],
      chunks: ['ground', 'block-6-5'], note: '九眼桥上游转弯处的岸侧与灯柱' },
  );
}

const fixtureOutput = resolve(output, outputLabel);
await mkdir(fixtureOutput, { recursive: true });
async function saveReport() {
  const payload = JSON.stringify(report, null, 2);
  await Promise.all([...new Set([output, fixtureOutput])]
    .map(dir => writeFile(resolve(dir, 'report.json'), payload)));
}
if (candidateManifest?.status === 'failed') {
  report.status = 'failed';
  report.errors.push('candidate asset manifest is incomplete or has byte-size mismatches');
  await saveReport();
  console.error(report.errors[0]);
  process.exit(1);
}
const channel = process.env.CHENGDU_BROWSER_CHANNEL
  ?? (process.platform === 'win32' && process.env.CI !== 'true' ? 'msedge' : undefined);
const browser = await chromium.launch({ channel,
  args: channel === 'msedge' ? ['--use-angle=d3d11'] : ['--enable-unsafe-swiftshader'] });
try {
  for (const view of scenes) {
    const page = await browser.newPage({ viewport });
    const errors = [];
    const requested = [];
    const chunkResponses = new Map();
    page.on('pageerror', error => errors.push(`pageerror: ${error.message}`));
    page.on('console', message => { if (message.type() === 'error') errors.push(`console: ${message.text()}`); });
    page.on('response', response => {
      if (response.status() >= 400) errors.push(`http ${response.status()}: ${response.url()}`);
      const file = v9FileFromUrl(response.url());
      if (file == null) return;
      const record = { file, url: response.url(), status: response.status(),
        headerBytes: response.headers()['content-length'] ?? null, actualBytes: null };
      requested.push(record);
      if (file.endsWith('.glb')) chunkResponses.set(file, { response, record });
    });
    if (baselineRef || candidateRoot) {
      await page.route('**/assets/models/v9/**', async route => {
        const file = v9FileFromUrl(route.request().url());
        if (baselineRef) {
          if (!listed.has(file)) {
            await route.fulfill({ status: 404, body: `Missing baseline asset ${file}` });
            return;
          }
          await route.fulfill({ body: baselineAsset(file), contentType: mimeType(file) });
          return;
        }
        // Candidate mode is intentionally strict.  Do not serve a published
        // asset when the staged directory is missing a file.
        try {
          const body = await readFile(assetPath(candidateRoot, file));
          await route.fulfill({ body, contentType: mimeType(file) });
        } catch (error) {
          await route.fulfill({ status: 404, body: `Missing candidate asset ${file}` });
        }
      });
    }
    const start = point(view.position);
    const yaw = heading(view.position, view.target);
    await page.addInitScript(({ start, yaw }) => {
      window.__r17LoadedChunks = [];
      window.addEventListener('chengdu-world-chunk', ({ detail }) => {
        window.__r17LoadedChunks.push(detail);
      });
      localStorage.setItem('rongcheng.solo.v1', JSON.stringify({
        layout: 'chengdu-v9', orderCount: 0, balance: 60, order: null, messages: [],
        player: { position: start, facing: Math.PI - yaw, mounted: false, vehicleUpgraded: false },
      }));
    }, { start, yaw });
    try {
      await page.goto(new URL('?debug=runtime', base).href);
      await waitForScene(page, view.chunks, { output: fixtureOutput, errors, timeout: 90_000 });
      const state = () => page.evaluate(() => JSON.parse(document.querySelector('#app').dataset.runtime));
      const initial = await state();
      assert.ok(Math.hypot(initial.position.x - start.x, initial.position.z - start.z) < .1,
        `${view.id} did not restore fixed position`);
      const currentYaw = initial.cameraYaw;
      const delta = wrap(yaw - currentYaw);
      // The camera drag uses the same input path as the game audit scripts.
      const dragX = viewport.width / 2;
      const dragY = viewport.height / 3;
      await page.mouse.move(dragX, dragY);
      await page.mouse.down();
      await page.mouse.move(dragX + delta / .014, dragY, { steps: 8 });
      await page.mouse.up();
      await page.waitForFunction(expected => {
        const value = JSON.parse(document.querySelector('#app').dataset.runtime);
        return Math.abs(Math.atan2(Math.sin(value.cameraYaw - expected),
          Math.cos(value.cameraYaw - expected))) < .02;
      }, yaw, { timeout: 12_000 });
      // Wait for several HUD windows after the chunk settle.  The samples are
      // collected without screenshots so capture/encoding does not contaminate
      // the frame-rate readings.
      const statsSamples = [];
      for (let index = 0; index < 4; index += 1) {
        await page.waitForTimeout(650);
        statsSamples.push(await page.evaluate(() => {
          const text = document.querySelector('.performance-stats')?.textContent ?? null;
          const match = text?.match(/^FPS (\d+) · ([\d.]+) ms · (\d+) calls$/);
          return { text, fps: match ? Number(match[1]) : null,
            frameTimeMs: match ? Number(match[2]) : null, drawCalls: match ? Number(match[3]) : null };
        }));
      }
      const sample = await page.evaluate(() => {
        const app = document.querySelector('#app');
        return {
          scene: JSON.parse(app.dataset.runtime),
          stats: document.querySelector('.performance-stats')?.textContent ?? null,
          firstFrameMs: performance.getEntriesByName('chengdu-first-frame')[0]?.startTime ?? null,
          heapBytes: performance.memory?.usedJSHeapSize ?? null,
          loadedChunks: window.__r17LoadedChunks,
        };
      });
      const expectedIds = [...new Set([...view.chunks, ...sample.scene.wanted])];
      const chunkAudit = await Promise.all(expectedIds.map(async id => {
        const file = `${id}.glb`;
        const captured = chunkResponses.get(file);
        const actual = sample.loadedChunks.find(item => item.id === id);
        const expected = meta.chunks[id];
        if (!expected || !captured || captured.record.status !== 200 || !actual) {
          return { file, status: 'missing-manifest-request-or-load', expected, actual };
        }
        const { response, record } = captured;
        const body = await response.body();
        record.actualBytes = body.length;
        const passed = body.length === expected.bytes && actual.meshes === expected.meshes
          && actual.triangles === expected.triangles && v9FileFromUrl(new URL(actual.url, base).href) === file;
        return { file, status: passed ? 'ok' : 'manifest-mismatch',
          expectedBytes: expected.bytes, actualBytes: body.length, meshes: actual.meshes, triangles: actual.triangles };
      }));
      for (const item of chunkAudit) if (item.status !== 'ok')
        errors.push(`${view.id} ${item.status}: ${item.file}`);
      const path = resolve(fixtureOutput, `${view.id}.jpg`);
      const image = await page.screenshot({ path, quality: 92 });
      assert.ok(image.length > 35_000, `${view.id} screenshot is empty`);
      const result = { id: view.id, note: view.note, chunks: view.chunks,
        requests: requested.filter(item => item.status === 200), chunkAudit, errors,
        image: path, stats: sample.stats, statsSamples,
        firstFrameMs: sample.firstFrameMs, heapBytes: bytes(sample.heapBytes),
        scene: sample.scene };
      assert.deepEqual(errors, []);
      assert.equal(statsSamples.filter(sample => sample.fps !== null).length, statsSamples.length,
        `${view.id} missing a HUD performance sample`);
      report.views.push(result);
    } catch (error) {
      report.status = 'failed';
      report.errors.push(`${view.id}: ${error.message}`);
      report.views.push({ id: view.id, note: view.note, errors, failure: error.stack });
    } finally {
      await page.close();
      await saveReport();
    }
  }
} finally {
  await browser.close();
}
if (report.views.some(view => view.failure) || report.errors.length) process.exitCode = 1;
console.log(JSON.stringify({ status: report.status, report: resolve(fixtureOutput, 'report.json'),
  views: report.views.map(({ id, statsSamples, firstFrameMs, failure }) => ({ id, statsSamples, firstFrameMs, failure })),
  errors: report.errors }, null, 2));
