export function bindPlayableControls(
  container: HTMLElement, canvas: HTMLCanvasElement,
  move: (code: string, down: boolean)=>void, interact: (code: string)=>void, rotate: (yaw:number,tilt:number)=>void,
) {
  const controls=document.createElement('div');
  controls.className='playable-touch';
  controls.setAttribute('aria-label','触屏移动');
  for (const [code,label,arrow,slot] of [
    ['KeyW','向前','↑','up'],['KeyA','向左','←','left'],['KeyS','向后','↓','down'],['KeyD','向右','→','right'],
  ] as const) {
    const button=document.createElement('button');
    button.type='button';
    button.className=slot;
    button.textContent=arrow;
    button.setAttribute('aria-label',label);
    button.addEventListener('pointerdown',event=>{
      event.preventDefault();
      button.setPointerCapture(event.pointerId);
      move(code,true);
    });
    for (const event of ['pointerup','pointercancel','lostpointercapture']) button.addEventListener(event,()=>move(code,false));
    controls.append(button);
  }
  const actions=document.createElement('div');
  actions.className='playable-touch actions';
  for (const [code,label] of [['Space','跳跃'],['KeyE','交互'],['KeyV','上下车']] as const) {
    const button=document.createElement('button');
    button.type='button';
    button.textContent=label;
    button.onclick=()=>interact(code);
    actions.append(button);
  }
  container.append(controls,actions);
  let drag: { id:number; x:number; y:number } | undefined;
  const start=(event:PointerEvent)=>{
    if (event.button!==0 || drag) return;
    drag={id:event.pointerId,x:event.clientX,y:event.clientY};
    canvas.setPointerCapture(event.pointerId);
  };
  const update=(event:PointerEvent)=>{
    if (drag?.id!==event.pointerId) return;
    rotate((event.clientX-drag.x)*.007,(event.clientY-drag.y)*.004);
    drag.x=event.clientX;
    drag.y=event.clientY;
  };
  const end=(event:PointerEvent)=>{ if (drag?.id===event.pointerId) drag=undefined; };
  canvas.addEventListener('pointerdown',start);
  canvas.addEventListener('pointermove',update);
  canvas.addEventListener('pointerup',end);
  canvas.addEventListener('pointercancel',end);
  canvas.addEventListener('lostpointercapture',end);
  return ()=>{
    canvas.removeEventListener('pointerdown',start);
    canvas.removeEventListener('pointermove',update);
    canvas.removeEventListener('pointerup',end);
    canvas.removeEventListener('pointercancel',end);
    canvas.removeEventListener('lostpointercapture',end);
    controls.remove();
    actions.remove();
  };
}
