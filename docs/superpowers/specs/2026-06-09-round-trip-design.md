# Round-Trip Support Design Spec

## Goal
Add round-trip ticket tracking alongside existing one-way tracking. Users choose trip type when adding a route; the system tracks the combined round-trip price as a single all-time low.

## Approach
`return_date IS NULL` = one-way (existing behavior preserved). `return_date` set = round-trip. No new `trip_type` column — the nullable date encodes the intent.

---

## 1. Database

### Migration 007 — `tracked_routes`
```sql
ALTER TABLE tracked_routes
  RENAME COLUMN travel_date TO departure_date;

ALTER TABLE tracked_routes
  ADD COLUMN return_date DATE
  CHECK (return_date IS NULL OR return_date > departure_date);
```
- Existing `departure_date` CHECK (`> CURRENT_DATE AND <= CURRENT_DATE + 365 days`) unchanged.
- No upper-bound check on `return_date` — a trip booked near the horizon may return past it.

### Migration 008 — `price_snapshots`
```sql
ALTER TABLE price_snapshots
  ADD COLUMN return_departure_time TIMESTAMPTZ,
  ADD COLUMN return_arrival_time   TIMESTAMPTZ;
```
Both nullable; NULL for one-way snapshots.

---

## 2. Lambda

### `provider/models.py` — `SearchParams`
Add `return_date: str | None`. `None` = one-way.

### `provider/models.py` — `Offer`
Add `return_departure_time: datetime | None` and `return_arrival_time: datetime | None`. `price_usd` represents the round-trip total when applicable.

### `provider/kiwi.py`
When `p.return_date` is set, add to search params:
```python
"return_from": p.return_date,
"return_to":   p.return_date,
```
Map `return_departure_time` / `return_arrival_time` from Tequila's `route` array (last segment's return leg).

### `provider/duffel.py`
When `p.return_date` is set, add a second slice to the offer request:
```python
{"origin": p.destination, "destination": p.origin, "departure_date": p.return_date}
```
Map return times from the second slice's first segment.

### `provider/amadeus.py`
When `p.return_date` is set, pass a second `originDestinations` entry (return leg). Map return times from the second itinerary's first segment.

### `db.py` — `insert_snapshot`
Pass `return_departure_time` and `return_arrival_time` from the `Offer` into the INSERT.

### `check.py`
Build `SearchParams` with `return_date=route.get("return_date")` (string or None). All existing logic (seat filter, first-sighting, confirm-before-alert) unchanged.

---

## 3. Frontend

### `NewSearch.jsx`
- Add `tripType` state (`'ONE_WAY'` | `'ROUND_TRIP'`), default `'ONE_WAY'`.
- Add `returnDate` state, default `''`.
- Render a trip type toggle above the date fields (reuse `ClassToggle` pattern — two buttons, same visual style).
- When `tripType === 'ROUND_TRIP'`, show a return date input (`required`).
- On submit: insert `departure_date`, `return_date` (null if one-way) into `tracked_routes`. Rename `travelDate` state → `departureDate`.

### `PriceCard.jsx`
- One-way: show `{route.departure_date}`
- Round-trip: show `{route.departure_date} → {route.return_date}`

### `RouteDetail.jsx`
- Header: show both dates for round-trips.
- Current prices table: add `Return dep.` column (shows `return_departure_time` if set, `—` otherwise).

### No changes needed
`useRoutes.js`, `useRouteDetail`, `checkNow.js`, `Dashboard.jsx`, `ClassToggle.jsx`, `PriceChart.jsx`.

---

## 4. Out of scope
- Mixed cabin class for outbound vs return legs.
- Flexible date ranges (e.g., "depart any day between Jan 15–20").
- Tracking outbound and return legs as separate price lows.
- Multi-city itineraries.
