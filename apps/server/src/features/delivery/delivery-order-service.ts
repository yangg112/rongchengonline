
import { randomUUID } from 'node:crypto';
import type { Pool, PoolClient } from 'pg';
import { DELIVERY_RADIUS, DELIVERY_ROUTE, isActiveDelivery, type DeliveryOrderStatus } from '@rongcheng/shared';
import { withTransaction } from '../../persistence/transaction.js';
import { applyWalletChangeInTransaction } from '../../persistence/wallet-repository.js';

export class DeliveryError extends Error {}

interface OrderRow {
  id: string;
  status: DeliveryOrderStatus;
  pickup_x: number;
  pickup_z: number;
  delivery_x: number;
  delivery_z: number;
  reward: string;
  expires_at: Date;
  overdue: boolean;
}

const orderFields = 'id, status, pickup_x, pickup_z, delivery_x, delivery_z, reward, expires_at, expires_at <= clock_timestamp() AS overdue';

function toSnapshot(row: OrderRow, balance: bigint) {
  return {
    id: row.id,
    status: row.status,
    pickup: { x: row.pickup_x, z: row.pickup_z },
    delivery: { x: row.delivery_x, z: row.delivery_z },
    reward: BigInt(row.reward),
    expiresAt: row.expires_at.getTime(),
    balance,
  };
}

async function latest(client: PoolClient, playerId: string): Promise<OrderRow | undefined> {
  const result = await client.query<OrderRow>(
    `SELECT ${orderFields} FROM delivery_orders WHERE player_id = $1
     ORDER BY accepted_at DESC, id DESC LIMIT 1`,
    [playerId],
  );
  return result.rows[0];
}

type OrderContext = { client: PoolClient; playerId: string; balance: bigint; order: OrderRow | undefined };

export class DeliveryOrderService {
  constructor(
    private readonly pool: Pool,
    private readonly config = { durationMs: 300_000, timeoutPenalty: 2n, crashPenalty: 2n },
  ) {}

  private run<T>(playerId: string, operation: (context: OrderContext) => Promise<T>): Promise<T> {
    return withTransaction(this.pool, async (client) => {
      // Lock before reading the latest order, including when the player has no orders yet.
      const wallet = await client.query<{ balance: string }>(
        'SELECT balance FROM wallets WHERE player_id = $1 FOR UPDATE', [playerId],
      );
      const row = wallet.rows[0];
      if (!row) throw new Error('wallet_not_found');
      const context = { client, playerId, balance: BigInt(row.balance), order: await latest(client, playerId) };
      if (context.order?.overdue && isActiveDelivery(context.order.status)) {
        await this.finishWithPenalty(context, 'timeout', this.config.timeoutPenalty);
      }
      return operation(context);
    });
  }

  private async finishWithPenalty(context: OrderContext, status: 'timeout' | 'crashed' | 'failed', configured: bigint) {
    const order = context.order!;
    const penalty = context.balance < configured ? context.balance : configured;
    if (penalty > 0n) {
      const result = await applyWalletChangeInTransaction(context.client, {
        playerId: context.playerId,
        delta: -penalty,
        reason: 'order_penalty',
        idempotencyKey: `order:${order.id}:penalty`,
      });
      context.balance = result.balance;
    }
    await context.client.query(
      'UPDATE delivery_orders SET status = $2, result_amount = $3, updated_at = now() WHERE id = $1',
      [order.id, status, (-penalty).toString()],
    );
    order.status = status;
  }

  getCurrent(playerId: string) {
    return this.run(playerId, async ({ order, balance }) => order ? toSnapshot(order, balance) : null);
  }

  getProfile(playerId: string) {
    return this.run(playerId, async ({ client, order, balance }) => {
      const messages = await client.query<{
        id: string; status: DeliveryOrderStatus; result_amount: string; unread: boolean;
      }>(
        `SELECT id, status, result_amount, result_read_at IS NULL AS unread FROM delivery_orders
         WHERE player_id = $1 AND status IN ('settled','timeout','crashed','cancelled','failed')
         ORDER BY result_read_at IS NOT NULL, updated_at DESC, id DESC LIMIT 30`, [playerId],
      );
      const view = order ? {
        id: order.id,
        status: order.status,
        pickup: { x: order.pickup_x, z: order.pickup_z },
        delivery: { x: order.delivery_x, z: order.delivery_z },
        reward: order.reward,
        expiresAt: order.expires_at.getTime(),
      } : null;
      return {
        balance: balance.toString(),
        order: view,
        messages: messages.rows.map(({ id, status, result_amount: amount, unread }) => ({ orderId: id, status, amount, unread })),
      };
    });
  }

