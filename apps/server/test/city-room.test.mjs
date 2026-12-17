import assert from 'node:assert/strict';
import { after, before, test } from 'node:test';
import { Client } from '@colyseus/sdk';
import { CITY_MOVE_MESSAGE, CITY_PLAYER_SPEED, CITY_ROOM_NAME, CITY_STEP_SECONDS } from '@rongcheng/shared';
import { createGameServer } from '../src/game-server.ts';

let gameServer;
let endpoint;
let firstClient;
let secondClient;
let firstRoom;
let secondRoom;
const capacityRooms = [];

function waitFor(predicate, timeoutMs = 2000) {
  const startedAt = Date.now();

  return new Promise((resolve, reject) => {
    const check = () => {
      if (predicate()) {
        resolve();
        return;
      }

      if (Date.now() - startedAt >= timeoutMs) {
        reject(new Error('Timed out waiting for the city room state.'));
        return;
      }

      setTimeout(check, 10);
    };

    check();
  });
}

before(async () => {
  gameServer = createGameServer();
  endpoint = await gameServer.listen(0, '127.0.0.1');
});

after(async () => {
  await Promise.all([
    firstRoom?.leave().catch(() => undefined),
    secondRoom?.leave().catch(() => undefined),
    ...capacityRooms.map((room) => room.leave().catch(() => undefined)),
  ]);
  await gameServer?.close();
});

test('shares players and applies only valid, increasing authoritative movement inputs', async () => {
  firstClient = new Client(endpoint);
  secondClient = new Client(endpoint);

  firstRoom = await firstClient.joinOrCreate(CITY_ROOM_NAME);
  secondRoom = await secondClient.joinOrCreate(CITY_ROOM_NAME);

  await waitFor(() => (
    firstRoom.state.players.size === 2
    && secondRoom.state.players.size === 2
  ));

  const firstPlayer = firstRoom.state.players.get(firstRoom.sessionId);
  const secondPlayerVisibleToFirst = firstRoom.state.players.get(secondRoom.sessionId);

  assert.ok(firstPlayer);
  assert.ok(secondPlayerVisibleToFirst);

  const startZ = firstPlayer.z;
  firstRoom.send(CITY_MOVE_MESSAGE, { sequence: 1, x: 0, z: -1 });

  await waitFor(() => firstPlayer.lastProcessedInputSequence === 1);
  assert.ok(firstPlayer.z < startZ);
  assert.ok(secondRoom.state.players.get(firstRoom.sessionId).z < startZ);

  const acceptedZ = firstPlayer.z;
  firstRoom.send(CITY_MOVE_MESSAGE, { sequence: 2, x: 2, z: 0 });
  await new Promise((resolve) => setTimeout(resolve, 100));

  assert.equal(firstPlayer.lastProcessedInputSequence, 1);
  assert.equal(firstPlayer.z, acceptedZ);

  firstRoom.send(CITY_MOVE_MESSAGE, { sequence: 2, x: 0, z: 0 });
  await waitFor(() => firstPlayer.lastProcessedInputSequence === 2);

  firstRoom.send(CITY_MOVE_MESSAGE, { sequence: 2, x: 1, z: 0 });
  await new Promise((resolve) => setTimeout(resolve, 100));

  assert.equal(firstPlayer.lastProcessedInputSequence, 2);

  await secondRoom.leave();
  await waitFor(() => firstRoom.state.players.size === 1);
  assert.equal(firstRoom.state.players.has(secondRoom.sessionId), false);
});

test('synchronizes 50 clients in one room and broadcasts authoritative movement', async () => {
  const clientCount = 50;
  assert.equal(firstRoom.state.players.size, 1);

  await Promise.all(Array.from({ length: clientCount - 1 }, async () => {
    const room = await new Client(endpoint).joinOrCreate(CITY_ROOM_NAME);
    capacityRooms.push(room);
  }));

  await waitFor(() => capacityRooms.every((room) => room.state?.players?.size === clientCount), 8000);
  assert.equal(new Set(capacityRooms.map(({ roomId }) => roomId)).size, 1);
  assert.equal(capacityRooms[0].roomId, firstRoom.roomId);

  const startingX = new Map(capacityRooms.map((room) => [
    room.sessionId, room.state.players.get(room.sessionId).x,
  ]));
  for (let sequence = 1; sequence <= 10; sequence += 1) {
    capacityRooms.forEach((room) => room.send(CITY_MOVE_MESSAGE, { sequence, x: 0.5, z: 0 }));
    await waitFor(() => capacityRooms.every((room) => (
      room.state.players.get(room.sessionId)?.lastProcessedInputSequence === sequence
    )), 2000);
  }

  const observer = capacityRooms.at(-1);
  await waitFor(() => Array.from(startingX.keys()).every((sessionId) => (
    observer.state.players.get(sessionId)?.lastProcessedInputSequence === 10
  )), 2000);
  const expectedTravel = CITY_PLAYER_SPEED * CITY_STEP_SECONDS * 10 * 0.5;
  assert.equal(observer.state.players.size, clientCount);
  for (const [sessionId, x] of startingX) {
    assert.ok(Math.abs(observer.state.players.get(sessionId).x - x - expectedTravel) < 0.01,
      `observer received authoritative movement for ${sessionId}`);
  }

  await Promise.all(capacityRooms.map((room) => room.leave()));
  capacityRooms.length = 0;
  await waitFor(() => firstRoom.state.players.size === 1);
});
