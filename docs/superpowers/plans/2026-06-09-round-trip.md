# Round-Trip Support Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add round-trip ticket tracking alongside one-way, storing the combined fare as a single all-time low, with departure + return date in the UI.

**Architecture:** Two SQL migrations update the schema (rename `travel_date` → `departure_date`, add nullable `return_date`, add return leg times to snapshots). The provider models and all three flight provider implementations are updated to pass round-trip params when `return_date` is set. The frontend gains a trip-type toggle and return date field.

**Tech Stack:** Python 3.12 (Lambda), psycopg3, React 18 + Vite, Supabase (Postgres)

---

## File Map

**Create:**
- `flight-tracker/supabase/migrations/007_add_round_trip.sql`
- `flight-tracker/supabase/migrations/008_add_return_times_to_snapshots.sql`

**Modify:**
- `flight-tracker/lambda/provider/models.py` — SearchParams + Offer
- `flight-tracker/lambda/provider/kiwi.py` — round-trip search + return times
- `flight-tracker/lambda/provider/duffel.py` — second slice for return leg
- `flight-tracker/lambda/provider/amadeus.py` — second originDestination
- `flight-tracker/lambda/db.py` — insert_snapshot adds return times
- `flight-tracker/lambda/check.py` — departure_date + return_date from route
- `flight-tracker/lambda/tests/test_models.py` — updated Offer fields
- `flight-tracker/lambda/tests/test_check.py` — _make_route + new round-trip test
- `flight-tracker/frontend/src/pages/NewSearch.jsx` — trip type toggle + return date
- `flight-tracker/frontend/src/components/PriceCard.jsx` — show date range
- `flight-tracker/frontend/src/pages/RouteDetail.jsx` — both dates + return column

---

## Task 1: SQL Migrations

**Files:**
- Create: `flight-tracker/supabase/migrations/007_add_round_trip.sql`
- Create: `flight-tracker/supabase/migrations/008_add_return_times_to_snapshots.sql`

- [ ] **Step 1: Create 007_add_round_trip.sql**

`flight-tracker/supabase/migrations/007_add_round_trip.sql`:
```sql
ALTER TABLE tracked_routes
  RENAME COLUMN travel_date TO departure_date;

ALTER TABLE tracked_routes
  ADD COLUMN return_date DATE
  CHECK (return_date IS NULL OR return_date > departure_date);
```

- [ ] **Step 2: Create 008_add_return_times_to_snapshots.sql**

`flight-tracker/supabase/migrations/008_add_return_times_to_snapshots.sql`:
```sql
ALTER TABLE price_snapshots
  ADD COLUMN return_departure_time TIMESTAMPTZ,
  ADD COLUMN return_arrival_time   TIMESTAMPTZ;
```

- [ ] **Step 3: Run migrations in Supabase SQL Editor**

Run 007 first, then 008, in the Supabase SQL editor. Verify with:
```sql
SELECT column_name FROM information_schema.columns
WHERE table_name = 'tracked_routes' ORDER BY ordinal_position;
```
Expected: `departure_date` present, `return_date` present, `travel_date` absent.

- [ ] **Step 4: Commit**

```bash
cd flight-tracker
git add supabase/migrations/007_add_round_trip.sql supabase/migrations/008_add_return_times_to_snapshots.sql
git commit -m "feat: add round-trip migrations (departure_date rename, return_date, return times)"
```

---

## Task 2: Update Provider Models + Tests

**Files:**
- Modify: `flight-tracker/lambda/provider/models.py`
- Modify: `flight-tracker/lambda/tests/test_models.py`

- [ ] **Step 1: Update test_models.py to add failing tests**

