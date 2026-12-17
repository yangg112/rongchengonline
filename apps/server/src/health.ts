import { createServer, type Server } from 'node:http';

export function createHealthServer(): Server {
  return createServer((request, response) => {
    const pathname = new URL(request.url ?? '/', 'http://localhost').pathname;
    response.setHeader('content-type', 'application/json; charset=utf-8');

    if (pathname !== '/healthz') {
      response.writeHead(404).end(JSON.stringify({ error: 'not_found' }));
      return;
    }

    response.writeHead(200).end(JSON.stringify({ status: 'ok' }));
  });
}
