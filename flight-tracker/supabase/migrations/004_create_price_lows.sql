CREATE TABLE price_lows (
  id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  route_id       UUID NOT NULL REFERENCES tracked_routes(id) ON DELETE CASCADE,
  airline_code   VARCHAR(3) NOT NULL,
  cabin_class    VARCHAR(10) NOT NULL,
  low_usd        NUMERIC(10, 2) NOT NULL,
  first_seen_usd NUMERIC(10, 2) NOT NULL,
  snapshot_id    UUID NOT NULL REFERENCES price_snapshots(id),
  updated_at     TIMESTAMPTZ DEFAULT NOW(),
  UNIQUE(route_id, airline_code, cabin_class)
);
