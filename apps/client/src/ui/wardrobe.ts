import { createFittingView, type createCourier } from '../renderer/courier.js';
import { defaultOutfit, restoreOutfit, saveOutfit, slots, wardrobe, type Slot } from '../simulation/outfit.js';
import './wardrobe.css';

function icon(slot:Slot, id='', color='currentColor') {
  const shape={
    hat: '<path d="M8 35C9 16 19 10 32 10s23 8 24 25L47 42H16Z"/><path d="M10 34h44l5 8c-8 5-15 7-27 7s-20-2-27-7Z"/>',
    pack: '<path fill="none" d="M24 13C24 5 40 5 40 13"/><rect x="13" y="12" width="38" height="44" rx="9"/><rect x="18" y="32" width="28" height="18" rx="4"/><path d="M19 38h26"/>',
    shirt: '<path d="M23 10q9 12 18 0l18 11-6 15-7-4v22H18V32l-7 4-6-15Z"/><path d="M19 49h26M23 10q9 20 18 0" fill="none"/>',
    pants: '<path d="M16 9h32l5 44-17 2-4-28-4 28-17-2Z"/><path d="M16 16h32M12 47l16 2m8 0 16-2" fill="none"/>',
  };
  const decoration:Record<string,string>={
    panda:'<circle cx="14" cy="14" r="7"/><circle cx="50" cy="14" r="7"/><ellipse cx="23" cy="25" rx="4" ry="5"/><ellipse cx="41" cy="25" rx="4" ry="5"/><circle cx="32" cy="29" r="2"/>',
    jade:'<path stroke="#ffefd0" d="M13 31h38M30 20h5"/>',
    bear:'<circle cx="23" cy="22" r="4"/><circle cx="41" cy="22" r="4"/><circle fill="#fff9dc" cx="32" cy="29" r="10"/><circle cx="28" cy="28" r="2"/><circle cx="36" cy="28" r="2"/>',
    box:'<path d="M15 25h34M22 14v37m20-37v37"/><path stroke="#fff4ce" stroke-width="4" d="M16 42h32"/>',
    hike:'<path d="M14 23h36M30 14v14h4V14"/>',
    mint:'<path stroke="#f4f0d7" d="M27 18v12m10-12v12"/><path fill="none" d="m22 44 4-8h12l4 8Z"/>',
    sailor:'<path stroke="#395b7e" d="M19 29h26M19 35h26M19 41h26"/>',
    sun:'<path d="M32 18v33M20 30h24"/><path stroke="#fff1d1" d="M19 24h26"/>',
    sand:'<path fill="none" d="M15 26h10v12H14m35-12H39v12h11"/>',
    denim:'<path fill="none" stroke="#e8cc99" d="M24 17q-1 9-8 9m24-9q1 9 8 9"/>',
  };
  const art=id==='none' ? '<circle cx="32" cy="32" r="20" fill="none"/><path d="M18 46 46 18"/>' : shape[slot];
  return `<svg aria-hidden="true" viewBox="0 0 64 64" stroke="currentColor" stroke-width="2.5"
    stroke-linejoin="round" stroke-linecap="round" fill="${color}">${art}<g fill="currentColor">${decoration[id]??''}</g></svg>`;
}

