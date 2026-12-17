import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createPerformanceSampler } from '../src/renderer/performance-stats.ts';

test('does not count the zero-duration first frame in FPS or frame-time averages', () => {
  const sampler = createPerformanceSampler(500);

  assert.equal(sampler.record(0, 42), null);

  let stats = null;
  for (let frame = 0; frame < 30; frame += 1) {
    stats = sampler.record(1000 / 60, 38 + frame);
  }

  assert.ok(stats);
  assert.equal(stats.fps, 60);
  assert.ok(Math.abs(stats.frameTimeMs - (1000 / 60)) < 1e-10);
  assert.equal(stats.drawCalls, 67);
});

test('ignores negative and non-finite frame durations without poisoning the sample', () => {
  const sampler = createPerformanceSampler(100);

  assert.equal(sampler.record(-10, 1), null);
  assert.equal(sampler.record(Number.NaN, 2), null);
  assert.equal(sampler.record(Number.POSITIVE_INFINITY, 3), null);
  assert.equal(sampler.record(50, 10), null);

  const stats = sampler.record(50, 14);

  assert.deepEqual(stats, {
    fps: 20,
    frameTimeMs: 50,
    drawCalls: 14,
  });
});

test('reports stable stats when the sample interval is reached by one long frame', () => {
  const sampler = createPerformanceSampler(250);

  assert.deepEqual(sampler.record(1000, 29), {
    fps: 1,
    frameTimeMs: 1000,
    drawCalls: 29,
  });
});
