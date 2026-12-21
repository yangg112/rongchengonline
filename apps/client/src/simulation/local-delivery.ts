import {
  CHUNXI_STREET_LAYOUT, CITY_VEHICLE_UPGRADE_COST, CITY_WORLD_LIMIT, DELIVERY_RADIUS, DELIVERY_ROUTE, isActiveDelivery,
  type DeliveryCommand, type DeliveryMessage, type DeliveryOrderView, type DeliveryUpdate,
} from '@rongcheng/shared';
import { wrapAngle, type PlayerState } from './player.ts';
import { canStandInTianfu, TIANFU_ROUTES } from './tianfu-layout.ts';
import { SLICE_ROUTES } from './chengdu-slice.ts';
import { isVehicleId, restoreGarage, vehicles, type GarageState, type RideGear, type VehicleId } from './garage.ts';

export const LOCAL_SAVE_KEY = 'rongcheng.solo.v1';

export const LOCAL_ROUTES = [
  DELIVERY_ROUTE,
  { pickup: DELIVERY_ROUTE.delivery, delivery: CHUNXI_STREET_LAYOUT.stationPlaza, reward: 32 },
  { pickup: CHUNXI_STREET_LAYOUT.stationPlaza, delivery: DELIVERY_ROUTE.pickup, reward: 34 },
] as const;

type Profile = NonNullable<DeliveryUpdate['profile']>;
type LocalStatus = 'heading_to_pickup' | 'heading_to_delivery' | 'settled' | 'timeout' | 'cancelled';
type LocalLayout = 'tianfu' | 'chengdu-v8' | 'chengdu-v9';
type Route = { pickup: { x: number; z: number; name: string }; delivery: { x: number; z: number; name: string }; reward: number };
type SavedLocation = Pick<PlayerState, 'position' | 'facing'>;
type Save = {
  layout?: LocalLayout;
  locations?: Partial<Record<LocalLayout, SavedLocation>>;
  balance: number;
  orderCount: number;
  order: { route: number; status: LocalStatus; expiresAt: number } | null;
  messages: DeliveryMessage[];
  player: PlayerState;
  garage?: GarageState;
};

const initialBalance = 60;
const orderDuration = 300_000;
const timeoutPenalty = 2;
const messageLimit = 30;

function validPosition(value: number): boolean {
  return Number.isFinite(value) && Math.abs(value) <= CITY_WORLD_LIMIT;
}

function readSave(storage?: Pick<Storage, 'getItem'>): Save | undefined {
  try {
    const saved = JSON.parse(storage?.getItem(LOCAL_SAVE_KEY) ?? 'null') as Save | null;
    if (!saved || !Number.isSafeInteger(saved.balance) || saved.balance < 0
      || !Number.isSafeInteger(saved.orderCount) || saved.orderCount < 0
      || !saved.player?.position
      || !Number.isFinite(saved.player.position.x) || !Number.isFinite(saved.player.position.z)
      || !Number.isFinite(saved.player.facing) || typeof saved.player.mounted !== 'boolean'
      || typeof saved.player.vehicleUpgraded !== 'boolean' || !Array.isArray(saved.messages)) return;
    const resultStatuses: string[] = ['settled', 'timeout', 'cancelled'];
    const order = saved.order;
    if (order !== null && (!order || saved.orderCount === 0 || !Number.isInteger(order.route)
      || order.route < 0 || order.route >= LOCAL_ROUTES.length
      || !Number.isFinite(order.expiresAt)
      || (!isActiveDelivery(order.status) && !resultStatuses.includes(order.status)))) return;
    saved.messages = saved.messages.slice(0, messageLimit).filter((message) => message
      && typeof message.orderId === 'string' && resultStatuses.includes(message.status)
      && typeof message.unread === 'boolean' && typeof message.amount === 'string' && /^-?\d+$/.test(message.amount));
    return saved;
  } catch {
    return undefined;
  }
}

