import type { CityMovementInput as Point } from '@rongcheng/shared';
import { lanes, namedRoads, type RoadLine } from './v9-route-roads.ts';

type Nav = { canStand(x:number,z:number):boolean; canTraverse(a:Point,b:Point):boolean };
const spacing = 2.4;
const distance = (a:Point,b:Point) => Math.hypot(a.x-b.x,a.z-b.z);
type Node = Point & { key:number; cost:number; score:number; parent?:Node };
// Coordinates are small signed integers in the v9 planning grid. Keep the
// decimal world coordinates out of the lookup keys.
const key=(x:number,z:number)=>x*65536+z;

function roadSegments(lines:readonly RoadLine[]) {
  return lines.flatMap(([street,radius,...points])=>{
    const segments=[];
    for (let i=2;i<points.length;i+=2) {
      const x=points[i-2]!/10,z=points[i-1]!/10;
      const dx=points[i]!/10-x,dz=points[i+1]!/10-z;
      const lengthSquared=dx*dx+dz*dz;
      if (lengthSquared) segments.push({street,radius:radius/10,x,z,dx,dz,lengthSquared});
    }
    return segments;
  });
}
type Road = ReturnType<typeof roadSegments>[number];
function axisDistance(x:number,z:number,road:Road) {
  const ox=x-road.x,oz=z-road.z;
  const t=Math.max(0,Math.min(1,(ox*road.dx+oz*road.dz)/road.lengthSquared));
  return Math.hypot(ox-road.dx*t,oz-road.dz*t);
}

let streets:Road[]|undefined;
/** Only label named surface roads within their rendered width; retain a
 * near-tie at a junction rather than alternating names as the rider moves. */
export function currentStreet(position:Point,previous?:string) {
  streets??=roadSegments(namedRoads);
  let name:string|undefined, best=Infinity;
  for (const road of streets) {
    const gap=axisDistance(position.x,position.z,road);
    if (gap>road.radius) continue;
    const score=gap-(road.street===previous?1:0);
    if (score<best) {name=road.street;best=score;}
  }
  return name;
}

// Rasterise once per planner worker. A mapped road is a preference only:
// neither an approximate road width nor its centreline can override the
// collision grid. Walkable courtyards and narrow approaches remain usable.
function buildRoadCosts() {
  const costs=new Map<number,number>();
  for (const r of roadSegments([...namedRoads,...lanes])) {
    const left=Math.ceil((r.x+Math.min(0,r.dx)-r.radius)/spacing);
    const right=Math.floor((r.x+Math.max(0,r.dx)+r.radius)/spacing);
    const top=Math.ceil((r.z+Math.min(0,r.dz)-r.radius)/spacing);
    const bottom=Math.floor((r.z+Math.max(0,r.dz)+r.radius)/spacing);
    for (let x=left;x<=right;x++) for (let z=top;z<=bottom;z++) {
      const d=axisDistance(x*spacing,z*spacing,r);
      if (d>r.radius) continue;
      const penalty=(r.radius>4.5 ? 0 : r.radius>3 ? .07 : .14)+.14*(d/r.radius)**2;
      const id=key(x,z);
      if (penalty<(costs.get(id)??Infinity)) costs.set(id,penalty);
    }
  }
  return costs;
}
let roads:Map<number,number>|undefined;

function travelCost(nav:Nav) {
  const surface=roads??=buildRoadCosts();
  const cache=new Map<number,number>();
  return (x:number,z:number)=>{
    const id=key(x,z);
    const known=cache.get(id);
    if (known!==undefined) return known;
    const a=x*spacing,b=z*spacing;
    const clear=nav.canStand(a-1.45,b) && nav.canStand(a+1.45,b)
      && nav.canStand(a,b-1.45) && nav.canStand(a,b+1.45);
    const cost=1+(surface.get(id)??.8)+(clear?0:1);
    cache.set(id,cost);
    return cost;
  };
}

