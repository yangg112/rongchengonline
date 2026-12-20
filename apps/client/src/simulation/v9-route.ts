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

export function followRoute(position:Point,points:readonly Point[],active=1) {
  let next=Math.max(1,active);
  while (next<points.length-1 && distance(position,points[next]!)<1.4) next++;
  const a=points[next-1]!, b=points[next]!;
  const x=b.x-a.x,z=b.z-a.z;
  const t=Math.min(1,Math.max(0,((position.x-a.x)*x+(position.z-a.z)*z)/(x*x+z*z || 1)));
  const offRoute=distance(position,{x:a.x+x*t,z:a.z+z*t});
  return {next,offRoute,remaining:distance(position,b)+routeLength(points.slice(next))};
}
