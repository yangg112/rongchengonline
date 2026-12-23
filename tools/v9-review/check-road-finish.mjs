// Inspect the shipped GLB, independently of the Blender pre-export ray casts.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {MeshoptDecoder} from '../../apps/client/node_modules/three/examples/jsm/libs/meshopt_decoder.module.js';
import {decodeV9Navigation} from '../../apps/client/src/simulation/v9-navigation.ts';

const root=resolve(import.meta.dirname,'../../apps/client/public/assets/models/v9');
const road=resolve(process.argv[2]??root);
const read=(file)=>JSON.parse(readFileSync(file,'utf8'));
const meta=read(resolve(road,'runtime.json'));
const navBytes=readFileSync(resolve(road,'navigation.bin'));
const nav=decodeV9Navigation(meta,navBytes.buffer.slice(navBytes.byteOffset,navBytes.byteOffset+navBytes.byteLength));
const data=readFileSync(resolve(road,'ground.glb'));
const end=20+data.readUInt32LE(12);
const {nodes,meshes,materials,bufferViews,accessors,images,textures}=JSON.parse(data.toString('utf8',20,end));
const binary=data.subarray(end+8);
await MeshoptDecoder.ready;
function decode(id) {
  const acc=accessors[id], view=bufferViews[acc.bufferView], opt=view.extensions.EXT_meshopt_compression;
  const bytes=new Uint8Array(view.byteLength),start=opt.byteOffset??0;
  MeshoptDecoder.decodeGltfBuffer(bytes,opt.count,opt.byteStride,binary.subarray(start,start+opt.byteLength),opt.mode,opt.filter);
  const Typed=({5126:Float32Array,5125:Uint32Array,5123:Uint16Array})[acc.componentType];
  return new Typed(bytes.buffer,acc.byteOffset??0,acc.count*(acc.type==='VEC3'?3:1));
}
const pick=name=>{
  const node=nodes.find(n=>n.name==='ground / '+name);
  const primitive=meshes[node.mesh].primitives[0];
  assert.equal(materials[primitive.material].name,name);
  return primitive;
};
const levels=[];
for (const name of ['primary','street']) {
  const material=materials[pick(name).material];
  const pbr=material.pbrMetallicRoughness;
  assert.ok(material.normalTexture && pbr.metallicRoughnessTexture);
  assert.equal(images[textures[pbr.baseColorTexture.index].source].name,'road-aggregate');
  const ys=decode(pick(name).attributes.POSITION).filter((v,i)=>i%3===1);
  levels.push([Math.min(...ys),Math.max(...ys)]);
}
const deckTop=.39;
const bridgeTop=nodes.filter(n=>/^ground \/ bridge(?:\.\d+)?$/.test(n.name))
  .flatMap(n=>Array.from(decode(meshes[n.mesh].primitives[0].attributes.POSITION)
    .filter((v,i)=>i%3===1 && Math.abs(v-deckTop)<.00004)));
assert.ok(bridgeTop.length>0,'missing elevated bridge geometry');
const bridgeRange=[Math.min(...bridgeTop),Math.max(...bridgeTop)];
const marks=pick('roadpaint');
const points=decode(marks.attributes.POSITION), colors=decode(marks.attributes.COLOR_0);
assert.equal(points.length,colors.length);
const palette=new Set();
let low=Infinity,high=-Infinity,bridgeLow=Infinity,bridgeHigh=-Infinity,bridgeVertices=0;
for(let i=0;i<colors.length;i+=3) {
  palette.add(colors.slice(i,i+3).join(','));
  // Meshopt can quantise the same elevation differently at either end of
  // the district. Bound the separation using the extremes on each deck.
  const y=points[i+1];
  if (y>.3) {
    bridgeVertices++;
    bridgeLow=Math.min(bridgeLow,(y-bridgeRange[1])/meta.scale*1000);
    bridgeHigh=Math.max(bridgeHigh,(y-bridgeRange[0])/meta.scale*1000);
    const [x,z]=[points[i],points[i+2]];
    assert.ok(x>=204 && x<=224 && z>=182 && z<=198,'bridge paint outside the Jiuyan crossing');
    continue;
  }
  const [min,max]=levels[y>.0197?0:1];
  low=Math.min(low,(y-max)/meta.scale*1000);
  high=Math.max(high,(y-min)/meta.scale*1000);
}
assert.ok(low>1.5 && high<2.5,'markings outside the 1.5–2.5 mm deck offset');
assert.ok(bridgeVertices>=200 && bridgeLow>1.5 && bridgeHigh<2.5,
  'missing Jiuyan markings or bad slab offset '+JSON.stringify({bridgeVertices,bridgeLow,bridgeHigh}));
assert.ok(palette.size>=6,'missing street colours');
const point=(x,z)=>({x:x/meta.scale,z:z/meta.scale});
for(const [name,x,z,dx,dz,s,top] of [
  ['IFS',132.8282,27.0768,.854,.521,.56,.019],
  ['Chengdu Museum',-15.6002,4.8102,.999,-.041,.88,.020],
]) {
  const a=point(x-dx*s,z-dz*s),b=point(x+dx*s,z+dz*s);
  assert.ok(Math.abs(nav.groundHeight(x/meta.scale,z/meta.scale)*meta.scale-top)<1e-6);
  assert.ok(nav.canTraverse(a,b) && nav.canTraverse(b,a),name+' crossing blocked');
  const bars=new Set();
  for (let i=0;i<points.length;i+=3) {
    const rx=points[i]-x,rz=points[i+2]-z;
    if (Math.abs(rx*dz-rz*dx)<.22 && Math.abs(rx*dx+rz*dz)<s && colors[i]>.60)
      bars.add(Math.round((rx*dx+rz*dz)*1000));
  }
  assert.ok(bars.size>=12,name+' missing stripes');
}
console.log({paintTriangles:accessors[marks.indices].count/3,colours:palette.size,offsetMm:[low,high],
  bridgeVertices,bridgeOffsetMm:[bridgeLow,bridgeHigh],
  crossings:'Chengdu Museum and IFS, both ways'});
