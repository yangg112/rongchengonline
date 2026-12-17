import assert from 'node:assert/strict';
import { test } from 'node:test';
import * as shared from '@rongcheng/shared';

test('exposes a configured Chengdu-wide district skeleton with staged unlock states', () => {
  assert.ok(Array.isArray(shared.CITY_DISTRICTS));
  assert.ok(shared.CITY_DISTRICTS.length >= 12);

  const byId = new Map(shared.CITY_DISTRICTS.map((district) => [district.districtId, district]));
  const required = [
    'chunxi-taikoo', 'kuanzhai', 'renmin-park', 'tianfu-square', 'jinli',
    'yulin', 'jianshe-road', 'tower-339', 'erxianqiao', 'gaoxin-global', 'panda-horizon', 'qingcheng-horizon',
  ];
  for (const id of required) assert.ok(byId.has(id), `missing district ${id}`);

  const playable = byId.get('chunxi-taikoo');
  assert.equal(playable.stage, 1);
  assert.equal(playable.unlockState, 'playable');
  assert.equal(playable.isPlayable, true);
  assert.ok(playable.transportLinks.length > 0);
  assert.ok('raceTrackHook' in playable);
  assert.ok('parkourRouteHook' in playable);
  assert.ok(Array.isArray(playable.shopPoints));
  assert.ok(Array.isArray(playable.pickupPoints));
  const limit = shared.CITY_WORLD_LIMIT;
  assert.deepEqual(playable.worldBounds, { minX: -limit, maxX: limit, minZ: -limit, maxZ: limit });
  assert.ok(shared.CITY_DISTRICTS.every((district) => district.transportLinks.every((link) => !link.enabled)));

  const horizon = byId.get('qingcheng-horizon');
  assert.equal(horizon.unlockState, 'horizon');
  assert.equal(horizon.isPlayable, false);
  const kuanzhai = byId.get('kuanzhai');
  assert.equal(kuanzhai.transportLinks[0].status, 'signposted');
});

test('maps current playable-world coordinates into the Chunxi district footprint', () => {
  assert.equal(typeof shared.findDistrictForWorldPosition, 'function');
  assert.equal(shared.findDistrictForWorldPosition({ x: 0, z: 0 }).districtId, 'chunxi-taikoo');
  assert.equal(shared.findDistrictForWorldPosition(shared.DELIVERY_ROUTE.pickup).districtId, 'chunxi-taikoo');
  assert.equal(shared.findDistrictForWorldPosition(shared.DELIVERY_ROUTE.delivery).districtId, 'chunxi-taikoo');
  assert.equal(shared.findDistrictForWorldPosition({ x: 20, z: 20 }).districtId, 'chunxi-taikoo');
  assert.equal(shared.findDistrictForWorldPosition({ x: 20.01, z: 20 }), undefined);
  assert.equal(shared.findDistrictForWorldPosition({ x: -21, z: 0 }), undefined);
  assert.equal(shared.findDistrictForWorldPosition({ x: 0, z: -20.01 }), undefined);
  assert.equal(shared.findDistrictForWorldPosition({ x: 0, z: 20.01 }), undefined);
  assert.equal(shared.findDistrictForWorldPosition({ x: Number.NaN, z: 0 }), undefined);
  assert.equal(shared.findDistrictForWorldPosition({ x: Number.POSITIVE_INFINITY, z: 0 }), undefined);
  assert.deepEqual(shared.KUANZHAI_WALK_ENTRANCE, { x: -18, z: 12 });
  assert.equal(shared.findDistrictForWorldPosition(shared.KUANZHAI_WALK_ENTRANCE).districtId, 'chunxi-taikoo');
});

