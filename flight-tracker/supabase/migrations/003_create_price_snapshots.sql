CREATE TABLE price_snapshots (
  id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  route_id       UUID NOT NULL REFERENCES tracked_routes(id) ON DELETE CASCADE,
  check_run_id   UUID NOT NULL,
  provider       VARCHAR(20) NOT NULL,
  airline_code   VARCHAR(3) NOT NULL,
  airline_name   VARCHAR(100) NOT NULL,
  cabin_class    VARCHAR(10) NOT NULL,
  pricing_type   VARCHAR(10) NOT NULL DEFAULT 'CASH'
                 CHECK (pricing_type IN ('CASH', 'POINTS')),
  price_usd      NUMERIC(10, 2) NOT NULL,
  currency       VARCHAR(3) NOT NULL DEFAULT 'USD',
  points_amount  INT,
  points_program VARCHAR(40),
  seats_available INT,
  departure_time TIMESTAMPTZ,
  arrival_time   TIMESTAMPTZ,
  duration_mins  INT,
  stops          INT DEFAULT 0,
  booking_url    TEXT,
  raw_offer      JSONB NOT NULL,
  checked_at     TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX ON price_snapshots(route_id, checked_at DESC);
CREATE INDEX ON price_snapshots(route_id, airline_code, cabin_class);
CREATE UNIQUE INDEX ON price_snapshots(check_run_id, airline_code, cabin_class, pricing_type);
