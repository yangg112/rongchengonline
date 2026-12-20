import assert from 'node:assert/strict';
import { test } from 'node:test';
import { clampRenderPixelRatio, createFramePacer } from '../src/renderer/performance.ts';

test('caps render pixel ratio to keep the 3D scene responsive', () => {
  assert.equal(clampRenderPixelRatio(1), 1);
  assert.equal(clampRenderPixelRatio(1.5), 1.25);
  assert.equal(clampRenderPixelRatio(2), 1.25);
});

test('presents at 60 Hz on high-refresh displays and accumulates elapsed simulation time', () => {
  const pacer = createFramePacer();
  const intervals = [];
  assert.equal(pacer.nextDelta(0), 0);
  for (let frame = 1; frame <= 400; frame += 1) {
    const delta = pacer.nextDelta(frame * 2.5);
    if (delta !== null) intervals.push(delta);
  }
  assert.equal(intervals.length, 60);
  assert.ok(Math.abs(intervals.reduce((sum, delta) => sum + delta, 0) - 1) < 1e-9);
  assert.ok(intervals.every((delta) => delta >= 0.014 && delta <= 0.02));
});

test('keeps 60 Hz cadence when display timestamps are rounded', () => {
  const pacer = createFramePacer();
  const intervals = [];
  pacer.nextDelta(0);
  for (let frame = 1; frame <= 60; frame += 1) {
    const delta = pacer.nextDelta(Math.round(frame * (10_000 / 60)) / 10);
    if (delta !== null) intervals.push(delta);
  }
  assert.equal(intervals.length, 60);
  assert.ok(intervals.every((delta) => Math.abs(delta - 1 / 60) < 0.0001));
});

test('v9 desktop does not skip alternating frames on 90 Hz and 144 Hz displays', () => {
  for (const hz of [90,144]) {
    const pacer=createFramePacer(Infinity);
    assert.equal(pacer.nextDelta(0),0);
    for(let i=1;i<=hz;i++) assert.ok(Math.abs(pacer.nextDelta(i*1000/hz)-1/hz)<1e-9);
  }
});

test('keeps movement time and measures real frame intervals below 60 Hz', () => {
  const pacer = createFramePacer();
  assert.equal(pacer.nextDelta(0), 0);
  let elapsedSeconds = 0;
  for (let frame = 1; frame <= 30; frame += 1) {
    const delta = pacer.nextDelta(frame * (1000 / 30));
    assert.ok(Math.abs(delta - 1 / 30) < 1e-9);
    elapsedSeconds += delta;
  }
  assert.ok(Math.abs(elapsedSeconds - 1) < 1e-9);
});

test('resets elapsed time after window focus changes', () => {
  const pacer = createFramePacer();
  assert.equal(pacer.nextDelta(0), 0);
  pacer.reset();
  assert.equal(pacer.nextDelta(5000), 0);
  assert.equal(pacer.nextDelta(5010), null);
  assert.ok(pacer.nextDelta(5020) > 0);
  assert.equal(pacer.nextDelta(Number.NaN), null);
});

test('reports a long frame without catch-up renders and ignores old timestamps', () => {
  const pacer = createFramePacer();
  assert.equal(pacer.nextDelta(100), 0);
  assert.equal(pacer.nextDelta(90), null);
  assert.equal(pacer.nextDelta(100), null);
  assert.equal(pacer.nextDelta(110), null);
  assert.equal(pacer.nextDelta(120), 0.02);
  assert.equal(pacer.nextDelta(1000), 0.88);
  assert.equal(pacer.nextDelta(1010), null);
  assert.equal(pacer.nextDelta(1020), 0.02);
});
