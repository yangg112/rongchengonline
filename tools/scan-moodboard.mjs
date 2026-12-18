import { createHash } from 'node:crypto';
import { readdir, readFile, stat, writeFile } from 'node:fs/promises';
import { join, relative, sep } from 'node:path';

const root = new URL('../references/private/moodboard/成都核心区3D建模参考街拍_全方位扩展版/', import.meta.url);
const rootPath = decodeURIComponent(root.pathname).replace(/^\/(\w:)/, '$1');
const entries = [];

async function walk(directory) {
  for (const entry of await readdir(directory, { withFileTypes: true })) {
    const path = join(directory, entry.name);
    if (entry.isDirectory()) await walk(path);
    else {
      const file = await stat(path);
      const bytes = await readFile(path);
      entries.push({
        path: relative(process.cwd(), path).split(sep).join('/'),
        size: file.size,
        mtime: file.mtime.toISOString(),
        sha256: createHash('sha256').update(bytes).digest('hex'),
      });
    }
  }
}

await walk(rootPath);
entries.sort((a, b) => a.path.localeCompare(b.path, 'zh-CN'));
const images = entries.filter(({ path }) => /\.(?:jpe?g|png|webp)$/i.test(path));
const folders = new Map();
for (const image of images) {
  const folder = image.path.split('/').at(-2);
  folders.set(folder, (folders.get(folder) ?? 0) + 1);
}
const manifest = {
  source: 'references/private/moodboard/成都核心区3D建模参考街拍_全方位扩展版',
  generatedAt: new Date().toISOString(),
  fileCount: entries.length,
  imageCount: images.length,
  imageBytes: images.reduce((sum, item) => sum + item.size, 0),
  folders: Object.fromEntries([...folders].sort(([a], [b]) => a.localeCompare(b, 'zh-CN'))),
  files: entries,
};
await writeFile('docs/moodboard-manifest.json', JSON.stringify(manifest, null, 2) + '\n', 'utf8');
console.log(JSON.stringify({ fileCount: manifest.fileCount, imageCount: manifest.imageCount, folders: manifest.folders }, null, 2));
