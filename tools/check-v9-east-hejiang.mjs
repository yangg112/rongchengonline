// Audit the shipped nav raster, land approaches and bridge approaches.
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { dirname, relative, resolve } from 'node:path';
import { decodeV9Navigation, v9MapBounds } from '../apps/client/src/simulation/v9-navigation.ts';
import { findV9Route, routeLength } from '../apps/client/src/simulation/v9-route.ts';

const root = resolve(import.meta.dirname, '..');
const args = process.argv.slice(2);
const assets = resolve(args.find(arg=>!arg.startsWith('--')) ?? resolve(root,'apps/client/public/assets/models/v9'));
const output = args.find(arg=>arg.startsWith('--out='))?.slice(6);
const readJson = async file=>JSON.parse(await readFile(file,'utf8'));
const data = resolve(root,'data/processed/chengdu-core-v9');
const [meta, bytes, landmarks, roads] = await Promise.all([
  readJson(resolve(assets,'runtime.json')), readFile(resolve(assets,'navigation.bin')),
  readJson(resolve(data,'landmarks.json')),readJson(resolve(data,'roads.json')),
]);
const nav = decodeV9Navigation(meta,bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength));
const mapBounds = v9MapBounds(meta);
const world = ([x,z])=>({x:x/meta.scale,z:z/meta.scale});
const planar = ({x,z})=>[x*meta.scale,z*meta.scale];
const contains = ([w,n,e,s],[x,z])=>x>=w && x<e && z>=n && z<s;
const pHeight = ({x,z})=>nav.groundHeight(x,z);
const canStand = ({x,z})=>nav.canStand(x,z);
const round=(value,n=3)=>Number(value.toFixed(n));
const needLand = meta.southeastApproaches ?? {};
const registered = id=>landmarks.find(item=>item.id===id).position;
const anchors = [
  ['ifs','成都国金中心',meta.chunxiApproaches.ifs],
  ['taikoo','太古里',needLand.taikoo ?? registered('taikoo')],
  ['dongmen','东门大桥',needLand.dongmen ?? registered('dongmen')],
  ['hejiang','合江亭',needLand.hejiangting ?? registered('hejiang')],
  ['jiuyan','九眼桥方向',registered('jiuyan')],
].map(([id,name,coordinate])=>{
  const position=world(coordinate);
  const insideMain=contains(meta.bounds,coordinate);
  const insideSoutheast=!!meta.southeast && contains(meta.southeast.bounds,coordinate);
  const standable=canStand(position);
  return {id,name,coordinate,position,insideMain,insideSoutheast,standable,
    heightMetres:standable ? round(pHeight(position)) : undefined,
    chunks:Object.entries(meta.chunks).filter(([,chunk])=>contains(chunk.bounds,coordinate)).map(([id])=>id)};
});

function route(a,b) {
  if (!canStand(a) || !canStand(b)) return null;
  const legs=findV9Route(nav,a,b);
  if (!legs) return null;
  return {legs:legs.length-1,metres:round(routeLength(legs)),
    allLegsTraversable:legs.slice(1).every((p,i)=>nav.canTraverse(legs[i],p))};
}
const itinerary = [anchors[0],...anchors.slice(1,4)];
const trips = itinerary.slice(1).map((to,i)=>{
  const from=itinerary[i];
  return {from:from.id,to:to.id,forward:route(from.position,to.position),
    reverse:route(to.position,from.position)};
});
const confluence = registered('hejiang');
const water = [{name:'府河无桥断面',coordinate:[179.75,106.39]},
  {name:'府河与南河汇流点',coordinate:confluence}].map(({name,coordinate})=>({
    name,coordinate,covered:contains(meta.bounds,coordinate)
      || (!!meta.southeast && contains(meta.southeast.bounds,coordinate)),
    walkable:canStand(world(coordinate)),
  }));

function auditBridge(id) {
  const road=roads.find(item=>item.id===id);
  if (!road) throw Error('Missing registered bridge centreline: '+id);
  const line=road.centerline;
  const a=line[0],b=line.at(-1);
  const length=Math.hypot(b[0]-a[0],b[1]-a[1]);
  const [dx,dz]=[(b[0]-a[0])/length,(b[1]-a[1])/length];
  const low=world([a[0]-dx*3.7,a[1]-dz*3.7]);
  const high=world([b[0]+dx*3.7,b[1]+dz*3.7]);
  const middle=world([(a[0]+b[0])/2,(a[1]+b[1])/2]);
  const samples=[];
  const count=Math.ceil(Math.hypot(high.x-low.x,high.z-low.z)/.105);
  let previous=low,firstBlocked;
  for (let i=0;i<=count;i++){
    const p={x:low.x+(high.x-low.x)*i/count,z:low.z+(high.z-low.z)*i/count};
    if (!firstBlocked && !nav.canTraverse(previous,p)) {
      firstBlocked={coordinate:planar(p).map(v=>round(v)),fromHeight:round(pHeight(previous)),
        toHeight:round(pHeight(p)),standable:canStand(p)};
    }
    if (canStand(p)) samples.push(pHeight(p));
    previous=p;
  }
  return {id,name:road.name??'人行桥面',endpoints:[planar(low),planar(high)].map(p=>p.map(v=>round(v))),
    deckHeightMetres:canStand(middle) ? round(pHeight(middle)) : null,
    maximumStepMetres:samples.length ? round(Math.max(0,...samples.slice(1).map((h,i)=>Math.abs(h-samples[i])))) : null,
    forward:nav.canTraverse(low,high),reverse:nav.canTraverse(high,low),firstBlocked};
}
const bridges = ['road-1002879262-0-0','road-9254802272-0-0','road-1152272772-0-0',
  'road-4590859962-0-0'].map(auditBridge);
const report = {
  assets:relative(root,assets).replaceAll('\\','/'),
  mainBounds:meta.bounds,
  southeastBounds:meta.southeast?.bounds,
  mapBounds,
  anchors,
  spawnToIfs:route(world(meta.start),anchors[0].position),
  trips,bridges,water,
  // Jiuyan Bridge is deliberately a comparison anchor beyond the playable
  // extent of this checkpoint. It is reported separately from the itinerary.
  pass:!!meta.southeast && !!meta.southeastApproaches
    && itinerary.every(anchor=>anchor.standable && anchor.chunks.some(id=>id.startsWith('block-')))
    && trips.every(t=>t.forward?.allLegsTraversable && t.reverse?.allLegsTraversable)
    && water.every(w=>w.covered && !w.walkable)
    && bridges.every(bridge=>bridge.forward && bridge.reverse && bridge.maximumStepMetres!==null
      && bridge.maximumStepMetres<=.15),
};
const json=JSON.stringify(report,null,2)+'\n';
if (output) {
  const target=resolve(output);
  await mkdir(dirname(target),{recursive:true});
  await writeFile(target,json);
}
process.stdout.write(json);
if (args.includes('--strict') && !report.pass) process.exitCode=1;
