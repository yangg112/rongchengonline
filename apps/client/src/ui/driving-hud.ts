import type { CityMovementInput as Point } from '@rongcheng/shared';
import type { PlayableMap } from '../renderer/chengdu-playable-scene.js';
import { gears, rideLimit, type GarageState, type RideGear } from '../simulation/garage.js';
import type { RouteView } from './route-guidance.js';

export function createDrivingHud(container:HTMLElement,map:PlayableMap,openMap:()=>void,selectGear:(gear:RideGear)=>void) {
  const nav=document.createElement('button');
  nav.type='button'; nav.className='driving-nav'; nav.hidden=true;
  nav.setAttribute('aria-label','打开 RPhone 导航地图');
  nav.innerHTML=`<svg class="driving-map" aria-hidden="true" preserveAspectRatio="none">
    <image preserveAspectRatio="none"/><polyline class="trace-casing"/><polyline class="trace"/>
    <circle class="trace-goal" r="3"/><g class="trace-player"><circle r="6"/><path d="M0 -4 3.1 3 0 1.5 -3.1 3Z"/></g>
    </svg><span class="drive-north" aria-hidden="true">↑ 北</span><span class="drive-instruction"><span class="drive-turn" aria-hidden="true"></span>
    <span class="drive-copy"><strong></strong><small></small></span></span>`;
  nav.onclick=openMap;
  const el=(selector:string)=>nav.querySelector(selector)!;
  const atlas=el('image'), viewport=el('svg'), tracePlayer=el('.trace-player'), goal=el('.trace-goal');
  const [a,b,c,d]=map.bounds;
  atlas.setAttribute('href',map.url);
  for (const [attr,value] of [['x',a],['y',b],['width',c-a],['height',d-b]] as const) atlas.setAttribute(attr,String(value));
  const directions=el('.drive-turn'), instruction=el('strong'), detail=el('small');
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
  container.append(nav,speedometer);
  let lastKey='',lastPoints:RouteView['points']|undefined;
  function label(node:Element,text:string) { if (node.textContent!==text) node.textContent=text; }
  return {
    route(p:Point,facing:number,route:RouteView|undefined,deliveryAction?:string) {
      nav.hidden=!route?.goal;
      if (!route?.goal) return;
      const key=[p.x,p.z,facing,route.status,route.goal.name,route.meters,route.turn?.direction,deliveryAction].join('|');
      if (key===lastKey && lastPoints===route.points) return;
      lastKey=key; lastPoints=route.points;
      // Frame the next section of the route. Long routes stay centered near
      // the player instead of shrinking the map to show a distant destination.
      const visible=[p];
      for (const point of route.points) {
        if (Math.abs(point.x-p.x)>45 || Math.abs(point.z-p.z)>28) break;
        visible.push(point);
      }
      if (Math.abs(route.goal.x-p.x)<=45 && Math.abs(route.goal.z-p.z)<=28) visible.push(route.goal);
      const minX=Math.min(...visible.map(q=>q.x)), maxX=Math.max(...visible.map(q=>q.x));
      const minZ=Math.min(...visible.map(q=>q.z)), maxZ=Math.max(...visible.map(q=>q.z));
      const aspect=120/76;
      const w=Math.min(c-a,(d-b)*aspect,Math.max(48,maxX-minX+22,(maxZ-minZ+22)*aspect));
      const h=w/aspect;
      const x=Math.max(a,Math.min(c-w,(minX+maxX-w)/2));
      const z=Math.max(b,Math.min(d-h,(minZ+maxZ-h)/2));
      viewport.setAttribute('viewBox',`${x} ${z} ${w} ${h}`);
      const symbolScale=w/120;
      tracePlayer.setAttribute('transform',`translate(${p.x} ${p.z}) rotate(${(Math.PI-facing)*180/Math.PI}) scale(${symbolScale})`);
      goal.setAttribute('cx',String(route.goal.x)); goal.setAttribute('cy',String(route.goal.z));
      goal.setAttribute('r',String(4*symbolScale));
      const points=(route.status==='ready' ? route.points : []).map(q=>`${q.x.toFixed(2)},${q.z.toFixed(2)}`).join(' ');
      for (const line of lines) line.setAttribute('points',points);
      const turn=route.turn && route.turn.meters<=100 ? route.turn : undefined;
      label(directions,route.status==='arrived'?'✓':route.status!=='ready'?'·':
        turn?.direction==='左转'?'↰':turn?.direction==='右转'?'↱':turn?'↶':'↑');
      label(instruction,route.status==='arrived'?(deliveryAction ?? '已抵达'):
        route.status==='searching'?'正在规划路线':route.status==='unavailable'?'暂未找到通行路线':
        turn?`${turn.meters} 米后${turn.direction}`:'沿蓝线前行');
      const meters=route.status==='ready' && route.meters!==undefined ? ` · ${Math.ceil(route.meters)} 米` : '';
      label(detail,route.goal.name+meters);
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
    dispose() { nav.remove();speedometer.remove(); },
  };
}