Add to `flight-tracker/lambda/tests/test_models.py`:
```python
def test_search_params_has_return_date():
    p = SearchParams(origin="AUS", destination="NRT", departure_date="2027-01-15",
                     return_date="2027-01-22", cabin_class="ECONOMY")
    assert p.return_date == "2027-01-22"

def test_search_params_one_way_return_date_none():
    p = SearchParams(origin="AUS", destination="NRT", departure_date="2027-01-15",
                     return_date=None, cabin_class="ECONOMY")
    assert p.return_date is None

def test_offer_has_return_times():
    o = Offer(
        airline_code="LH", airline_name="Lufthansa", cabin_class="ECONOMY",
        price_usd=1240.0, currency="USD", seats_available=2,
        departure_time=None, arrival_time=None,
        return_departure_time=None, return_arrival_time=None,
        duration_mins=None, stops=0, booking_url=None, raw_offer={}
    )
    assert o.return_departure_time is None
```

Also update the existing `test_offer_defaults` test — it constructs `Offer` without the new fields, so it will fail once the dataclass is updated. Replace it with:
```python
def test_offer_defaults():
    o = Offer(
        airline_code="LH", airline_name="Lufthansa", cabin_class="ECONOMY",
        price_usd=712.0, currency="USD", seats_available=4,
        departure_time=None, arrival_time=None,
        return_departure_time=None, return_arrival_time=None,
        duration_mins=None, stops=0, booking_url=None, raw_offer={"id": "abc"}
    )
    assert o.price_usd == 712.0
    assert o.stops == 0
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd flight-tracker/lambda
python -m pytest tests/test_models.py -v
```
Expected: errors about unexpected keyword argument `return_date` / `return_departure_time`.

- [ ] **Step 3: Update provider/models.py**

Replace the full content of `flight-tracker/lambda/provider/models.py`:
```python
from dataclasses import dataclass
from datetime import datetime

@dataclass
class SearchParams:
    origin: str
    destination: str
    departure_date: str
    cabin_class: str
    return_date: str | None = None

@dataclass
class Offer:
    airline_code: str
    airline_name: str
    cabin_class: str
    price_usd: float
    currency: str
    seats_available: int | None
    departure_time: datetime | None
    arrival_time: datetime | None
    return_departure_time: datetime | None
    return_arrival_time: datetime | None
    duration_mins: int | None
    stops: int
    booking_url: str | None
    raw_offer: dict

@dataclass
class Confirmation:
    available: bool
    confirmed_price_usd: float | None
    seats_available: int | None
    reason: str | None
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
cd flight-tracker/lambda
python -m pytest tests/test_models.py -v
```
Expected: all tests PASS (including the 3 new ones).

- [ ] **Step 5: Commit**

```bash
git add lambda/provider/models.py lambda/tests/test_models.py
git commit -m "feat: add return_date to SearchParams and return times to Offer"
```

---

## Task 3: Update Kiwi Provider

**Files:**
- Modify: `flight-tracker/lambda/provider/kiwi.py`

- [ ] **Step 1: Update search() in kiwi.py**

Replace the `search` method in `flight-tracker/lambda/provider/kiwi.py`:
```python
def search(self, p: SearchParams) -> list[Offer]:
    self._throttle()
    cabin_map = {"ECONOMY": "M", "BUSINESS": "C"}
    params = {
        "fly_from": p.origin,
        "fly_to": p.destination,
        "date_from": p.departure_date,
        "date_to": p.departure_date,
        "selected_cabins": cabin_map.get(p.cabin_class, "M"),
        "curr": "USD",
        "limit": 50,
        "sort": "price",
    }
    if p.return_date:
        params["return_from"] = p.return_date
        params["return_to"] = p.return_date

    resp = requests.get(TEQUILA_SEARCH, params=params,
                        headers={"apikey": self._api_key}, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    offers = []
    for item in data.get("data", []):
        airline_code = item.get("airlines", ["??"])[0]
        booking_url = item.get("deep_link") or build_fallback_url(
            p.origin, p.destination, p.departure_date, airline_code
        )
        dep = item.get("dTime")
        arr = item.get("aTime")

        # Extract return leg times for round trips
        return_dep_time = None
        return_arr_time = None
        if p.return_date:
            route_segs = item.get("route", [])
            return_segs = [s for s in route_segs if s.get("flyFrom") == p.destination]
            if return_segs:
                if return_segs[0].get("dTime"):
                    return_dep_time = datetime.utcfromtimestamp(return_segs[0]["dTime"])
                if return_segs[-1].get("aTime"):
                    return_arr_time = datetime.utcfromtimestamp(return_segs[-1]["aTime"])

        offers.append(Offer(
            airline_code=airline_code,
            airline_name=item.get("airlines", [airline_code])[0],
            cabin_class=p.cabin_class,
            price_usd=float(item.get("price", 0)),
            currency="USD",
            seats_available=item.get("availability", {}).get("seats"),
            departure_time=datetime.utcfromtimestamp(dep) if dep else None,
            arrival_time=datetime.utcfromtimestamp(arr) if arr else None,
            return_departure_time=return_dep_time,
            return_arrival_time=return_arr_time,
            duration_mins=item.get("duration", {}).get("total", 0) // 60 if item.get("duration") else None,
            stops=len(item.get("route", [])) - 1,
            booking_url=booking_url,
            raw_offer=item,
        ))
    return offers
```

