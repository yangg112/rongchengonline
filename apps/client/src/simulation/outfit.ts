// IDs match the Blender mesh prefixes. New skins can share a slot and a rig
// without changing older saves or the delivery wallet.
export const wardrobe = {
  hat: { title:'帽子', pieces:[
    { id:'panda', name:'团团熊猫帽', color:'#f4e6ca' },
    { id:'jade', name:'青竹骑行盔', color:'#286763' },
    { id:'maple', name:'枫糖鸭舌帽', color:'#b55b44' },
  ] },
  pack: { title:'背包', pieces:[
    { id:'box', name:'橘子配送箱', color:'#db873b' },
    { id:'bear', name:'糯米熊猫包', color:'#e9d8b7' },
    { id:'hike', name:'山野双肩包', color:'#5c8275' },
    { id:'none', name:'不背包', color:'#ddd5c7' },
  ] },
  shirt: { title:'上衣', pieces:[
    { id:'sun', name:'橙光骑手服', color:'#de7c3d' },
    { id:'mint', name:'薄荷连帽衫', color:'#74ad96' },
    { id:'sailor', name:'海风条纹衫', color:'#f6eddc' },
  ] },
  pants: { title:'裤子', pieces:[
    { id:'ink', name:'藏蓝束脚裤', color:'#37475b' },
    { id:'sand', name:'麦色工装裤', color:'#bb966f' },
    { id:'denim', name:'水洗牛仔裤', color:'#6283a1' },
  ] },
} as const;

export type Slot = keyof typeof wardrobe;
export const slots = Object.keys(wardrobe) as Slot[];
export type Outfit = Record<Slot,string>;
export const defaultOutfit: Outfit = {hat:'panda',pack:'box',shirt:'sun',pants:'ink'};
export const outfitKey = 'rongcheng.outfit.v1';

export function restoreOutfit(storage?: Pick<Storage,'getItem'>): Outfit {
  const result = {...defaultOutfit};
  try {
    const saved = JSON.parse(storage?.getItem(outfitKey) ?? 'null');
    if (saved?.version===1) for (const slot of slots) {
      const id = saved.pieces?.[slot];
      if (wardrobe[slot].pieces.some(piece=>piece.id===id)) result[slot]=id;
    }
  } catch { /* Missing or blocked storage must not prevent entering the city. */ }
  return result;
}

export function saveOutfit(storage: Pick<Storage,'setItem'>|undefined, pieces: Outfit): boolean {
  if (!storage) return false;
  try {
    storage.setItem(outfitKey,JSON.stringify({version:1,pieces}));
    return true;
  } catch { return false; }
}
