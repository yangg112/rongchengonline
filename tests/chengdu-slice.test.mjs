import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { createSliceCollision, SLICE_ORIGIN, SLICE_STOPS } from '../apps/client/src/simulation/chengdu-slice.ts';

const assets = new URL('../apps/client/public/assets/models/v8/', import.meta.url);
const source = new URL('../data/processed/chengdu-core-v8/', import.meta.url);
const slice = JSON.parse(readFileSync(new URL('slice.json', assets), 'utf8'));

test('the route models use the approved v8 source and remain scoped to four slices', () => {
  const manifest = JSON.parse(readFileSync(new URL('manifest.json', source), 'utf8'));
  assert.equal(slice.attribution, manifest.meta.attribution);
  for (const file of Object.values(manifest.layers).flatMap((layer) => layer.files)) {
    const hash = createHash('sha256').update(readFileSync(new URL(file, source))).digest('hex');
    assert.equal(slice.sourceSha256[file], hash, file);
  }
  assert.deepEqual(slice.zones.map((zone) => zone.id), ['tianfu', 'shudu', 'chunxi', 'taikoo']);
  assert.equal(slice.visualVersion, 2);
  assert.ok(slice.triangles.rider <= 2_000);
  assert.ok(slice.triangles.scooter <= 3_000);
  for (const name of [...slice.zones.map((zone) => zone.id), 'rider', 'scooter', 'tower339',
    'modules/taikoo-tile-roof', 'modules/taikoo-glass-box', 'modules/taikoo-timber-front']) {
    const glb = readFileSync(new URL(name + '.glb', assets));
    assert.equal(glb.toString('ascii', 0, 4), 'glTF');
    assert.equal(glb.readUInt32LE(8), glb.byteLength);
    const header = JSON.parse(glb.toString('utf8', 20, 20 + glb.readUInt32LE(12)));
    assert.ok(header.bufferViews.some((view) => view.extensions?.EXT_meshopt_compression), name);
    if (name === 'tianfu') {
      assert.ok(header.nodes.some((node) => node.extensions?.EXT_mesh_gpu_instancing));
    }
  }
  assert.ok(slice.zones.find((zone) => zone.id === 'chunxi').signs.some((sign) => sign[6] > sign[4]));
  for (const zone of slice.zones) {
    for (const [, , , , width, label, height] of zone.signs) {
      assert.ok(width > 0 && label >= 0 && label < slice.labels.length && (height === undefined || height > 0));
    }
  }
});

test('every segment of the route is traversable by the client collision system', () => {
  const collision = createSliceCollision(slice.zones);
  const position = { x: slice.route[0][0], z: slice.route[0][1] };
  for (const [x, z] of slice.route) {
    const dx = x - position.x;
    const dz = z - position.z;
    const steps = Math.max(1, Math.ceil(Math.hypot(dx, dz) / .1));
    for (let index = 0; index < steps; index++) {
      collision.move(position, dx / steps, dz / steps);
    }
    assert.ok(Math.hypot(x - position.x, z - position.z) < .0001, `blocked at ${x}, ${z}`);
  }
  for (const stop of [SLICE_ORIGIN, ...SLICE_STOPS]) {
    assert.ok(collision.canStand(stop.x, stop.z));
    assert.ok(slice.route.some(([x, z]) => x === stop.x && z === stop.z));
  }
});
