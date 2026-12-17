import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const directory = new URL('../data/processed/chengdu-core-v8/', import.meta.url);
const load = (file) => JSON.parse(readFileSync(new URL(file, directory), 'utf8'));
const manifest = load('manifest.json');
const readLayer = (name) => manifest.layers[name].files.flatMap(load);

test('v8 keeps source attribution and all sharded 2D layers at the review checkpoint', () => {
  assert.equal(manifest.status, 'pending-overlay-approval');
  assert.deepEqual(manifest.meta.origin, [0, 0, 0]);
  assert.equal(manifest.meta.license, 'ODbL-1.0');
  assert.deepEqual(readLayer('landmarks').find((item) => item.id === 'tianfu').position, [0, 0]);
  for (const [name, layer] of Object.entries(manifest.layers)) {
    assert.equal(readLayer(name).length, layer.count, name);
  }
  assert.equal(readLayer('roads').some((road) => road.ring === 1), true);
  assert.equal(readLayer('roads').some((road) => road.ring === 2), true);
});

test('v8 stitches river seams through the confluence and preserves the downstream bridge', () => {
  const confluence = readLayer('waterConnections')[0];
  const rivers = new Map(readLayer('rivers').map((river) => [river.id, river.centerline]));
  for (const id of confluence.inbound) {
    assert.deepEqual(rivers.get(id).at(-1), confluence.position);
    assert.ok(rivers.get(id).length > 40, `${id} must extend across multiple tiles`);
  }
  assert.deepEqual(rivers.get(confluence.outbound)[0], confluence.position);
  assert.ok(rivers.get(confluence.outbound).length > 20);
  const roads = new Map(readLayer('roads').map((road) => [road.id, road]));
  const bridges = readLayer('bridges');
  assert.deepEqual(new Set(bridges.map((bridge) => bridge.id)),
    new Set(['renmin-south-bridge', 'dongmen', 'jiuyan']));
  for (const bridge of bridges) {
    assert.ok(bridge.roadIds.every((id) => roads.get(id)?.grade === 'bridge'));
  }
});

test('v8 verifies the south carriageway and keeps retired reference points out of active checks', () => {
  const auditDirectory = new URL('../docs/map-check/', import.meta.url);
  const deviations = JSON.parse(readFileSync(new URL('v8-deviations.json', auditDirectory), 'utf8'));
  const active = new Map(deviations.samples.map((sample) => [sample.id, sample]));
  assert.equal(active.has('P3'), false);
  assert.equal(active.has('R2-old'), false);
  assert.equal(deviations.historical['P3-v7-report'].distancePx, 6.4);
  for (const id of ['R1', 'R2', 'R3', 'T1', 'T2', 'T3', 'T4']) {
    assert.ok(active.get(id).afterPx < 10, id);
  }
  const roads = readLayer('roads').filter((road) => road.id.startsWith('road-8951114542-'));
  assert.equal(roads.length, 2);
  assert.ok(roads.every((road) => road.name === '人民东路'));
});
