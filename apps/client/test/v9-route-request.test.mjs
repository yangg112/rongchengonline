import test from 'node:test';
import assert from 'node:assert/strict';
import { routeRequests } from '../src/simulation/v9-route-request.ts';

const position={x:3,z:4};
const taikoo={x:169,z:43};
const dongmen={x:182,z:91};
const hejiang={x:172,z:158};

test('switching landmarks during a computation only submits the newest queued route',()=>{
  const sent=[], replies=[];
  const queue=routeRequests(job=>sent.push(job));
  queue.request(position,taikoo,points=>replies.push(['taikoo',points]));
  queue.request(position,dongmen,points=>replies.push(['dongmen',points]));
  queue.request(position,hejiang,points=>replies.push(['hejiang',points]));
  assert.deepEqual(sent.map(job=>job.goal),[taikoo]);
  queue.finish(sent[0].id,[position,taikoo]);
  assert.deepEqual(sent.map(job=>job.goal),[taikoo,hejiang]);
  assert.deepEqual(replies,[]);
  queue.finish(sent[0].id,[position,taikoo]);
  queue.finish(sent[1].id,[position,hejiang]);
  assert.deepEqual(replies,[['hejiang',[position,hejiang]]]);
});

test('a worker error reaches the newest request and the queue can be reused',()=>{
  const sent=[], replies=[];
  const queue=routeRequests(job=>sent.push(job));
  queue.request(position,taikoo,points=>replies.push(['taikoo',points]));
  queue.request(position,dongmen,points=>replies.push(['dongmen',points]));
  queue.fail();
  assert.deepEqual(replies,[['dongmen',undefined]]);
  queue.request(position,hejiang,points=>replies.push(['hejiang',points]));
  queue.finish(sent[0].id,[position,taikoo]);
  queue.finish(sent[1].id,[position,hejiang]);
  assert.deepEqual(replies,[['dongmen',undefined],['hejiang',[position,hejiang]]]);
});

test('postMessage errors and scene disposal do not leave pending callbacks',()=>{
  const sent=[], replies=[];
  const queue=routeRequests(job=>{
    sent.push(job);
    if (job.id===1) throw new Error('worker unavailable');
  });
  queue.request(position,taikoo,points=>replies.push(points));
  assert.deepEqual(replies,[undefined]);
  queue.request(position,dongmen,points=>replies.push(points));
  queue.request(position,hejiang,points=>replies.push(points));
  queue.dispose();
  queue.finish(sent[1].id,[position,dongmen]);
  assert.equal(sent.length,2);
  assert.deepEqual(replies,[undefined]);
});
