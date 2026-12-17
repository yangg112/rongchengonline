import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';

const config = JSON.parse(await readFile(
  new URL('../data/processed/chengdu-core-calibration.json', import.meta.url), 'utf8',
));

test('keeps the review data in game coordinates with one confluence', () => {
  assert.deepEqual(config.meta.origin, [0, 0, 0]);
  assert.equal(config.meta.east, '+X');
  assert.equal(config.meta.north, '-Z');
  assert.deepEqual(config.landmarks.find(({ id }) => id === 'tianfu').position, [0, 0]);
  const [confluence] = config.waterConnections;
  const rivers = new Map(config.rivers.map(river => [river.id, river.centerline]));
  assert.deepEqual(confluence.inbound, ['fu', 'nan']);
  assert.equal(confluence.outbound, 'downstream');
  assert.equal(rivers.size, 3);
  for (const id of confluence.inbound) {
    assert.deepEqual(rivers.get(id).at(-1), confluence.position);
  }
  assert.deepEqual(rivers.get(confluence.outbound)[0], confluence.position);
  assert.equal(config.meta.osmIntegrated, false);
  assert.equal(config.status, 'pending-osm-and-overlay-approval');
});

test('keeps junction references consistent with the compiled roads', () => {
  const roads = new Map(config.roads.map(road => [road.id, road]));
  const junctions = new Map(config.junctions.map(junction => [junction.id, junction]));
  assert.equal(roads.size, config.roads.length);
  assert.equal(junctions.size, config.junctions.length);
  for (const road of roads.values()) {
    assert.equal(road.widthBasis, 'gameplay-estimate');
    for (const id of road.candidateJunctionIds) {
      assert.ok(junctions.get(id)?.roadIds.includes(road.id), `${road.id} → ${id}`);
    }
  }
  for (const junction of junctions.values()) {
    assert.ok(junction.roadIds.length >= 2);
    for (const id of junction.roadIds) {
      assert.ok(roads.get(id)?.candidateJunctionIds.includes(junction.id), `${junction.id} → ${id}`);
    }
  }
});
