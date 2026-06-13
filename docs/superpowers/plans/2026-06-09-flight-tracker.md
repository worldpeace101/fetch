# Flight Price Tracker Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a personal flight price tracker that monitors routes, records all-time lows per airline, and emails the user when a confirmed new low is found.

**Architecture:** React SPA talks directly to Supabase (Postgres + Auth, RLS) for all CRUD; a single Python AWS Lambda handles all flight-provider work triggered by EventBridge (4×/day) and a Function URL (on-demand check-now). Email alerts via Resend. No always-on server.

**Tech Stack:** React 18 + Vite + React Router v6, Supabase (Postgres + Auth), Python 3.12 AWS Lambda, psycopg v3, PyJWT, requests, Kiwi Tequila API, Resend, Terraform

---

## File Map

```
flight-tracker/
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   ├── .env.example
│   └── src/
│       ├── main.jsx
│       ├── App.jsx
│       ├── lib/supabase.js
│       ├── lib/checkNow.js
│       ├── hooks/useAuth.js
│       ├── hooks/useRoutes.js
│       ├── pages/Login.jsx
│       ├── pages/Register.jsx
│       ├── pages/Dashboard.jsx
│       ├── pages/NewSearch.jsx
│       └── pages/RouteDetail.jsx
│       └── components/
│           ├── PriceCard.jsx
│           ├── PriceChart.jsx
│           └── ClassToggle.jsx
├── lambda/
│   ├── handler.py
│   ├── check.py
│   ├── db.py
│   ├── email_sender.py
│   ├── auth.py
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── README.md
│   ├── provider/
│   │   ├── __init__.py
│   │   ├── models.py
│   │   ├── base.py
│   │   ├── kiwi.py
│   │   ├── duffel.py
│   │   ├── amadeus.py
│   │   ├── factory.py
│   │   └── booking_url.py
│   └── tests/
│       ├── __init__.py
│       ├── test_check.py
│       ├── test_auth.py
│       ├── test_booking_url.py
│       └── test_factory.py
├── supabase/migrations/
│   ├── 001_create_profiles.sql
│   ├── 002_create_tracked_routes.sql
│   ├── 003_create_price_snapshots.sql
│   ├── 004_create_price_lows.sql
│   ├── 005_create_alerts.sql
│   └── 006_enable_rls.sql
├── infra/
│   ├── main.tf
│   ├── variables.tf
│   ├── outputs.tf
│   ├── lambda_package.sh
│   └── README.md
└── README.md
```

---

## Task 1: Project Scaffold

**Files:**
- Create: `flight-tracker/` directory tree
- Create: `flight-tracker/lambda/requirements.txt`
- Create: `flight-tracker/lambda/requirements-dev.txt`
- Create: `flight-tracker/lambda/provider/__init__.py`
- Create: `flight-tracker/lambda/tests/__init__.py`
- Create: `flight-tracker/frontend/package.json`
- Create: `flight-tracker/frontend/vite.config.js`
- Create: `flight-tracker/frontend/index.html`
- Create: `flight-tracker/frontend/.env.example`

- [ ] **Step 1: Create directory structure**

```bash
mkdir -p flight-tracker/lambda/provider
mkdir -p flight-tracker/lambda/tests
mkdir -p flight-tracker/frontend/src/pages
mkdir -p flight-tracker/frontend/src/components
mkdir -p flight-tracker/frontend/src/hooks
mkdir -p flight-tracker/frontend/src/lib
mkdir -p flight-tracker/supabase/migrations
mkdir -p flight-tracker/infra
```

- [ ] **Step 2: Create lambda requirements files**

`flight-tracker/lambda/requirements.txt`:
```
psycopg[binary]>=3.1
requests>=2.31
PyJWT>=2.8
```

`flight-tracker/lambda/requirements-dev.txt`:
```
pytest>=8.0
pytest-mock>=3.12
```

`flight-tracker/lambda/provider/__init__.py` and `flight-tracker/lambda/tests/__init__.py`: empty files.

- [ ] **Step 3: Create frontend package.json**

`flight-tracker/frontend/package.json`:
```json
{
  "name": "flight-tracker-frontend",
  "private": true,
  "version": "0.0.1",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "@supabase/supabase-js": "^2.43",
    "react": "^18.3",
    "react-dom": "^18.3",
    "react-router-dom": "^6.23",
    "recharts": "^2.12",
    "date-fns": "^3.6"
  },
  "devDependencies": {
    "@vitejs/plugin-react": "^4.3",
    "vite": "^5.2"
  }
}
```

- [ ] **Step 4: Create vite.config.js and index.html**

`flight-tracker/frontend/vite.config.js`:
```js
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
})
```

`flight-tracker/frontend/index.html`:
```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Flight Price Tracker</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.jsx"></script>
  </body>
</html>
```

`flight-tracker/frontend/.env.example`:
```
VITE_SUPABASE_URL=
VITE_SUPABASE_ANON_KEY=
VITE_CHECK_NOW_URL=
```

- [ ] **Step 5: Install frontend dependencies**

```bash
cd flight-tracker/frontend && npm install
```
Expected: `node_modules/` created, no errors.

- [ ] **Step 6: Commit scaffold**

```bash
cd flight-tracker
git add .
git commit -m "chore: scaffold project structure"
```

---

## Task 2: Supabase Migrations

**Files:**
- Create: all 6 SQL files under `flight-tracker/supabase/migrations/`

- [ ] **Step 1: 001_create_profiles.sql**

`flight-tracker/supabase/migrations/001_create_profiles.sql`:
```sql
CREATE TABLE profiles (
  id           UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  email_alerts BOOLEAN DEFAULT TRUE,
  created_at   TIMESTAMPTZ DEFAULT NOW()
);

CREATE FUNCTION handle_new_user() RETURNS TRIGGER AS $$
BEGIN
  INSERT INTO profiles (id) VALUES (NEW.id);
  RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

CREATE TRIGGER on_auth_user_created
  AFTER INSERT ON auth.users
  FOR EACH ROW EXECUTE FUNCTION handle_new_user();
```

- [ ] **Step 2: 002_create_tracked_routes.sql**

`flight-tracker/supabase/migrations/002_create_tracked_routes.sql`:
```sql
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
```

- [ ] **Step 3: 003_create_price_snapshots.sql**

`flight-tracker/supabase/migrations/003_create_price_snapshots.sql`:
```sql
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
```

- [ ] **Step 4: 004_create_price_lows.sql**

`flight-tracker/supabase/migrations/004_create_price_lows.sql`:
```sql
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
```

- [ ] **Step 5: 005_create_alerts.sql**

`flight-tracker/supabase/migrations/005_create_alerts.sql`:
```sql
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
```

- [ ] **Step 6: 006_enable_rls.sql**

`flight-tracker/supabase/migrations/006_enable_rls.sql`:
```sql
-- profiles
ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;
CREATE POLICY "profiles: owner only" ON profiles
  USING (id = auth.uid());

-- tracked_routes
ALTER TABLE tracked_routes ENABLE ROW LEVEL SECURITY;
CREATE POLICY "tracked_routes: owner only" ON tracked_routes
  USING (user_id = auth.uid());

-- price_snapshots (read through route ownership)
ALTER TABLE price_snapshots ENABLE ROW LEVEL SECURITY;
CREATE POLICY "price_snapshots: owner only" ON price_snapshots
  USING (
    route_id IN (
      SELECT id FROM tracked_routes WHERE user_id = auth.uid()
    )
  );

-- price_lows
ALTER TABLE price_lows ENABLE ROW LEVEL SECURITY;
CREATE POLICY "price_lows: owner only" ON price_lows
  USING (
    route_id IN (
      SELECT id FROM tracked_routes WHERE user_id = auth.uid()
    )
  );

-- alerts
ALTER TABLE alerts ENABLE ROW LEVEL SECURITY;
CREATE POLICY "alerts: owner only" ON alerts
  USING (user_id = auth.uid());
```

- [ ] **Step 7: Commit migrations**

```bash
git add supabase/
git commit -m "feat: add supabase schema migrations"
```

---

## Task 3: Provider Models and Base Class

**Files:**
- Create: `flight-tracker/lambda/provider/models.py`
- Create: `flight-tracker/lambda/provider/base.py`

- [ ] **Step 1: Write failing test for models**

`flight-tracker/lambda/tests/test_models.py`:
```python
from provider.models import SearchParams, Offer, Confirmation
from datetime import datetime

def test_search_params_fields():
    p = SearchParams(origin="AUS", destination="NRT", travel_date="2027-01-15", cabin_class="ECONOMY")
    assert p.origin == "AUS"
    assert p.destination == "NRT"

def test_offer_defaults():
    o = Offer(
        airline_code="LH", airline_name="Lufthansa", cabin_class="ECONOMY",
        price_usd=712.0, currency="USD", seats_available=4,
        departure_time=None, arrival_time=None, duration_mins=None,
        stops=0, booking_url=None, raw_offer={"id": "abc"}
    )
    assert o.price_usd == 712.0
    assert o.stops == 0

def test_confirmation_unavailable():
    c = Confirmation(available=False, confirmed_price_usd=None, seats_available=None, reason="sold out")
    assert not c.available
    assert c.reason == "sold out"
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd flight-tracker/lambda
python -m pytest tests/test_models.py -v
```
Expected: `ModuleNotFoundError: No module named 'provider.models'`

- [ ] **Step 3: Create provider/models.py**

`flight-tracker/lambda/provider/models.py`:
```python
from dataclasses import dataclass
from datetime import datetime

@dataclass
class SearchParams:
    origin: str
    destination: str
    travel_date: str
    cabin_class: str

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

- [ ] **Step 4: Create provider/base.py**

`flight-tracker/lambda/provider/base.py`:
```python
from abc import ABC, abstractmethod
from provider.models import SearchParams, Offer, Confirmation

class FlightProvider(ABC):
    name: str

    @abstractmethod
    def search(self, p: SearchParams) -> list[Offer]: ...

    @abstractmethod
    def confirm_offer(self, raw_offer: dict) -> Confirmation: ...
