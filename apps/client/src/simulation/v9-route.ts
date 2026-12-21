import type { CityMovementInput as Point } from '@rongcheng/shared';

type Nav = { canStand(x:number,z:number):boolean; canTraverse(a:Point,b:Point):boolean };
const spacing = 2.4;
const distance = (a:Point,b:Point) => Math.hypot(a.x-b.x,a.z-b.z);
type Node = { x:number; z:number; key:string; cost:number; score:number; parent?:Node };

/** Coarse A* with exact traversal checks for every edge and shortcut. */
export function findV9Route(nav:Nav,start:Point,goal:Point,limit=60_000):Point[] | undefined {
  if (!nav.canStand(start.x,start.z) || !nav.canStand(goal.x,goal.z)) return;
  if (nav.canTraverse(start,goal)) return [start,goal];
  const heap:Node[]=[];
  const best=new Map<string,Node>();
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
  const key=(x:number,z:number)=>`${x},${z}`;
  const ix=Math.round(start.x/spacing),iz=Math.round(start.z/spacing);
  for (let x=ix-1;x<=ix+1;x++) for (let z=iz-1;z<=iz+1;z++) {
    const p={x:x*spacing,z:z*spacing};
    if (!nav.canTraverse(start,p)) continue;
    const cost=distance(start,p);
    put({...p,key:key(x,z),cost,score:cost+1.13*distance(p,goal)});
  }
  for (let n=0;n<limit && heap.length;) {
    const at=take();
    if (best.get(at.key)!==at) continue;
    n++;
    if (distance(at,goal)<spacing*2 && nav.canTraverse(at,goal)) {
      const points=[goal];
      for (let node:Node|undefined=at;node;node=node.parent) points.push({x:node.x,z:node.z});
      points.push(start);
      points.reverse();
      // Remove grid stair-stepping while keeping the swept collision radius.
      const result=[start];
      for (let i=0;i<points.length-1;) {
        let j=Math.min(i+42,points.length-1);
        while (j>i+1 && !nav.canTraverse(points[i]!,points[j]!)) j--;
        result.push(points[j]!);
        i=j;
      }
      return result;
    }
    const cx=Math.round(at.x/spacing),cz=Math.round(at.z/spacing);
    for (let x=cx-1;x<=cx+1;x++) for (let z=cz-1;z<=cz+1;z++) {
      if (x===cx && z===cz) continue;
      const p={x:x*spacing,z:z*spacing}, id=key(x,z);
      const cost=at.cost+distance(at,p);
      if ((best.get(id)?.cost ?? Infinity)<=cost || !nav.canTraverse(at,p)) continue;
      put({...p,key:id,cost,score:cost+1.13*distance(p,goal),parent:at});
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

export function nextTurn(points:readonly Point[]) {
  let meters=0;
  for (let i=1;i<points.length-1;i++) {
    const a=points[i-1]!, b=points[i]!, c=points[i+1]!;
    const dx=b.x-a.x, dz=b.z-a.z, ex=c.x-b.x, ez=c.z-b.z;
    meters+=distance(a,b);
    const angle=Math.atan2(dx*ez-dz*ex,dx*ex+dz*ez);
    if (Math.abs(angle)<Math.PI/7) continue;
    const direction=Math.abs(angle)>Math.PI*.8?'掉头':angle>0?'右转':'左转';
    return {meters:Math.ceil(meters),direction};
  }
}