export function createWardrobe(container:HTMLElement,courier:ReturnType<typeof createCourier>,
  storage:Storage|undefined,canOpen:()=>boolean,toggle:(open:boolean)=>void) {
  let outfit=restoreOutfit(storage);
  let draft={...outfit};
  let slot:Slot='hat';
  let view:ReturnType<typeof createFittingView>|undefined;
  let drag:{id:number;x:number}|undefined;
  courier.wear(outfit);
  const launch=document.createElement('button');
  launch.className='closet-launch';
  launch.setAttribute('aria-label','打开衣橱');
  launch.setAttribute('aria-haspopup','dialog');
  launch.innerHTML=icon('shirt','','none')+'衣橱 <kbd>C</kbd>';
  const dialog=document.createElement('dialog');
  dialog.className='closet';
  dialog.setAttribute('aria-labelledby','closet-title');
  dialog.innerHTML=`
    <section class="closet-studio">
      <div class="closet-tag">蓉城 <i>·</i> 日常穿搭</div>
      <canvas aria-label="角色试穿预览，可左右拖动旋转"></canvas>
      <div class="closet-spin">
        <button data-turn="-1" aria-label="向左旋转">↶</button>
        <span>拖动旋转</span>
        <button data-turn="1" aria-label="向右旋转">↷</button>
      </div>
    </section>
    <section class="closet-editor">
      <header><h2 id="closet-title">我的衣橱</h2><button class="closet-close" aria-label="取消换装">×</button></header>
      <nav aria-label="服饰分类"></nav>
      <div class="closet-items"></div>
      <div class="closet-footer">
        <button class="closet-reset">恢复初始</button>
        <button class="closet-save">保存穿搭</button>
      </div>
      <span class="closet-status" role="status"></span>
    </section>`;
  container.append(launch,dialog);
  const canvas=dialog.querySelector('canvas')!;
  const items=dialog.querySelector<HTMLElement>('.closet-items')!;
  const nav=dialog.querySelector('nav')!;
  const status=dialog.querySelector<HTMLElement>('.closet-status')!;
  const save=dialog.querySelector<HTMLButtonElement>('.closet-save')!;
  const tabs=new Map<Slot,HTMLButtonElement>();
  function refresh() {
    for (const [key,tab] of tabs) tab.setAttribute('aria-pressed',String(slot===key));
    for (const item of items.querySelectorAll('button'))
      item.setAttribute('aria-pressed',String(item.dataset.id===draft[slot]));
    view?.wear(draft);
    status.textContent='';
    save.textContent='保存穿搭';
  }
  function select(key:Slot) {
    slot=key;
    items.replaceChildren();
    for (const piece of wardrobe[slot].pieces) {
      const button=document.createElement('button');
      button.dataset.id=piece.id;
      button.setAttribute('aria-label',piece.name);
      button.innerHTML=icon(slot,piece.id,piece.color)+`<span>${piece.name}</span>`;
      button.onclick=()=>{draft[slot]=piece.id; refresh();};
      items.append(button);
    }
    view?.face(slot==='pack');
    refresh();
  }
  for (const key of slots) {
    const tab=document.createElement('button');
    tab.textContent=wardrobe[key].title;
    tab.onclick=()=>select(key);
    tabs.set(key,tab);
    nav.append(tab);
  }
  const resize=new ResizeObserver(()=>view?.draw());
  function close() {
    if (!dialog.open) return;
    drag=undefined;
    resize.disconnect();
    dialog.close();
    toggle(false);
  }
  function open() {
    if (dialog.open || !canOpen()) return;
    draft={...outfit};
    view??=createFittingView(courier.fittingModel,canvas);
    toggle(true);
    dialog.showModal();
    select('hat');
    resize.observe(canvas);
    dialog.querySelector<HTMLButtonElement>('.closet-close')?.focus();
  }
  launch.onclick=open;
  dialog.querySelector<HTMLButtonElement>('.closet-close')!.onclick=close;
  dialog.querySelector<HTMLButtonElement>('.closet-reset')!.onclick=()=>{
    draft={...defaultOutfit}; refresh();
  };
  save.onclick=()=>{
    outfit={...draft};
    courier.wear(outfit);
    const persisted=saveOutfit(storage,outfit);
    if (persisted || status.textContent) close();
    else {
      status.textContent='浏览器无法存档，本次穿搭仅在当前游戏生效。';
      save.textContent='知道了';
    }
  };
  for (const button of dialog.querySelectorAll<HTMLButtonElement>('[data-turn]'))
    button.onclick=()=>view?.turn(Number(button.dataset.turn)*Math.PI/2);
  canvas.onpointerdown=event=>{
    if (drag) return;
    drag={id:event.pointerId,x:event.clientX};
    canvas.setPointerCapture(event.pointerId);
  };
  canvas.onpointermove=event=>{
    if (drag?.id!==event.pointerId) return;
    view?.turn((event.clientX-drag.x)*.017);
    drag.x=event.clientX;
  };
  canvas.onlostpointercapture=()=>{drag=undefined;};
  dialog.oncancel=event=>{event.preventDefault();close();};
  function keydown(event:KeyboardEvent) {
    if (event.code!=='KeyC' || event.repeat || event.metaKey || event.ctrlKey || event.altKey) return;
    if (dialog.open || canOpen()) event.preventDefault();
    if (dialog.open) close(); else open();
  }
  window.addEventListener('keydown',keydown);
  return {
    get open() { return dialog.open; },
    dispose() {
      window.removeEventListener('keydown',keydown);
      close(); view?.dispose();
      launch.remove(); dialog.remove();
    },
  };
}