```

- [ ] **Step 5: Run test to verify it passes**

```bash
cd flight-tracker/lambda
python -m pytest tests/test_models.py -v
```
Expected: all 3 tests PASS.

- [ ] **Step 6: Commit**

```bash
git add lambda/provider/models.py lambda/provider/base.py lambda/tests/test_models.py
git commit -m "feat: add provider models and base class"
```

---

## Task 4: booking_url.py

**Files:**
- Create: `flight-tracker/lambda/provider/booking_url.py`
- Test: `flight-tracker/lambda/tests/test_booking_url.py`

- [ ] **Step 1: Write failing tests**

`flight-tracker/lambda/tests/test_booking_url.py`:
```python
from provider.booking_url import build_fallback_url

def test_google_flights_fallback():
    url = build_fallback_url(origin="AUS", destination="NRT", travel_date="2027-01-15", airline_code=None)
    assert "google.com/flights" in url
    assert "AUS" in url
    assert "NRT" in url

def test_airline_fallback_when_code_given():
    url = build_fallback_url(origin="AUS", destination="NRT", travel_date="2027-01-15", airline_code="LH")
    assert url  # Returns something non-empty
    assert isinstance(url, str)
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd flight-tracker/lambda
python -m pytest tests/test_booking_url.py -v
```
Expected: `ModuleNotFoundError`

- [ ] **Step 3: Create provider/booking_url.py**

`flight-tracker/lambda/provider/booking_url.py`:
```python
AIRLINE_BOOKING_SITES = {
    "LH": "https://www.lufthansa.com/us/en/search",
    "UA": "https://www.united.com/en/us/fsr/choose-flights",
    "AA": "https://www.aa.com/booking/find-flights",
    "DL": "https://www.delta.com/us/en/flight-search/book-a-flight",
    "BA": "https://www.britishairways.com/en-us/flights",
    "NH": "https://www.ana.co.jp/en/us/",
    "JL": "https://www.jal.co.jp/en/",
}

def build_fallback_url(origin: str, destination: str, travel_date: str, airline_code: str | None) -> str:
    date_compact = travel_date.replace("-", "")
    google = (
        f"https://www.google.com/flights"
        f"?hl=en#flt={origin}.{destination}.{date_compact};c:USD;e:1;sd:1;t:f"
    )
    if airline_code and airline_code in AIRLINE_BOOKING_SITES:
        return AIRLINE_BOOKING_SITES[airline_code]
    return google
```

- [ ] **Step 4: Run test to verify it passes**

```bash
cd flight-tracker/lambda
python -m pytest tests/test_booking_url.py -v
```
Expected: 2 PASS.

- [ ] **Step 5: Commit**

```bash
git add lambda/provider/booking_url.py lambda/tests/test_booking_url.py
git commit -m "feat: add booking URL fallback builder"
```

---

## Task 5: Provider Factory and Implementations

**Files:**
- Create: `flight-tracker/lambda/provider/factory.py`
- Create: `flight-tracker/lambda/provider/kiwi.py`
- Create: `flight-tracker/lambda/provider/duffel.py`
- Create: `flight-tracker/lambda/provider/amadeus.py`
- Test: `flight-tracker/lambda/tests/test_factory.py`

- [ ] **Step 1: Write failing factory test**

`flight-tracker/lambda/tests/test_factory.py`:
```python
import os
import pytest
from unittest.mock import patch

def test_factory_returns_kiwi():
    with patch.dict(os.environ, {"FLIGHT_PROVIDER": "kiwi", "KIWI_API_KEY": "test"}):
        from provider.factory import get_provider
        p = get_provider()
        assert p.name == "kiwi"

def test_factory_returns_duffel():
    with patch.dict(os.environ, {"FLIGHT_PROVIDER": "duffel", "DUFFEL_ACCESS_TOKEN": "test"}):
        import importlib, provider.factory as f
        importlib.reload(f)
        p = f.get_provider()
        assert p.name == "duffel"

def test_factory_raises_for_unknown():
    with patch.dict(os.environ, {"FLIGHT_PROVIDER": "unknown"}):
        import importlib, provider.factory as f
        importlib.reload(f)
        with pytest.raises(ValueError, match="Unknown FLIGHT_PROVIDER"):
            f.get_provider()
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd flight-tracker/lambda
python -m pytest tests/test_factory.py -v
```
Expected: `ModuleNotFoundError`

- [ ] **Step 3: Create provider/kiwi.py**

`flight-tracker/lambda/provider/kiwi.py`:
```python
import os
import time
import requests
from datetime import datetime
from provider.base import FlightProvider
from provider.models import SearchParams, Offer, Confirmation
from provider.booking_url import build_fallback_url

TEQUILA_SEARCH = "https://tequila-api.kiwi.com/v2/search"
TEQUILA_CHECK  = "https://tequila-api.kiwi.com/v2/booking/check_flights"

class KiwiProvider(FlightProvider):
    name = "kiwi"

    def __init__(self):
        self._api_key = os.environ["KIWI_API_KEY"]
        self._last_call = 0.0

    def _throttle(self):
        gap = time.time() - self._last_call
        if gap < 1.0:
            time.sleep(1.0 - gap)
        self._last_call = time.time()

    def search(self, p: SearchParams) -> list[Offer]:
        self._throttle()
        cabin_map = {"ECONOMY": "M", "BUSINESS": "C"}
        params = {
            "fly_from": p.origin,
            "fly_to": p.destination,
            "date_from": p.travel_date,
            "date_to": p.travel_date,
            "selected_cabins": cabin_map.get(p.cabin_class, "M"),
            "curr": "USD",
            "limit": 50,
            "sort": "price",
        }
        resp = requests.get(TEQUILA_SEARCH, params=params,
                            headers={"apikey": self._api_key}, timeout=30)
        resp.raise_for_status()
        data = resp.json()

        offers = []
        for item in data.get("data", []):
            airline_code = item.get("airlines", ["??"])[0]
            booking_url = item.get("deep_link") or build_fallback_url(
                p.origin, p.destination, p.travel_date, airline_code
            )
            dep = item.get("dTime")
            arr = item.get("aTime")
            offers.append(Offer(
                airline_code=airline_code,
                airline_name=item.get("airlines", [airline_code])[0],
                cabin_class=p.cabin_class,
                price_usd=float(item.get("price", 0)),
                currency="USD",
                seats_available=item.get("availability", {}).get("seats"),
                departure_time=datetime.utcfromtimestamp(dep) if dep else None,
                arrival_time=datetime.utcfromtimestamp(arr) if arr else None,
                duration_mins=item.get("duration", {}).get("total", 0) // 60 if item.get("duration") else None,
                stops=len(item.get("route", [])) - 1,
                booking_url=booking_url,
                raw_offer=item,
            ))
        return offers

    def confirm_offer(self, raw_offer: dict) -> Confirmation:
        self._throttle()
        booking_token = raw_offer.get("booking_token")
        if not booking_token:
            return Confirmation(available=False, confirmed_price_usd=None,
                                seats_available=None, reason="no booking token")
        params = {
            "booking_token": booking_token,
            "bnum": 1,
            "curr": "USD",
        }
        resp = requests.get(TEQUILA_CHECK, params=params,
                            headers={"apikey": self._api_key}, timeout=30)
        if resp.status_code != 200:
            return Confirmation(available=False, confirmed_price_usd=None,
                                seats_available=None, reason=f"HTTP {resp.status_code}")
        data = resp.json()
        if data.get("flights_invalid") or not data.get("flights_checked"):
            return Confirmation(available=False, confirmed_price_usd=None,
                                seats_available=None, reason="flights_invalid")
        price = data.get("total", {}).get("amount")
        return Confirmation(
            available=True,
            confirmed_price_usd=float(price) if price else None,
            seats_available=data.get("flights_checked", [{}])[0].get("seats_availability"),
            reason=None,
        )
```

- [ ] **Step 4: Create provider/duffel.py**

`flight-tracker/lambda/provider/duffel.py`:
```python
import os
import time
import requests
from datetime import datetime
from provider.base import FlightProvider
from provider.models import SearchParams, Offer, Confirmation
from provider.booking_url import build_fallback_url

DUFFEL_API = "https://api.duffel.com"

