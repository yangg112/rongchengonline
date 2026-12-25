import assert from 'node:assert/strict';
import { createHash, randomUUID } from 'node:crypto';
import { mkdtemp, rmdir, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { test } from 'node:test';
import { createDatabasePool } from '../src/persistence/pool.ts';
import { runMigrations } from '../src/persistence/migrate.ts';
import { GuestPlayerService } from '../src/features/players/guest-player-service.ts';
import { WalletService } from '../src/features/economy/wallet-service.ts';

const databaseUrl = process.env.DATABASE_URL;

test('guest player and wallet persistence is atomic and idempotent', {
  skip: databaseUrl ? false : 'DATABASE_URL is not set',
}, async (t) => {
  const pool = createDatabasePool(databaseUrl);
  const guests = new GuestPlayerService(pool);
  const wallets = new WalletService(pool);

  t.after(async () => pool.end());

  await runMigrations(pool);
  const repeatedMigrations = await runMigrations(pool);
  assert.deepEqual(repeatedMigrations, []);

  const migrations = await pool.query(
    'SELECT name, checksum FROM schema_migrations ORDER BY name',
  );
  assert.deepEqual(migrations.rows.filter(({ name }) => /^00[1-4]_/.test(name)).map(({ name }) => name), [
    '001_guest_wallet.sql', '002_delivery_orders.sql', '003_delivery_results.sql', '004_vehicle_progression.sql',
  ]);
  for (const migration of migrations.rows) {
    assert.match(migration.checksum, /^[0-9a-f]{64}$/);
  }

  await t.test('refuses to run an applied migration after its content changes', async (subtest) => {
    const directory = await mkdtemp(path.join(tmpdir(), 'rongcheng-migrations-'));
    const fixtureTable = `migration_checksum_${randomUUID().replaceAll('-', '')}`;
    const migrationName = `${fixtureTable}.sql`;
    const migrationPath = path.join(directory, migrationName);

    subtest.after(async () => {
      await pool.query(`DROP TABLE IF EXISTS ${fixtureTable}`);
      await pool.query('DELETE FROM schema_migrations WHERE name = $1', [migrationName]);
      await rm(migrationPath, { force: true });
      await rmdir(directory);
    });

    await writeFile(migrationPath, `CREATE TABLE ${fixtureTable} (id integer PRIMARY KEY);`);
    const concurrentResults = await Promise.all([
      runMigrations(pool, directory),
      runMigrations(pool, directory),
    ]);
    assert.deepEqual(concurrentResults.flat(), [migrationName]);
    await writeFile(migrationPath, `CREATE TABLE ${fixtureTable} (id integer PRIMARY KEY);\n-- changed`);

    await assert.rejects(runMigrations(pool, directory), new RegExp(`Applied migration ${migrationName} has changed`));
  });

  await t.test('creates a guest, stores only a token hash, and records the welcome balance', async (subtest) => {
    const guest = await guests.create();

    subtest.after(async () => {
      await pool.query('DELETE FROM players WHERE id = $1', [guest.playerId]);
    });

    assert.match(guest.playerId, /^[0-9a-f-]{36}$/i);
    assert.match(guest.displayName, /^蓉城游客-[0-9a-f]{6}$/);
    assert.match(guest.token, /^[A-Za-z0-9_-]{40,}$/);
    assert.equal(guest.balance, 1000n);

    const credential = await pool.query(
      'SELECT token_hash FROM guest_credentials WHERE player_id = $1',
      [guest.playerId],
    );
    assert.equal(credential.rows[0].token_hash, createHash('sha256').update(guest.token).digest('hex'));
    assert.notEqual(credential.rows[0].token_hash, guest.token);

    const ledger = await pool.query(
      'SELECT delta, balance_after, reason FROM wallet_ledger WHERE player_id = $1',
      [guest.playerId],
    );
    assert.deepEqual(ledger.rows[0], {
      delta: '1000',
      balance_after: '1000',
      reason: 'welcome',
    });
  });

  await t.test('applies each idempotent wallet change once', async (subtest) => {
    const guest = await guests.create();

    subtest.after(async () => {
      await pool.query('DELETE FROM players WHERE id = $1', [guest.playerId]);
    });

    const change = {
      playerId: guest.playerId,
      idempotencyKey: 'order:order-123:reward',
      delta: 250n,
      reason: 'order_reward',
    };
    const results = await Promise.all([
      wallets.changeBalance(change),
      wallets.changeBalance(change),
    ]);

    // Both requests race for the same transaction lock. Either can win.
    assert.deepEqual(results.map(result => result.balance), [1250n, 1250n]);
    assert.deepEqual(results.map(result => result.alreadyApplied).sort(), [false, true]);

    const ledger = await pool.query(
      'SELECT count(*)::int AS count FROM wallet_ledger WHERE player_id = $1 AND idempotency_key = $2',
      [guest.playerId, change.idempotencyKey],
    );
    assert.equal(ledger.rows[0].count, 1);
  });

  await t.test('rejects an idempotency key reused for a different change', async (subtest) => {
    const guest = await guests.create();

    subtest.after(async () => {
      await pool.query('DELETE FROM players WHERE id = $1', [guest.playerId]);
    });

    const change = {
      playerId: guest.playerId,
      idempotencyKey: 'order:order-456:reward',
      delta: 100n,
      reason: 'order_reward',
    };
    await wallets.changeBalance(change);

    await assert.rejects(
      wallets.changeBalance({ ...change, delta: 200n }),
      /idempotency_key_reused/,
    );
  });

  await t.test('does not change the wallet when a debit would make it negative', async (subtest) => {
    const guest = await guests.create();

    subtest.after(async () => {
      await pool.query('DELETE FROM players WHERE id = $1', [guest.playerId]);
    });

    await assert.rejects(
      wallets.changeBalance({
        playerId: guest.playerId,
        idempotencyKey: 'vehicle:purchase:1',
        delta: -1001n,
        reason: 'vehicle_purchase',
      }),
      /insufficient_funds/,
    );

    const wallet = await pool.query(
      'SELECT balance FROM wallets WHERE player_id = $1',
      [guest.playerId],
    );
    const ledger = await pool.query(
      'SELECT count(*)::int AS count FROM wallet_ledger WHERE player_id = $1',
      [guest.playerId],
    );
    assert.equal(wallet.rows[0].balance, '1000');
    assert.equal(ledger.rows[0].count, 1);
  });

  await t.test('rolls back the balance when the ledger rejects a change', async (subtest) => {
    const guest = await guests.create();

    subtest.after(async () => {
      await pool.query('DELETE FROM players WHERE id = $1', [guest.playerId]);
    });

    await assert.rejects(
      wallets.changeBalance({
        playerId: guest.playerId,
        idempotencyKey: 'order:invalid:reward',
        delta: 100n,
        reason: 'invalid_reason',
      }),
      /wallet_ledger_reason_check/,
    );

    const wallet = await pool.query(
      'SELECT balance FROM wallets WHERE player_id = $1',
      [guest.playerId],
    );
    const ledger = await pool.query(
      'SELECT count(*)::int AS count FROM wallet_ledger WHERE player_id = $1',
      [guest.playerId],
    );
    assert.equal(wallet.rows[0].balance, '1000');
    assert.equal(ledger.rows[0].count, 1);
  });

  await t.test('serializes concurrent wallet changes without losing an update', async (subtest) => {
    const guest = await guests.create();

    subtest.after(async () => {
      await pool.query('DELETE FROM players WHERE id = $1', [guest.playerId]);
    });

    const results = await Promise.all([
      wallets.changeBalance({
        playerId: guest.playerId,
        idempotencyKey: 'order:a:reward',
        delta: 17n,
        reason: 'order_reward',
      }),
      wallets.changeBalance({
        playerId: guest.playerId,
        idempotencyKey: 'order:b:reward',
        delta: 23n,
        reason: 'order_reward',
      }),
    ]);

    const balances = results.map((result) => result.balance).sort();
    assert.equal(balances[1], 1040n);
    assert.ok(balances[0] === 1017n || balances[0] === 1023n);

    const wallet = await pool.query(
      'SELECT balance FROM wallets WHERE player_id = $1',
      [guest.playerId],
    );
    assert.equal(wallet.rows[0].balance, '1040');
  });
});

