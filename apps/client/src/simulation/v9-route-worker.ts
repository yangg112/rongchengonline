import { decodeV9Navigation,type V9Stage } from './v9-navigation.js';
import { findV9Route } from './v9-route.js';
import type { CityMovementInput as Point } from '@rongcheng/shared';

type Request = { meta:V9Stage; binary:ArrayBuffer } | { id:number; start:Point; goal:Point };
let navigation:ReturnType<typeof decodeV9Navigation>;
self.addEventListener('message',(event:MessageEvent<Request>)=>{
  const request=event.data;
  if ('meta' in request) navigation=decodeV9Navigation(request.meta,request.binary);
  else self.postMessage({id:request.id,points:findV9Route(navigation,request.start,request.goal)});
});
