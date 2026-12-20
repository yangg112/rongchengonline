// Compare decoded vertices with accessor bounds. Metadata alone can hide collapsed geometry.
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import assert from 'node:assert/strict';
import {MeshoptDecoder} from '../../apps/client/node_modules/three/examples/jsm/libs/meshopt_decoder.module.js';

const dir=process.argv[2] ? resolve(process.argv[2], 'models') :
  resolve(import.meta.dirname,'../../outputs/chengdu-v9-detail/models');
const {chunks}=JSON.parse(readFileSync(resolve(dir,'manifest.json')));
await MeshoptDecoder.ready;
const results={};
for (const file of Object.keys(chunks)){
  const blob=readFileSync(resolve(dir,file+'.glb'));
  const end=20+blob.readUInt32LE(12);
  const {meshes,accessors,bufferViews}=JSON.parse(blob.toString('utf8',20,end));
  const bin=blob.subarray(end+8);
  let maxDelta=0, vertices=0, lawnHeights;
  for (const mesh of meshes) for(const primitive of mesh.primitives){
    const acc=accessors[primitive.attributes.POSITION];
    const v=bufferViews[acc.bufferView];
    const opt=v.extensions.EXT_meshopt_compression;
    assert.equal(opt.byteStride,12);
    const bytes=new Uint8Array(v.byteLength);
    const start=opt.byteOffset??0;
    MeshoptDecoder.decodeGltfBuffer(bytes,opt.count,opt.byteStride,bin.subarray(start,start+opt.byteLength),opt.mode,opt.filter);
    const points=new Float32Array(bytes.buffer,acc.byteOffset??0,acc.count*3);
    vertices+=acc.count;
    const lo=[Infinity,Infinity,Infinity],hi=lo.map(()=>-Infinity);
    for (let i=0;i<points.length;i++) {
      const axis=i%3;
      lo[axis]=Math.min(lo[axis],points[i]);
      hi[axis]=Math.max(hi[axis],points[i]);
    }
    if(mesh.name.endsWith(' / lawn')) lawnHeights=[lo[1],hi[1]];
    for(let j=0;j<3;j++) maxDelta=Math.max(maxDelta,Math.abs(lo[j]-acc.min[j]),Math.abs(hi[j]-acc.max[j]));
  }
  results[file]={maxDelta,vertices,lawnHeights};
}
console.table(results);
writeFileSync(resolve(dir,'../decoded-geometry.json'),JSON.stringify(results,null,2));
assert(Object.values(results).every(r=>r.maxDelta<.0001),'Decoded bounds outside the precision budget');
assert(results.terrain.lawnHeights.every(h=>Math.abs(h-.012)<.0001),'Grass collapsed onto ground');
