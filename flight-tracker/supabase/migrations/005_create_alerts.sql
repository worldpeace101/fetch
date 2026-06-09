CREATE TABLE alerts (
  id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id          UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  route_id         UUID NOT NULL REFERENCES tracked_routes(id) ON DELETE CASCADE,
  snapshot_id      UUID NOT NULL REFERENCES price_snapshots(id),
  airline_code     VARCHAR(3) NOT NULL,
  airline_name     VARCHAR(100) NOT NULL,
  cabin_class      VARCHAR(10) NOT NULL,
  previous_low_usd NUMERIC(10, 2) NOT NULL,
  new_price_usd    NUMERIC(10, 2) NOT NULL,
  drop_pct         NUMERIC(5, 2) NOT NULL,
  confirmed        BOOLEAN DEFAULT TRUE,
  seats_available  INT,
  booking_url      TEXT,
  email_sent       BOOLEAN DEFAULT FALSE,
  created_at       TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX ON alerts(route_id, created_at DESC);
CREATE INDEX ON alerts(email_sent);
