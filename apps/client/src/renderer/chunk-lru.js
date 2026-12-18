/**
 * Return the least recently used resident chunks that can be evicted while
 * preserving the chunks currently requested around the player.
 *
 * @param {readonly {id: string, lastUsed: number}[]} entries
 * @param {ReadonlySet<string>} retainedIds
 * @param {number} capacity
 * @returns {string[]}
 */
export function selectLruEvictions(entries, retainedIds, capacity) {
  if (!Number.isInteger(capacity) || capacity < 0) {
    throw new RangeError('Chunk capacity must be a non-negative integer');
  }
  const overflow = Math.max(0, entries.length - capacity);
  if (overflow === 0) return [];
  return entries
    .filter(({ id }) => !retainedIds.has(id))
    .sort((left, right) => left.lastUsed - right.lastUsed || left.id.localeCompare(right.id))
    .slice(0, overflow)
    .map(({ id }) => id);
}
