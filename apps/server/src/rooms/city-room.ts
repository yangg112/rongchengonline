import { Room, ServerError, type Client } from '@colyseus/core';
import {
  CITY_MOVE_MESSAGE,
  CITY_PHONE_MESSAGE,
  CITY_VEHICLE_MESSAGE,
  CITY_VEHICLE_UPDATE_MESSAGE,
  DELIVERY_COMMAND_MESSAGE,
  DELIVERY_UPDATE_MESSAGE,
  isActiveDelivery,
  type DeliveryUpdate,
  CITY_PLAYER_LIMIT,
  CITY_SIMULATION_HZ,
  type CityMoveInputMessage,
  type VehicleState,
  type VehicleUpdate,
} from '@rongcheng/shared';
import { DeliveryError, type DeliveryOrderService } from '../features/delivery/delivery-order-service.js';
import type { GuestPlayer, GuestPlayerService } from '../features/players/guest-player-service.js';
import { advanceWorldPlayer, parseWorldMovement } from '../features/world/player-movement.js';
import { CityPlayerState, CityRoomState } from './city-room-state.js';
import type { VehicleService } from '../features/vehicles/vehicle-service.js';

const MAX_QUEUED_INPUTS = 4;
const SPAWN_LANES = [0, 1.5, -1.5, 3, -3];

interface PlayerInputQueue {
  spawnSlot: number;
  commands: CityMoveInputMessage[];
  paused: boolean;
  deliveryBusy: boolean;
  vehicleBusy: boolean;
  expiration?: ReturnType<typeof setTimeout>;
}

export class CityRoom extends Room<{ state: CityRoomState }> {
  override maxClients = CITY_PLAYER_LIMIT;
  override maxMessagesPerSecond = CITY_SIMULATION_HZ * 4;

  protected readonly delivery?: { guests: GuestPlayerService; orders: DeliveryOrderService; vehicles: VehicleService };
  private readonly playerInputs = new Map<string, PlayerInputQueue>();
  private readonly freeSpawnSlots = Array.from({ length: CITY_PLAYER_LIMIT }, (_, index) => index);

  override onCreate(): void {
    this.state = new CityRoomState();
    this.patchRate = 1000 / CITY_SIMULATION_HZ;

    this.setFixedTimestep(({ dt }) => {
      for (const [sessionId, player] of this.state.players) {
        const input = this.playerInputs.get(sessionId)?.commands.shift();
        if (input) {
          advanceWorldPlayer(player, input, dt);
          player.lastProcessedInputSequence = input.sequence;
        }
      }
    }, CITY_SIMULATION_HZ);

    this.onMessage<unknown>(CITY_MOVE_MESSAGE, (client, message) => {
      this.acceptMovementInput(client, message);
    });
    this.onMessage<unknown>(CITY_PHONE_MESSAGE, (client, paused) => {
      const input = this.playerInputs.get(client.sessionId);
      const player = this.state.players.get(client.sessionId);
      if (!input || !player || typeof paused !== 'boolean') return;
      input.paused = paused;
      this.clearMovementQueue(input, player);
    });
    this.onMessage<unknown>(CITY_VEHICLE_MESSAGE, (client, message) => {
      void this.handleVehicle(client, message);
    });
    this.onMessage<unknown>(DELIVERY_COMMAND_MESSAGE, (client, message) => {
      void this.handleDelivery(client, message);
    });
  }

  override async onAuth(_client: Client, options: { guest?: unknown } = {}): Promise<GuestPlayer | true> {
    if (!this.delivery) return true;
    if (options.guest === undefined) return this.delivery.guests.create();

    const guest = options.guest as { playerId?: unknown; token?: unknown } | null;
    if (typeof guest?.playerId === 'string' && typeof guest.token === 'string') {
      const verified = await this.delivery.guests.authenticate(guest.playerId, guest.token);
      if (verified) return verified;
    }
    throw new ServerError(4215, 'guest_invalid');
  }

  override async onJoin(client: Client): Promise<void> {
    const spawnSlot = this.freeSpawnSlots.shift();
    if (spawnSlot === undefined) {
      throw new Error('No city spawn slots available.');
    }

    const x = SPAWN_LANES[spawnSlot % SPAWN_LANES.length]!;
    const z = -Math.floor(spawnSlot / SPAWN_LANES.length) * 1.5;
    const player = new CityPlayerState({ x, z });
    const guest = client.auth as GuestPlayer | undefined;
    if (this.delivery?.vehicles && guest?.playerId) {
      try {
        const vehicle = await this.delivery.vehicles.get(guest.playerId);
        player.mounted = vehicle.mounted;
        player.vehicleUpgraded = vehicle.upgraded;
      } catch {
        this.freeSpawnSlots.unshift(spawnSlot);
        throw new Error('vehicle_state_unavailable');
      }
    }
    this.state.players.set(client.sessionId, player);
    this.playerInputs.set(client.sessionId, {
      spawnSlot, commands: [], paused: false, deliveryBusy: false, vehicleBusy: false,
    });
  }

