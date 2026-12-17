import type { Pool, PoolClient } from 'pg';
import { CITY_VEHICLE_UPGRADE_COST, type VehicleState } from '@rongcheng/shared';
import { withTransaction } from '../../persistence/transaction.js';
import { applyWalletChangeInTransaction } from '../../persistence/wallet-repository.js';

async function ensureVehicle(client: PoolClient, playerId: string): Promise<void> {
  await client.query(
    `INSERT INTO player_vehicles (player_id)
     VALUES ($1)
     ON CONFLICT (player_id) DO NOTHING`,
    [playerId],
  );
}

export class VehicleService {
  constructor(private readonly pool: Pool) {}

  async get(playerId: string): Promise<VehicleState> {
    const result = await this.pool.query<VehicleState>(
      'SELECT upgraded, mounted FROM player_vehicles WHERE player_id = $1', [playerId],
    );
    return result.rows[0] ?? { mounted: false, upgraded: false };
  }

  async setMounted(playerId: string, mounted: boolean): Promise<VehicleState> {
    const result = await this.pool.query<VehicleState>(
      `INSERT INTO player_vehicles (player_id, mounted) VALUES ($1, $2)
       ON CONFLICT (player_id) DO UPDATE SET mounted = EXCLUDED.mounted, updated_at = now()
       RETURNING upgraded, mounted`, [playerId, mounted],
    );
    return result.rows[0]!;
  }

  async upgrade(playerId: string): Promise<VehicleState> {
    return withTransaction(this.pool, async (client) => {
      await ensureVehicle(client, playerId);
      const vehicle = await client.query<VehicleState>(
        'SELECT upgraded, mounted FROM player_vehicles WHERE player_id = $1 FOR UPDATE', [playerId],
      );
      const row = vehicle.rows[0];
      if (!row) throw new Error('vehicle_not_found');
      if (row.upgraded) return row;

      await applyWalletChangeInTransaction(client, {
        playerId,
        idempotencyKey: 'vehicle:shared-electric-scooter:speed-upgrade',
        delta: -BigInt(CITY_VEHICLE_UPGRADE_COST),
        reason: 'vehicle_purchase',
      });
      const updated = await client.query<VehicleState>(
        `UPDATE player_vehicles SET upgraded = true, updated_at = now()
         WHERE player_id = $1 RETURNING upgraded, mounted`, [playerId],
      );
      return updated.rows[0]!;
    });
  }
}
