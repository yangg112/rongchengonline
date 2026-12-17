CREATE TABLE player_vehicles (
  player_id uuid PRIMARY KEY REFERENCES players(id) ON DELETE CASCADE,
  vehicle_type text NOT NULL DEFAULT 'shared_electric_scooter' CHECK (vehicle_type = 'shared_electric_scooter'),
  upgraded boolean NOT NULL DEFAULT false,
  mounted boolean NOT NULL DEFAULT false,
  updated_at timestamptz NOT NULL DEFAULT now()
);

