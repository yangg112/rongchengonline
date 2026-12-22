import type { CityMovementInput as Point } from '@rongcheng/shared';
import type { PlayableMap } from '../renderer/chengdu-playable-scene.js';
import { gears, rideLimit, type GarageState, type RideGear } from '../simulation/garage.js';
import type { RouteView } from './route-guidance.js';

type HudMap=Pick<PlayableMap,'bounds'|'url'> & Partial<Pick<PlayableMap,'exits'>>;

export function createDrivingHud(container:HTMLElement,map:HudMap,openMap:()=>void,openGarage:()=>void,selectGear:(gear:RideGear)=>void) {
  const nav=document.createElement('button');
  nav.type='button'; nav.className='driving-nav'; nav.hidden=false;
  nav.setAttribute('aria-label','打开 RPhone 导航地图');
  nav.innerHTML=`<svg class="driving-map" aria-hidden="true" preserveAspectRatio="none">
    <image preserveAspectRatio="none"/><g class="drive-places"/><polyline class="trace-casing"/><polyline class="trace"/>
    <circle class="trace-bend" visibility="hidden"/><circle class="trace-goal" r="3"/><g class="trace-player"><circle r="6"/><path d="M0 -4 3.1 3 0 1.5 -3.1 3Z"/></g>
    </svg><span class="drive-north" aria-hidden="true">↑ 北</span><span class="drive-instruction"><span class="drive-turn" aria-hidden="true"></span>
    <span class="drive-copy"><strong></strong><small></small></span><span class="drive-after" hidden></span></span>`;
  nav.onclick=openMap;
  const el=(selector:string)=>nav.querySelector(selector)!;
  const atlas=el('image'), viewport=el('svg'), tracePlayer=el('.trace-player'), goal=el('.trace-goal');
  const [a,b,c,d]=map.bounds;
  atlas.setAttribute('href',map.url);
  for (const [attr,value] of [['x',a],['y',b],['width',c-a],['height',d-b]] as const) atlas.setAttribute(attr,String(value));
  const directions=nav.querySelector<HTMLElement>('.drive-turn')!, instruction=el('strong'), detail=el('small');
  const after=nav.querySelector<HTMLElement>('.drive-after')!,bend=el('.trace-bend');
  const places=(map.exits??[]).map(point=>{
    const tag=document.createElementNS('http://www.w3.org/2000/svg','text');
    tag.textContent=point.name;
    el('.drive-places').append(tag);
    return {point,tag};
  });
  const lines=[...nav.querySelectorAll('polyline')];
  const speedometer=document.createElement('section');
  speedometer.className='drive-speed'; speedometer.hidden=true;
  speedometer.setAttribute('aria-label','骑行调速');
  const speed=document.createElement('output');
  speed.setAttribute('aria-label','当前车速');
  const group=document.createElement('div');
  group.className='drive-gears';
  const buttons=gears.map((mode,i)=>{
    const button=document.createElement('button');
    button.type='button'; button.textContent=mode;
    button.title=`${i+1} · ${mode}`;
    button.onclick=()=>selectGear(i as RideGear);
    group.append(button);
    return button;
  });
  speedometer.append(speed,group);
  const garage=document.createElement('button');
  garage.type='button'; garage.className='driving-garage';
  garage.innerHTML='<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M2 10 12 4l10 6v10H2V10Zm5 10v-8h10v8m-10-4h10"/></svg>车库 <kbd>G</kbd>';
  garage.setAttribute('aria-label','打开 RPhone 车库');
  garage.onclick=openGarage;
  container.append(nav,garage,speedometer);
  let lastKey='',lastPoints:RouteView['points']|undefined;
  function label(node:Element,text:string) { if (node.textContent!==text) node.textContent=text; }
  return {
    route(p:Point,facing:number,route:RouteView|undefined,district:string,guideAngle?:number,deliveryAction?:string) {
      // Looking around changes the next-leg bearing even while the rider is stationary.
      const rotation=route?.status==='ready' && guideAngle!==undefined
        ? `rotate(${Math.round(guideAngle*180/Math.PI)}deg)` : '';
      if (directions.style.transform!==rotation) directions.style.transform=rotation;
      const key=route?.goal
        ? [p.x,p.z,facing,route.status,route.goal.name,route.meters,route.turn?.direction,route.currentStreet,deliveryAction].join('|')
        : [Math.round(p.x*10),Math.round(p.z*10),Math.round(facing*100),district,route?.currentStreet].join('|');
      if (key===lastKey && lastPoints===route?.points) return;
      lastKey=key; lastPoints=route?.points;
      // Frame the next section of the route. Long routes stay centered near
      // the player instead of shrinking the map to show a distant destination.
      const aspect=120/76;
      const span=route?.goal ? Math.max(Math.abs(route.goal.x-p.x),Math.abs(route.goal.z-p.z)*aspect) : 0;
      const extent=map.exits ? Math.min(340,Math.max(124,span*1.42)) : 124;
      const visible=[p];
      // Clip the look-ahead by distance, interpolating the final segment
      // instead of making the map jump as distant bends enter the frame.
      let budget=extent*.68;
      for (const point of route?.points ?? []) {
        const last=visible.at(-1)!;
        const dx=point.x-last.x,dz=point.z-last.z,cost=Math.hypot(dx,dz*aspect);
        if (cost>budget) {
          visible.push({x:last.x+dx*budget/cost,z:last.z+dz*budget/cost});
          break;
        }
        visible.push(point);budget-=cost;
      }
      if (route?.goal && span<=extent*.75) visible.push(route.goal);
      const minX=Math.min(...visible.map(q=>q.x)), maxX=Math.max(...visible.map(q=>q.x));
      const minZ=Math.min(...visible.map(q=>q.z)), maxZ=Math.max(...visible.map(q=>q.z));
      // v9 uses metres. A 62 m crop showed only paving in the square.
      // The older atlases use compressed world units.
      const w=Math.min(c-a,(d-b)*aspect,route?.goal
        ? Math.max(extent,maxX-minX+22,(maxZ-minZ+22)*aspect)
        : map.exits ? 480 : 62);
      const h=w/aspect;
      const x=Math.max(a,Math.min(c-w,(minX+maxX-w)/2));
      const z=Math.max(b,Math.min(d-h,(minZ+maxZ-h)/2));
      viewport.setAttribute('viewBox',`${x} ${z} ${w} ${h}`);
      const symbolScale=w/120;
      const px=(p.x-x)/symbolScale, py=(p.z-z)/symbolScale;
      // Leave space for the north badge, player and previously placed names.
      const used:[number,number,number][]=[[14,8,15],[px,py,9]];
      for (const {point,tag} of places) {
        const tx=(point.x-x)/symbolScale, ty=(point.z-z)/symbolScale;
        const half=point.name.length*3.6;
        const show=!route?.goal && tx>half+2 && tx<118-half && ty>6 && ty<70 &&
          used.every(([u,v,r])=>Math.abs(tx-u)>r+half+2 || Math.abs(ty-v)>13);
        tag.setAttribute('visibility',show?'visible':'hidden');
        if (show) {
          used.push([tx,ty,half]);
          tag.setAttribute('transform',`translate(${point.x} ${point.z}) scale(${symbolScale})`);
        }
      }
      tracePlayer.setAttribute('transform',`translate(${p.x} ${p.z}) rotate(${(Math.PI-facing)*180/Math.PI}) scale(${symbolScale})`);
      if (route?.goal) {
        goal.setAttribute('cx',String(route.goal.x)); goal.setAttribute('cy',String(route.goal.z));
        goal.setAttribute('r',String(4*symbolScale));
      }
      goal.setAttribute('visibility',route?.goal?'visible':'hidden');
      const corner=route?.turnPoint;
      const mark=corner && Math.hypot(corner.x-p.x,corner.z-p.z)>symbolScale*10 &&
        corner.x>x+symbolScale*5 && corner.x<x+w-symbolScale*5 &&
        corner.z>z+symbolScale*5 && corner.z<z+h-symbolScale*5;
      bend.setAttribute('visibility',mark?'visible':'hidden');
      if (mark) {
        bend.setAttribute('cx',String(corner.x));bend.setAttribute('cy',String(corner.z));
        bend.setAttribute('r',String(symbolScale*3.3));
      }
      const points=(route?.status==='ready' ? route.points : []).map(q=>`${q.x.toFixed(2)},${q.z.toFixed(2)}`).join(' ');
      for (const line of lines) line.setAttribute('points',points);
      const turn=route?.turn && route.turn.meters<=160 ? route.turn : undefined;
      const following=turn && turn.meters<=80 && route?.followingTurn;
      after.hidden=!following;
      if (following) label(after,`再行 ${following.meters} 米\n${following.direction}`);
      nav.dataset.guidance=route?.status??'idle';
      label(directions,!route?.goal?'◎':route.status==='arrived'?'✓':route.status!=='ready'?'·':'↑');
      label(instruction,!route?.goal?district:route.status==='arrived'?(deliveryAction ?? '已抵达'):
        route.status==='searching'?(route.rerouting?'正在重新规划':'正在规划路线'):route.status==='unavailable'?'暂未找到通行路线':
        turn?(turn.meters<=4?'现在'+turn.direction:`${turn.meters} 米后${turn.direction}`):
        (route.meters??Infinity)<40?'前方到达目的地':'沿蓝线前行');
      const meters=route?.status==='ready' && route.meters!==undefined ? ` · ${Math.ceil(route.meters)} 米` : '';
      label(detail,route?.goal ? route.goal.name+meters : route?.currentStreet??'打开 RPhone 地图');
    },
    speed(garage:GarageState,mounted:boolean,velocity:number) {
      speedometer.hidden=!mounted;
      if (!mounted) return;
      label(speed,`${Math.round(velocity*3.6)} km/h · 限 ${Math.round(rideLimit(garage)*3.6)}`);
      buttons.forEach((button,i)=>{
        const value=String(i===garage.gear);
        if (button.getAttribute('aria-pressed')!==value) button.setAttribute('aria-pressed',value);
      });
    },
    dispose() { nav.remove();garage.remove();speedometer.remove(); },
  };
}
