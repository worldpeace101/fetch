CREATE TABLE tracked_routes (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id     UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  origin      VARCHAR(3) NOT NULL CHECK (origin ~ '^[A-Z]{3}$'),
  destination VARCHAR(3) NOT NULL CHECK (destination ~ '^[A-Z]{3}$'),
  travel_date DATE NOT NULL CHECK (
    travel_date > CURRENT_DATE AND
    travel_date <= CURRENT_DATE + INTERVAL '365 days'
  ),
  cabin_class VARCHAR(10) NOT NULL CHECK (cabin_class IN ('ECONOMY', 'BUSINESS')),
  min_seats   INT NOT NULL DEFAULT 1 CHECK (min_seats BETWEEN 1 AND 9),
  created_at  TIMESTAMPTZ DEFAULT NOW(),
  is_active   BOOLEAN DEFAULT TRUE
);

CREATE INDEX ON tracked_routes(user_id);
CREATE INDEX ON tracked_routes(is_active);