- [ ] **Step 2: Run full test suite to verify no regressions**

```bash
cd flight-tracker/lambda
python -m pytest tests/ -v
```
Expected: all tests pass (providers are not unit-tested against live API; factory tests still pass).

- [ ] **Step 3: Commit**

```bash
git add lambda/provider/kiwi.py
git commit -m "feat: add round-trip search to Kiwi provider"
```

---

## Task 4: Update Duffel Provider

**Files:**
- Modify: `flight-tracker/lambda/provider/duffel.py`

- [ ] **Step 1: Update search() in duffel.py**

Replace the `search` method in `flight-tracker/lambda/provider/duffel.py`:
```python
def search(self, p: SearchParams) -> list[Offer]:
    self._throttle()
    cabin_map = {"ECONOMY": "economy", "BUSINESS": "business"}
    slices = [{"origin": p.origin, "destination": p.destination, "departure_date": p.departure_date}]
    if p.return_date:
        slices.append({"origin": p.destination, "destination": p.origin, "departure_date": p.return_date})

    payload = {
        "data": {
            "slices": slices,
            "passengers": [{"type": "adult"}],
            "cabin_class": cabin_map.get(p.cabin_class, "economy"),
        }
    }
    resp = requests.post(f"{DUFFEL_API}/air/offer_requests?return_offers=true",
                         json=payload, headers=self._headers(), timeout=30)
    resp.raise_for_status()
    data = resp.json()

    offers = []
    for item in data.get("data", {}).get("offers", []):
        slc = item.get("slices", [{}])[0]
        seg = slc.get("segments", [{}])[0]
        airline_code = seg.get("operating_carrier", {}).get("iata_code", "??")
        airline_name = seg.get("operating_carrier", {}).get("name", airline_code)
        price = float(item.get("total_amount", 0))
        dep_str = seg.get("departing_at")
        arr_str = seg.get("arriving_at")

        return_dep_time = None
        return_arr_time = None
        if p.return_date and len(item.get("slices", [])) > 1:
            ret_slc = item["slices"][1]
            ret_seg_first = ret_slc.get("segments", [{}])[0]
            ret_seg_last = ret_slc.get("segments", [{}])[-1]
            dep_s = ret_seg_first.get("departing_at")
            arr_s = ret_seg_last.get("arriving_at")
            return_dep_time = datetime.fromisoformat(dep_s) if dep_s else None
            return_arr_time = datetime.fromisoformat(arr_s) if arr_s else None

        offers.append(Offer(
            airline_code=airline_code,
            airline_name=airline_name,
            cabin_class=p.cabin_class,
            price_usd=price,
            currency=item.get("total_currency", "USD"),
            seats_available=item.get("available_services_metadata", {}).get("total_available_seats"),
            departure_time=datetime.fromisoformat(dep_str) if dep_str else None,
            arrival_time=datetime.fromisoformat(arr_str) if arr_str else None,
            return_departure_time=return_dep_time,
            return_arrival_time=return_arr_time,
            duration_mins=slc.get("duration"),
            stops=len(slc.get("segments", [])) - 1,
            booking_url=build_fallback_url(p.origin, p.destination, p.departure_date, airline_code),
            raw_offer=item,
        ))
    return offers
```