  accept(playerId: string) {
    return this.run(playerId, async ({ client, order, balance }) => {
      if (order && isActiveDelivery(order.status)) return toSnapshot(order, balance);
      const { pickup, delivery, reward } = DELIVERY_ROUTE;
      const result = await client.query<OrderRow>(
        `INSERT INTO delivery_orders (id, player_id, status, pickup_x, pickup_z, delivery_x, delivery_z, reward, expires_at)
         VALUES ($1, $2, 'accepted', $3, $4, $5, $6, $7, clock_timestamp() + ($8::integer * interval '1 millisecond'))
         RETURNING ${orderFields}`,
        [randomUUID(), playerId, pickup.x, pickup.z, delivery.x, delivery.z, reward, this.config.durationMs],
      );
      const row = result.rows[0]!;
      await client.query("UPDATE delivery_orders SET status = 'heading_to_pickup' WHERE id = $1", [row.id]);
      row.status = 'heading_to_pickup';
      return toSnapshot(row, balance);
    });
  }

  pickup(playerId: string, x: number, z: number, orderId?: string) {
    return this.advance(playerId, 'pickup', x, z, orderId);
  }

  deliver(playerId: string, x: number, z: number, orderId?: string) {
    return this.advance(playerId, 'deliver', x, z, orderId);
  }

  private async advance(playerId: string, action: 'pickup' | 'deliver', x: number, z: number, orderId?: string) {
    const result = await this.run(playerId, async ({ client, order, balance }) => {
      if (!order || (orderId !== undefined && order.id !== orderId)) return new DeliveryError('order_not_found');
      const isPickup = action === 'pickup';
      const expected = isPickup ? 'heading_to_pickup' : 'heading_to_delivery';
      const completed = isPickup ? 'heading_to_delivery' : 'settled';
      if (order.status === completed) return toSnapshot(order, balance);
      if (order.status !== expected) return new DeliveryError('order_not_ready');
      const distance = Math.hypot(
        x - (isPickup ? order.pickup_x : order.delivery_x),
        z - (isPickup ? order.pickup_z : order.delivery_z),
      );
      if (!Number.isFinite(distance) || distance > DELIVERY_RADIUS) {
        return new DeliveryError(isPickup ? 'too_far_from_pickup' : 'too_far_from_delivery');
      }
      if (isPickup) {
        await client.query("UPDATE delivery_orders SET status = 'picked_up', picked_up_at = now() WHERE id = $1", [order.id]);
        await client.query("UPDATE delivery_orders SET status = 'heading_to_delivery', updated_at = now() WHERE id = $1", [order.id]);
      } else {
        await client.query("UPDATE delivery_orders SET status = 'delivered', delivered_at = now() WHERE id = $1", [order.id]);
        const reward = await applyWalletChangeInTransaction(client, {
          playerId, delta: BigInt(order.reward), reason: 'order_reward', idempotencyKey: `order:${order.id}:reward`,
        });
        balance = reward.balance;
        await client.query(
          "UPDATE delivery_orders SET status = 'settled', settled_at = now(), updated_at = now(), result_amount = reward WHERE id = $1",
          [order.id],
        );
      }
      order.status = completed;
      return toSnapshot(order, balance);
    });
    if (result instanceof DeliveryError) throw result;
    return result;
  }

  async cancel(playerId: string, orderId: string): Promise<void> {
    const error = await this.run(playerId, async ({ client, order }) => {
      if (!order || order.id !== orderId) return new DeliveryError('order_not_found');
      if (order.status === 'cancelled') return;
      if (!isActiveDelivery(order.status)) return new DeliveryError('order_not_ready');
      await client.query("UPDATE delivery_orders SET status = 'cancelled', updated_at = now() WHERE id = $1", [orderId]);
    });
    if (error) throw error;
  }

  // Reserved for trusted gameplay events handled on the server.
  failOrder(playerId: string, orderId: string, reason: 'crashed' | 'failed') {
    return this.run(playerId, async (context) => {
      if (context.order?.id === orderId && isActiveDelivery(context.order.status)) {
        const penalty = reason === 'crashed' ? this.config.crashPenalty : 0n;
        await this.finishWithPenalty(context, reason, penalty);
      }
    });
  }

  markRead(playerId: string, orderId: string) {
    return this.run(playerId, async ({ client }) => {
      await client.query(
        `UPDATE delivery_orders SET result_read_at = now()
         WHERE player_id = $1 AND id = $2 AND result_read_at IS NULL
           AND status IN ('settled','timeout','crashed','cancelled','failed')`,
        [playerId, orderId],
      );
    });
  }
}