  private async handleVehicle(client: Client, message: unknown): Promise<void> {
    const vehicles = this.delivery?.vehicles;
    const guest = client.auth as GuestPlayer | undefined;
    const player = this.state.players.get(client.sessionId);
    const input = this.playerInputs.get(client.sessionId);
    if (!input || !player) return;
    if (!vehicles || !guest?.playerId) {
      client.send(CITY_VEHICLE_UPDATE_MESSAGE, { error: 'vehicle_unavailable' } satisfies VehicleUpdate);
      return;
    }
    const mounted = (message as { mounted?: unknown } | null)?.mounted;
    if (typeof mounted !== 'boolean' || input.vehicleBusy) return;
    if (input.paused) {
      client.send(CITY_VEHICLE_UPDATE_MESSAGE, { error: 'phone_open' } satisfies VehicleUpdate);
      return;
    }
    input.vehicleBusy = true;
    try {
      const vehicle = await vehicles.setMounted(guest.playerId, mounted);
      if (this.playerInputs.get(client.sessionId) === input) {
        this.applyVehicle(player, input, vehicle);
      }
    } catch {
      if (this.playerInputs.get(client.sessionId) === input) {
        client.send(CITY_VEHICLE_UPDATE_MESSAGE, { error: 'vehicle_unavailable' } satisfies VehicleUpdate);
      }
    } finally {
      input.vehicleBusy = false;
    }
  }

  private clearMovementQueue(input: PlayerInputQueue, player: InstanceType<typeof CityPlayerState>): void {
    const last = input.commands.at(-1);
    if (last) player.lastProcessedInputSequence = last.sequence;
    input.commands.length = 0;
  }

  private applyVehicle(player: InstanceType<typeof CityPlayerState>, input: PlayerInputQueue, vehicle: VehicleState): void {
    if (player.mounted !== vehicle.mounted || (player.mounted && player.vehicleUpgraded !== vehicle.upgraded)) {
      this.clearMovementQueue(input, player);
    }
    player.mounted = vehicle.mounted;
    player.vehicleUpgraded = vehicle.upgraded;
  }

  override onLeave(client: Client): void {
    const inputs = this.playerInputs.get(client.sessionId);
    if (inputs) {
      clearTimeout(inputs.expiration);
      this.freeSpawnSlots.push(inputs.spawnSlot);
      this.playerInputs.delete(client.sessionId);
    }
    this.state.players.delete(client.sessionId);
  }

  private async handleDelivery(client: Client, message: unknown): Promise<void> {
    const services = this.delivery;
    const guest = client.auth as GuestPlayer | undefined;
    const input = this.playerInputs.get(client.sessionId);
    const player = this.state.players.get(client.sessionId);
    if (!input || !player || input.deliveryBusy) return;
    if (!services || !guest?.playerId) {
      client.send(DELIVERY_UPDATE_MESSAGE, { error: 'delivery_unavailable' } satisfies DeliveryUpdate);
      return;
    }

    const command = message as { action?: unknown; orderId?: unknown } | null;
    const action = command?.action;
    const orderId = command?.orderId;
    if (action !== 'sync' && action !== 'accept' && action !== 'upgrade_vehicle') {
      if (action !== 'pickup' && action !== 'deliver' && action !== 'cancel' && action !== 'read') return;
      if (typeof orderId !== 'string' || !/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(orderId)) return;
    }

    input.deliveryBusy = true;
    clearTimeout(input.expiration);
    const update: DeliveryUpdate = action === 'upgrade_vehicle' ? { vehicleUpgrade: true } : {};
    const { orders, vehicles } = services;
    try {
      try {
        if (action === 'accept') await orders.accept(guest.playerId);
        if (action === 'pickup') await orders.pickup(guest.playerId, player.x, player.z, orderId as string);
        if (action === 'deliver') await orders.deliver(guest.playerId, player.x, player.z, orderId as string);
        if (action === 'cancel') await orders.cancel(guest.playerId, orderId as string);
        if (action === 'read') await orders.markRead(guest.playerId, orderId as string);
        if (action === 'upgrade_vehicle') {
          if (!input.paused) {
            update.error = 'phone_closed';
          } else {
            const vehicle = await vehicles.upgrade(guest.playerId);
            if (this.playerInputs.get(client.sessionId) === input) this.applyVehicle(player, input, vehicle);
          }
        }
      } catch (error) {
        if (!(error instanceof DeliveryError)
          && !(action === 'upgrade_vehicle' && error instanceof Error && error.message === 'insufficient_funds')) throw error;
        update.error = error.message;
      }
      update.profile = await orders.getProfile(guest.playerId);
      if (action === 'sync') update.credentials = { playerId: guest.playerId, token: guest.token };
      const current = update.profile.order;
      if (current && isActiveDelivery(current.status) && this.playerInputs.get(client.sessionId) === input) {
        input.expiration = setTimeout(() => {
          void this.handleDelivery(client, { action: 'sync' });
        }, Math.max(100, current.expiresAt - Date.now() + 50));
        input.expiration.unref();
      }
    } catch {
      update.error = action === 'upgrade_vehicle' ? 'vehicle_unavailable' : 'delivery_unavailable';
    } finally {
      input.deliveryBusy = false;
    }
    if (this.playerInputs.get(client.sessionId) === input) client.send(DELIVERY_UPDATE_MESSAGE, update);
  }

  private acceptMovementInput(client: Client, message: unknown): void {
    const player = this.state.players.get(client.sessionId);
    const input = this.playerInputs.get(client.sessionId);
    const commands = input?.commands;
    const movement = parseWorldMovement(message);
    if (!player || !commands || !movement) {
      return;
    }

    const { sequence } = message as { sequence?: unknown };
    const previousSequence = commands.at(-1)?.sequence ?? player.lastProcessedInputSequence;
    if (typeof sequence !== 'number' || !Number.isSafeInteger(sequence) || sequence <= previousSequence) {
      return;
    }

    if (input?.paused) {
      player.lastProcessedInputSequence = sequence;
      return;
    }

    // Bound delayed input so a stalled connection cannot leave seconds of movement queued.
    if (commands.length >= MAX_QUEUED_INPUTS) {
      commands.shift();
    }
    commands.push({ sequence, ...movement });
  }
}