- [ ] **Step 2: Run full test suite**

```bash
cd flight-tracker/lambda
python -m pytest tests/ -v
```
Expected: all tests pass.

- [ ] **Step 3: Commit**

```bash
git add lambda/provider/duffel.py
git commit -m "feat: add round-trip search to Duffel provider"
```

---

## Task 5: Update Amadeus Provider

**Files:**
- Modify: `flight-tracker/lambda/provider/amadeus.py`

- [ ] **Step 1: Update search() in amadeus.py**

Replace the `search` method in `flight-tracker/lambda/provider/amadeus.py`:
```python
def search(self, p: SearchParams) -> list[Offer]:
    self._throttle()
    cabin_map = {"ECONOMY": "ECONOMY", "BUSINESS": "BUSINESS"}

    if p.return_date:
        # Round-trip: POST with originDestinations
        origin_destinations = [
            {
                "id": "1",
                "originLocationCode": p.origin,
                "destinationLocationCode": p.destination,
                "departureDateTimeRange": {"date": p.departure_date},
            },
            {
                "id": "2",
                "originLocationCode": p.destination,
                "destinationLocationCode": p.origin,
                "departureDateTimeRange": {"date": p.return_date},
            },
        ]
        body = {
            "currencyCode": "USD",
            "originDestinations": origin_destinations,
            "travelers": [{"id": "1", "travelerType": "ADULT"}],
            "sources": ["GDS"],
            "searchCriteria": {
                "cabinRestrictions": [
                    {"cabin": cabin_map.get(p.cabin_class, "ECONOMY"),
                     "coverage": "MOST_SEGMENTS",
                     "originDestinationIds": ["1", "2"]}
                ]
            },
        }
        resp = requests.post(
            f"{self._base_url}/v2/shopping/flight-offers",
            json=body,
            headers={**self._headers(), "Content-Type": "application/json"},
            timeout=30,
        )
    else:
        params = {
            "originLocationCode": p.origin,
            "destinationLocationCode": p.destination,
            "departureDate": p.departure_date,
            "adults": 1,
            "travelClass": cabin_map.get(p.cabin_class, "ECONOMY"),
            "currencyCode": "USD",
            "max": 50,
        }
        resp = requests.get(
            f"{self._base_url}/v2/shopping/flight-offers",
            params=params,
            headers=self._headers(),
            timeout=30,
        )

    resp.raise_for_status()
    data = resp.json()

    offers = []
    for item in data.get("data", []):
        itineraries = item.get("itineraries", [])
        itin = itineraries[0] if itineraries else {}
        seg = itin.get("segments", [{}])[0]
        airline_code = seg.get("carrierCode", "??")
        price = float(item.get("price", {}).get("total", 0))
        dep_str = seg.get("departure", {}).get("at")
        arr_str = itin.get("segments", [{}])[-1].get("arrival", {}).get("at")
        seats = item.get("numberOfBookableSeats")

        return_dep_time = None
        return_arr_time = None
        if p.return_date and len(itineraries) > 1:
            ret_itin = itineraries[1]
            ret_segs = ret_itin.get("segments", [])
            dep_s = ret_segs[0].get("departure", {}).get("at") if ret_segs else None
            arr_s = ret_segs[-1].get("arrival", {}).get("at") if ret_segs else None
            return_dep_time = datetime.fromisoformat(dep_s) if dep_s else None
            return_arr_time = datetime.fromisoformat(arr_s) if arr_s else None

        offers.append(Offer(
            airline_code=airline_code,
            airline_name=airline_code,
            cabin_class=p.cabin_class,
            price_usd=price,
            currency="USD",
            seats_available=int(seats) if seats else None,
            departure_time=datetime.fromisoformat(dep_str) if dep_str else None,
            arrival_time=datetime.fromisoformat(arr_str) if arr_str else None,
            return_departure_time=return_dep_time,
            return_arrival_time=return_arr_time,
            duration_mins=None,
            stops=len(itin.get("segments", [])) - 1,
            booking_url=build_fallback_url(p.origin, p.destination, p.departure_date, airline_code),
            raw_offer=item,
        ))
    return offers
```

