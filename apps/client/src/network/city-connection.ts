
import { Client, type Room } from '@colyseus/sdk';
import {
  CITY_MOVE_MESSAGE, CITY_PHONE_MESSAGE, CITY_ROOM_NAME, DELIVERY_COMMAND_MESSAGE, DELIVERY_UPDATE_MESSAGE,
  CITY_VEHICLE_MESSAGE, CITY_VEHICLE_UPDATE_MESSAGE,
  type CityMoveInputMessage, type CityRoomSnapshot, type DeliveryCommand, type DeliveryUpdate, type GuestCredentials,
  type VehicleCommand, type VehicleUpdate,
} from '@rongcheng/shared';

export type CityConnectionStatus = 'connecting' | 'online' | 'offline';

const guestStorageKey = 'rongcheng.guest.v1';

function loadGuest(): GuestCredentials | undefined {
  try {
    const guest = JSON.parse(localStorage.getItem(guestStorageKey) ?? 'null') as GuestCredentials | null;
    if (guest && typeof guest.playerId === 'string' && typeof guest.token === 'string') return guest;
  } catch {
    // The session still works if browser storage is unavailable.
  }
}

export function connectToCity(callbacks: {
  onStatus(status: CityConnectionStatus): void;
  onState(sessionId: string, state: CityRoomSnapshot): void;
  onDelivery(update: DeliveryUpdate): void;
  onVehicle(update: VehicleUpdate): void;
}, endpoint: string) {
  let room: Room<any, CityRoomSnapshot> | undefined;
  let guest = loadGuest();
  let disposed = false;
  let phoneOpen = false;
  let retryDelay = 1500;
  let retry: ReturnType<typeof setTimeout> | undefined;
  let initialStateTimeout: ReturnType<typeof setTimeout> | undefined;

  callbacks.onStatus('connecting');

  function goOffline(error?: unknown): void {
    clearTimeout(initialStateTimeout);
    room = undefined;
    if (disposed) return;
    callbacks.onStatus('offline');
    if ((error as { code?: number } | undefined)?.code === 4215) {
      callbacks.onDelivery({ error: 'guest_invalid' });
      return;
    }
    clearTimeout(retry);
    retry = setTimeout(() => { void join().catch(goOffline); }, retryDelay);
    retryDelay = Math.min(8000, retryDelay * 2);
  }

  async function join(): Promise<void> {
    const client = new Client(endpoint, {
      fetchFn: (url, init) => {
        const timeout = AbortSignal.timeout(5000);
        const signal = init?.signal ? AbortSignal.any([init.signal, timeout]) : timeout;
        return fetch(url, { ...init, signal });
      },
    });
    const joined = await client.joinOrCreate<CityRoomSnapshot>(
      CITY_ROOM_NAME, guest ? { guest } : {},
    );
    if (disposed) {
      await joined.leave();
      return;
    }

    room = joined;
    joined.reconnection.enabled = false;
    joined.onLeave(() => { if (room === joined) goOffline(); });
    joined.onMessage<DeliveryUpdate>(DELIVERY_UPDATE_MESSAGE, ({ credentials, ...update }) => {
      if (room !== joined) return;
      if (credentials) {
        guest = credentials;
        try { localStorage.setItem(guestStorageKey, JSON.stringify(credentials)); } catch { /* Memory fallback. */ }
      }
      callbacks.onDelivery(update);
    });
    joined.onMessage<VehicleUpdate>(CITY_VEHICLE_UPDATE_MESSAGE, (update) => {
      if (room === joined) callbacks.onVehicle(update);
    });
    initialStateTimeout = setTimeout(() => {
      void joined.leave().catch(() => { if (room === joined) goOffline(); });
    }, 5000);

    let hasState = false;
    const publish = (state: CityRoomSnapshot): void => {
      if (room !== joined || !state.players?.has(joined.sessionId)) return;
      if (!hasState) {
        hasState = true;
        retryDelay = 1500;
        clearTimeout(initialStateTimeout);
        joined.send(CITY_PHONE_MESSAGE, phoneOpen);
        joined.send(DELIVERY_COMMAND_MESSAGE, { action: 'sync' });
        callbacks.onStatus('online');
      }
      callbacks.onState(joined.sessionId, state);
    };
    joined.onStateChange(publish);
    if (joined.state) publish(joined.state);
  }

  void join().catch(goOffline);

  return {
    send(command: CityMoveInputMessage): void {
      if (!phoneOpen && room?.connection.isOpen) room.send(CITY_MOVE_MESSAGE, command);
    },
    setPhoneOpen(open: boolean): void {
      phoneOpen = open;
      if (room?.connection.isOpen) room.send(CITY_PHONE_MESSAGE, open);
    },
    sendDelivery(command: DeliveryCommand): boolean {
      if (!room?.connection.isOpen) return false;
      room.send(DELIVERY_COMMAND_MESSAGE, command);
      return true;
    },
    sendVehicle(command: VehicleCommand): boolean {
      if (phoneOpen || !room?.connection.isOpen) return false;
      room.send(CITY_VEHICLE_MESSAGE, command);
      return true;
    },
    dispose(): void {
      disposed = true;
      clearTimeout(retry);
      clearTimeout(initialStateTimeout);
      const joined = room;
      room = undefined;
      if (joined) void joined.leave().catch(() => {});
    },
  };
}
