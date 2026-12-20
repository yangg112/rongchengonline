import type { CityMovementInput as Point } from '@rongcheng/shared';
import { followRoute } from '../simulation/v9-route.js';

export type Place = Point & { name:string };
export type RouteView = {
  goal?: Place;
  manual: boolean;
  status: 'idle'|'searching'|'ready'|'unavailable'|'arrived';
  points: readonly Point[];
  next?:Point;
  meters?:number;
};
type Plan = (a:Point,b:Point,cb:(points:Point[]|undefined)=>void)=>void;
const idle:RouteView={manual:false,status:'idle',points:[]};

export function createRouteGuidance(plan:Plan) {
  let manual:Place|undefined, view=idle, key='', revision=0;
  let next=1, lastAttempt=-Infinity;
  let attemptedAt:Point|undefined;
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
      if ((manual ? straight<2.4 : nearDelivery)) {
        if (view.status!=='arrived') { revision++;view={goal,manual:Boolean(manual),status:'arrived',points:[],meters:0}; }
        return view;
      }
      if (view.status==='arrived') {view={...view,status:'searching'}; lastAttempt=-Infinity;}
      let drift=Infinity;
      if (view.status==='ready') {
        const result=followRoute(position,view.points,next);
        next=result.next; drift=result.offRoute;
        view={...view,meters:result.remaining,next:view.points[next]!};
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
          view=points && points.length>=2 ? {goal,manual:Boolean(manual),status:'ready',points,next:points[1]!} :
            {goal,manual:Boolean(manual),status:'unavailable',points:[]};
        });
      }
      return view;
    },
  };
}