- [ ] **Step 2: Run full test suite**

```bash
cd flight-tracker/lambda
python -m pytest tests/ -v
```
Expected: all tests pass.

- [ ] **Step 3: Commit**

```bash
git add lambda/provider/amadeus.py
git commit -m "feat: add round-trip search to Amadeus provider"
```

---

## Task 6: Update db.py — insert_snapshot

**Files:**
- Modify: `flight-tracker/lambda/db.py`

- [ ] **Step 1: Update insert_snapshot to include return times**

Replace the `insert_snapshot` function in `flight-tracker/lambda/db.py`:
```python
def insert_snapshot(conn, route_id: str, check_run_id: str, provider_name: str, offer: Offer) -> str:
    sid = str(uuid.uuid4())
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO price_snapshots
              (id, route_id, check_run_id, provider, airline_code, airline_name,
               cabin_class, price_usd, currency, seats_available,
               departure_time, arrival_time, return_departure_time, return_arrival_time,
               duration_mins, stops, booking_url, raw_offer)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (check_run_id, airline_code, cabin_class, pricing_type) DO NOTHING
            RETURNING id
            """,
            (sid, route_id, check_run_id, provider_name,
             offer.airline_code, offer.airline_name, offer.cabin_class,
             offer.price_usd, offer.currency, offer.seats_available,
             offer.departure_time, offer.arrival_time,
             offer.return_departure_time, offer.return_arrival_time,
             offer.duration_mins, offer.stops, offer.booking_url, Jsonb(offer.raw_offer)),
        )
        row = cur.fetchone()
        conn.commit()
        return row["id"] if row else sid
```

- [ ] **Step 2: Run full test suite**

```bash
cd flight-tracker/lambda
python -m pytest tests/ -v
```
Expected: all tests pass.

- [ ] **Step 3: Commit**

```bash
git add lambda/db.py
git commit -m "feat: insert return_departure_time and return_arrival_time in snapshots"
```

---

## Task 7: Update check.py + Fix Tests

**Files:**
- Modify: `flight-tracker/lambda/check.py`
- Modify: `flight-tracker/lambda/tests/test_check.py`

- [ ] **Step 1: Update failing tests in test_check.py**

Replace `_make_offer` and `_make_route` helpers, and add one new test. Replace the top section of `flight-tracker/lambda/tests/test_check.py` (everything up to `# --- seat filter ---`):

```python
import pytest
from unittest.mock import MagicMock, patch
from provider.models import Offer, Confirmation
from check import filter_offers_by_seats, process_route

def _make_offer(price=500.0, seats=5, airline="LH"):
    return Offer(
        airline_code=airline, airline_name="Lufthansa", cabin_class="ECONOMY",
        price_usd=price, currency="USD", seats_available=seats,
        departure_time=None, arrival_time=None,
        return_departure_time=None, return_arrival_time=None,
        duration_mins=None, stops=0,
        booking_url="https://example.com", raw_offer={"booking_token": "tok"}
    )

def _make_route(min_seats=1, departure_date="2027-01-15", return_date=None):
    return {
        "id": "route-1", "user_id": "user-1",
        "origin": "AUS", "destination": "NRT",
        "departure_date": departure_date,
        "return_date": return_date,
        "cabin_class": "ECONOMY", "min_seats": min_seats,
    }
```

Then add this new test at the end of the file (after all existing tests):
```python
def test_round_trip_route_passes_return_date_to_provider():
    conn = MagicMock()
    provider = MagicMock()
    provider.name = "kiwi"
    provider.search.return_value = []

    with patch("check.insert_snapshot", return_value="snap-1"), \
         patch("check.get_price_low", return_value=None):
        process_route(conn, provider, _make_route(return_date="2027-01-22"), "run-1", email_fn=MagicMock())

    call_args = provider.search.call_args[0][0]
    assert call_args.return_date == "2027-01-22"
    assert call_args.departure_date == "2027-01-15"
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd flight-tracker/lambda
python -m pytest tests/test_check.py -v
```
Expected: failures due to `travel_date` key errors and `Offer` missing `return_departure_time`.

