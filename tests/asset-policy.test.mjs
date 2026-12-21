import assert from 'node:assert/strict';
import {execFileSync, spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {copyFileSync, mkdirSync, mkdtempSync, rmSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import test from 'node:test';
import {checkV9Surfaces} from '../tools/check-v9-surfaces.mjs';

test('shared browser textures must exist and match their content-addressed GLB references', t => {
  const root=mkdtempSync(join(tmpdir(),'rongcheng-surfaces-'));
  t.after(()=>rmSync(root,{recursive:true,force:true}));
  mkdirSync(join(root,'surfaces'));
  const data=Buffer.from('texture');
  const uri='surfaces/'+createHash('sha256').update(data).digest('hex').slice(0,24)+'.jpg';
  const json=Buffer.from(JSON.stringify({images:[{uri},{bufferView:0}]}));
  const header=Buffer.alloc(20);
  header.write('glTF');
  header.writeUInt32LE(2,4);
  header.writeUInt32LE(json.length+20,8);
  header.writeUInt32LE(json.length,12);
  header.write('JSON',16);
  const file=Buffer.concat([header,json]);
  writeFileSync(join(root,'runtime.json'),JSON.stringify({chunks:{ground:{bytes:file.length}},textureBytes:data.length}));
  for (const id of ['ground','courier','bicycle','scooter']) writeFileSync(join(root,id+'.glb'),file);
  assert.throws(()=>checkV9Surfaces(root),{code:'ENOENT'});
  writeFileSync(join(root,uri),'changed');
  assert.throws(()=>checkV9Surfaces(root),/digest mismatch/);
  writeFileSync(join(root,uri),data);
  assert.deepEqual(checkV9Surfaces(root),{models:4,surfaces:1,bytes:data.length});
});

test('asset size is informational while local references still fail index and build checks', t => {
  const root=mkdtempSync(join(tmpdir(),'rongcheng-assets-'));
  t.after(()=>rmSync(root,{recursive:true,force:true}));
  const dist=join(root,'apps/client/dist');
  const audit=join(root,'tools/check-project-assets.mjs');
  mkdirSync(join(root,'tools'));
  mkdirSync(dist,{recursive:true});
  copyFileSync(new URL('../tools/check-project-assets.mjs',import.meta.url),audit);
  const git=(...args)=>execFileSync('git',args,{cwd:root});
  git('init','-q');
  const run=(args,status)=>{
    const res=spawnSync(process.execPath,[audit,...args],{cwd:root,encoding:'utf8'});
    assert.equal(res.status,status,res.stderr+res.stdout);
    return JSON.parse(res.stdout);
  };
  writeFileSync(join(root,'detail.glb'),Buffer.alloc(6_000_000));
  writeFileSync(join(dist,'detail.glb'),Buffer.alloc(16_000_000));
  git('add','-f','detail.glb');
  assert.equal(run([],0).largest[0].bytes,6_000_000);
  assert.equal(run(['--bundle'],0).buildBytes,16_000_000);
  mkdirSync(join(root,'references/private'),{recursive:true});
  writeFileSync(join(root,'references/private/source.jpg'),'stub');
  git('add','-f','references/private/source.jpg');
  assert.deepEqual(run([],1).forbidden,['references/private/source.jpg']);
  writeFileSync(join(dist,'tile.sat.webp'),'stub');
  assert.deepEqual(run(['--bundle'],1).forbidden,['tile.sat.webp']);
});
