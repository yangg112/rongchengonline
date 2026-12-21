import type { CityMovementInput as Point } from '@rongcheng/shared';
import { followRoute, nextTurn } from '../simulation/v9-route.ts';

export type Place = Point & { name:string; arrivalArea?:readonly [number,number,number,number] };
export type RouteView = {
  goal?: Place;
  manual: boolean;
  status: 'idle'|'searching'|'ready'|'unavailable'|'arrived';
  points: readonly Point[];
  next?:Point;
  meters?:number;
  turn?:ReturnType<typeof nextTurn>;
};
type Plan = (a:Point,b:Point,cb:(points:Point[]|undefined)=>void)=>void;
const idle:RouteView={manual:false,status:'idle',points:[]};

export function createRouteGuidance(plan:Plan,canTraverse?:(a:Point,b:Point)=>boolean) {
  let manual:Place|undefined, view=idle, key='', revision=0;
  let next=1, lastAttempt=-Infinity;
  let attemptedAt:Point|undefined;
  let path:Point[]=[], lastPosition:Point|undefined, drift=0;
  return {
    select(place:Place|undefined) { manual=place; },
    update(position:Point, delivery:Place|undefined, nearDelivery:boolean, now=performance.now()):RouteView {
      const goal=manual ?? delivery;
      const goalKey=goal ? `${goal.x},${goal.z},${goal.name},${Boolean(manual)}` : '';
      if (goalKey!==key) {
        key=goalKey; revision++; lastAttempt=-Infinity; attemptedAt=undefined;
        view=goal ? {goal,manual:Boolean(manual),status:'searching',points:[]} : idle;
      }
      if (!goal) return view;
      const straight=Math.hypot(goal.x-position.x,goal.z-position.z);
      // The route ends before the first step. Do not send a pedestrian back
      // down the stairs after walking on to the entrance platform.
      const area=manual?.arrivalArea;
      const inside=area && position.x>=area[0] && position.z>=area[1]
        && position.x<=area[2] && position.z<=area[3];
      if (manual ? straight<2.4 || inside : nearDelivery) {
        if (view.status!=='arrived') { revision++;view={goal,manual:Boolean(manual),status:'arrived',points:[],meters:0}; }
        return view;
      }
      if (view.status==='arrived') {
        view={goal,manual:Boolean(manual),status:'searching',points:[]};
        lastAttempt=-Infinity;
        attemptedAt=undefined;
      }
      if (view.status==='ready') {
        if (lastPosition?.x===position.x && lastPosition.z===position.z && (drift<=4 || now-lastAttempt<=1000)) return view;
        const result=followRoute(position,path,next,canTraverse);
        next=result.next; drift=result.offRoute;
        lastPosition={x:position.x,z:position.z};
        const points=[result.projection,...path.slice(next)];
        view={...view,meters:result.remaining,next:path[next]!,points,turn:nextTurn(points)};
      }
      const useDirect = view.status==='unavailable' && !manual;
      if (useDirect) view={...view,meters:straight,next:goal};
      const moved=attemptedAt ? Math.hypot(position.x-attemptedAt.x,position.z-attemptedAt.z) : Infinity;
      const expired=view.status==='searching' && now-lastAttempt>6000 && moved>4;
      if (now-lastAttempt>1000 && (!attemptedAt || expired
          || (view.status==='ready' && drift>4) || (view.status==='unavailable' && moved>12))) {
        lastAttempt=now; attemptedAt={x:position.x,z:position.z};
        const request=++revision, lastStart=attemptedAt;
        view={goal,manual:Boolean(manual),status:'searching',points:[]};
        plan(lastStart,goal,points=>{
          if (request!==revision) return;
          next=1;
          path=points ?? [];
          lastPosition=undefined;
          view=points && points.length>=2 ? {goal,manual:Boolean(manual),status:'ready',points,next:points[1]!} :
            {goal,manual:Boolean(manual),status:'unavailable',points:[]};
        });
      }
      return view;
    },
  };
}
