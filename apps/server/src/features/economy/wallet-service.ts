import type { Pool } from 'pg';
import {
  applyWalletChange,
  type WalletChange,
  type WalletChangeResult,
} from '../../persistence/wallet-repository.js';

export class WalletService {
  constructor(private readonly pool: Pool) {}

  changeBalance(change: WalletChange): Promise<WalletChangeResult> {
    if (change.delta === 0n) {
      throw new RangeError('wallet_delta_must_not_be_zero');
    }

    if (change.idempotencyKey.length < 1 || change.idempotencyKey.length > 128) {
      throw new RangeError('wallet_idempotency_key_length_invalid');
    }

    return applyWalletChange(this.pool, change);
  }
}
