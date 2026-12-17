
import { createGameServer } from './game-server.js';
import { createDatabasePool } from './persistence/pool.js';

const port = Number(process.env.PORT ?? 2567);
const pool = process.env.DATABASE_URL ? createDatabasePool() : undefined;
const gameServer = createGameServer(pool);

await gameServer.listen(port, '0.0.0.0');

async function shutdown() {
  try {
    await gameServer.close();
  } finally {
    await pool?.end();
  }
}

process.once('SIGINT', () => { void shutdown(); });
process.once('SIGTERM', () => { void shutdown(); });
