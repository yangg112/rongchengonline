import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { test } from 'node:test';

const root = new URL('../../', import.meta.url);
const read = (path) => readFile(new URL(path, root), 'utf8');
const map = JSON.parse(await read('docs/maps/chengdu-world-blueprint.json'));
const road = (id) => map.roads.find((item) => item.id === id);
const node = (id) => map.nodes.find((item) => item.id === id);
const district = (id) => map.districts.find((item) => item.id === id);
const same = (a, b) => a[0] === b[0] && a[1] === b[1];

function segments(points) {
  return points.slice(1).map((point, index) => [points[index], point]);
}

function cross([ax, az], [bx, bz], [cx, cz]) {
  return (bx - ax) * (cz - az) - (bz - az) * (cx - ax);
}

function contains([a, b], point) {
  return cross(a, b, point) === 0 && [0, 1].every((i) =>
    point[i] >= Math.min(a[i], b[i]) && point[i] <= Math.max(a[i], b[i]));
}

function intersects([a, b], [c, d]) {
  return contains([a, b], c) || contains([a, b], d) || contains([c, d], a) || contains([c, d], b)
    || (cross(a, b, c) * cross(a, b, d) < 0 && cross(c, d, a) * cross(c, d, b) < 0);
}

test('the diagram keeps a centered Tianfu origin and continuous straight main axes', () => {
  assert.deepEqual(map.coordinates.origin, [0, 0]);
  assert.deepEqual(node('tianfu').point, [0, 0]);
  assert.deepEqual(district('tianfu').center, [0, 0]);
  assert.equal(map.coordinates.north, '-Z');
  for (const bounds of [map.bounds.x, map.bounds.z]) assert.equal(bounds[0] + bounds[1], 0);
  for (const [id, constantAxis] of [['renmin-axis', 0], ['shudu-axis', 1]]) {
    const { points } = road(id);
    assert.equal(points.length, 2);
    assert.ok(points.every((point) => point[constantAxis] === 0));
    assert.ok(contains(points, [0, 0]));
  }
});

test('the road map contains only the requested corridors and uses 45-degree or orthogonal segments', () => {
  assert.deepEqual(map.roads.map(({ id }) => id),
    ['renmin-axis', 'shudu-axis', 'shuncheng', 'hongxing', 'dongdajie', 'west-link', 'riverside']);
  for (const { points, label, id } of map.roads) {
    for (const [[ax, az], [bx, bz]] of segments(points)) {
      const dx = Math.abs(bx - ax), dz = Math.abs(bz - az);
      assert.ok((dx || dz) && (dx === 0 || dz === 0 || dx === dz), id);
    }
    assert.ok(segments(points).some((segment) => contains(segment, label)), id);
  }
  assert.ok(road('shuncheng').points.every(([x]) => x > 0));
  assert.ok(road('hongxing').points.every(([x]) => x > 0));
  assert.ok(road('dongdajie').points.every(([x, z]) => x > 0 && z >= 0));
  assert.ok(road('west-link').points.every(([x]) => x < 0));
  assert.ok(road('riverside').points.every(([, z]) => z > 0));
});

test('Fu and Nan only meet at Hejiangting and flow southeast beyond Jiuyan Bridge', () => {
  assert.deepEqual(map.rivers.map(({ id }) => id), ['fu', 'nan']);
  const [fu, nan] = map.rivers;
  const confluence = node('hejiang').point;
  const join = nan.points.findIndex((point) => same(point, confluence));
  assert.deepEqual(fu.points.at(-1), confluence);
  assert.ok(join > 0 && join < nan.points.length - 1);
  assert.ok(fu.points.some((point) => same(point, node('dongmen').point)));
  const downstream = nan.points.slice(join + 1);
  assert.ok(downstream.some((point) => same(point, node('jiuyan').point)));
  assert.ok(downstream.every(([x, z]) => x > confluence[0] && z >= confluence[1]));
  for (const first of segments(fu.points)) {
    for (const second of segments(nan.points)) {
      if (intersects(first, second)) assert.ok(
        first.some((point) => same(point, confluence)) && second.some((point) => same(point, confluence)),
        'the only shared point must be the confluence',
      );
    }
  }

  const [left, top, right, bottom] = district('tianfu').bounds;
  for (const { points } of map.rivers) {
    const margin = 5;
    const a = [left - margin, top - margin], b = [right + margin, top - margin];
    const c = [right + margin, bottom + margin], d = [left - margin, bottom + margin];
    for (const segment of segments(points)) {
      assert.ok(![[a, b], [b, c], [c, d], [d, a]].some((edge) => intersects(edge, segment)));
      assert.ok(segment.every(([x, z]) => x < a[0] || x > c[0] || z < a[1] || z > c[1]));
    }
  }
});

test('core footprints are rectangles and preserve their stated relative positions', () => {
  assert.deepEqual(map.districts.map(({ id }) => id), ['tianfu', 'park', 'kuanzhai', 'chunxi', 'taikoo']);
  for (const { center: [x, z], bounds: [left, top, right, bottom] } of map.districts) {
    assert.ok(left < x && x < right && top < z && z < bottom);
  }
  assert.ok(node('park').point[0] < 0);
  assert.ok(node('kuanzhai').point[0] < node('park').point[0]);
  assert.ok(node('kuanzhai').point[1] < node('park').point[1]);
  assert.ok(0 < node('chunxi').point[0] && node('chunxi').point[0] < node('taikoo').point[0]);
  assert.ok([node('chunxi'), node('taikoo')].every(({ point }) => point[1] < 0));
});

test('the internal diagram is isolated from the game and private imagery', async () => {
  const [html, renderer, game, ignore] = await Promise.all([
    read('apps/client/blueprint.html'), read('apps/client/blueprint.js'),
    read('apps/client/index.html'), read('.gitignore'),
  ]);
  assert.doesNotMatch(html + renderer, /references\/private|chengdu_sat_ref\.png|tb239831120524|three\.js/i);
  assert.doesNotMatch(game, /blueprint/i);
  assert.match(ignore, /\/references\/private\//);
  assert.doesNotMatch(html, /<input[^>]*\schecked(?:\s|>)/i);
});
