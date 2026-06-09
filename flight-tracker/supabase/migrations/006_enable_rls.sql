ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;
CREATE POLICY "profiles: owner only" ON profiles
  USING (id = auth.uid());

ALTER TABLE tracked_routes ENABLE ROW LEVEL SECURITY;
CREATE POLICY "tracked_routes: owner only" ON tracked_routes
  USING (user_id = auth.uid());

ALTER TABLE price_snapshots ENABLE ROW LEVEL SECURITY;
CREATE POLICY "price_snapshots: owner only" ON price_snapshots
  USING (
    route_id IN (
      SELECT id FROM tracked_routes WHERE user_id = auth.uid()
    )
  );

ALTER TABLE price_lows ENABLE ROW LEVEL SECURITY;
CREATE POLICY "price_lows: owner only" ON price_lows
  USING (
    route_id IN (
      SELECT id FROM tracked_routes WHERE user_id = auth.uid()
    )
  );

ALTER TABLE alerts ENABLE ROW LEVEL SECURITY;
CREATE POLICY "alerts: owner only" ON alerts
  USING (user_id = auth.uid());
