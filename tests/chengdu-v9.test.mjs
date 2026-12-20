import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const read = (version, file) => readFileSync(new URL('../data/processed/chengdu-core-v'+version+'/'+file, import.meta.url));
const manifest = version => JSON.parse(read(version, 'manifest.json'));
const base = manifest(8);
const v9 = manifest(9);
const buildings = version => manifest(version).layers.buildings.files.flatMap(file => JSON.parse(read(version,file)));

test('v9 preserves the v8 registration, every non-building layer and all original footprint rings', () => {
  assert.deepEqual(v9.meta.origin, [0,0,0]);
  assert.deepEqual(v9.meta.axes, base.meta.axes);
  assert.equal(v9.meta.license, 'ODbL-1.0');
  assert.match(v9.meta.attribution, /© OpenStreetMap contributors/);
  assert.deepEqual(v9.bounds, base.bounds);
  assert.ok(v9.meta.gameUnitsPerGroundMetre > .09 && v9.meta.gameUnitsPerGroundMetre < .10);
  for (const [name,spec] of Object.entries(base.layers)) {
    assert.equal(v9.layers[name].count, spec.count);
    for (const file of spec.files) {
      const bytes = read(8,file);
      // Match the canonical LF bytes on Windows checkouts too.
      const digest=createHash('sha256').update(bytes.toString().replaceAll('\r\n','\n')).digest('hex');
      assert.equal(v9.derivedFromV8Sha256[file],digest,file);
      if (name !== 'buildings') assert.deepEqual(JSON.parse(read(9,file)), JSON.parse(bytes));
    }
  }
  const source=buildings(8);
  const updated=buildings(9);
  assert.equal(updated.length,27389);
  updated.forEach(({height,osmMatch,representedByParts,partsCoverage,...rest},i)=>assert.deepEqual(rest,source[i]));
});

test('v9 height evidence is exclusive, bounded, uniquely matched and explicitly unverified', () => {
  const sources={};
  const matches=new Set();
  const items=new Map(buildings(9).map(b=>[b.id,b]));
  assert.equal(items.size, v9.layers.buildings.count);
  assert.equal(v9.meta.surveyedHeightRecords,0);
  assert.ok(v9.osmTagMatch.registration.controlP95GameUnits<.1);
  assert.ok(v9.osmTagMatch.registration.controls>=50);
  for(const b of items.values()) {
    const {height:h,osmMatch:m}=b;
    assert.ok(h.renderHeightM>0 && h.renderHeightM<=600);
    assert.equal(h.measuredGroundTruth,false);
    assert.equal(h.tier,h.renderHeightM<8?'low':h.renderHeightM<18?'mid':'high');
    sources[h.evidence]=(sources[h.evidence]??0)+1;
    if(m) {
      assert.ok(m.geometryIoU>=.8 && m.centroidDistanceGameUnits<=.35);
      const key=[m.objectType,m.objectId,m.part].join('/');
      assert.ok(!matches.has(key));
      matches.add(key);
    }
    if(h.evidence==='tagged-levels') {
      assert.ok(Math.abs(Number(m.tags['building:levels'])*3.15+1-h.renderHeightM)<.01);
    } else if(h.evidence==='tagged-height') {
      assert.ok(m.tags.height);
    } else assert.equal(h.evidence,'estimated');
    if(b.representedByParts) {
      assert.ok(b.partsCoverage>=.95);
      assert.ok(b.representedByParts.every(id=>items.get(id).osmMatch.tags['building:part']));
    }
  }
  assert.equal(matches.size,v9.osmTagMatch.matchedFootprints);
  assert.deepEqual(sources,v9.buildingHeightEvidence);
  assert.equal(items.get('science-museum-main').height.evidence,'estimated');
  assert.equal(items.get('sports-center').height.evidence,'estimated');
  assert.equal(items.get('building-178768220-0-12').height.renderHeightM,8.1);
  assert.ok([...items.values()].some(b=>b.height.evidence==='tagged-height' && b.height.renderHeightM>160));
});
