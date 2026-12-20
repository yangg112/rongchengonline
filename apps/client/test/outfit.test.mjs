import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { defaultOutfit, outfitKey, restoreOutfit, saveOutfit, slots, wardrobe } from '../src/simulation/outfit.ts';

test('outfit storage restores slots independently and preserves gameplay save',()=>{
  const gameKey='rongcheng.solo.v1';
  const values=new Map([[gameKey,'existing wallet and order']]);
  const store={getItem:key=>values.get(key),setItem:(key,value)=>values.set(key,value)};
  assert.deepEqual(restoreOutfit(store),defaultOutfit);
  const mix={hat:'maple',pack:'none',shirt:'sailor',pants:'denim'};
  assert.ok(saveOutfit(store,mix));
  assert.equal(values.get(gameKey),'existing wallet and order');
  assert.deepEqual(restoreOutfit(store),mix);
  values.set(outfitKey,JSON.stringify({version:1,pieces:{...mix,shirt:'unknown'}}));
  assert.deepEqual(restoreOutfit(store),{...mix,shirt:defaultOutfit.shirt});
  values.set(outfitKey,'unsafe JSON {');
  assert.deepEqual(restoreOutfit(store),defaultOutfit);
  assert.equal(saveOutfit({setItem(){throw Error('blocked')}},mix),false);
});

test('every piece ships with an atlas and respects the visible triangle budget',()=>{
  const url=new URL('../public/assets/models/v9/courier.glb',import.meta.url);
  const bytes=readFileSync(url);
  assert.equal(bytes.subarray(0,4).toString(),'glTF');
  const model=JSON.parse(bytes.toString('utf8',20,20+bytes.readUInt32LE(12)));
  assert.ok(model.extensionsUsed.includes('EXT_meshopt_compression'));
  assert.equal(model.images.length,1);
  const tris=mesh=>mesh.primitives.reduce((total,p)=>total+model.accessors[p.indices ?? p.attributes.POSITION].count/3,0);
  const nodes=model.nodes.filter(node=>node.mesh!==undefined);
  const common=nodes.filter(node=>!slots.includes(node.name.split('_')[0])).reduce((t,n)=>t+tris(model.meshes[n.mesh]),0);
  let most=common;
  for (const slot of slots) {
    const options=wardrobe[slot].pieces.filter(p=>p.id!=='none').map(piece=>{
      const rows=nodes.filter(node=>node.name===slot+'_'+piece.id || node.name.startsWith(slot+'_'+piece.id+'_'));
      assert.equal(rows.length,slot==='shirt'?5:slot==='pants'?4:1);
      return rows.reduce((t,n)=>t+tris(model.meshes[n.mesh]),0);
    });
    most+=Math.max(...options);
  }
  assert.ok(most<=2000);
});
