import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import test from 'node:test';

const rootPackage = JSON.parse(await readFile(new URL('../package.json', import.meta.url), 'utf8'));

test('pins the approved runtime and package manager versions', async () => {
  assert.equal(rootPackage.engines.node, '>=24.0.0 <25');
  assert.equal(rootPackage.packageManager, 'pnpm@12.28.0');
  assert.equal((await readFile(new URL('../.nvmrc', import.meta.url), 'utf8')).trim(), '24.24.0');
  assert.equal((await readFile(new URL('../.node-version', import.meta.url), 'utf8')).trim(), '24.24.0');
});

test('declares the approved pnpm workspace packages', async () => {
  const workspace = await readFile(new URL('../pnpm-workspace.yaml', import.meta.url), 'utf8');

  for (const directory of ['apps/*', 'packages/*']) {
    assert.ok(workspace.includes(`- '${directory}'`) || workspace.includes(`- "${directory}"`));
  }
});

test('contains each approved project boundary', () => {
  const directories = [
    'apps/client',
    'apps/server',
    'packages/shared',
    'packages/game-core',
    'packages/config',
    'infra',
    'assets',
    'tools',
  ];

  for (const directory of directories) {
    assert.ok(existsSync(new URL(`../${directory}/`, import.meta.url)), `${directory} is missing`);
  }
});

test('keeps secrets out of the committed environment example', async () => {
  const example = await readFile(new URL('../.env.example', import.meta.url), 'utf8');

  assert.match(example, /^DATABASE_URL=/m);
  assert.match(example, /^REDIS_URL=/m);
  assert.match(example, /^SESSION_SECRET=replace-me$/m);
});