// Greedy string pulling alone cuts corners, including a common shortcut
// through the back alleys south of Chunxi Road. Compare the cost of the
// candidate line to the chain it replaces before checking every collision.
function simplify(points:Point[],nav:Nav,cost:ReturnType<typeof travelCost>) {
  const sample=(p:Point)=>cost(Math.round(p.x/spacing),Math.round(p.z/spacing));
  const cumulative=[0];
  for (let i=1;i<points.length;i++) {
    const from=points[i-1]!,to=points[i]!;
    cumulative.push(cumulative[i-1]!+distance(from,to)*(sample(from)+sample(to))*.5);
  }
  function shortcut(i:number,j:number) {
    const a=points[i]!,b=points[j]!,len=distance(a,b);
    const budget=(cumulative[j]!-cumulative[i]!)*1.04+2;
    const count=Math.ceil(len/spacing);
    let weight=0;
    for (let k=0;k<count;k++) {
      const t=(k+.5)/count;
      const x=a.x+(b.x-a.x)*t,z=a.z+(b.z-a.z)*t;
      weight+=cost(Math.round(x/spacing),Math.round(z/spacing))*len/count;
      if (weight>budget) return false;
    }
    if (!nav.canTraverse(a,b) || !len) return false;
    // Keep the swept line clear on either side too. A single diagonal can
    // skim a corner that blocks the same leg when approached a step later.
    // If no wider option exists, retain the tested A* edges at the doorway.
    const dx=(b.z-a.z)*.65/len,dz=(a.x-b.x)*.65/len;
    return nav.canTraverse({x:a.x+dx,z:a.z+dz},{x:b.x+dx,z:b.z+dz})
      && nav.canTraverse({x:a.x-dx,z:a.z-dz},{x:b.x-dx,z:b.z-dz});
  }
  const result=[points[0]!];
  for (let i=0;i<points.length-1;) {
    let j=Math.min(i+42,points.length-1);
    while (j>i+1 && !shortcut(i,j)) j--;
    result.push(points[j]!);
    i=j;
  }
  return result;
}

// Increase the progress bias on cross-city searches. Local directions retain
// the original balance between following streets and shortening the route.
function routeHeuristic(directMetres:number) {
  const blend=Math.max(0,Math.min(1,(directMetres-1500)/700));
  return 1.38+.47*blend;
}

export function findV9Route(nav:Nav,start:Point,goal:Point,limit=180_000):Point[] | undefined {
  if (!nav.canStand(start.x,start.z) || !nav.canStand(goal.x,goal.z)) return;
  if (nav.canTraverse(start,goal)) return [start,goal];
  const heuristic=routeHeuristic(distance(start,goal));
  const costAt=travelCost(nav);
  const heap:Node[]=[];
  const best=new Map<number,Node>();
  const closed=new Set<number>();
  const put=(node:Node)=>{
    best.set(node.key,node);
    let i=heap.length;
    heap.push(node);
    while (i>0) {
      const p=(i-1)>>1;
      if (heap[p]!.score<=node.score) break;
      heap[i]=heap[p]!;
      i=p;
    }
    heap[i]=node;
  };
  function take() {
    const head=heap[0]!, tail=heap.pop()!;
    if (heap.length) {
      let i=0;
      while (i*2+1<heap.length) {
        let ch=i*2+1;
        if (ch+1<heap.length && heap[ch+1]!.score<heap[ch]!.score) ch++;
        if (heap[ch]!.score>=tail.score) break;
        heap[i]=heap[ch]!;
        i=ch;
      }
      heap[i]=tail;
    }
    return head;
  }
  const ix=Math.round(start.x/spacing),iz=Math.round(start.z/spacing);
  for (let x=ix-1;x<=ix+1;x++) for (let z=iz-1;z<=iz+1;z++) {
    const p={x:x*spacing,z:z*spacing};
    if (!nav.canTraverse(start,p)) continue;
    const cost=distance(start,p);
    put({...p,key:key(x,z),cost,score:cost+heuristic*distance(p,goal)});
  }
  for (let n=0;n<limit && heap.length;) {
    const at=take();
    if (best.get(at.key)!==at) continue;
    closed.add(at.key);
    n++;
    if (distance(at,goal)<spacing*2 && nav.canTraverse(at,goal)) {
      const points=[goal];
      for (let node:Node|undefined=at;node;node=node.parent) points.push({x:node.x,z:node.z});
      points.push(start);
      points.reverse();
      return simplify(points,nav,costAt);
    }
    const cx=Math.round(at.x/spacing),cz=Math.round(at.z/spacing);
    for (let x=cx-1;x<=cx+1;x++) for (let z=cz-1;z<=cz+1;z++) {
      if (x===cx && z===cz) continue;
      const p={x:x*spacing,z:z*spacing}, id=key(x,z);
      if (closed.has(id)) continue;
      const cost=at.cost+distance(at,p)*costAt(x,z);
      if ((best.get(id)?.cost ?? Infinity)<=cost || !nav.canTraverse(at,p)) continue;
      put({...p,key:id,cost,score:cost+heuristic*distance(p,goal),parent:at});
    }
  }
}

