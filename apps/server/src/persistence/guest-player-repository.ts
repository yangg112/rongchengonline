import type { Pool } from 'pg';
import { withTransaction } from './transaction.js';

export interface NewGuestPlayer {
  playerId: string;
  displayName: string;
  tokenHash: string;
  startingBalance: bigint;
}

export async function insertGuestPlayer(pool: Pool, guest: NewGuestPlayer): Promise<void> {
  await withTransaction(pool, async (client) => {
    await client.query(
      'INSERT INTO players (id, display_name) VALUES ($1, $2)',
      [guest.playerId, guest.displayName],
    );
    await client.query(
      'INSERT INTO guest_credentials (player_id, token_hash) VALUES ($1, $2)',
      [guest.playerId, guest.tokenHash],
    );
    await client.query(
      'INSERT INTO wallets (player_id, balance) VALUES ($1, $2)',
      [guest.playerId, guest.startingBalance.toString()],
    );
    await client.query(
      `INSERT INTO wallet_ledger
        (player_id, idempotency_key, delta, reason, balance_after)
       VALUES ($1, $2, $3, 'welcome', $3)`,
      [guest.playerId, `welcome:${guest.playerId}`, guest.startingBalance.toString()],
    );
  });
}

export interface StoredGuestPlayer {
  playerId: string;
  displayName: string;
  tokenHash: string;
  balance: bigint;
}

export async function findGuestPlayer(
  pool: Pool,
  playerId: string,
): Promise<StoredGuestPlayer | null> {
  const result = await pool.query<{
    player_id: string;
    display_name: string;
    token_hash: string;
    balance: string;
  }>(
    `SELECT p.id AS player_id, p.display_name, g.token_hash, w.balance
     FROM players p
     JOIN guest_credentials g ON g.player_id = p.id
     JOIN wallets w ON w.player_id = p.id
     WHERE p.id = $1`,
    [playerId],
  );

  const row = result.rows[0];
  return row ? {
    playerId: row.player_id,
    displayName: row.display_name,
    tokenHash: row.token_hash,
    balance: BigInt(row.balance),
  } : null;
}
