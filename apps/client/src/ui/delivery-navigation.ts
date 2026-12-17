
import { DELIVERY_RADIUS, DELIVERY_ROUTE, type CityMovementInput, type DeliveryOrderView } from '@rongcheng/shared';

export function deliveryTarget(order: DeliveryOrderView | null | undefined) {
  if (order?.status === 'heading_to_pickup') {
    return { point: order.pickup, name: order.pickup.name ?? DELIVERY_ROUTE.pickup.name, action: 'pickup' } as const;
  }
  if (order?.status === 'heading_to_delivery') {
    return { point: order.delivery, name: order.delivery.name ?? DELIVERY_ROUTE.delivery.name, action: 'deliver' } as const;
  }
}

export function getDeliveryNavigation(
  player: CityMovementInput, forward: CityMovementInput, target: CityMovementInput,
) {
  const x = target.x - player.x;
  const z = target.z - player.z;
  const distance = Math.hypot(x, z);
  const angle = Math.atan2(-forward.z * x + forward.x * z, forward.x * x + forward.z * z);
  return { distance, angle, nearby: distance <= DELIVERY_RADIUS };
}