- [ ] **Step 3: Update check.py**

Replace the `process_route` function's first section (up to the `for offer in offers` loop) in `flight-tracker/lambda/check.py`:

```python
def process_route(conn, provider: FlightProvider, route: dict, check_run_id: str, email_fn):
    departure_date = date.fromisoformat(str(route["departure_date"]))
    if departure_date < date.today():
        deactivate_route(conn, route["id"])
        logger.info("Route %s expired, deactivated", route["id"])
        return

    from provider.models import SearchParams
    params = SearchParams(
        origin=route["origin"],
        destination=route["destination"],
        departure_date=str(route["departure_date"]),
        return_date=str(route["return_date"]) if route.get("return_date") else None,
        cabin_class=route["cabin_class"],
    )

    offers = provider.search(params)
    offers = filter_offers_by_seats(offers, route["min_seats"])
    logger.info("Route %s: %d offers after seat filter", route["id"], len(offers))
```

(The rest of `process_route` — the `stats` dict, the `for offer in offers` loop — stays exactly as-is.)

- [ ] **Step 4: Run all tests to verify they pass**

```bash
cd flight-tracker/lambda
python -m pytest tests/ -v
```
Expected: all 22 tests PASS (21 existing + 1 new round-trip test).

- [ ] **Step 5: Commit**

```bash
git add lambda/check.py lambda/tests/test_check.py
git commit -m "feat: pass departure_date and return_date from route to SearchParams"
```

---

## Task 8: Update Frontend — NewSearch

**Files:**
- Modify: `flight-tracker/frontend/src/pages/NewSearch.jsx`

- [ ] **Step 1: Replace NewSearch.jsx**

