import { writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';

// An empty request queue alone doesn't prove all the models for this view
// were rendered. Require both the fixture's landmarks and the active selection.
export async function waitForScene(page,required,{output,errors,timeout}) {
  const started=Date.now();
  try {
    const status=await page.waitForFunction(ids=>{
      const app=document.querySelector('#app');
      const scene=JSON.parse(app?.dataset.runtime??'null');
      if (app?.dataset.cityLayout==='startup-error' || document.querySelector('.asset-error')
          || scene?.failed?.length) return 'error';
      if (app?.dataset.cityLayout!=='chengdu-v9' || !scene || scene.pending.length) return false;
      // Historical --baseline captures predate the requested-set diagnostic.
      return [...ids,...(scene.wanted??[])].every(id=>scene.chunks.includes(id)) && 'ready';
    },required,{timeout});
    if (await status.jsonValue()!=='ready') throw new Error('v9 asset or startup error');
  } catch (error) {
    const details=await page.evaluate(()=>{
      const app=document.querySelector('#app');
      return {
        layout:app?.dataset.cityLayout,
        scene:JSON.parse(app?.dataset.runtime??'null'),
        assetErrors:Array.from(document.querySelectorAll('.asset-error'),element=>element.textContent),
      };
    }).catch(e=>({inspectError:e.message}));
    const scene=details.scene;
    const missing=[...new Set([...required,...(scene?.wanted??[])])].filter(id=>!scene?.chunks.includes(id));
    const failure={elapsedMs:Date.now()-started,required,missing,errors,...details};
    console.error('Scene did not settle',failure);
    await writeFile(resolve(output,'scene-failure.json'),JSON.stringify(failure,null,2));
    throw error;
  }
}