export function routeLength(points:readonly Point[]):number {
  let length=0;
  for (let i=1;i<points.length;i++) length+=distance(points[i-1]!,points[i]!);
  return length;
}

function project(position:Point,a:Point,b:Point) {
  const x=b.x-a.x,z=b.z-a.z;
  const t=Math.min(1,Math.max(0,((position.x-a.x)*x+(position.z-a.z)*z)/(x*x+z*z || 1)));
  const point={x:a.x+x*t,z:a.z+z*t};
  return {t,point,gap:distance(position,point)};
}

export function followRoute(position:Point,points:readonly Point[],active=1,canTraverse?:Nav['canTraverse']) {
  let next=Math.max(1,active);
  let segment=project(position,points[next-1]!,points[next]!);
  // A missed turn can put the player back on the previous stretch. Only
  // rejoin an adjacent stretch when its corner is reachable from this side.
  while (next>1 && segment.gap>1.4) {
    const corner=points[next-1]!;
    const back=project(position,points[next-2]!,corner);
    if (back.gap>1.4 || back.gap>=segment.gap || (canTraverse && !canTraverse(position,corner))) break;
    segment=back;
    next--;
  }
  // Match adjacent segments only. At a hairpin a more distant leg of the
  // same route can be close in plan but separated by a wall.
  while (next<points.length-1) {
    const corner=points[next]!, end=points[next+1]!;
    const ahead=project(position,corner,end);
    const passed=ahead.t>0 && ahead.gap<1.4 && ahead.gap<segment.gap;
    if ((!passed && distance(position,corner)>=1.4) || (canTraverse && !canTraverse(position,end))) break;
    segment=ahead;
    next++;
  }
  const remaining=distance(position,points[next]!)+routeLength(points.slice(next));
  return {next,offRoute:segment.gap,remaining,projection:segment.point};
}

export type Turn = {meters:number;direction:'左转'|'右转'|'掉头'};
export type TurnPreview = {turn?:Turn;turnPoint?:Point;followingTurn?:Turn};

/** Use the same route for both displays. Small bends on the same corner
 * count as a single turn. An immediate second instruction is leg-relative. */
export function turnPreview(points:readonly Point[],from:Point=points[0]!):TurnPreview {
  const bends:{at:number;angle:number;point:Point}[]=[];
  let meters=0;
  for (let i=1;i<points.length-1;i++) {
    const a=points[i-1]!, b=points[i]!, c=points[i+1]!;
    const dx=b.x-a.x, dz=b.z-a.z, ex=c.x-b.x, ez=c.z-b.z;
    meters+=distance(i===1?from:a,b);
    if ((!dx && !dz) || (!ex && !ez)) continue;
    const angle=Math.atan2(dx*ez-dz*ex,dx*ex+dz*ez);
    if (Math.abs(angle)<.08) continue;
    const prior=bends.at(-1);
    if (prior && meters-prior.at<9 && angle*prior.angle>0) prior.angle+=angle;
    else bends.push({at:meters,point:b,angle});
  }
  const [first,second]=bends.filter(b=>Math.abs(b.angle)>=Math.PI/7);
  if (!first) return {};
  const direction=(angle:number):Turn['direction']=>Math.abs(angle)>Math.PI*.8?'掉头':angle>0?'右转':'左转';
  return {
    turn:{meters:Math.ceil(first.at),direction:direction(first.angle)},
    turnPoint:first.point,
    ...(second && second.at-first.at<=65 && {
      followingTurn:{meters:Math.ceil(second.at-first.at),direction:direction(second.angle)},
    }),
  };
}

export function nextTurn(points:readonly Point[]) {
  return turnPreview(points).turn;
}
