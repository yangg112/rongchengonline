import { createHash, randomBytes, randomUUID, timingSafeEqual } from 'node:crypto';
import type { Pool } from 'pg';
import { findGuestPlayer, insertGuestPlayer } from '../../persistence/guest-player-repository.js';

const startingBalance = 1000n;

export interface GuestPlayer {
  playerId: string;
  displayName: string;
  token: string;
  balance: bigint;
}

export class GuestPlayerService {
  constructor(private readonly pool: Pool) {}

  async create(): Promise<GuestPlayer> {
    const playerId = randomUUID();
    const token = randomBytes(32).toString('base64url');
    const tokenHash = createHash('sha256').update(token).digest('hex');
    const displayName = `蓉城游客-${playerId.slice(0, 6)}`;

    await insertGuestPlayer(this.pool, { playerId, displayName, tokenHash, startingBalance });
    return { playerId, displayName, token, balance: startingBalance };
  }

  async authenticate(playerId: string, token: string): Promise<GuestPlayer | null> {
    if (!/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(playerId) || !/^[A-Za-z0-9_-]{43}$/.test(token)) {
      return null;
    }
    const stored = await findGuestPlayer(this.pool, playerId);
    if (!stored) return null;
    const tokenHash = createHash('sha256').update(token).digest('hex');
    if (!timingSafeEqual(Buffer.from(stored.tokenHash, 'hex'), Buffer.from(tokenHash, 'hex'))) return null;
    return {
      playerId: stored.playerId,
      displayName: stored.displayName,
      token,
      balance: stored.balance,
    };
  }
}
