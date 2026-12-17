import type { Pool } from 'pg';
import { DeliveryOrderService } from './features/delivery/delivery-order-service.js';
import { GuestPlayerService } from './features/players/guest-player-service.js';
import { createServer } from 'node:http';
import { createEndpoint, createRouter, Server } from '@colyseus/core';
import { WebSocketTransport } from '@colyseus/ws-transport';
import { CITY_ROOM_NAME } from '@rongcheng/shared';
import { CityRoom } from './rooms/city-room.js';
import { VehicleService } from './features/vehicles/vehicle-service.js';

export interface GameServerHandle {
  listen(port: number, hostname?: string): Promise<string>;
  close(): Promise<void>;
}

export function createGameServer(pool?: Pool): GameServerHandle {
  const httpServer = createServer();
  const gameServer = new Server({
    transport: new WebSocketTransport({ server: httpServer }),
    greet: false,
  });
  gameServer.router = createRouter({
    health: createEndpoint('/healthz', { method: 'GET' }, async () => (
      Response.json({ status: 'ok' })
    )),
  });

  if (pool) {
    const services = { guests: new GuestPlayerService(pool), orders: new DeliveryOrderService(pool), vehicles: new VehicleService(pool) };
    gameServer.define(CITY_ROOM_NAME, class extends CityRoom {
      protected override readonly delivery = services;
    });
  } else {
    gameServer.define(CITY_ROOM_NAME, CityRoom);
  }

  return {
    async listen(port, hostname = '0.0.0.0') {
      const preparedServer = await gameServer.serverless();
      await new Promise<void>((resolve, reject) => {
        const handleError = (error: Error) => reject(error);
        preparedServer.once('error', handleError);
        preparedServer.listen(port, hostname, () => {
          preparedServer.removeListener('error', handleError);
          resolve();
        });
      });

      const address = httpServer.address();
      if (!address || typeof address === 'string') {
        throw new Error('The game server did not bind to a TCP port.');
      }

      const urlHostname = hostname.includes(':') ? `[${hostname}]` : hostname;
      return `ws://${urlHostname}:${address.port}`;
    },
    async close() {
      await gameServer.gracefullyShutdown(false);
      if (httpServer.listening) {
        await new Promise<void>((resolve, reject) => {
          httpServer.close((error) => (error ? reject(error) : resolve()));
        });
      }
    },
  };
}
