
ALTER TABLE delivery_orders
  ADD COLUMN expires_at timestamptz,
  ADD COLUMN result_amount bigint NOT NULL DEFAULT 0,
  ADD COLUMN result_read_at timestamptz;

UPDATE delivery_orders
SET expires_at = accepted_at + interval '5 minutes',
    result_amount = CASE WHEN status = 'settled' THEN reward ELSE 0 END;

ALTER TABLE delivery_orders ALTER COLUMN expires_at SET NOT NULL;

ALTER TABLE wallet_ledger DROP CONSTRAINT wallet_ledger_reason_check;
ALTER TABLE wallet_ledger ADD CONSTRAINT wallet_ledger_reason_check
  CHECK (reason IN ('welcome', 'order_reward', 'order_penalty', 'vehicle_purchase', 'vehicle_repair'));