Replace the full content of `flight-tracker/frontend/src/pages/NewSearch.jsx`:
```jsx
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { supabase } from '../lib/supabase'
import { checkNow } from '../lib/checkNow'
import ClassToggle from '../components/ClassToggle'

function TripTypeToggle({ value, onChange }) {
  const btn = (v) => ({
    padding: '6px 18px',
    background: value === v ? '#333' : '#eee',
    color: value === v ? '#fff' : '#333',
    border: 'none', cursor: 'pointer', borderRadius: 4,
  })
  return (
    <div style={{ display: 'flex', gap: 8 }}>
      <button type="button" style={btn('ONE_WAY')} onClick={() => onChange('ONE_WAY')}>One-way</button>
      <button type="button" style={btn('ROUND_TRIP')} onClick={() => onChange('ROUND_TRIP')}>Round-trip</button>
    </div>
  )
}

export default function NewSearch() {
  const navigate = useNavigate()
  const [tripType, setTripType] = useState('ONE_WAY')
  const [origin, setOrigin] = useState('')
  const [destination, setDestination] = useState('')
  const [departureDate, setDepartureDate] = useState('')
  const [returnDate, setReturnDate] = useState('')
  const [cabinClass, setCabinClass] = useState('ECONOMY')
  const [minSeats, setMinSeats] = useState(1)
  const [error, setError] = useState(null)
  const [status, setStatus] = useState(null)
  const [loading, setLoading] = useState(false)

  async function handleSubmit(e) {
    e.preventDefault()
    setError(null)
    setStatus(null)
    setLoading(true)

    const { data, error: insertErr } = await supabase
      .from('tracked_routes')
      .insert({
        origin: origin.toUpperCase(),
        destination: destination.toUpperCase(),
        departure_date: departureDate,
        return_date: tripType === 'ROUND_TRIP' ? returnDate : null,
        cabin_class: cabinClass,
        min_seats: minSeats,
      })
      .select()
      .single()

    if (insertErr) {
      setError(insertErr.message)
      setLoading(false)
      return
    }

    setStatus('Fetching first prices…')
    try {
      await checkNow(data.id)
    } catch {
      setStatus('First prices will arrive on the next scheduled check.')
    }

    setLoading(false)
    navigate(`/routes/${data.id}`)
  }

  const iataStyle = { width: '80px', textTransform: 'uppercase' }

  return (
    <div style={{ maxWidth: 480, margin: '40px auto', fontFamily: 'sans-serif', padding: '0 16px' }}>
      <h1>Track a New Flight</h1>
      <form onSubmit={handleSubmit}>
        <div style={{ marginBottom: 12 }}>
          <label>Trip type</label><br />
          <TripTypeToggle value={tripType} onChange={setTripType} />
        </div>
        <div style={{ display: 'flex', gap: 12, marginBottom: 12 }}>
          <label>Origin (IATA)<br />
            <input value={origin} onChange={e => setOrigin(e.target.value)} maxLength={3} required style={iataStyle} placeholder="AUS" />
          </label>
          <label>Destination (IATA)<br />
            <input value={destination} onChange={e => setDestination(e.target.value)} maxLength={3} required style={iataStyle} placeholder="NRT" />
          </label>
        </div>
        <div style={{ display: 'flex', gap: 12, marginBottom: 12 }}>
          <label>Departure date<br />
            <input type="date" value={departureDate} onChange={e => setDepartureDate(e.target.value)} required />
          </label>
          {tripType === 'ROUND_TRIP' && (
            <label>Return date<br />
              <input type="date" value={returnDate} onChange={e => setReturnDate(e.target.value)}
                min={departureDate || undefined} required />
            </label>
          )}
        </div>
        <div style={{ marginBottom: 12 }}>
          <label>Cabin class</label><br />
          <ClassToggle value={cabinClass} onChange={setCabinClass} />
        </div>
        <div style={{ marginBottom: 16 }}>
          <label>Minimum seats<br />
            <select value={minSeats} onChange={e => setMinSeats(parseInt(e.target.value))}>
              <option value={1}>Any availability</option>
              {[2,3,4,5,6,7,8,9].map(n => <option key={n} value={n}>{n}+ seats</option>)}
            </select>
          </label>
        </div>
        {error && <p style={{ color: 'red' }}>{error}</p>}
        {status && <p style={{ color: '#555' }}>{status}</p>}
        <button type="submit" disabled={loading} style={{ width: '100%' }}>
          {loading ? 'Tracking…' : 'Start tracking'}
        </button>
      </form>
    </div>
  )
}
```

- [ ] **Step 2: Commit**

```bash
cd flight-tracker
git add frontend/src/pages/NewSearch.jsx
git commit -m "feat: add trip type toggle and return date to NewSearch"
```

---

## Task 9: Update Frontend — PriceCard + RouteDetail

**Files:**
- Modify: `flight-tracker/frontend/src/components/PriceCard.jsx`
- Modify: `flight-tracker/frontend/src/pages/RouteDetail.jsx`

- [ ] **Step 1: Update PriceCard.jsx**

Replace the full content of `flight-tracker/frontend/src/components/PriceCard.jsx`:
```jsx
import { Link } from 'react-router-dom'

const cardStyle = {
  border: '1px solid #ddd', borderRadius: 8, padding: 16,
  marginBottom: 12, fontFamily: 'sans-serif', background: '#fafafa',
}

export default function PriceCard({ route, low }) {
  const lowPrice = low ? `$${parseFloat(low.low_usd).toFixed(2)}` : 'No prices yet'
  const isRoundTrip = !!route.return_date
  const dateLabel = isRoundTrip
    ? `${route.departure_date} → ${route.return_date}`
    : route.departure_date
  const tripLabel = isRoundTrip ? 'Round-trip' : 'One-way'

  return (
    <div style={cardStyle}>
      <div style={{ fontWeight: 700, fontSize: 18 }}>
        {route.origin} → {route.destination}
      </div>
      <div style={{ color: '#555', marginTop: 4 }}>
        {dateLabel} · {tripLabel} · {route.cabin_class} · {route.min_seats}+ seat(s)
      </div>
      <div style={{ marginTop: 8, fontSize: 20, color: '#2a7' }}>
        All-time low: {lowPrice}
      </div>
      <Link to={`/routes/${route.id}`} style={{ display: 'inline-block', marginTop: 8, color: '#05f' }}>
        View details →
      </Link>
    </div>
  )
}
```

