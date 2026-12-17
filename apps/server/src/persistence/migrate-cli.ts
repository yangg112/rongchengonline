import { createDatabasePool } from './pool.js';
import { runMigrations } from './migrate.js';

const pool = createDatabasePool();

try {
  const appliedNames = await runMigrations(pool);
  console.info(JSON.stringify({ appliedMigrations: appliedNames }));
} catch (error) {
  console.error('Database migrations failed', error);
  process.exitCode = 1;
} finally {
  await pool.end();
}
