import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { createSliceCollision, SLICE_ORIGIN, SLICE_STOPS } from '../apps/client/src/simulation/chengdu-slice.ts';

const assets = new URL('../apps/client/public/assets/models/v8/', import.meta.url);
const source = new URL('../data/processed/chengdu-core-v8/', import.meta.url);
const slice = JSON.parse(readFileSync(new URL('slice.json', assets), 'utf8'));
const contract = JSON.parse(readFileSync(new URL('asset-contract.json', assets), 'utf8'));

test('the route models use the approved v8 source and remain scoped to four slices', () => {
  const manifest = JSON.parse(readFileSync(new URL('manifest.json', source), 'utf8'));
  assert.equal(slice.attribution, manifest.meta.attribution);
  for (const file of Object.values(manifest.layers).flatMap((layer) => layer.files)) {
    const hash = createHash('sha256').update(readFileSync(new URL(file, source))).digest('hex');
    assert.equal(slice.sourceSha256[file], hash, file);
  }
  assert.deepEqual(slice.zones.map((zone) => zone.id), ['tianfu', 'shudu', 'chunxi', 'taikoo']);
  assert.equal(slice.visualVersion, 5);
  assert.deepEqual(contract.actors['rider.glb'].size, [0.46, 1.4, 0.471]);
  assert.deepEqual(contract.actors['scooter.glb'].size, [0.507, 1, 1.8]);
  assert.deepEqual(contract['taikoo-street.glb'].lod, ['LOD0', 'LOD1', 'LOD2']);
  assert.ok(slice.triangles.rider <= 2_000);
  assert.ok(slice.triangles.scooter <= 3_000);
  for (const name of [...slice.zones.map((zone) => zone.id), 'rider', 'scooter', 'tower339',
    'modules/taikoo-tile-roof', 'modules/taikoo-glass-box', 'modules/taikoo-timber-front', 'taikoo-street']) {
    const glb = readFileSync(new URL(name + '.glb', assets));
    assert.equal(glb.toString('ascii', 0, 4), 'glTF');
    assert.equal(glb.readUInt32LE(8), glb.byteLength);
    const header = JSON.parse(glb.toString('utf8', 20, 20 + glb.readUInt32LE(12)));
    assert.ok(header.bufferViews.some((view) => view.extensions?.EXT_meshopt_compression), name);
    if (name === 'tianfu') {
      assert.ok(header.nodes.some((node) => node.extensions?.EXT_mesh_gpu_instancing));
    }
    if (name === 'taikoo-street') {
      assert.ok(header.images.length >= 4);
      assert.ok(header.materials.some((material) => material.alphaMode === 'BLEND'));
      assert.ok(header.materials.some((material) => material.emissiveFactor?.some((value) => value > 0)));
      assert.deepEqual(header.nodes.flatMap((node) => node.name.match(/^LOD[0-2](?=\.|$)/)?.[0] ?? []).sort(),
        ['LOD0', 'LOD1', 'LOD2']);
    }
  }
  assert.ok(slice.zones.find((zone) => zone.id === 'chunxi').signs.some((sign) => sign[6] > sign[4]));
  for (const zone of slice.zones) {
    for (const [, , , , width, label, height] of zone.signs) {
      assert.ok(width > 0 && label >= 0 && label < slice.labels.length && (height === undefined || height > 0));
    }
  }
});

test('the Taikoo sample stays on the v8 corridor and leaves its center clear', () => {
  const zone = slice.zones.find(({ id }) => id === 'taikoo');
  assert.equal(zone.street.file, 'taikoo-street.glb');
  assert.deepEqual(zone.streetPrototype.footprintMeters, [4.07, 10.26]);
  assert.equal(zone.streetPrototype.heightMeters, 10.8);
  assert.equal(zone.streetPrototype.clearLaneMeters, 6.32);
  assert.ok(zone.streetPrototype.referenceFeatures.length >= 8);
  assert.ok(zone.street.signs.length > 0);
  for (const sign of zone.street.signs) {
    assert.ok(zone.signs.some((candidate) => JSON.stringify(candidate) === JSON.stringify(sign)));
  }
  assert.ok(zone.roads.some(([first, last]) =>
    JSON.stringify([last, first]) === JSON.stringify(zone.street.centerline)));
  const collision = createSliceCollision(slice.zones);
  const [[x1, z1], [x2, z2]] = zone.street.centerline;
  for (let i = 0; i <= 50; i++) {
    const along = i / 50;
    assert.ok(collision.canStand(x1 + (x2 - x1) * along, z1 + (z2 - z1) * along));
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