class DuffelProvider(FlightProvider):
    name = "duffel"

    def __init__(self):
        self._token = os.environ["DUFFEL_ACCESS_TOKEN"]
        self._last_call = 0.0

    def _throttle(self):
        gap = time.time() - self._last_call
        if gap < 0.5:
            time.sleep(0.5 - gap)
        self._last_call = time.time()

    def _headers(self):
        return {
            "Authorization": f"Bearer {self._token}",
            "Duffel-Version": "v2",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def search(self, p: SearchParams) -> list[Offer]:
        self._throttle()
        cabin_map = {"ECONOMY": "economy", "BUSINESS": "business"}
        payload = {
            "data": {
                "slices": [{"origin": p.origin, "destination": p.destination, "departure_date": p.travel_date}],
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
            offers.append(Offer(
                airline_code=airline_code,
                airline_name=airline_name,
                cabin_class=p.cabin_class,
                price_usd=price,
                currency=item.get("total_currency", "USD"),
                seats_available=item.get("available_services_metadata", {}).get("total_available_seats"),
                departure_time=datetime.fromisoformat(dep_str) if dep_str else None,
                arrival_time=datetime.fromisoformat(arr_str) if arr_str else None,
                duration_mins=slc.get("duration"),
                stops=len(slc.get("segments", [])) - 1,
                booking_url=build_fallback_url(p.origin, p.destination, p.travel_date, airline_code),
                raw_offer=item,
            ))
        return offers

    def confirm_offer(self, raw_offer: dict) -> Confirmation:
        self._throttle()
        offer_id = raw_offer.get("id")
        if not offer_id:
            return Confirmation(available=False, confirmed_price_usd=None,
                                seats_available=None, reason="no offer id")
        resp = requests.get(f"{DUFFEL_API}/air/offers/{offer_id}",
                            headers=self._headers(), timeout=30)
        if resp.status_code == 404:
            return Confirmation(available=False, confirmed_price_usd=None,
                                seats_available=None, reason="offer expired or not found")
        resp.raise_for_status()
        data = resp.json().get("data", {})
        price = data.get("total_amount")
        return Confirmation(
            available=True,
            confirmed_price_usd=float(price) if price else None,
            seats_available=None,
            reason=None,
        )
```

- [ ] **Step 5: Create provider/amadeus.py**

`flight-tracker/lambda/provider/amadeus.py`:
```python
import os
import time
import requests
from datetime import datetime
from provider.base import FlightProvider
from provider.models import SearchParams, Offer, Confirmation
from provider.booking_url import build_fallback_url

class AmadeusProvider(FlightProvider):
    name = "amadeus"

    def __init__(self):
        self._client_id = os.environ["AMADEUS_CLIENT_ID"]
        self._client_secret = os.environ["AMADEUS_CLIENT_SECRET"]
        self._base_url = os.environ.get("AMADEUS_BASE_URL", "https://test.api.amadeus.com")
        self._token: str | None = None
        self._token_expiry: float = 0.0
        self._last_call = 0.0

    def _throttle(self):
        gap = time.time() - self._last_call
        if gap < 0.5:
            time.sleep(0.5 - gap)
        self._last_call = time.time()

    def _get_token(self) -> str:
        if self._token and time.time() < self._token_expiry - 60:
            return self._token
        resp = requests.post(
            f"{self._base_url}/v1/security/oauth2/token",
            data={
                "grant_type": "client_credentials",
                "client_id": self._client_id,
                "client_secret": self._client_secret,
            },
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        self._token = data["access_token"]
        self._token_expiry = time.time() + data.get("expires_in", 1800)
        return self._token

    def _headers(self):
        return {"Authorization": f"Bearer {self._get_token()}"}

    def search(self, p: SearchParams) -> list[Offer]:
        self._throttle()
        cabin_map = {"ECONOMY": "ECONOMY", "BUSINESS": "BUSINESS"}
        params = {
            "originLocationCode": p.origin,
            "destinationLocationCode": p.destination,
            "departureDate": p.travel_date,
            "adults": 1,
            "travelClass": cabin_map.get(p.cabin_class, "ECONOMY"),
            "currencyCode": "USD",
            "max": 50,
        }
        resp = requests.get(f"{self._base_url}/v2/shopping/flight-offers",
                            params=params, headers=self._headers(), timeout=30)
        resp.raise_for_status()
        data = resp.json()

        offers = []
        for item in data.get("data", []):
            itin = item.get("itineraries", [{}])[0]
            seg = itin.get("segments", [{}])[0]
            airline_code = seg.get("carrierCode", "??")
            price = float(item.get("price", {}).get("total", 0))
            dep_str = seg.get("departure", {}).get("at")
            arr_str = seg.get("arrival", {}).get("at")
            seats = item.get("numberOfBookableSeats")
            offers.append(Offer(
                airline_code=airline_code,
                airline_name=airline_code,
                cabin_class=p.cabin_class,
                price_usd=price,
                currency="USD",
                seats_available=int(seats) if seats else None,
                departure_time=datetime.fromisoformat(dep_str) if dep_str else None,
                arrival_time=datetime.fromisoformat(arr_str) if arr_str else None,
                duration_mins=None,
                stops=len(itin.get("segments", [])) - 1,
                booking_url=build_fallback_url(p.origin, p.destination, p.travel_date, airline_code),
                raw_offer=item,
            ))
        return offers

    def confirm_offer(self, raw_offer: dict) -> Confirmation:
        self._throttle()
        resp = requests.post(
            f"{self._base_url}/v1/shopping/flight-offers/pricing",
            json={"data": {"type": "flight-offers-pricing", "flightOffers": [raw_offer]}},
            headers={**self._headers(), "Content-Type": "application/json"},
            timeout=30,
        )
        if resp.status_code in (400, 404):
            return Confirmation(available=False, confirmed_price_usd=None,
                                seats_available=None, reason=f"HTTP {resp.status_code}")
        resp.raise_for_status()
        data = resp.json()
        offer = data.get("data", {}).get("flightOffers", [{}])[0]
        price = offer.get("price", {}).get("total")
        seats = offer.get("numberOfBookableSeats")
        return Confirmation(
            available=True,
            confirmed_price_usd=float(price) if price else None,
            seats_available=int(seats) if seats else None,
            reason=None,
        )
```

- [ ] **Step 6: Create provider/factory.py**

`flight-tracker/lambda/provider/factory.py`:
```python
import os
from provider.base import FlightProvider

def get_provider() -> FlightProvider:
    name = os.environ.get("FLIGHT_PROVIDER", "kiwi").lower()
    if name == "kiwi":
        from provider.kiwi import KiwiProvider
        return KiwiProvider()
    if name == "duffel":
        from provider.duffel import DuffelProvider
        return DuffelProvider()
    if name == "amadeus":
        from provider.amadeus import AmadeusProvider
        return AmadeusProvider()
    raise ValueError(f"Unknown FLIGHT_PROVIDER: {name!r}. Choose kiwi, duffel, or amadeus.")
```

- [ ] **Step 7: Run factory tests**

```bash
cd flight-tracker/lambda
python -m pytest tests/test_factory.py -v
```
Expected: 3 PASS.

- [ ] **Step 8: Commit providers**

```bash
git add lambda/provider/
git commit -m "feat: add flight provider implementations (kiwi, duffel, amadeus, factory)"
```

---

## Task 6: Lambda Core — db.py, email_sender.py, auth.py

**Files:**
- Create: `flight-tracker/lambda/db.py`
- Create: `flight-tracker/lambda/email_sender.py`
- Create: `flight-tracker/lambda/auth.py`
- Test: `flight-tracker/lambda/tests/test_auth.py`

- [ ] **Step 1: Create db.py**

`flight-tracker/lambda/db.py`:
```python
import uuid
import psycopg
from provider.models import Offer

def get_connection(db_url: str):
    return psycopg.connect(db_url, row_factory=psycopg.rows.dict_row)

def get_active_routes(conn) -> list[dict]:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT * FROM tracked_routes WHERE is_active = TRUE"
        )
        return cur.fetchall()

def get_route(conn, route_id: str) -> dict | None:
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM tracked_routes WHERE id = %s", (route_id,))
        return cur.fetchone()

def insert_snapshot(conn, route_id: str, check_run_id: str, provider_name: str, offer: Offer) -> str:
    sid = str(uuid.uuid4())
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO price_snapshots
              (id, route_id, check_run_id, provider, airline_code, airline_name,
               cabin_class, price_usd, currency, seats_available,
               departure_time, arrival_time, duration_mins, stops,
               booking_url, raw_offer)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (check_run_id, airline_code, cabin_class, pricing_type) DO NOTHING
            RETURNING id
            """,
            (sid, route_id, check_run_id, provider_name,
             offer.airline_code, offer.airline_name, offer.cabin_class,
             offer.price_usd, offer.currency, offer.seats_available,
             offer.departure_time, offer.arrival_time, offer.duration_mins,
             offer.stops, offer.booking_url, psycopg.types.json.Jsonb(offer.raw_offer)),
        )
        row = cur.fetchone()
        conn.commit()
        return row["id"] if row else sid

def get_price_low(conn, route_id: str, airline_code: str, cabin_class: str) -> dict | None:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT * FROM price_lows WHERE route_id=%s AND airline_code=%s AND cabin_class=%s",
            (route_id, airline_code, cabin_class),
        )
        return cur.fetchone()

def insert_price_low(conn, route_id: str, airline_code: str, cabin_class: str,
                     low_usd: float, first_seen_usd: float, snapshot_id: str) -> str:
    lid = str(uuid.uuid4())
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO price_lows (id, route_id, airline_code, cabin_class,
                                    low_usd, first_seen_usd, snapshot_id)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
            """,
            (lid, route_id, airline_code, cabin_class, low_usd, first_seen_usd, snapshot_id),
        )
        conn.commit()
    return lid

def update_price_low(conn, low_id: str, new_price: float, snapshot_id: str):
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE price_lows SET low_usd=%s, snapshot_id=%s, updated_at=NOW() WHERE id=%s",
            (new_price, snapshot_id, low_id),
        )
        conn.commit()

def insert_alert(conn, data: dict) -> str:
    aid = str(uuid.uuid4())
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO alerts (id, user_id, route_id, snapshot_id, airline_code,
                                airline_name, cabin_class, previous_low_usd, new_price_usd,
                                drop_pct, seats_available, booking_url)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """,
            (aid, data["user_id"], data["route_id"], data["snapshot_id"],
             data["airline_code"], data["airline_name"], data["cabin_class"],
             data["previous_low_usd"], data["new_price_usd"], data["drop_pct"],
             data.get("seats_available"), data.get("booking_url")),
        )
        conn.commit()
    return aid

def mark_alert_emailed(conn, alert_id: str):
    with conn.cursor() as cur:
        cur.execute("UPDATE alerts SET email_sent=TRUE WHERE id=%s", (alert_id,))
        conn.commit()

def get_user_email(conn, user_id: str) -> str | None:
    with conn.cursor() as cur:
        cur.execute("SELECT email FROM auth.users WHERE id=%s", (user_id,))
        row = cur.fetchone()
        return row["email"] if row else None

def get_user_email_alerts(conn, user_id: str) -> bool:
    with conn.cursor() as cur:
        cur.execute("SELECT email_alerts FROM profiles WHERE id=%s", (user_id,))
        row = cur.fetchone()
        return row["email_alerts"] if row else True

def deactivate_route(conn, route_id: str):
    with conn.cursor() as cur:
        cur.execute("UPDATE tracked_routes SET is_active=FALSE WHERE id=%s", (route_id,))
        conn.commit()

def verify_route_owner(conn, user_id: str, route_id: str) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM tracked_routes WHERE id=%s AND user_id=%s",
            (route_id, user_id),
        )
        return cur.fetchone() is not None
```

- [ ] **Step 2: Create email_sender.py**

`flight-tracker/lambda/email_sender.py`:
```python
import os
import requests

RESEND_URL = "https://api.resend.com/emails"

def send_alert_email(to_email: str, route: dict, alert: dict) -> bool:
    api_key = os.environ["RESEND_API_KEY"]
    from_email = os.environ.get("RESEND_FROM_EMAIL", "alerts@example.com")

    origin = route["origin"]
    dest = route["destination"]
    airline = alert["airline_name"]
    cabin = alert["cabin_class"].capitalize()
    new_price = alert["new_price_usd"]
    prev_price = alert["previous_low_usd"]
    drop_pct = alert["drop_pct"]
    seats = alert.get("seats_available")
    travel_date = str(route["travel_date"])
    booking_url = alert.get("booking_url", "")

    subject = f"✈ New all-time low: {origin} → {dest} on {airline} — ${new_price:.2f} (was ${prev_price:.2f})"
    seats_line = f"{seats} seat(s) available" if seats else "Seat availability not confirmed"
    html_body = f"""
<h2>New All-Time Low Fare Found!</h2>
<p><strong>Route:</strong> {origin} &rarr; {dest}</p>
<p><strong>Airline:</strong> {airline}</p>
<p><strong>Cabin:</strong> {cabin}</p>
<p><strong>Travel Date:</strong> {travel_date}</p>
<p><strong>New Price:</strong> ${new_price:.2f} &nbsp; <em>({drop_pct:.1f}% below previous low of ${prev_price:.2f})</em></p>
<p><strong>Seats:</strong> {seats_line}</p>
<p>This price was confirmed live at alert time. The final price shown at checkout may differ.</p>
<p><a href="{booking_url}">Book this fare &rarr;</a></p>
"""
    payload = {
        "from": from_email,
        "to": [to_email],
        "subject": subject,
        "html": html_body,
    }
    resp = requests.post(RESEND_URL, json=payload,
                         headers={"Authorization": f"Bearer {api_key}"}, timeout=15)
    return resp.status_code == 200

```

- [ ] **Step 3: Write failing auth tests**

`flight-tracker/lambda/tests/test_auth.py`:
```python
import time
import jwt
import pytest
from unittest.mock import MagicMock
from auth import verify_jwt, AuthError

SECRET = "test-secret-1234567890abcdef"

def _make_token(sub="user-123", exp_offset=3600, secret=SECRET):
    payload = {"sub": sub, "exp": int(time.time()) + exp_offset}
    return jwt.encode(payload, secret, algorithm="HS256")

def test_valid_jwt_returns_user_id():
    token = _make_token()
    user_id = verify_jwt(token, SECRET)
    assert user_id == "user-123"

def test_expired_jwt_raises():
    token = _make_token(exp_offset=-10)
    with pytest.raises(AuthError, match="expired"):
        verify_jwt(token, SECRET)

def test_wrong_secret_raises():
    token = _make_token(secret="wrong-secret")
    with pytest.raises(AuthError):
        verify_jwt(token, SECRET)

def test_missing_sub_raises():
    payload = {"exp": int(time.time()) + 3600}
    token = jwt.encode(payload, SECRET, algorithm="HS256")
    with pytest.raises(AuthError, match="sub"):
        verify_jwt(token, SECRET)
```

- [ ] **Step 4: Run auth tests to verify they fail**

```bash
cd flight-tracker/lambda
python -m pytest tests/test_auth.py -v
```
Expected: `ModuleNotFoundError: No module named 'auth'`

- [ ] **Step 5: Create auth.py**

`flight-tracker/lambda/auth.py`:
```python
import jwt

class AuthError(Exception):
    pass

def verify_jwt(token: str, secret: str) -> str:
    try:
        payload = jwt.decode(token, secret, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise AuthError("Token expired")
    except jwt.InvalidTokenError as e:
        raise AuthError(f"Invalid token: {e}")
    sub = payload.get("sub")
    if not sub:
        raise AuthError("Token missing sub claim")
    return sub
```

- [ ] **Step 6: Run auth tests to verify they pass**

```bash
cd flight-tracker/lambda
python -m pytest tests/test_auth.py -v
```
Expected: 4 PASS.

- [ ] **Step 7: Commit**

```bash
git add lambda/db.py lambda/email_sender.py lambda/auth.py lambda/tests/test_auth.py
git commit -m "feat: add lambda db layer, email sender, and JWT auth"
```

---

## Task 7: Lambda Core — check.py and handler.py

**Files:**
- Create: `flight-tracker/lambda/check.py`
- Create: `flight-tracker/lambda/handler.py`
- Test: `flight-tracker/lambda/tests/test_check.py`

- [ ] **Step 1: Write failing check tests**

`flight-tracker/lambda/tests/test_check.py`:
```python
import pytest
from unittest.mock import MagicMock, patch, call
from provider.models import Offer, Confirmation
from check import filter_offers_by_seats, process_route

def _make_offer(price=500.0, seats=5, airline="LH"):
    return Offer(
        airline_code=airline, airline_name="Lufthansa", cabin_class="ECONOMY",
        price_usd=price, currency="USD", seats_available=seats,
        departure_time=None, arrival_time=None, duration_mins=None,
        stops=0, booking_url="https://example.com", raw_offer={"booking_token": "tok"}
    )

def _make_route(min_seats=1, travel_date="2027-01-15"):
    return {
        "id": "route-1", "user_id": "user-1",
        "origin": "AUS", "destination": "NRT",
        "travel_date": travel_date,
        "cabin_class": "ECONOMY", "min_seats": min_seats,
    }

# --- seat filter ---

def test_filter_drops_below_min_seats():
    offers = [_make_offer(seats=1), _make_offer(seats=3)]
    result = filter_offers_by_seats(offers, min_seats=2)
    assert len(result) == 1
    assert result[0].seats_available == 3

def test_filter_min_seats_1_includes_unknown():
    offer = _make_offer(seats=None)
    result = filter_offers_by_seats([offer], min_seats=1)
    assert len(result) == 1

def test_filter_min_seats_2_excludes_unknown():
    offer = _make_offer(seats=None)
    result = filter_offers_by_seats([offer], min_seats=2)
    assert len(result) == 0

# --- first sighting ---

def test_first_sighting_no_alert():
    conn = MagicMock()
    provider = MagicMock()
    provider.name = "kiwi"
    provider.search.return_value = [_make_offer(price=500.0)]

    with patch("check.insert_snapshot", return_value="snap-1"), \
         patch("check.get_price_low", return_value=None), \
         patch("check.insert_price_low") as mock_insert_low, \
         patch("check.insert_alert") as mock_alert, \
         patch("check.get_user_email_alerts", return_value=True), \
         patch("check.get_user_email", return_value="user@example.com"):
        process_route(conn, provider, _make_route(), "run-1", email_fn=MagicMock())

    mock_insert_low.assert_called_once()
    mock_alert.assert_not_called()

def test_existing_low_not_beaten_no_alert():
    conn = MagicMock()
    provider = MagicMock()
    provider.name = "kiwi"
    provider.search.return_value = [_make_offer(price=600.0)]

    existing_low = {"id": "low-1", "low_usd": 500.0}

    with patch("check.insert_snapshot", return_value="snap-1"), \
         patch("check.get_price_low", return_value=existing_low), \
         patch("check.insert_alert") as mock_alert:
        process_route(conn, provider, _make_route(), "run-1", email_fn=MagicMock())

    mock_alert.assert_not_called()

def test_new_low_triggers_confirm_then_alert():
    conn = MagicMock()
    provider = MagicMock()
    provider.name = "kiwi"
    provider.search.return_value = [_make_offer(price=400.0)]
    provider.confirm_offer.return_value = Confirmation(
        available=True, confirmed_price_usd=395.0, seats_available=4, reason=None
    )

    existing_low = {"id": "low-1", "low_usd": 500.0}
    email_fn = MagicMock(return_value=True)

    with patch("check.insert_snapshot", return_value="snap-1"), \
         patch("check.get_price_low", return_value=existing_low), \
         patch("check.update_price_low") as mock_update, \
         patch("check.insert_alert", return_value="alert-1") as mock_alert, \
         patch("check.mark_alert_emailed") as mock_mark, \
         patch("check.get_user_email_alerts", return_value=True), \
         patch("check.get_user_email", return_value="user@example.com"):
        process_route(conn, provider, _make_route(), "run-1", email_fn=email_fn)

    provider.confirm_offer.assert_called_once()
    mock_update.assert_called_once_with(conn, "low-1", 395.0, "snap-1")
    mock_alert.assert_called_once()
    email_fn.assert_called_once()
    mock_mark.assert_called_once_with(conn, "alert-1")

def test_confirm_unavailable_no_alert():
    conn = MagicMock()
    provider = MagicMock()
    provider.name = "kiwi"
    provider.search.return_value = [_make_offer(price=400.0)]
    provider.confirm_offer.return_value = Confirmation(
        available=False, confirmed_price_usd=None, seats_available=None, reason="sold out"
    )

    existing_low = {"id": "low-1", "low_usd": 500.0}

    with patch("check.insert_snapshot", return_value="snap-1"), \
         patch("check.get_price_low", return_value=existing_low), \
         patch("check.update_price_low") as mock_update, \
         patch("check.insert_alert") as mock_alert:
        process_route(conn, provider, _make_route(), "run-1", email_fn=MagicMock())

    mock_update.assert_not_called()
    mock_alert.assert_not_called()

def test_confirm_seat_recheck_excludes_when_min_seats_2():
    conn = MagicMock()
    provider = MagicMock()
    provider.name = "kiwi"
    provider.search.return_value = [_make_offer(price=400.0, seats=3)]
    provider.confirm_offer.return_value = Confirmation(
        available=True, confirmed_price_usd=395.0, seats_available=1, reason=None
    )

    existing_low = {"id": "low-1", "low_usd": 500.0}

    with patch("check.insert_snapshot", return_value="snap-1"), \
         patch("check.get_price_low", return_value=existing_low), \
         patch("check.insert_alert") as mock_alert:
        process_route(conn, provider, _make_route(min_seats=2), "run-1", email_fn=MagicMock())

    mock_alert.assert_not_called()
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd flight-tracker/lambda
python -m pytest tests/test_check.py -v
```
Expected: `ModuleNotFoundError: No module named 'check'`

- [ ] **Step 3: Create check.py**

`flight-tracker/lambda/check.py`:
```python
import logging
import uuid
from datetime import date

from provider.base import FlightProvider
from provider.models import Offer
from db import (
    insert_snapshot, get_price_low, insert_price_low,
    update_price_low, insert_alert, mark_alert_emailed,
    get_user_email, get_user_email_alerts, deactivate_route,
)

logger = logging.getLogger(__name__)


def filter_offers_by_seats(offers: list[Offer], min_seats: int) -> list[Offer]:
    if min_seats == 1:
        return [o for o in offers if o.seats_available is None or o.seats_available >= 1]
    return [o for o in offers if o.seats_available is not None and o.seats_available >= min_seats]


def process_route(conn, provider: FlightProvider, route: dict, check_run_id: str, email_fn):
    travel_date = date.fromisoformat(str(route["travel_date"]))
    if travel_date < date.today():
        deactivate_route(conn, route["id"])
        logger.info("Route %s expired, deactivated", route["id"])
        return

    from provider.models import SearchParams
    params = SearchParams(
        origin=route["origin"],
        destination=route["destination"],
        travel_date=str(route["travel_date"]),
        cabin_class=route["cabin_class"],
    )

    offers = provider.search(params)
    offers = filter_offers_by_seats(offers, route["min_seats"])
    logger.info("Route %s: %d offers after seat filter", route["id"], len(offers))

    stats = {"first_sightings": 0, "new_lows": 0, "alerts_sent": 0, "offer_gone": 0}

    for offer in offers:
        snapshot_id = insert_snapshot(conn, route["id"], check_run_id, provider.name, offer)
        low = get_price_low(conn, route["id"], offer.airline_code, offer.cabin_class)

        if low is None:
            insert_price_low(conn, route["id"], offer.airline_code, offer.cabin_class,
                             offer.price_usd, offer.price_usd, snapshot_id)
            stats["first_sightings"] += 1
            logger.info("First sighting %s %s $%.2f", offer.airline_code, offer.cabin_class, offer.price_usd)
            continue

        if offer.price_usd >= float(low["low_usd"]):
            continue

        confirmation = provider.confirm_offer(offer.raw_offer)

        if not confirmation.available:
            stats["offer_gone"] += 1
            logger.info("Offer %s unavailable: %s", offer.airline_code, confirmation.reason)
            continue

        confirmed_seats = confirmation.seats_available
        if route["min_seats"] >= 2 and (confirmed_seats is None or confirmed_seats < route["min_seats"]):
            logger.info("Confirmed offer %s lacks %d seats", offer.airline_code, route["min_seats"])
            continue

        confirmed_price = confirmation.confirmed_price_usd or offer.price_usd
        prev_low = float(low["low_usd"])
        drop_pct = round((prev_low - confirmed_price) / prev_low * 100, 2)

        update_price_low(conn, low["id"], confirmed_price, snapshot_id)

        alert_id = insert_alert(conn, {
            "user_id": route["user_id"],
            "route_id": route["id"],
            "snapshot_id": snapshot_id,
            "airline_code": offer.airline_code,
            "airline_name": offer.airline_name,
            "cabin_class": offer.cabin_class,
            "previous_low_usd": prev_low,
            "new_price_usd": confirmed_price,
            "drop_pct": drop_pct,
            "seats_available": confirmed_seats,
            "booking_url": offer.booking_url,
        })

        stats["new_lows"] += 1

        if get_user_email_alerts(conn, route["user_id"]):
            user_email = get_user_email(conn, route["user_id"])
            if user_email:
                sent = email_fn(user_email, route, {
                    "airline_name": offer.airline_name,
                    "cabin_class": offer.cabin_class,
                    "previous_low_usd": prev_low,
                    "new_price_usd": confirmed_price,
                    "drop_pct": drop_pct,
                    "seats_available": confirmed_seats,
                    "booking_url": offer.booking_url,
                })
                if sent:
                    mark_alert_emailed(conn, alert_id)
                    stats["alerts_sent"] += 1

    logger.info("Route %s done: %s", route["id"], stats)
    return stats
```

- [ ] **Step 4: Run check tests to verify they pass**

```bash
cd flight-tracker/lambda
python -m pytest tests/test_check.py -v
```
Expected: all 7 tests PASS.

- [ ] **Step 5: Create handler.py**

`flight-tracker/lambda/handler.py`:
```python
import json
import logging
import os
import uuid

import psycopg

from auth import verify_jwt, AuthError
from check import process_route
from db import get_connection, get_active_routes, get_route, verify_route_owner
from email_sender import send_alert_email
from provider.factory import get_provider

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def lambda_handler(event, context):
    db_url = os.environ["SUPABASE_DB_URL"]
    jwt_secret = os.environ["SUPABASE_JWT_SECRET"]

    provider = get_provider()
    check_run_id = str(uuid.uuid4())

    # Determine trigger type
    is_function_url = "requestContext" in event and "http" in event.get("requestContext", {})

    with psycopg.connect(db_url, row_factory=psycopg.rows.dict_row) as conn:
        if is_function_url:
            return _handle_check_now(event, conn, provider, check_run_id, jwt_secret)
        else:
            return _handle_scheduled(conn, provider, check_run_id)


def _handle_check_now(event, conn, provider, check_run_id, jwt_secret):
    try:
        auth_header = (event.get("headers") or {}).get("authorization", "")
        if not auth_header.lower().startswith("bearer "):
            return {"statusCode": 401, "body": json.dumps({"ok": False, "error": "Missing Authorization header"})}
        token = auth_header[7:]
        user_id = verify_jwt(token, jwt_secret)
    except AuthError as e:
        return {"statusCode": 401, "body": json.dumps({"ok": False, "error": str(e)})}

    try:
        body = json.loads(event.get("body") or "{}")
        route_id = body["route_id"]
    except (json.JSONDecodeError, KeyError):
        return {"statusCode": 400, "body": json.dumps({"ok": False, "error": "Missing route_id"})}

    if not verify_route_owner(conn, user_id, route_id):
        return {"statusCode": 403, "body": json.dumps({"ok": False, "error": "Route not found or not yours"})}

    route = get_route(conn, route_id)
    if not route:
        return {"statusCode": 404, "body": json.dumps({"ok": False, "error": "Route not found"})}

    stats = process_route(conn, provider, route, check_run_id, email_fn=send_alert_email)
    snapshots = (stats or {}).get("first_sightings", 0) + (stats or {}).get("new_lows", 0)
    return {"statusCode": 200, "body": json.dumps({"ok": True, "snapshots": snapshots})}


def _handle_scheduled(conn, provider, check_run_id):
    routes = get_active_routes(conn)
    logger.info("Scheduled run: %d active routes", len(routes))
    for route in routes:
        try:
            process_route(conn, provider, route, check_run_id, email_fn=send_alert_email)
        except Exception as e:
            logger.error("Error processing route %s: %s", route["id"], e, exc_info=True)
    return {"ok": True, "routes_processed": len(routes)}
```

- [ ] **Step 6: Run all lambda tests**

```bash
cd flight-tracker/lambda
python -m pytest tests/ -v
```
Expected: all tests PASS.

- [ ] **Step 7: Commit**

```bash
git add lambda/check.py lambda/handler.py lambda/tests/test_check.py
git commit -m "feat: add core check logic and lambda handler"
```

---

## Task 8: Lambda README and requirements

**Files:**
- Create: `flight-tracker/lambda/README.md`

- [ ] **Step 1: Create lambda/README.md**

`flight-tracker/lambda/README.md`:
```markdown
# Lambda — Flight Price Checker

Single Python function that handles both triggers:
- **Scheduled (EventBridge):** processes all active routes 4x/day
- **Function URL (HTTP POST):** checks one route on demand (called by the frontend after adding a route)

## Local dev

```bash
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest tests/ -v
```

## Environment variables

| Variable | Required | Notes |
|---|---|---|
| SUPABASE_DB_URL | yes | postgres://... direct connection |
| SUPABASE_JWT_SECRET | yes | from Supabase project settings |
| FLIGHT_PROVIDER | yes | kiwi \| duffel \| amadeus |
| KIWI_API_KEY | if provider=kiwi | Tequila API key |
| DUFFEL_ACCESS_TOKEN | if provider=duffel | |
| AMADEUS_CLIENT_ID | if provider=amadeus | |
| AMADEUS_CLIENT_SECRET | if provider=amadeus | |
| AMADEUS_BASE_URL | if provider=amadeus | defaults to test API |
| RESEND_API_KEY | yes | |
| RESEND_FROM_EMAIL | yes | verified sender address |

## Deployment

See `../infra/README.md` for Terraform deployment.
```

- [ ] **Step 2: Commit**

```bash
git add lambda/README.md
git commit -m "docs: add lambda README"
```

---

## Task 9: Frontend — Core Setup, Auth Context, and Auth Pages

**Files:**
- Create: `flight-tracker/frontend/src/main.jsx`
- Create: `flight-tracker/frontend/src/App.jsx`
- Create: `flight-tracker/frontend/src/lib/supabase.js`
- Create: `flight-tracker/frontend/src/hooks/useAuth.js`
- Create: `flight-tracker/frontend/src/pages/Login.jsx`
- Create: `flight-tracker/frontend/src/pages/Register.jsx`

- [ ] **Step 1: Create supabase.js**

`flight-tracker/frontend/src/lib/supabase.js`:
```js
import { createClient } from '@supabase/supabase-js'

const url = import.meta.env.VITE_SUPABASE_URL
const key = import.meta.env.VITE_SUPABASE_ANON_KEY

if (!url || !key) {
  throw new Error('VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY must be set in .env')
}

export const supabase = createClient(url, key)
```

- [ ] **Step 2: Create useAuth.js**

`flight-tracker/frontend/src/hooks/useAuth.js`:
```js
import { useState, useEffect, createContext, useContext } from 'react'
import { supabase } from '../lib/supabase'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [session, setSession] = useState(undefined) // undefined = loading

  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => setSession(data.session ?? null))
    const { data: { subscription } } = supabase.auth.onAuthStateChange((_e, s) => setSession(s))
    return () => subscription.unsubscribe()
  }, [])

  return <AuthContext.Provider value={session}>{children}</AuthContext.Provider>
}

export function useAuth() {
  return useContext(AuthContext)
}
```

- [ ] **Step 3: Create App.jsx**

`flight-tracker/frontend/src/App.jsx`:
```jsx
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider, useAuth } from './hooks/useAuth'
import Login from './pages/Login'
import Register from './pages/Register'
import Dashboard from './pages/Dashboard'
import NewSearch from './pages/NewSearch'
import RouteDetail from './pages/RouteDetail'

function PrivateRoute({ children }) {
  const session = useAuth()
  if (session === undefined) return <div>Loading…</div>
  return session ? children : <Navigate to="/login" replace />
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/" element={<PrivateRoute><Dashboard /></PrivateRoute>} />
          <Route path="/search" element={<PrivateRoute><NewSearch /></PrivateRoute>} />
          <Route path="/routes/:id" element={<PrivateRoute><RouteDetail /></PrivateRoute>} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
```

- [ ] **Step 4: Create main.jsx**

`flight-tracker/frontend/src/main.jsx`:
```jsx
import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App'

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
)
```

- [ ] **Step 5: Create Login.jsx**

`flight-tracker/frontend/src/pages/Login.jsx`:
```jsx
import { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { supabase } from '../lib/supabase'

export default function Login() {
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(false)

  async function handleSubmit(e) {
    e.preventDefault()
    setError(null)
    setLoading(true)
    const { error: err } = await supabase.auth.signInWithPassword({ email, password })
    setLoading(false)
    if (err) { setError(err.message); return }
    navigate('/')
  }

  return (
    <div style={{ maxWidth: 400, margin: '80px auto', fontFamily: 'sans-serif' }}>
      <h1>Flight Tracker</h1>
      <h2>Sign in</h2>
      <form onSubmit={handleSubmit}>
        <div><label>Email<br />
          <input type="email" value={email} onChange={e => setEmail(e.target.value)} required style={{ width: '100%' }} />
        </label></div>
        <div style={{ marginTop: 12 }}><label>Password<br />
          <input type="password" value={password} onChange={e => setPassword(e.target.value)} required style={{ width: '100%' }} />
        </label></div>
        {error && <p style={{ color: 'red' }}>{error}</p>}
        <button type="submit" disabled={loading} style={{ marginTop: 16, width: '100%' }}>
          {loading ? 'Signing in…' : 'Sign in'}
        </button>
      </form>
      <p><Link to="/register">Create an account</Link></p>
    </div>
  )
}
```

- [ ] **Step 6: Create Register.jsx**

`flight-tracker/frontend/src/pages/Register.jsx`:
```jsx
import { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { supabase } from '../lib/supabase'

export default function Register() {
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(false)

  async function handleSubmit(e) {
    e.preventDefault()
    setError(null)
    setLoading(true)
    const { error: err } = await supabase.auth.signUp({ email, password })
    setLoading(false)
    if (err) { setError(err.message); return }
    navigate('/')
  }

  return (
    <div style={{ maxWidth: 400, margin: '80px auto', fontFamily: 'sans-serif' }}>
      <h1>Flight Tracker</h1>
      <h2>Create account</h2>
      <form onSubmit={handleSubmit}>
        <div><label>Email<br />
          <input type="email" value={email} onChange={e => setEmail(e.target.value)} required style={{ width: '100%' }} />
        </label></div>
        <div style={{ marginTop: 12 }}><label>Password<br />
          <input type="password" value={password} onChange={e => setPassword(e.target.value)} required style={{ width: '100%' }} />
        </label></div>
        {error && <p style={{ color: 'red' }}>{error}</p>}
        <button type="submit" disabled={loading} style={{ marginTop: 16, width: '100%' }}>
          {loading ? 'Creating account…' : 'Create account'}
        </button>
      </form>
      <p><Link to="/login">Already have an account?</Link></p>
    </div>
  )
}
```

- [ ] **Step 7: Commit**

```bash
git add frontend/src/
git commit -m "feat: add frontend core setup and auth pages"
```

---

## Task 10: Frontend — useRoutes.js, checkNow.js, PriceCard, Dashboard

**Files:**
- Create: `flight-tracker/frontend/src/hooks/useRoutes.js`
- Create: `flight-tracker/frontend/src/lib/checkNow.js`
- Create: `flight-tracker/frontend/src/components/PriceCard.jsx`
- Create: `flight-tracker/frontend/src/pages/Dashboard.jsx`

- [ ] **Step 1: Create useRoutes.js**

`flight-tracker/frontend/src/hooks/useRoutes.js`:
```js
import { useState, useEffect, useCallback } from 'react'
import { supabase } from '../lib/supabase'

export function useRoutes() {
  const [routes, setRoutes] = useState([])
  const [loading, setLoading] = useState(true)

  const load = useCallback(async () => {
    setLoading(true)
    const { data } = await supabase
      .from('tracked_routes')
      .select('*')
      .eq('is_active', true)
      .order('created_at', { ascending: false })
    setRoutes(data ?? [])
    setLoading(false)
  }, [])

  useEffect(() => { load() }, [load])
  return { routes, loading, reload: load }
}

export function useRouteDetail(routeId) {
  const [route, setRoute] = useState(null)
  const [snapshots, setSnapshots] = useState([])
  const [lows, setLows] = useState([])
  const [alerts, setAlerts] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!routeId) return
    async function load() {
      setLoading(true)
      const [{ data: r }, { data: s }, { data: l }, { data: a }] = await Promise.all([
        supabase.from('tracked_routes').select('*').eq('id', routeId).single(),
        supabase.from('price_snapshots').select('*').eq('route_id', routeId).order('checked_at', { ascending: false }),
        supabase.from('price_lows').select('*').eq('route_id', routeId),
        supabase.from('alerts').select('*').eq('route_id', routeId).order('created_at', { ascending: false }),
      ])
      setRoute(r)
      setSnapshots(s ?? [])
      setLows(l ?? [])
      setAlerts(a ?? [])
      setLoading(false)
    }
    load()
  }, [routeId])

  return { route, snapshots, lows, alerts, loading }
}
```

- [ ] **Step 2: Create checkNow.js**

`flight-tracker/frontend/src/lib/checkNow.js`:
```js
import { supabase } from './supabase'

export async function checkNow(routeId) {
  const url = import.meta.env.VITE_CHECK_NOW_URL
  if (!url) throw new Error('VITE_CHECK_NOW_URL not set')

  const { data: { session } } = await supabase.auth.getSession()
  if (!session) throw new Error('Not authenticated')

  const resp = await fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${session.access_token}`,
    },
    body: JSON.stringify({ route_id: routeId }),
  })
  return resp.json()
}
```

- [ ] **Step 3: Create PriceCard.jsx**

`flight-tracker/frontend/src/components/PriceCard.jsx`:
```jsx
import { Link } from 'react-router-dom'

const cardStyle = {
  border: '1px solid #ddd', borderRadius: 8, padding: 16,
  marginBottom: 12, fontFamily: 'sans-serif', background: '#fafafa',
}

export default function PriceCard({ route, low }) {
  const lowPrice = low ? `$${parseFloat(low.low_usd).toFixed(2)}` : 'No prices yet'
  return (
    <div style={cardStyle}>
      <div style={{ fontWeight: 700, fontSize: 18 }}>
        {route.origin} → {route.destination}
      </div>
      <div style={{ color: '#555', marginTop: 4 }}>
        {route.travel_date} · {route.cabin_class} · {route.min_seats}+ seat(s)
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

- [ ] **Step 4: Create Dashboard.jsx**

`flight-tracker/frontend/src/pages/Dashboard.jsx`:
```jsx
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { supabase } from '../lib/supabase'
import { useRoutes } from '../hooks/useRoutes'
import PriceCard from '../components/PriceCard'

export default function Dashboard() {
  const { routes, loading } = useRoutes()
  const [lows, setLows] = useState({})

  useEffect(() => {
    if (!routes.length) return
    const ids = routes.map(r => r.id)
    supabase
      .from('price_lows')
      .select('*')
      .in('route_id', ids)
      .then(({ data }) => {
        const map = {}
        for (const row of data ?? []) {
          if (!map[row.route_id] || row.low_usd < map[row.route_id].low_usd) {
            map[row.route_id] = row
          }
        }
        setLows(map)
      })
  }, [routes])

  async function handleSignOut() {
    await supabase.auth.signOut()
  }

  return (
    <div style={{ maxWidth: 640, margin: '40px auto', fontFamily: 'sans-serif', padding: '0 16px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h1>My Tracked Flights</h1>
        <button onClick={handleSignOut}>Sign out</button>
      </div>

      <Link to="/search">
        <button style={{ marginBottom: 20 }}>+ Track new flight</button>
      </Link>

      {loading && <p>Loading…</p>}
      {!loading && routes.length === 0 && (
        <p>No tracked flights yet. <Link to="/search">Add one →</Link></p>
      )}
      {routes.map(r => <PriceCard key={r.id} route={r} low={lows[r.id]} />)}
    </div>
  )
}
```

- [ ] **Step 5: Commit**

```bash
git add frontend/src/hooks/ frontend/src/lib/checkNow.js frontend/src/components/PriceCard.jsx frontend/src/pages/Dashboard.jsx
git commit -m "feat: add dashboard, price card, useRoutes hook, checkNow util"
```

---

## Task 11: Frontend — ClassToggle, NewSearch

**Files:**
- Create: `flight-tracker/frontend/src/components/ClassToggle.jsx`
- Create: `flight-tracker/frontend/src/pages/NewSearch.jsx`

- [ ] **Step 1: Create ClassToggle.jsx**

`flight-tracker/frontend/src/components/ClassToggle.jsx`:
```jsx
export default function ClassToggle({ value, onChange }) {
  const btn = (v) => ({
    padding: '6px 18px',
    background: value === v ? '#333' : '#eee',
    color: value === v ? '#fff' : '#333',
    border: 'none', cursor: 'pointer', borderRadius: 4,
  })
  return (
    <div style={{ display: 'flex', gap: 8 }}>
      <button type="button" style={btn('ECONOMY')} onClick={() => onChange('ECONOMY')}>Economy</button>
      <button type="button" style={btn('BUSINESS')} onClick={() => onChange('BUSINESS')}>Business</button>
    </div>
  )
}
```

- [ ] **Step 2: Create NewSearch.jsx**

`flight-tracker/frontend/src/pages/NewSearch.jsx`:
```jsx
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { supabase } from '../lib/supabase'
import { checkNow } from '../lib/checkNow'
import ClassToggle from '../components/ClassToggle'

export default function NewSearch() {
  const navigate = useNavigate()
  const [origin, setOrigin] = useState('')
  const [destination, setDestination] = useState('')
  const [travelDate, setTravelDate] = useState('')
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
        travel_date: travelDate,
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
        <div style={{ display: 'flex', gap: 12, marginBottom: 12 }}>
          <label>Origin (IATA)<br />
            <input value={origin} onChange={e => setOrigin(e.target.value)} maxLength={3} required style={iataStyle} placeholder="AUS" />
          </label>
          <label>Destination (IATA)<br />
            <input value={destination} onChange={e => setDestination(e.target.value)} maxLength={3} required style={iataStyle} placeholder="NRT" />
          </label>
        </div>
        <div style={{ marginBottom: 12 }}>
          <label>Travel date<br />
            <input type="date" value={travelDate} onChange={e => setTravelDate(e.target.value)} required />
          </label>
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

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/ClassToggle.jsx frontend/src/pages/NewSearch.jsx
git commit -m "feat: add new search page with cabin toggle and min seats selector"
```

---

## Task 12: Frontend — PriceChart, RouteDetail

**Files:**
- Create: `flight-tracker/frontend/src/components/PriceChart.jsx`
- Create: `flight-tracker/frontend/src/pages/RouteDetail.jsx`

- [ ] **Step 1: Create PriceChart.jsx**

`flight-tracker/frontend/src/components/PriceChart.jsx`:
```jsx
import { LineChart, Line, XAxis, YAxis, Tooltip, Legend, ResponsiveContainer, ReferenceLine } from 'recharts'
import { format } from 'date-fns'

export default function PriceChart({ snapshots, lows }) {
  const lowByAirline = {}
  for (const l of lows) lowByAirline[l.airline_code] = parseFloat(l.low_usd)

  const byDate = {}
  for (const s of snapshots) {
    const day = format(new Date(s.checked_at), 'MM/dd')
    if (!byDate[day]) byDate[day] = { date: day }
    const key = s.airline_code
    if (!byDate[day][key] || s.price_usd < byDate[day][key]) {
      byDate[day][key] = parseFloat(s.price_usd)
    }
  }
  const data = Object.values(byDate).reverse()

  const airlines = [...new Set(snapshots.map(s => s.airline_code))]
  const colors = ['#2563eb', '#16a34a', '#dc2626', '#d97706', '#7c3aed']

  if (!data.length) return <p>No price history yet.</p>

  return (
    <ResponsiveContainer width="100%" height={280}>
      <LineChart data={data}>
        <XAxis dataKey="date" />
        <YAxis tickFormatter={v => `$${v}`} />
        <Tooltip formatter={v => `$${v}`} />
        <Legend />
        {airlines.map((a, i) => (
          <Line key={a} type="monotone" dataKey={a} stroke={colors[i % colors.length]}
                dot={false} name={a} connectNulls />
        ))}
        {airlines.map((a, i) =>
          lowByAirline[a]
            ? <ReferenceLine key={`low-${a}`} y={lowByAirline[a]} stroke={colors[i % colors.length]}
                strokeDasharray="4 2" label={{ value: `${a} low`, position: 'insideTopRight', fontSize: 11 }} />
            : null
        )}
      </LineChart>
    </ResponsiveContainer>
  )
}
```

- [ ] **Step 2: Create RouteDetail.jsx**

`flight-tracker/frontend/src/pages/RouteDetail.jsx`:
```jsx
import { useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { supabase } from '../lib/supabase'
import { useRouteDetail } from '../hooks/useRoutes'
import PriceChart from '../components/PriceChart'
import ClassToggle from '../components/ClassToggle'

export default function RouteDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { route, snapshots, lows, alerts, loading } = useRouteDetail(id)
  const [minSeatsEdit, setMinSeatsEdit] = useState(null)

  if (loading) return <div style={{ padding: 40, fontFamily: 'sans-serif' }}>Loading…</div>
  if (!route) return <div style={{ padding: 40, fontFamily: 'sans-serif' }}>Route not found.</div>

  const currentMinSeats = minSeatsEdit ?? route.min_seats

  async function saveMinSeats() {
    await supabase.from('tracked_routes').update({ min_seats: currentMinSeats }).eq('id', id)
    setMinSeatsEdit(null)
  }

  async function handleDelete() {
    if (!confirm('Delete this route?')) return
    await supabase.from('tracked_routes').delete().eq('id', id)
    navigate('/')
  }

  async function handlePause() {
    await supabase.from('tracked_routes').update({ is_active: false }).eq('id', id)
    navigate('/')
  }

  const latest = {}
  for (const s of snapshots) {
    if (!latest[s.airline_code] || s.checked_at > latest[s.airline_code].checked_at) {
      latest[s.airline_code] = s
    }
  }
  const lowMap = {}
  for (const l of lows) lowMap[l.airline_code] = l

  const td = { padding: '8px 12px', borderBottom: '1px solid #eee', fontFamily: 'sans-serif' }

  return (
    <div style={{ maxWidth: 800, margin: '40px auto', fontFamily: 'sans-serif', padding: '0 16px' }}>
      <button onClick={() => navigate('/')} style={{ marginBottom: 12 }}>← Dashboard</button>

      <h1>{route.origin} → {route.destination}</h1>
      <p style={{ color: '#555' }}>
        {route.travel_date} · {route.cabin_class} ·&nbsp;
        Minimum {currentMinSeats} seat(s)&nbsp;
        <select value={currentMinSeats} onChange={e => setMinSeatsEdit(parseInt(e.target.value))} style={{ marginLeft: 4 }}>
          <option value={1}>Any</option>
          {[2,3,4,5,6,7,8,9].map(n => <option key={n} value={n}>{n}+</option>)}
        </select>
        {minSeatsEdit !== null && <button onClick={saveMinSeats} style={{ marginLeft: 8 }}>Save</button>}
      </p>

      <PriceChart snapshots={snapshots} lows={lows} />

      <h2>Current Prices</h2>
      {Object.keys(latest).length === 0 && <p>No prices yet — check back shortly.</p>}
      <table style={{ width: '100%', borderCollapse: 'collapse' }}>
        <thead>
          <tr>
            {['Airline','Price','All-time low','vs Original','Departure','Stops','Seats','Book'].map(h =>
              <th key={h} style={{ ...td, textAlign: 'left', background: '#f4f4f4' }}>{h}</th>
            )}
          </tr>
        </thead>
        <tbody>
          {Object.values(latest).map(s => {
            const low = lowMap[s.airline_code]
            const orig = low ? parseFloat(low.first_seen_usd) : null
            const lowPrice = low ? parseFloat(low.low_usd) : null
            const vsOrig = orig ? ((parseFloat(s.price_usd) - orig) / orig * 100).toFixed(1) : null
            return (
              <tr key={s.airline_code}>
                <td style={td}>{s.airline_name}</td>
                <td style={td}>${parseFloat(s.price_usd).toFixed(2)}</td>
                <td style={td}>{lowPrice ? `$${lowPrice.toFixed(2)}` : '—'}</td>
                <td style={td}>{vsOrig ? `${vsOrig}%` : '—'}</td>
                <td style={td}>{s.departure_time ? new Date(s.departure_time).toLocaleString() : '—'}</td>
                <td style={td}>{s.stops ?? '—'}</td>
                <td style={td}>{s.seats_available ?? '?'}</td>
                <td style={td}>
                  {s.booking_url
                    ? <a href={s.booking_url} target="_blank" rel="noreferrer">Book ↗</a>
                    : '—'}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>

      {alerts.length > 0 && (
        <>
          <h2>Past Deals</h2>
          {alerts.map(a => (
            <div key={a.id} style={{ border: '1px solid #ddd', borderRadius: 6, padding: 12, marginBottom: 8 }}>
              <strong>{a.airline_name}</strong> — ${parseFloat(a.new_price_usd).toFixed(2)} ({a.drop_pct}% drop from ${parseFloat(a.previous_low_usd).toFixed(2)})
              {a.booking_url && <>&nbsp;<a href={a.booking_url} target="_blank" rel="noreferrer">Book ↗</a></>}
            </div>
          ))}
        </>
      )}

      <div style={{ marginTop: 32, display: 'flex', gap: 12 }}>
        <button onClick={handlePause}>Pause monitoring</button>
        <button onClick={handleDelete} style={{ color: 'red' }}>Delete route</button>
      </div>
    </div>
  )
}
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/PriceChart.jsx frontend/src/pages/RouteDetail.jsx
git commit -m "feat: add route detail page with price chart and past deals"
```

---

## Task 13: Terraform Infra

**Files:**
- Create: `flight-tracker/infra/variables.tf`
- Create: `flight-tracker/infra/main.tf`
- Create: `flight-tracker/infra/outputs.tf`
- Create: `flight-tracker/infra/lambda_package.sh`
- Create: `flight-tracker/infra/README.md`

- [ ] **Step 1: Create variables.tf**

`flight-tracker/infra/variables.tf`:
```hcl
variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "supabase_db_url" {
  type      = string
  sensitive = true
}

variable "supabase_jwt_secret" {
  type      = string
  sensitive = true
}

variable "flight_provider" {
  type    = string
  default = "kiwi"
}

variable "kiwi_api_key" {
  type      = string
  default   = ""
  sensitive = true
}

variable "duffel_access_token" {
  type      = string
  default   = ""
  sensitive = true
}

variable "amadeus_client_id" {
  type    = string
  default = ""
}

variable "amadeus_client_secret" {
  type      = string
  default   = ""
  sensitive = true
}

variable "amadeus_base_url" {
  type    = string
  default = "https://test.api.amadeus.com"
}

variable "resend_api_key" {
  type      = string
  sensitive = true
}

variable "resend_from_email" {
  type = string
}
```

- [ ] **Step 2: Create main.tf**

`flight-tracker/infra/main.tf`:
```hcl
terraform {
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
}

provider "aws" {
  region = var.aws_region
}

# IAM role for Lambda
resource "aws_iam_role" "lambda_exec" {
  name = "flight-tracker-lambda-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "lambda_basic" {
  role       = aws_iam_role.lambda_exec.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

# CloudWatch log group
resource "aws_cloudwatch_log_group" "lambda_logs" {
  name              = "/aws/lambda/flight-tracker"
  retention_in_days = 14
}

# Deployment package (built by lambda_package.sh)
data "archive_file" "lambda_zip" {
  type        = "zip"
  source_dir  = "${path.module}/../lambda/package"
  output_path = "${path.module}/lambda.zip"
}

# Lambda function
resource "aws_lambda_function" "flight_tracker" {
  function_name    = "flight-tracker"
  role             = aws_iam_role.lambda_exec.arn
  handler          = "handler.lambda_handler"
  runtime          = "python3.12"
  filename         = data.archive_file.lambda_zip.output_path
  source_code_hash = data.archive_file.lambda_zip.output_base64sha256
  timeout          = 300
  memory_size      = 256

  depends_on = [aws_cloudwatch_log_group.lambda_logs]

  environment {
    variables = {
      SUPABASE_DB_URL       = var.supabase_db_url
      SUPABASE_JWT_SECRET   = var.supabase_jwt_secret
      FLIGHT_PROVIDER       = var.flight_provider
      KIWI_API_KEY          = var.kiwi_api_key
      DUFFEL_ACCESS_TOKEN   = var.duffel_access_token
      AMADEUS_CLIENT_ID     = var.amadeus_client_id
      AMADEUS_CLIENT_SECRET = var.amadeus_client_secret
      AMADEUS_BASE_URL      = var.amadeus_base_url
      RESEND_API_KEY        = var.resend_api_key
      RESEND_FROM_EMAIL     = var.resend_from_email
    }
  }
}

# Function URL (auth enforced inside the Lambda via JWT)
resource "aws_lambda_function_url" "check_now" {
  function_name      = aws_lambda_function.flight_tracker.function_name
  authorization_type = "NONE"

  cors {
    allow_origins = ["*"]
    allow_methods = ["POST"]
    allow_headers = ["content-type", "authorization"]
    max_age       = 86400
  }
}

# EventBridge Scheduler IAM role
resource "aws_iam_role" "scheduler_exec" {
  name = "flight-tracker-scheduler-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "scheduler.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "scheduler_invoke" {
  role = aws_iam_role.scheduler_exec.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "lambda:InvokeFunction"
      Resource = aws_lambda_function.flight_tracker.arn
    }]
  })
}

# EventBridge Scheduler — fires 4x/day (00:00, 06:00, 12:00, 18:00 UTC)
resource "aws_scheduler_schedule" "four_times_daily" {
  name       = "flight-tracker-4x-daily"
  group_name = "default"

  flexible_time_window { mode = "OFF" }

  schedule_expression = "cron(0 */6 * * ? *)"

  target {
    arn      = aws_lambda_function.flight_tracker.arn
    role_arn = aws_iam_role.scheduler_exec.arn
    input    = "{}"
  }
}
```

- [ ] **Step 3: Create outputs.tf**

`flight-tracker/infra/outputs.tf`:
```hcl
output "lambda_function_url" {
  description = "Paste this into the frontend VITE_CHECK_NOW_URL env var"
  value       = aws_lambda_function_url.check_now.function_url
}
```

- [ ] **Step 4: Create lambda_package.sh**

`flight-tracker/infra/lambda_package.sh`:
```bash
#!/usr/bin/env bash
set -euo pipefail

LAMBDA_DIR="$(cd "$(dirname "$0")/../lambda" && pwd)"
PACKAGE_DIR="$LAMBDA_DIR/package"

echo "Cleaning package dir..."
rm -rf "$PACKAGE_DIR"
mkdir -p "$PACKAGE_DIR"

echo "Installing dependencies..."
pip install -r "$LAMBDA_DIR/requirements.txt" -t "$PACKAGE_DIR" --quiet

echo "Copying source files..."
cp -r "$LAMBDA_DIR"/*.py "$PACKAGE_DIR/"
cp -r "$LAMBDA_DIR/provider" "$PACKAGE_DIR/"

echo "Done. Package ready at $PACKAGE_DIR"
echo "Now run: cd infra && terraform apply"
```

Make it executable: `chmod +x flight-tracker/infra/lambda_package.sh`

- [ ] **Step 5: Create infra/README.md**

`flight-tracker/infra/README.md`:
```markdown
# Infra — Terraform for AWS Lambda

## Prerequisites
- AWS CLI configured (`aws configure`)
- Terraform >= 1.6
- Python 3.12 with pip

## Deploy

1. **Build the Lambda package:**
   ```bash
   ./lambda_package.sh
   ```

2. **Initialize Terraform:**
   ```bash
   terraform init
   ```

3. **Create a `terraform.tfvars` file** (never commit this):
   ```hcl
   supabase_db_url     = "postgres://postgres:PASSWORD@db.YOURPROJECT.supabase.co:5432/postgres"
   supabase_jwt_secret = "your-supabase-jwt-secret"
   kiwi_api_key        = "your-kiwi-api-key"
   resend_api_key      = "your-resend-api-key"
   resend_from_email   = "alerts@yourdomain.com"
   ```

4. **Plan and apply:**
   ```bash
   terraform plan
   terraform apply
   ```

5. **Copy the output URL** into the frontend `.env`:
   ```
   VITE_CHECK_NOW_URL=https://xxxxx.lambda-url.us-east-1.on.aws/
   ```

## State
Terraform state is stored locally (`terraform.tfstate`). Keep it out of git — it contains secret values.

Add to `.gitignore`:
```
infra/terraform.tfstate*
infra/.terraform/
infra/terraform.tfvars
infra/lambda.zip
lambda/package/
```
```

- [ ] **Step 6: Commit infra**

```bash
git add infra/
git commit -m "feat: add terraform infra for lambda, function url, and eventbridge schedule"
```

---

## Task 14: Root README and .gitignore

**Files:**
- Create: `flight-tracker/.gitignore`
- Create: `flight-tracker/README.md`

- [ ] **Step 1: Create .gitignore**

`flight-tracker/.gitignore`:
```
# Python
__pycache__/
*.pyc
lambda/package/

# Terraform
infra/.terraform/
infra/terraform.tfstate*
infra/terraform.tfvars
infra/lambda.zip

# Node / frontend
frontend/node_modules/
frontend/dist/
frontend/.env

# Secrets
.env
*.tfvars
```

- [ ] **Step 2: Create root README.md**

`flight-tracker/README.md`:
```markdown
# Flight Price Tracker

Personal flight price monitor. Checks prices 4x/day, records all-time lows per airline, and emails you whenever a confirmed new low is found.

**~$0/month** — Lambda free tier + Supabase free tier + Kiwi Tequila free tier + Resend free tier.

## Quickstart

### 1. Supabase
- Create a project at supabase.com
- Run migrations in `supabase/migrations/` in order (001 → 006) via the SQL editor

### 2. Kiwi Tequila API key
- Sign up at tequila.kiwi.com and get a free API key

### 3. Resend
- Sign up at resend.com, verify a sender domain/address, get an API key

### 4. Deploy the Lambda
```bash
cd infra
./lambda_package.sh
terraform init
# create terraform.tfvars (see infra/README.md)
terraform apply
```
Copy the `lambda_function_url` output.

### 5. Run the frontend
```bash
cd frontend
cp .env.example .env
# fill in VITE_SUPABASE_URL, VITE_SUPABASE_ANON_KEY, VITE_CHECK_NOW_URL
npm install
npm run dev
```

## Architecture
- **Frontend:** React SPA → Supabase (CRUD) + Lambda Function URL (check-now)
- **Backend:** Python Lambda triggered by EventBridge (4×/day) or Function URL
- **Alerts:** Email via Resend when a confirmed new all-time low is found
- **No always-on server**

See `flight-tracker-design-doc.md` for full design details.
```

- [ ] **Step 3: Commit**

```bash
git add .gitignore README.md
git commit -m "chore: add root readme and gitignore"
```

---

## Self-Review

**Spec coverage check:**

| Requirement | Task |
|---|---|
| 4x/day scheduled check | Task 13 (EventBridge cron) |
| Email new all-time low | Task 6 (email_sender.py), Task 7 (check.py) |
| First sighting: no alert | Task 7 (check.py + test) |
| Confirm before alerting | Task 7 (check.py + test) |
| min_seats filter | Task 7 (filter_offers_by_seats + tests) |
| Unknown seats: pass when min=1, exclude when min≥2 | Task 7 (test_filter_min_seats_1_includes_unknown, test_filter_min_seats_2_excludes_unknown) |
| Re-check seats at confirm time | Task 7 (test_confirm_seat_recheck_excludes_when_min_seats_2) |
| Function URL + JWT auth | Task 6 (auth.py), Task 7 (handler.py) |
| raw_offer stored and used for confirm_offer | Tasks 5, 6, 7 |
| check_run_id idempotency | Task 6 (db.py insert_snapshot ON CONFLICT), Task 7 |
| Route expiry → deactivate | Task 7 (check.py travel_date check) |
| profiles.email_alerts gates sending | Task 7 (get_user_email_alerts check) |
| booking_url fallback | Task 4 |
| Pluggable provider | Tasks 3–5 |
| RLS on all tables | Task 2 migration 006 |
| Dashboard page | Task 10 |
| NewSearch + check-now | Task 11 |
| RouteDetail with chart | Task 12 |
| Economy/Business toggle | Task 11 (ClassToggle) |
| min_seats editable in UI | Task 12 (RouteDetail save) |
| Terraform Lambda + Function URL + EventBridge | Task 13 |

**Type consistency check:**
- `Offer`, `SearchParams`, `Confirmation` defined in `provider/models.py` (Task 3), imported in `check.py` (Task 7) — consistent
- `filter_offers_by_seats` signature in `check.py` matches tests in `test_check.py` — consistent
- `verify_jwt` signature in `auth.py` matches `test_auth.py` — consistent
- `insert_snapshot(conn, route_id, check_run_id, provider_name, offer)` used consistently in `check.py` and defined in `db.py`

**No placeholder scan:** No TBD, TODO, or "similar to Task N" found.
