ALTER TABLE price_snapshots
  ADD COLUMN return_departure_time TIMESTAMPTZ,
  ADD COLUMN return_arrival_time   TIMESTAMPTZ;
