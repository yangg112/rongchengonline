export function selectLruEvictions(
  entries: readonly { id: string; lastUsed: number }[],
  retainedIds: ReadonlySet<string>,
  capacity: number,
): string[];
