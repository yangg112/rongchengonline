CREATE TABLE delivery_orders (
  id uuid PRIMARY KEY,
  player_id uuid NOT NULL REFERENCES players(id) ON DELETE CASCADE,
  status text NOT NULL CHECK (status IN ('idle','accepted','heading_to_pickup','picked_up','heading_to_delivery','delivered','settled','timeout','crashed','cancelled','failed')),
  pickup_x double precision NOT NULL,
  pickup_z double precision NOT NULL,
  delivery_x double precision NOT NULL,
  delivery_z double precision NOT NULL,
  reward bigint NOT NULL CHECK (reward > 0),
  accepted_at timestamptz NOT NULL DEFAULT now(),
  picked_up_at timestamptz,
  delivered_at timestamptz,
  settled_at timestamptz,
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX delivery_orders_one_active_per_player_idx
  ON delivery_orders (player_id)
  WHERE status IN ('accepted','heading_to_pickup','picked_up','heading_to_delivery','delivered');

CREATE INDEX delivery_orders_player_updated_idx
  ON delivery_orders (player_id, updated_at DESC);
