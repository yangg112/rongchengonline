import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {join, resolve} from 'node:path';
import {vehicles} from '../apps/client/src/simulation/garage.ts';

function checkChunxiShops(model) {
  const batches=model.meshes.flatMap(mesh=>mesh.primitives);
  // 36 double-fronted shops. Each has two lit recesses, a fascia, and
  // two independent transparent panes. The three large prints use a second atlas.
  for (const [name,minTriangles] of [['chunxi-display',144],['chunxi-retail',216],
                                     ['chunxi-print',6],['chunxi-contact',1]]) {
    const id=model.materials.findIndex(mat=>mat.name===name);
    assert.ok(id>=0,'Missing Chunxi material '+name);
    const mat=model.materials[id], parts=batches.filter(p=>p.material===id);
    const triangles=parts.reduce((n,p)=>n+model.accessors[p.indices].count/3,0);
    assert.ok(triangles>=minTriangles,'Missing shop geometry for '+name);
    if (name==='chunxi-contact'||name==='chunxi-display') assert.equal(mat.alphaMode,'BLEND',name);
    if (name==='chunxi-display') {
      const alpha=mat.pbrMetallicRoughness.baseColorFactor[3];
      assert.ok(alpha>0 && alpha<.5,'Shop glazing masks the merchandise');
      continue;
    }
    assert.ok(parts.every(p=>p.attributes.TEXCOORD_0!==undefined),'Missing UVs for '+name);
    const source=model.textures[mat.pbrMetallicRoughness.baseColorTexture.index].source;
    assert.equal(model.images[source].name,name==='chunxi-print'?'chunxi-prints':name);
    if (name!=='chunxi-contact') {
      assert.equal(model.textures[mat.emissiveTexture.index].source,source);
      assert.ok(mat.emissiveFactor.some(v=>v>0),'Unlit shop surface '+name);
    }
  }
}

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
    if (id==='chunxi-ifs') checkChunxiShops(model);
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
