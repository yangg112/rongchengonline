import assert from 'node:assert/strict';
import {execFileSync, spawnSync} from 'node:child_process';
import {copyFileSync, mkdirSync, mkdtempSync, rmSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import test from 'node:test';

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
