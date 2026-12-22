import type { CityMovementInput as Point } from '@rongcheng/shared';
import { currentStreet, followRoute, turnPreview, type TurnPreview } from '../simulation/v9-route.ts';

export type Place = Point & { name:string; arrivalArea?:readonly [number,number,number,number] };
export type RouteView = TurnPreview & {
  goal?: Place;
  manual: boolean;
  status: 'idle'|'searching'|'ready'|'unavailable'|'arrived';
  points: readonly Point[];
  next?:Point;
  meters?:number;
  currentStreet?:string;
  rerouting?:boolean;
};
type Plan = (a:Point,b:Point,cb:(points:Point[]|undefined)=>void)=>void;
const idle:RouteView={manual:false,status:'idle',points:[]};

export function createRouteGuidance(plan:Plan,canTraverse?:(a:Point,b:Point)=>boolean) {
  let manual:Place|undefined, view=idle, key='', revision=0;
  let next=1, lastAttempt=-Infinity, waiting=false;
  let attemptedAt:Point|undefined;
  let path:Point[]=[], lastPosition:Point|undefined;
  const snapshot=(position:Point)=>{
    const street=currentStreet(position,view.currentStreet);
    if (street!==view.currentStreet) {
      const {currentStreet:old,...rest}=view;
      view=street ? {...rest,currentStreet:street} : rest;
    }
    return view;
  };
  return {
    select(place:Place|undefined) { manual=place; },
    update(position:Point, delivery:Place|undefined, nearDelivery:boolean, now=performance.now()):RouteView {
      const goal=manual ?? delivery;
      const goalKey=goal ? `${goal.x},${goal.z},${goal.name},${Boolean(manual)}` : '';
      if (goalKey!==key) {
        key=goalKey; revision++; lastAttempt=-Infinity; attemptedAt=undefined; waiting=false;
        view=goal ? {goal,manual:Boolean(manual),status:'searching',points:[]} : idle;
      }
      if (!goal) return snapshot(position);
      const straight=Math.hypot(goal.x-position.x,goal.z-position.z);
      // The route ends before the first step. Do not send a pedestrian back
      // down the stairs after walking on to the entrance platform.
      const area=manual?.arrivalArea;
      const inside=area && position.x>=area[0] && position.z>=area[1]
        && position.x<=area[2] && position.z<=area[3];
      // A wall can separate two adjacent entrances. Keep a small exit buffer
      // to avoid toggling between arrival and searching at a destination.
      const close=straight<(view.status==='arrived'?4:2.4);
      if (manual ? inside || (close && (!canTraverse || canTraverse(position,goal))) : nearDelivery) {
        if (view.status!=='arrived') { revision++;view={goal,manual:Boolean(manual),status:'arrived',points:[],meters:0}; }
        return snapshot(position);
      }
      if (view.status==='arrived') {
        view={goal,manual:Boolean(manual),status:'searching',points:[]};
        lastAttempt=-Infinity;
        attemptedAt=undefined;
        waiting=false;
      }
      if (view.status==='ready') {
        if (lastPosition?.x===position.x && lastPosition.z===position.z) return view;
        let result=followRoute(position,path,next,canTraverse);
        // At 16 m/s a 300 ms worker round-trip already moves the rider
        // beyond the 4 m drift limit. On the first update only, re-anchor
        // the remaining leg to the rider if the connector is actually open.
        // Keep the new origin so the next tick doesn't reject the same route.
        if (!lastPosition && result.offRoute>4
            && Math.hypot(position.x-path[0]!.x,position.z-path[0]!.z)<=8
            && canTraverse?.(position,path[result.next]!)) {
          path=[{x:position.x,z:position.z},...path.slice(result.next)];
          result=followRoute(position,path,1,canTraverse);
        }
        next=result.next;
        lastPosition={x:position.x,z:position.z};
        // Drift alone cannot detect crossing a narrow wall. Never draw a
        // connector through a wall during the worker's re-plan cooldown.
        if (result.offRoute>4 || (canTraverse && !canTraverse(position,path[next]!))) {
          view={goal,manual:Boolean(manual),status:'searching',points:[],rerouting:true};
        } else {
          const points=[result.projection,...path.slice(next)];
          const preview=turnPreview(points,lastPosition);
          // Preserve road bearings even when the rider is beside the line.
          // The displayed line itself starts at their actual position.
          points[0]=lastPosition;
          view={goal,manual:Boolean(manual),status:'ready',meters:result.remaining,next:path[next]!,
            points,...preview,...(view.currentStreet && {currentStreet:view.currentStreet})};
        }
      }
      if (view.status==='unavailable' && !manual) {
        if (!canTraverse || canTraverse(position,goal)) view={...view,meters:straight,next:goal};
        else if (view.next) view={goal,manual:false,status:'unavailable',points:[]};
      }
      const moved=attemptedAt ? Math.hypot(position.x-attemptedAt.x,position.z-attemptedAt.z) : Infinity;
      const expired=waiting && now-lastAttempt>6000;
      if (now-lastAttempt>850 && (!attemptedAt || expired
          || (view.status==='searching' && !waiting) || (view.status==='unavailable' && moved>8))) {
        lastAttempt=now; attemptedAt={x:position.x,z:position.z};
        const request=++revision, lastStart=attemptedAt;
        waiting=true;
        view={goal,manual:Boolean(manual),status:'searching',points:[],...(view.rerouting && {rerouting:true})};
        plan(lastStart,goal,points=>{
          if (request!==revision) return;
          waiting=false;
          next=1;
          path=points ?? [];
          lastPosition=undefined;
          view=points && points.length>=2 ? {goal,manual:Boolean(manual),status:'ready',points,next:points[1]!} :
            {goal,manual:Boolean(manual),status:'unavailable',points:[]};
        });
      }
      return snapshot(position);
    },
  };
}
