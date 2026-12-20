import { execFileSync } from 'node:child_process';
import { readdirSync, statSync } from 'node:fs';
import { resolve } from 'node:path';

const root = resolve(import.meta.dirname, '..');
const privatePath = (file) =>
  /(?:^|\/)(?:references\/private\/|docs\/map-check\/private\/|data\/raw\/bbbike\/|data\/raw\/chengdu_core_osm\.geojson$)/i.test(file) ||
  /\.(?:sat\.(?:png|jpe?g|webp)|tiff?|osm\.pbf)$/i.test(file);
const localOnly = (file) =>
  /(^|\/)(?:node_modules|dist|outputs|work|__pycache__)(?:\/|$)/i.test(file) ||
  (/(^|\/)\.env(?:\..*)?$/i.test(file) && !file.endsWith('.env.example'));

function checkGitIndex() {
  const entries = execFileSync('git', ['ls-files', '-s', '-z'], { cwd: root, encoding: 'utf8' })
    .split('\0').filter(Boolean).map((entry) => {
      const separator = entry.indexOf('\t');
      const [, hash] = entry.slice(0, separator).split(' ');
      return { hash, file: entry.slice(separator + 1) };
    });
  const sizes = execFileSync('git', ['cat-file', '--batch-check=%(objectsize)'], {
    cwd: root, input: entries.map(({ hash }) => hash + '\n').join(''), encoding: 'utf8',
  }).trim().split('\n');
  const forbidden = entries.map(({ file }) => file).filter((file) => privatePath(file) || localOnly(file));
  const files = entries.map(({ file }, index) => ({ file, bytes: Number(sizes[index]) }));
  const unreadable = files.filter(({ bytes }) => !Number.isFinite(bytes));
  const largest = files.sort((a,b) => b.bytes-a.bytes).slice(0,5);
  console.log(JSON.stringify({ indexedFiles: entries.length, forbidden, unreadable, largest }, null, 2));
  return !forbidden.length && !unreadable.length;
}

function checkBundle() {
  const dist = resolve(root, 'apps/client/dist');
  let bytes = 0;
  const forbidden = [];
  for (const entry of readdirSync(dist, { recursive: true, withFileTypes: true })) {
    if (!entry.isFile()) continue;
    const file = resolve(entry.parentPath, entry.name);
    const path = file.slice(dist.length + 1).replaceAll('\\', '/');
    if (privatePath(path) || /chengdu_sat_ref|core-road-reference|core-detail-(?:east|west)|tb239831120524|chengdu-tiff-review/i.test(path)) {
      forbidden.push(path);
    }
    bytes += statSync(file).size;
  }
  console.log(JSON.stringify({ buildBytes: bytes, forbidden }, null, 2));
  return !forbidden.length;
}

process.exitCode = (process.argv.includes('--bundle') ? checkBundle() : checkGitIndex()) ? 0 : 1;
