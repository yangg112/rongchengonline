import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {join, resolve} from 'node:path';
import {vehicles} from '../apps/client/src/simulation/garage.ts';

// v9 GLBs share external textures. Loading a mesh without its images can still
// succeed, so verify the browser's actual production files after Vite builds.
export function checkV9Surfaces(root) {
  const manifest = JSON.parse(readFileSync(join(root,'runtime.json'),'utf8'));
  const surfaces = new Set();
  const models = [...Object.keys(manifest.chunks),'courier',...Object.keys(vehicles)];
  for (const id of models) {
    assert.match(id,/^[\w-]+$/);
    const name = id+'.glb';
    const bytes = readFileSync(join(root,name));
    assert.equal(bytes.toString('ascii',0,4),'glTF',name);
    assert.equal(bytes.readUInt32LE(8),bytes.length,name);
    if (manifest.chunks[id]) assert.equal(bytes.length,manifest.chunks[id].bytes,name);
    const model = JSON.parse(bytes.toString('utf8',20,20+bytes.readUInt32LE(12)));
    for (const image of model.images ?? []) {
      if (image.bufferView !== undefined) continue;
      assert.match(image.uri,/^surfaces\/[0-9a-f]{24}\.(png|jpg)$/,name);
      surfaces.add(image.uri);
    }
  }
  let size = 0;
  for (const path of surfaces) {
    const data = readFileSync(join(root,path));
    const digest = createHash('sha256').update(data).digest('hex');
    assert.ok(path.startsWith('surfaces/'+digest.slice(0,24)+'.'),'Surface digest mismatch: '+path);
    size += data.length;
  }
  assert.ok(surfaces.size > 0);
  assert.equal(size,manifest.textureBytes,'External texture total differs from runtime.json');
  return { models:models.length, surfaces:surfaces.size, bytes:size };
}

if (import.meta.main) {
  console.log(checkV9Surfaces(resolve(import.meta.dirname,'../apps/client/dist/assets/models/v9')));
}
