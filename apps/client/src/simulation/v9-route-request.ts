import type { CityMovementInput as Point } from '@rongcheng/shared';

type Result = Point[] | undefined;
type Request = {id:number;start:Point;goal:Point};
type Job = Request & {done:(points:Result)=>void};

/**
 * One worker computes one route at a time. Keep only the latest waiting
 * destination, so clicking several landmarks cannot build up a backlog.
 */
export function routeRequests(send:(request:Request)=>void) {
  let id=0, active:Job|undefined, queued:Job|undefined;

  function dispatch() {
    if (active || !queued) return;
    const job=queued;
    active=job;
    queued=undefined;
    const {start,goal}=job;
    try {
      send({id:job.id,start,goal});
    } catch {
      finish(job.id,undefined);
    }
  }

  function finish(responseId:number, points:Result) {
    if (!active || active.id!==responseId) return;
    const job=active;
    active=undefined;
    if (!queued) job.done(points);
    dispatch();
  }

  return {
    request(start:Point,goal:Point,done:Job['done']) {
      queued={id:++id,start,goal,done};
      dispatch();
    },
    finish,
    fail() {
      const latest=queued ?? active;
      active=queued=undefined;
      latest?.done(undefined);
    },
    dispose() { active=queued=undefined; },
  };
}