test('preserves Chengdu district direction relationships on the schematic atlas', () => {
  const byId = new Map(shared.CITY_DISTRICTS.map((district) => [district.districtId, district]));
  const chunxi = byId.get('chunxi-taikoo');
  const kuanzhai = byId.get('kuanzhai');
  const renmin = byId.get('renmin-park');
  const tianfu = byId.get('tianfu-square');
  const jinli = byId.get('jinli');
  const yulin = byId.get('yulin');
  const gaoxin = byId.get('gaoxin-global');
  const tower = byId.get('tower-339');
  const jianshe = byId.get('jianshe-road');
  const erxianqiao = byId.get('erxianqiao');
  const panda = byId.get('panda-horizon');
  const qingcheng = byId.get('qingcheng-horizon');

  assert.ok(kuanzhai.center.x < chunxi.center.x && kuanzhai.center.z < chunxi.center.z, 'Kuanzhai sits northwest of Chunxi');
  assert.ok(renmin.center.x < chunxi.center.x && renmin.center.z < chunxi.center.z, 'Renmin Park sits northwest of Chunxi');
  assert.ok(tianfu.center.x < chunxi.center.x && tianfu.center.z > chunxi.center.z, 'Tianfu Square sits southwest of Chunxi');
  assert.ok(jinli.center.x < chunxi.center.x && jinli.center.z > chunxi.center.z, 'Jinli sits southwest of Chunxi');
  assert.ok(yulin.center.z > chunxi.center.z && gaoxin.center.z > yulin.center.z, 'Yulin and Gaoxin extend south');
  assert.ok(tower.center.x > chunxi.center.x, '339 lies east of Chunxi');
  assert.ok(jianshe.center.x > tower.center.x && erxianqiao.center.x > tower.center.x, 'Jianshe Road and Erxianqiao extend east');
  assert.ok(panda.center.x > chunxi.center.x && panda.center.z < chunxi.center.z, 'Panda Base direction is northeast');
  assert.ok(qingcheng.center.x < chunxi.center.x && qingcheng.center.z < chunxi.center.z, 'Qingcheng is northwest');

  for (const district of shared.CITY_DISTRICTS) {
    assert.ok(district.mapPosition.x >= 0 && district.mapPosition.x <= 100);
    assert.ok(district.mapPosition.y >= 0 && district.mapPosition.y <= 100);
  }
  assert.ok(kuanzhai.mapPosition.x < chunxi.mapPosition.x && kuanzhai.mapPosition.y < chunxi.mapPosition.y);
  assert.ok(tianfu.mapPosition.x < chunxi.mapPosition.x && jinli.mapPosition.x < chunxi.mapPosition.x);
  assert.ok(yulin.mapPosition.x > chunxi.mapPosition.x && gaoxin.mapPosition.x > chunxi.mapPosition.x);
  assert.ok(yulin.mapPosition.y > chunxi.mapPosition.y && gaoxin.mapPosition.y > yulin.mapPosition.y);
  assert.ok(tower.mapPosition.x > chunxi.mapPosition.x && jianshe.mapPosition.x > tower.mapPosition.x);
});

test('keeps district, atlas, unlock, and transport configuration internally consistent', () => {
  const ids = new Set();
  const names = new Set();
  const links = new Set();
  const playable = [];

  for (const district of shared.CITY_DISTRICTS) {
    assert.ok(!ids.has(district.districtId), `duplicate district id ${district.districtId}`);
    assert.ok(!names.has(district.name), `duplicate district name ${district.name}`);
    ids.add(district.districtId);
    names.add(district.name);

    for (const [axis, coordinate] of Object.entries(district.mapPosition)) {
      assert.ok(Number.isFinite(coordinate), `${district.districtId} has a non-finite map ${axis}`);
      assert.ok(coordinate >= 0 && coordinate <= 100, `${district.districtId} map ${axis} is outside the atlas`);
    }
    assert.ok(Number.isFinite(district.center.x) && Number.isFinite(district.center.z));
    assert.ok(district.landmarks.length > 0, `${district.districtId} needs a map detail landmark`);
    assert.equal(district.isPlayable, district.unlockState === 'playable');
    if (district.isPlayable) playable.push(district);
    if (district.worldBounds) {
      const { minX, maxX, minZ, maxZ } = district.worldBounds;
      assert.ok(minX <= maxX && minZ <= maxZ, `${district.districtId} has inverted world bounds`);
      assert.ok(minX >= -shared.CITY_WORLD_LIMIT && maxX <= shared.CITY_WORLD_LIMIT);
      assert.ok(minZ >= -shared.CITY_WORLD_LIMIT && maxZ <= shared.CITY_WORLD_LIMIT);
    }

    for (const link of district.transportLinks) {
      assert.ok(!links.has(link.id), `duplicate transport id ${link.id}`);
      links.add(link.id);
      assert.equal(link.enabled, false, `${link.id} is only a signpost or future plan in this phase`);
      if (link.targetDistrictId) {
        assert.ok(shared.CITY_DISTRICTS.some((target) => target.districtId === link.targetDistrictId),
          `${link.id} targets unknown district ${link.targetDistrictId}`);
      }
    }
  }

  assert.deepEqual(playable.map(({ districtId }) => districtId), ['chunxi-taikoo']);
});
