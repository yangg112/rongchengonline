import type { CityMovementInput as Point, DeliveryOrderView } from '@rongcheng/shared';
import type { PlayableMap } from '../renderer/chengdu-playable-scene.js';
import type { Place, RouteView } from './route-guidance.js';

type Bounds = PlayableMap['bounds'];
type Mode = 'overview' | 'nearby' | 'route';
type Job = Pick<DeliveryOrderView,'status'|'pickup'|'delivery'>;
type State = { player:Point; facing:number; route:RouteView|undefined; job:Job|undefined };
type Rect = { x:number; y:number; w:number; h:number };
const clamp=(n:number,lo:number,hi:number)=>Math.max(lo,Math.min(hi,n));
const svg='http://www.w3.org/2000/svg';

// Fit the complete detour, not just its endpoints. Keep the same scale in X/Z.
export function focusBounds(bounds:Bounds,points:Point[],nearby=false):Bounds {
  const [a,b,c,d]=bounds;
  const xs=points.map(p=>p.x), zs=points.map(p=>p.z);
  const minX=Math.min(...xs), maxX=Math.max(...xs), minZ=Math.min(...zs), maxZ=Math.max(...zs);
  const ratio=(c-a)/(d-b);
  const h=Math.min(d-b,Math.max(nearby?185:108,(maxZ-minZ)*1.24+32,((maxX-minX)*1.25+55)/ratio));
  const w=h*ratio;
  const x=clamp((maxX+minX-w)/2,a,c-w), z=clamp((maxZ+minZ-h)/2,b,d-h);
  return [x,z,x+w,z+h];
}

function intersects(a:Rect,b:Rect) {
  return Math.abs(a.x-b.x)<(a.w+b.w)/2+3 && Math.abs(a.y-b.y)<(a.h+b.h)/2+3;
}

// Move the callout, never the mapped entrance. Give the player and current
// stop first choice of space. A leader line preserves each true anchor.
function placeLabel(x:number,y:number,w:number,h:number,width:number,height:number,taken:Rect[]) {
  for (const gap of [10,30,52,77]) {
    const dx=gap+w/2, dy=gap+h/2;
    for (const [ox,oy] of [[dx,0],[-dx,0],[0,-dy],[0,dy],[dx,-dy],[-dx,-dy],[dx,dy],[-dx,dy]] as const) {
      const box={x:clamp(x+ox,5+w/2,width-5-w/2),y:clamp(y+oy,5+h/2,height-5-h/2),w,h};
      if (!taken.some(obstacle=>intersects(box,obstacle))) return box;
    }
  }
}

