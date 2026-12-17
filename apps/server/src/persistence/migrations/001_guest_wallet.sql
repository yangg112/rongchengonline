CREATE TABLE players (
  id uuid PRIMARY KEY,
  display_name text NOT NULL UNIQUE CHECK (length(display_name) BETWEEN 1 AND 32),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE guest_credentials (
  player_id uuid PRIMARY KEY REFERENCES players(id) ON DELETE CASCADE,
  token_hash char(64) NOT NULL UNIQUE CHECK (token_hash ~ '^[0-9a-f]{64}$'),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE wallets (
  player_id uuid PRIMARY KEY REFERENCES players(id) ON DELETE CASCADE,
  balance bigint NOT NULL CHECK (balance >= 0),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE wallet_ledger (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  player_id uuid NOT NULL REFERENCES players(id) ON DELETE CASCADE,
  idempotency_key text NOT NULL CHECK (length(idempotency_key) BETWEEN 1 AND 128),
  delta bigint NOT NULL CHECK (delta <> 0),
  reason text NOT NULL CHECK (reason IN ('welcome', 'order_reward', 'vehicle_purchase', 'vehicle_repair')),
  balance_after bigint NOT NULL CHECK (balance_after >= 0),
  created_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT wallet_ledger_player_idempotency_key_unique UNIQUE (player_id, idempotency_key)
);

CREATE INDEX wallet_ledger_player_created_idx
  ON wallet_ledger (player_id, created_at DESC, id DESC);