- [ ] **Step 2: Update the header section of RouteDetail.jsx**

In `flight-tracker/frontend/src/pages/RouteDetail.jsx`, replace the `<h1>` and `<p>` header block (the part showing route info, after the `← Dashboard` button):

```jsx
      <h1>{route.origin} → {route.destination}</h1>
      <p style={{ color: '#555' }}>
        {route.departure_date}
        {route.return_date && <> → {route.return_date} &nbsp;·&nbsp; Round-trip</>}
        {!route.return_date && <> &nbsp;·&nbsp; One-way</>}
        &nbsp;·&nbsp; {route.cabin_class} &nbsp;·&nbsp;
        Minimum {currentMinSeats} seat(s)&nbsp;
        <select value={currentMinSeats} onChange={e => setMinSeatsEdit(parseInt(e.target.value))} style={{ marginLeft: 4 }}>
          <option value={1}>Any</option>
          {[2,3,4,5,6,7,8,9].map(n => <option key={n} value={n}>{n}+</option>)}
        </select>
        {minSeatsEdit !== null && <button onClick={saveMinSeats} style={{ marginLeft: 8 }}>Save</button>}
      </p>
```

Also update the table header in RouteDetail.jsx to add a `Return dep.` column. Replace the `<thead>` section:
```jsx
        <thead>
          <tr>
            {['Airline','Price','All-time low','vs Original','Departure','Return dep.','Stops','Seats','Book'].map(h =>
              <th key={h} style={{ ...td, textAlign: 'left', background: '#f4f4f4' }}>{h}</th>
            )}
          </tr>
        </thead>
```

And in each `<tr>` in `<tbody>`, add a `Return dep.` cell after the `Departure` cell:
```jsx
                <td style={td}>{s.departure_time ? new Date(s.departure_time).toLocaleString() : '—'}</td>
                <td style={td}>{s.return_departure_time ? new Date(s.return_departure_time).toLocaleString() : '—'}</td>
                <td style={td}>{s.stops ?? '—'}</td>
```

- [ ] **Step 3: Commit**

```bash
cd flight-tracker
git add frontend/src/components/PriceCard.jsx frontend/src/pages/RouteDetail.jsx
git commit -m "feat: show trip type and return dates in PriceCard and RouteDetail"
```

---

## Self-Review

**Spec coverage:**
| Requirement | Task |
|---|---|
| Rename travel_date → departure_date | Task 1 (007 migration) |
| Add nullable return_date with CHECK | Task 1 (007 migration) |
| Add return times to price_snapshots | Task 1 (008 migration) |
| SearchParams.return_date | Task 2 |
| Offer.return_departure_time / return_arrival_time | Task 2 |
| Kiwi round-trip params + return times | Task 3 |
| Duffel second slice + return times | Task 4 |
| Amadeus second originDestination + return times | Task 5 |
| db.py insert_snapshot stores return times | Task 6 |
| check.py uses departure_date + return_date | Task 7 |
| Test: round-trip route passes return_date to provider | Task 7 |
| NewSearch trip type toggle + return date field | Task 8 |
| PriceCard shows date range + trip type | Task 9 |
| RouteDetail shows both dates + return dep. column | Task 9 |

**No placeholders found.**

**Type consistency:**
- `SearchParams.departure_date` used in Tasks 2, 3, 4, 5, 7 — consistent
- `SearchParams.return_date` used in Tasks 2, 3, 4, 5, 7 — consistent
- `Offer.return_departure_time` / `return_arrival_time` used in Tasks 2, 3, 4, 5, 6 — consistent
- `route["departure_date"]` used in Task 7 check.py, matches migration column name — consistent
