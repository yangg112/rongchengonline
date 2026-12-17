
export const CITY_PHONE_MESSAGE = 'phone';
export const DELIVERY_COMMAND_MESSAGE = 'delivery:command';
export const DELIVERY_UPDATE_MESSAGE = 'delivery:update';

export const DELIVERY_RADIUS = 2.4;
export const DELIVERY_ROUTE = {
  pickup: { x: -4, z: -14, name: '春熙小食铺' },
  delivery: { x: 5, z: 16, name: '南街签收点' },
  reward: 36,
} as const;

export type DeliveryOrderStatus =
  | 'idle' | 'accepted' | 'heading_to_pickup' | 'picked_up'
  | 'heading_to_delivery' | 'delivered' | 'settled'
  | 'timeout' | 'crashed' | 'cancelled' | 'failed';

export function isActiveDelivery(status: DeliveryOrderStatus): boolean {
  return status === 'heading_to_pickup' || status === 'heading_to_delivery';
}

export interface GuestCredentials {
  playerId: string;
  token: string;
}

export type DeliveryCommand =
  | { action: 'sync' | 'accept' | 'upgrade_vehicle' }
  | { action: 'pickup' | 'deliver' | 'cancel' | 'read'; orderId: string };

export interface DeliveryOrderView {
  id: string;
  status: DeliveryOrderStatus;
  pickup: { x: number; z: number; name?: string };
  delivery: { x: number; z: number; name?: string };
  reward: string;
  expiresAt: number;
}

export interface DeliveryMessage {
  orderId: string;
  status: DeliveryOrderStatus;
  amount: string;
  unread: boolean;
}

export interface DeliveryUpdate {
  profile?: { balance: string; order: DeliveryOrderView | null; messages: DeliveryMessage[] };
  credentials?: GuestCredentials;
  error?: string;
  vehicleUpgrade?: true;
}
