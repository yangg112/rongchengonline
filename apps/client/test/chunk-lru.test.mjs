import test from 'node:test';
import assert from 'node:assert/strict';
import { selectLruEvictions } from '../src/renderer/chunk-lru.js';

test('evicts least recently used non-active chunks until within capacity', () => {
  const entries = [
    { id: 'old', lastUsed: 1 },
    { id: 'active', lastUsed: 2 },
    { id: 'middle', lastUsed: 3 },
    { id: 'recent', lastUsed: 4 },
  ];
  assert.deepEqual(selectLruEvictions(entries, new Set(['active']), 2), ['old', 'middle']);
});

test('keeps active chunks even when resident count exceeds capacity', () => {
  const entries = [
    { id: 'active-a', lastUsed: 1 },
    { id: 'active-b', lastUsed: 2 },
    { id: 'old', lastUsed: 3 },
  ];
  assert.deepEqual(selectLruEvictions(entries, new Set(['active-a', 'active-b']), 1), ['old']);
});

test('does not evict chunks when already under capacity', () => {
  assert.deepEqual(selectLruEvictions([{ id: 'one', lastUsed: 1 }], new Set(), 3), []);
});
