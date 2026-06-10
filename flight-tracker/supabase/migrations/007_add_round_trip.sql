ALTER TABLE tracked_routes
  RENAME COLUMN travel_date TO departure_date;

ALTER TABLE tracked_routes
  ADD COLUMN return_date DATE
  CHECK (return_date IS NULL OR return_date > departure_date);
