// Local-only review. No directory listing, Vite filesystem access or private reference routes.
import { createServer } from 'node:http';
import { createReadStream, readFileSync, statSync, existsSync } from 'node:fs';
import { resolve, extname } from 'node:path';

const root = resolve(import.meta.dirname, '../..');
const latest = 'outputs/chengdu-v9-detail-r2';
const detailDir = !process.argv.includes('--first-detail') &&
  existsSync(resolve(root, latest, 'models/manifest.json')) ? latest : 'outputs/chengdu-v9-detail';
const detailed = !process.argv.includes('--l1') && existsSync(resolve(root, detailDir, 'models/manifest.json'));
const output = resolve(root, detailed ? detailDir : 'outputs/chengdu-v9-l1');
const data = resolve(root, 'data/processed/chengdu-core-v9');
const three = resolve(root, 'apps/client/node_modules/three');
const paths = new Map([['/', resolve(import.meta.dirname,'index.html')], ['/viewer.js',resolve(import.meta.dirname,'viewer.js')]]);
const allow = (prefix, dir, names) => {
  for (const name of names) paths.set(prefix+name,resolve(dir,name));
};

const chunks = JSON.parse(readFileSync(resolve(output,'models/manifest.json'))).chunks;
const layers = JSON.parse(readFileSync(resolve(data,'manifest.json'))).layers;
allow('/models/', resolve(output,'models'), ['manifest.json', ...Object.keys(chunks).map(name=>name+'.glb')]);
allow('/data/', data, ['manifest.json', ...layers.buildings.files]);
allow('/three/', three, [
  'build/three.module.js','build/three.core.js',
  ...['controls/OrbitControls','loaders/GLTFLoader','utils/SkeletonUtils','utils/BufferGeometryUtils',
    'libs/meshopt_decoder.module'].map(path=>'examples/jsm/'+path+'.js'),
]);
allow('/',output,['v9-first-districts.jpg','v9-height-evidence.png','orthographic-overlay.jpg','l1-v9-city-overview.png']);
if (detailed) allow('/',output,['v9-pairs.jpg']);
if (existsSync(resolve(output,'v9-street-corrections.jpg'))) allow('/',output,['v9-street-corrections.jpg']);
const types = {'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8',
  '.glb':'model/gltf-binary','.json':'application/json','.jpg':'image/jpeg','.png':'image/png'};
createServer((req,res)=>{
  const file = paths.get(req.url.split('?')[0]);
  if (!file || !['GET','HEAD'].includes(req.method)) return res.writeHead(404).end();
  const stats = statSync(file,{throwIfNoEntry:false});
  if (!stats?.isFile()) return res.writeHead(404).end();
  res.writeHead(200,{'Content-Type':types[extname(file)],'Content-Length':stats.size,'Cache-Control':'no-store'});
  if (req.method==='HEAD') return res.end();
  createReadStream(file).pipe(res);
}).listen(Number(process.env.V9_PORT || 5199),'127.0.0.1',function() {
  console.log('V9 local model review http://127.0.0.1:'+this.address().port+'/');
});
