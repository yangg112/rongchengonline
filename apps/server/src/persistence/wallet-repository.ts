import type { Pool, PoolClient } from 'pg';
import { withTransaction } from './transaction.js';

export type WalletChangeReason = 'order_reward' | 'order_penalty' | 'vehicle_purchase' | 'vehicle_repair';

export interface WalletChange {
  playerId: string;
  idempotencyKey: string;
  delta: bigint;
  reason: WalletChangeReason;
}

export interface WalletChangeResult {
  balance: bigint;
  alreadyApplied: boolean;
}

export async function applyWalletChange(
  pool: Pool,
  change: WalletChange,
): Promise<WalletChangeResult> {
  return withTransaction(pool, (client) => applyWalletChangeInTransaction(client, change));
}

export async function applyWalletChangeInTransaction(
  client: PoolClient,
  change: WalletChange,
): Promise<WalletChangeResult> {
  const wallet = await client.query<{ balance: string }>(
    'SELECT balance FROM wallets WHERE player_id = $1 FOR UPDATE',
    [change.playerId],
  );

  if (!wallet.rowCount) {
    throw new Error('wallet_not_found');
  }

  const existing = await client.query<{ delta: string; reason: string; balance_after: string }>(
    `SELECT delta, reason, balance_after
     FROM wallet_ledger
     WHERE player_id = $1 AND idempotency_key = $2`,
    [change.playerId, change.idempotencyKey],
  );

  const entry = existing.rows[0];
  if (entry) {
    if (BigInt(entry.delta) !== change.delta || entry.reason !== change.reason) {
      throw new Error('idempotency_key_reused');
    }

    return { balance: BigInt(entry.balance_after), alreadyApplied: true };
  }

  const updated = await client.query<{ balance: string }>(
    `UPDATE wallets
     SET balance = balance + $1::bigint, updated_at = now()
     WHERE player_id = $2 AND balance + $1::bigint >= 0
     RETURNING balance`,
    [change.delta.toString(), change.playerId],
  );

  const updatedBalance = updated.rows[0]?.balance;
  if (updatedBalance === undefined) {
    throw new Error('insufficient_funds');
  }

  const balance = BigInt(updatedBalance);
  await client.query(
    `INSERT INTO wallet_ledger
      (player_id, idempotency_key, delta, reason, balance_after)
     VALUES ($1, $2, $3, $4, $5)`,
    [
      change.playerId,
      change.idempotencyKey,
      change.delta.toString(),
      change.reason,
      balance.toString(),
    ],
  );

  return { balance, alreadyApplied: false };
}