export function createLocalDelivery(player: PlayerState, storage?: Pick<Storage, 'getItem' | 'setItem'>,
  now = Date.now, layout?: LocalLayout, canStandInSlice?: (x: number, z: number) => boolean, routesOverride?: readonly Route[]) {
  const routes = routesOverride ?? (layout === 'chengdu-v8' ? SLICE_ROUTES : layout === 'tianfu' ? TIANFU_ROUTES : LOCAL_ROUTES);
  const restored = readSave(storage);
  const saved: Save = restored ?? { balance: initialBalance, orderCount: 0, order: null, messages: [], player };
  if (restored) {
    const locations: Save['locations'] = {};
    for (const id of ['tianfu','chengdu-v8','chengdu-v9'] as const) {
      const row = restored.layout === id ? restored.player : restored.locations?.[id];
      if (row?.position && Number.isFinite(row.position.x) && Number.isFinite(row.position.z) && Number.isFinite(row.facing)) {
        locations[id]={position:{...row.position},facing:wrapAngle(row.facing)};
      }
    }
    saved.locations=locations;
    const previous = restored.layout === layout ? restored.player : layout && locations[layout];
    const { x,z } = previous?.position ?? player.position;
    const canRestorePosition = layout === 'chengdu-v8' || layout === 'chengdu-v9' ? canStandInSlice?.(x, z)
      : layout === 'tianfu' ? canStandInTianfu(x, z) : validPosition(x) && validPosition(z);
    if (previous && canRestorePosition) {
      player.position = { ...previous.position };
      player.facing = wrapAngle(previous.facing);
    }
    player.mounted = restored.player.mounted;
    player.vehicleUpgraded = restored.player.vehicleUpgraded;
    saved.player = player;
  }
  if (layout) saved.layout = layout;
  else delete saved.layout;
  const garage=restoreGarage(saved.garage,player.vehicleUpgraded);
  if (layout) saved.garage=garage;

  let persisted: string | undefined;
  let storageAvailable = Boolean(storage);
  const currentId = () => String(saved.orderCount);
  const nextRoute = () => routes[saved.orderCount % routes.length]!;

  function save(): void {
    if (!storageAvailable) return;
    const serialized = JSON.stringify(saved);
    if (serialized === persisted) return;
    try {
      storage!.setItem(LOCAL_SAVE_KEY, serialized);
      persisted = serialized;
    } catch {
      storageAvailable = false;
    }
  }

  function profile(): Profile {
    let order: DeliveryOrderView | null = null;
    if (saved.order) {
      const route = routes[saved.order.route]!;
      order = { id: currentId(), status: saved.order.status, pickup: route.pickup, delivery: route.delivery,
        reward: String(route.reward), expiresAt: saved.order.expiresAt };
    }
    const messages = saved.messages.map((message) => ({ ...message }))
      .sort((left, right) => Number(right.unread) - Number(left.unread));
    return { balance: String(saved.balance), order, messages };
  }

  function finish(status: 'settled' | 'timeout' | 'cancelled', amount: number): void {
    saved.order!.status = status;
    saved.balance += amount;
    saved.messages.unshift({ orderId: currentId(), status, amount: String(amount), unread: true });
    saved.messages.length = Math.min(saved.messages.length, messageLimit);
  }

  function updateDeadline(): boolean {
    const order = saved.order;
    if (!order || !isActiveDelivery(order.status) || now() < order.expiresAt) return false;
    finish('timeout', -Math.min(saved.balance, timeoutPenalty));
    save();
    return true;
  }

  function dispatch(command: DeliveryCommand, phoneOpen: boolean): DeliveryUpdate {
    updateDeadline();
    const order = saved.order;
    let error: string | undefined;
    switch (command.action) {
      case 'sync': break;
      case 'accept':
        if (!order || !isActiveDelivery(order.status)) {
          const route = saved.orderCount % routes.length;
          saved.orderCount += 1;
          saved.order = { route, status: 'heading_to_pickup', expiresAt: now() + orderDuration };
        }
        break;
      case 'read': {
        const message = saved.messages.find(({ orderId }) => orderId === command.orderId);
        if (message?.unread) message.unread = false;
        break;
      }
      case 'upgrade_vehicle':
        if (layout) { error = 'vehicle_unavailable'; break; }
        if (!phoneOpen) error = 'phone_closed';
        else if (!player.vehicleUpgraded) {
          if (saved.balance < CITY_VEHICLE_UPGRADE_COST) error = 'insufficient_funds';
          else {
            saved.balance -= CITY_VEHICLE_UPGRADE_COST;
            player.vehicleUpgraded = true;
          }
        }
        break;
      case 'cancel':
        if (!order || command.orderId !== currentId()) error = 'order_not_found';
        else if (isActiveDelivery(order.status)) finish('cancelled', 0);
        else if (order.status !== 'cancelled') error = 'order_not_ready';
        break;
      case 'pickup':
      case 'deliver': {
        if (!order || command.orderId !== currentId()) {
          error = 'order_not_found';
          break;
        }
        const pickingUp = command.action === 'pickup';
        const expected = pickingUp ? 'heading_to_pickup' : 'heading_to_delivery';
        if (order.status === (pickingUp ? 'heading_to_delivery' : 'settled')) break;
        if (order.status !== expected) {
          error = 'order_not_ready';
          break;
        }
        const route = routes[order.route]!;
        const target = pickingUp ? route.pickup : route.delivery;
        const distance = Math.hypot(player.position.x - target.x, player.position.z - target.z);
        if (!Number.isFinite(distance) || distance > DELIVERY_RADIUS) {
          error = pickingUp ? 'too_far_from_pickup' : 'too_far_from_delivery';
        } else if (pickingUp) {
          order.status = 'heading_to_delivery';
        } else {
          finish('settled', route.reward);
        }
        break;
      }
    }

    save();
    return { profile: profile(), ...(error ? { error } : {}), ...(command.action === 'upgrade_vehicle' ? { vehicleUpgrade: true } : {}) };
  }

  function validateVehicleSelection(id: VehicleId, buy: boolean, phoneOpen: boolean): string | undefined {
    if (!layout) return 'vehicle_unavailable';
    if (!phoneOpen) return 'phone_closed';
    if (player.mounted) return 'vehicle_mounted';
    if (!garage.owned.includes(id)) {
      if (!buy) return 'vehicle_unavailable';
      if (saved.balance<vehicles[id].price) return 'insufficient_funds';
    }
  }

  function selectVehicle(id: unknown, buy: boolean, phoneOpen: boolean): string | undefined {
    if (!isVehicleId(id)) return 'vehicle_unavailable';
    const error=validateVehicleSelection(id,buy,phoneOpen);
    if (error) return error;
    if (!garage.owned.includes(id)) {
      saved.balance-=vehicles[id].price;
      garage.owned.push(id);
    }
    garage.selected=id;
    save();
  }
  function selectGear(gear: RideGear) {
    if (!layout || ![0,1,2].includes(gear)) return;
    garage.gear=gear;
    save();
  }
  return { dispatch, nextRoute, updateDeadline, save, garage, validateVehicleSelection, selectVehicle, selectGear,
    get canSave() { return storageAvailable; } };
}
