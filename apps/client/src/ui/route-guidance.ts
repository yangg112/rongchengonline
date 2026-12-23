import type { CityMovementInput as Point } from '@rongcheng/shared';
import { vehicles } from '../simulation/garage.ts';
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
const fastestRide=Math.max(...Object.values(vehicles).map(vehicle=>vehicle.speeds[2]));
const ordinaryDrift=4;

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
        // A long calculation may return after the rider has moved past
        // the normal drift limit. Allow one collision-tested rejoin, with
        // a budget based on the elapsed time and the fastest in-game ride.
        // Cap the offset even if rendering was paused.
        const joinBudget=Math.min(32,Math.max(8,fastestRide*(now-lastAttempt)/1000));
        if (!lastPosition && canTraverse && result.offRoute>ordinaryDrift
            && Math.hypot(position.x-path[0]!.x,position.z-path[0]!.z)<=joinBudget) {
          const projected=result.projection, waypoint=path[result.next]!;
          const tail=path.slice(result.next);
          if (canTraverse(position,waypoint)) {
            path=[{x:position.x,z:position.z},...tail];
            result=followRoute(position,path,1,canTraverse);
          } else if ((projected.x!==waypoint.x || projected.z!==waypoint.z)
              && canTraverse(position,projected) && canTraverse(projected,waypoint)) {
            path=[{x:position.x,z:position.z},projected,...tail];
            result=followRoute(position,path,1,canTraverse);
          }
        }
        next=result.next;
        lastPosition={x:position.x,z:position.z};
        // Drift alone cannot detect crossing a narrow wall. Never draw a
        // connector through a wall during the worker's re-plan cooldown.
        if (result.offRoute>ordinaryDrift || (canTraverse && !canTraverse(position,path[next]!))) {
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