export function createStreetMap(city:PlayableMap,navigate:(goal:Place|undefined)=>void) {
  const root=document.createElement('section');
  root.className='phone-map-section phone-local-section rphone-streets';
  root.innerHTML=`
    <div class="street-toolbar">
      <strong class="phone-map-location"></strong>
      <div class="street-modes" role="group" aria-label="地图范围">
        <button type="button" aria-label="查看街区总览">总览</button>
        <button type="button" aria-label="查看我的附近">附近</button>
        <button type="button" aria-label="查看配送区域">配送</button>
      </div>
    </div>
    <div class="phone-map" role="group" aria-label="成都核心街区与导航路线">
      <img class="phone-v9-map" alt="">
      <svg class="phone-route-overlay" aria-hidden="true" preserveAspectRatio="none">
        <polyline class="route-casing"/><polyline class="route-stroke"/>
      </svg>
      <svg class="street-leaders" aria-hidden="true"></svg>
      <div class="street-labels"></div>
      <span class="phone-pin you" aria-label="你的位置"><svg viewBox="0 0 24 24"><path d="M12 2 3 21l9-4 9 4Z"/></svg></span>
    </div>
    <div class="phone-nav-summary">
      <span class="street-symbol" aria-hidden="true"></span>
      <div class="phone-nav-text"><strong></strong><span></span></div>
      <button type="button" class="phone-read phone-nav-action" aria-label="结束导航"></button>
    </div>
    <div class="phone-places" role="group" aria-label="地标导航"></div>
    <a class="phone-map-attribution" href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener"></a>`;
  const find=<T extends Element=HTMLElement>(selector:string)=>root.querySelector<T>(selector)!;
  const map=find('.phone-map'), image=find<HTMLImageElement>('img'), player=find('.you');
  const overlay=find<SVGSVGElement>('.phone-route-overlay'), leaders=find<SVGSVGElement>('.street-leaders');
  const labels=find('.street-labels'), summary=find('.phone-nav-summary');
  const end=find<HTMLButtonElement>('.phone-nav-action');
  const modes=[...root.querySelectorAll<HTMLButtonElement>('.street-modes button')];
  const [a,b,c,d]=city.bounds;
  map.style.aspectRatio=String((c-a)/(d-b));
  image.src=city.url;
  find('a').textContent=city.attribution;

  let mode:Mode|undefined, last:State|undefined, lastKey='';
  const options:Mode[]=['overview','nearby','route'];
  modes.forEach((button,i)=>button.onclick=()=>{mode=options[i]; draw();});
  function select(place:Place|undefined) {
    mode=place?'route':undefined;
    navigate(place);
    if (place && last?.route?.manual && last.route.goal?.name===place.name) draw();
  }
  end.onclick=()=>select(undefined);
  const shortcuts=city.exits.map(exit=>{
    const button=document.createElement('button');
    button.type='button';
    button.className='phone-place';
    button.textContent=exit.name;
    button.onclick=()=>select(exit);
    find('.phone-places').append(button);
    return button;
  });

  function draw() {
    const width=map.clientWidth, height=map.clientHeight;
    if (!last || !width || !height) return;
    const {player:p,route,job,facing}=last;
    const manual=route?.manual ? route.goal : undefined;
    const goal=route?.goal;
    const path=route?.status==='ready'?route.points:[];
    const active=manual || job;
    if (mode==='route' && !active) mode=undefined;
    const selected=mode ?? (active?'route':'overview');
    modes.forEach((button,i)=>button.setAttribute('aria-pressed',String(options[i]===selected)));
    const fit=modes[2]!;
    fit.hidden=!active;
    fit.textContent=manual?'全程':'配送';
    fit.setAttribute('aria-label',manual?'查看导航全程':'查看配送区域');
    const targets=manual?[manual]:job?[job.pickup,job.delivery]:[];
    const [x,z,X,Z]=selected==='overview' ? city.bounds :
      focusBounds(city.bounds,selected==='nearby'?[p]:[p,...path,...targets],selected==='nearby');
    find('.phone-map-location').textContent='当前位置 · '+(route?.currentStreet??city.districtAt(p.x,p.z).name);
    if (selected==='overview') image.removeAttribute('style');
    else Object.assign(image.style,{left:`${(a-x)*100/(X-x)}%`,top:`${(b-z)*100/(Z-z)}%`,
      width:`${(c-a)*100/(X-x)}%`,height:`${(d-b)*100/(Z-z)}%`});
    overlay.setAttribute('viewBox',`${x} ${z} ${X-x} ${Z-z}`);
    const coords=path.map(q=>`${q.x.toFixed(2)},${q.z.toFixed(2)}`).join(' ');
    for (const line of overlay.querySelectorAll('polyline')) line.setAttribute('points',coords);
    const screen=(q:Point)=>({x:(q.x-x)*width/(X-x),y:(q.z-z)*height/(Z-z)});
    const here=screen(p);
    const px=clamp(here.x,12,width-12), py=clamp(here.y,12,height-12);
    player.style.left=px+'px';
    player.style.top=py+'px';
    player.style.setProperty('--marker-angle',`${Math.round((Math.PI-facing)*180/Math.PI)}deg`);
    const markers:{point:Place;kind:string;text:string}[]=[];
    if (job && !manual) {
      if (job.status==='heading_to_pickup') markers.push({
        point:{...job.pickup,name:job.pickup.name ?? '取餐点'},kind:'pickup',text:'取'});
      markers.push({point:{...job.delivery,name:job.delivery.name ?? '送达点'},kind:'delivery',text:'送'});
    }
    if (manual) markers.push({point:manual,kind:'destination',text:'终'});
    for (const point of city.exits) {
      if (point.name!==manual?.name) markers.push({point,kind:'wayfinding',text:''});
    }
    labels.replaceChildren();
    leaders.replaceChildren();
    const taken:Rect[]=[{x:px,y:py,w:27,h:27}];
    const visible=markers.filter(({point})=>{
      const pos=screen(point);
      if (pos.x<0 || pos.x>width || pos.y<0 || pos.y>height) return false;
      taken.push({...pos,w:9,h:9});
      return true;
    });
    const pending=visible.map(({point,kind,text})=>{
      const tag=document.createElement(kind==='wayfinding'?'button':'span');
      tag.className='street-label '+kind;
      if (text) {
        const icon=document.createElement('b');
        icon.textContent=text;
        tag.append(icon);
      }
      tag.append(point.name);
      if (tag instanceof HTMLButtonElement) {
        tag.type='button';
        tag.setAttribute('aria-label','导航至'+point.name);
        tag.onclick=()=>select(point);
      }
      labels.append(tag);
      return {tag,point,kind};
    });
    const sizes=pending.map(({tag})=>({w:tag.offsetWidth,h:tag.offsetHeight}));
    pending.forEach(({tag,point,kind},i)=>{
      const pos=screen(point), size=sizes[i]!;
      const box=placeLabel(pos.x,pos.y,size.w,size.h,width,height,taken);
      if (!box) {tag.hidden=true;return;}
      taken.push(box);
      tag.style.left=box.x+'px';
      tag.style.top=box.y+'px';
      const line=document.createElementNS(svg,'line');
      line.setAttribute('x1',String(pos.x));line.setAttribute('y1',String(pos.y));
      line.setAttribute('x2',String(box.x));line.setAttribute('y2',String(box.y));
      const dot=document.createElementNS(svg,'circle');
      dot.setAttribute('cx',String(pos.x));dot.setAttribute('cy',String(pos.y));
      dot.setAttribute('r',kind==='wayfinding'?'3.6':'5');
      dot.setAttribute('class',kind);
      leaders.append(line,dot);
    });
    shortcuts.forEach((button,i)=>button.setAttribute('aria-pressed',String(city.exits[i]?.name===manual?.name)));
    summary.dataset.status=route?.status ?? 'idle';
    const turn=route?.turn;
    const second=route?.followingTurn;
    const instruction=turn?`${turn.meters} 米后${turn.direction}`+
      (second && turn.meters<=80 ? `，再行 ${second.meters} 米${second.direction}`:''):'沿蓝线前行';
    find('.street-symbol').textContent=route?.status==='arrived'?'✓':turn?.direction==='右转'?'↱':
      turn?.direction==='左转'?'↰':turn?'↶':goal?'↑':'◎';
    find('.phone-nav-text strong').textContent=goal?(manual?'导航至 · ':'')+goal.name:'探索成都核心街区';
    find('.phone-nav-text span').textContent=route?.status==='searching'?(route.rerouting?'正在重新规划路线…':'正在查找可通行路线…'):
      route?.status==='ready'?instruction+(route.meters===undefined?'':` · 剩余 ${Math.ceil(route.meters)} 米`):
      route?.status==='unavailable'?'暂未找到可通行路线':route?.status==='arrived'?'已抵达目的地':'点选地标开始导航';
    end.hidden=!manual;
    end.textContent=job?'返回配送':'结束导航';
    end.setAttribute('aria-label',job?'结束导航，返回配送':'结束导航');
  }
  const observer=new ResizeObserver(draw);
  observer.observe(map);
  return {
    root,
    update(state:State) {
      const {player,route,job,facing}=state;
      const key=[player.x,player.z,facing,route?.goal?.name,route?.status,route?.meters,job?.status,job?.pickup.name].join('|');
      const redraw=lastKey!==key || last?.route?.points!==route?.points;
      last=state;
      lastKey=key;
      if (redraw) draw();
    },
    dispose() { observer.disconnect(); },
  };
}
