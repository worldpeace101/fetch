# Flight Price Tracker — Design Document
> For Claude Code autonomous implementation

---

## 1. Product Overview

A web application that monitors flight prices for a user-specified destination and travel date, records the running all-time-low price per airline, then checks four times a day and emails the user whenever that all-time low is beaten. Supports economy and business class, and lets the user set a minimum number of available seats per route so flights with too few seats are ignored entirely. Designed for advance trip planning. The system is **alert-only** — it does not book or issue tickets. When a new low is found, the alert email includes an outbound link so the user can complete the purchase on the airline's website or a third-party platform.

**Minimal footprint.** This is a personal-use tool built to cost ~$0/month. There is no always-on server. The React app talks directly to Supabase (Postgres + Auth) for all create/read/update/delete, secured by Row Level Security. The only backend code is a single Python AWS Lambda that does all flight-provider work, triggered two ways: an EventBridge schedule that fires four times a day, and an on-demand Function URL used to fetch first prices the moment a route is added.

**Trustworthy alerts.** Flight search APIs return *indicative* prices only — fares fluctuate and may already be gone. To honor the requirement that an alerted fare still be available, the Lambda confirms availability *before* emailing: when a candidate new low appears, it makes a single confirmation call (the provider's `confirm_offer()`, which revalidates live price + seat availability against airline inventory). Only confirmed-available lows produce an alert. There is no click-time confirmation step — once alerted, the user follows the booking link to the airline/third-party site, which shows the live price at point of sale.

---

## 2. Final Stack

| Layer | Technology | Reason |
|---|---|---|
| Frontend | React 18 + Vite + React Router v6 | Runs locally or on a free static host; talks to Supabase directly |
| Database + Auth | Supabase (Postgres + Auth) | Managed Postgres, built-in JWT auth, RLS; the SPA's CRUD backend with no custom server |
| Backend logic | **Python AWS Lambda** (single function) | All flight-provider work; only server-side code in the system |
| Lambda triggers | Amazon EventBridge Scheduler (4×/day) + Lambda Function URL (on-demand "check now") | Scheduled monitoring runs autonomously; Function URL gives instant first prices on add |
| Flight Data | Pluggable provider behind a `FlightProvider` base class — default Kiwi Tequila; Duffel or Amadeus selectable | Avoids lock-in; survives the Amadeus self-service shutdown (see §16) |
| Alerts | Email via Resend API | The single alert channel — reaches you whether or not the app is open |
| Frontend Hosting | Local dev server, or static host (Cloudflare Pages / Netlify) | Near-zero cost |
| Secrets | Lambda env vars (or SSM Parameter Store standard tier) | No Secrets Manager charge |

No Go, no always-on server, no in-app/realtime alerts. The secret flight-provider key lives in exactly one place: the Lambda.

---

## 3. Repository Structure

```
flight-tracker/
├── frontend/                       # React + Vite — talks directly to Supabase
│   ├── src/
│   │   ├── pages/
│   │   │   ├── Login.jsx
│   │   │   ├── Register.jsx
│   │   │   ├── Dashboard.jsx        # List of tracked routes (read from Supabase)
│   │   │   ├── NewSearch.jsx        # Add-route form (insert to Supabase + call check-now)
│   │   │   └── RouteDetail.jsx      # Price history + past deals for one route
│   │   ├── components/
│   │   │   ├── PriceCard.jsx
│   │   │   ├── PriceChart.jsx       # Historical price line chart
│   │   │   └── ClassToggle.jsx      # Economy / Business toggle
│   │   ├── hooks/
│   │   │   ├── useAuth.js
│   │   │   └── useRoutes.js         # Supabase queries for routes/snapshots/alerts
│   │   ├── lib/
│   │   │   ├── supabase.js          # Supabase client (auth + all CRUD)
│   │   │   └── checkNow.js          # POST to the Lambda Function URL with the user JWT
│   │   └── main.jsx
│   ├── .env.example
│   └── vite.config.js
│
├── lambda/                         # Python price-check Lambda (the only backend)
│   ├── handler.py                  # Entry point: routes scheduled vs Function-URL invocations
│   ├── check.py                    # Core logic: search → confirm → update lows → email
│   ├── db.py                       # psycopg queries (raw SQL)
│   ├── email.py                    # Resend integration
│   ├── auth.py                     # Verify Supabase JWT (Function URL path)
│   ├── provider/                   # Flight data source — pluggable
│   │   ├── base.py                 # FlightProvider ABC (search, confirm_offer)
│   │   ├── kiwi.py                 # Kiwi Tequila implementation (default)
│   │   ├── duffel.py               # Duffel implementation (NDC, optional)
│   │   ├── amadeus.py              # Amadeus implementation (legacy/fallback)
│   │   ├── factory.py              # Selects implementation from FLIGHT_PROVIDER env
│   │   ├── booking_url.py          # Fallback outbound link builder
│   │   └── models.py               # Offer / SearchParams / Confirmation dataclasses
│   ├── requirements.txt
│   └── README.md
│
├── supabase/
│   └── migrations/
│       ├── 001_create_profiles.sql        # app profile + notify prefs (auth.users is managed by Supabase)
│       ├── 002_create_tracked_routes.sql  # includes CHECK constraints for direct-write validation
│       ├── 003_create_price_snapshots.sql
│       ├── 004_create_price_lows.sql       # running all-time low per route+airline+cabin
│       ├── 005_create_alerts.sql
│       └── 006_enable_rls.sql              # row-level security policies on all tables
│
├── infra/                          # AWS deployment for the Lambda — Terraform
│   ├── main.tf                     # Lambda + Function URL + EventBridge Schedule + IAM role + log group
│   ├── variables.tf                # input vars (region, secret values, schedule expression)
│   ├── outputs.tf                  # the Function URL value (for the frontend .env)
│   ├── lambda_package.sh           # builds the Python zip with dependencies
│   └── README.md                   # init / plan / apply workflow
│
└── README.md
```

---

## 4. Database Schema

All tables live in Supabase (Postgres). Auth is handled by Supabase Auth — the user identity table is the built-in `auth.users`, which you do **not** create. Because the React app writes directly to these tables, validation that a server would normally do is enforced with `CHECK` constraints, and access control with Row Level Security (§14).

### `profiles`
App-level user data, including whether the user wants email alerts. The alert email address comes from `auth.users.email` (joined at send time) — not duplicated here.

```sql
CREATE TABLE profiles (
  id              UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  email_alerts    BOOLEAN DEFAULT TRUE,
  created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Auto-create a profile row when a new auth user signs up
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

### `tracked_routes`
One user's monitored search. The SPA inserts here directly, so the `CHECK` constraints are the validation layer (IATA format, cabin, future date, seat range). `min_seats` lets the user require a minimum number of available seats — flights offering fewer are filtered out entirely (not stored, not compared, not alerted; see §7).

```sql
CREATE TABLE tracked_routes (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id       UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  origin        VARCHAR(3) NOT NULL CHECK (origin ~ '^[A-Z]{3}$'),
  destination   VARCHAR(3) NOT NULL CHECK (destination ~ '^[A-Z]{3}$'),
  travel_date   DATE NOT NULL CHECK (travel_date > CURRENT_DATE
                  AND travel_date <= CURRENT_DATE + INTERVAL '365 days'),
  cabin_class   VARCHAR(10) NOT NULL CHECK (cabin_class IN ('ECONOMY', 'BUSINESS')),
  min_seats     INT NOT NULL DEFAULT 1 CHECK (min_seats BETWEEN 1 AND 9),  -- ignore flights offering fewer than this many seats
  created_at    TIMESTAMPTZ DEFAULT NOW(),
  is_active     BOOLEAN DEFAULT TRUE         -- user can pause monitoring
);

CREATE INDEX ON tracked_routes(user_id);
CREATE INDEX ON tracked_routes(is_active);
```

### `price_snapshots`
One row per airline per cabin per check. Builds the historical chart. Stores the **complete raw offer** (`raw_offer`) because the provider's `confirm_offer()` needs the full original payload to revalidate — extracted fields alone can't be re-priced.

```sql
CREATE TABLE price_snapshots (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  route_id        UUID NOT NULL REFERENCES tracked_routes(id) ON DELETE CASCADE,
  check_run_id    UUID NOT NULL,             -- groups all rows from one invocation (idempotency)
  provider        VARCHAR(20) NOT NULL,      -- 'kiwi' | 'duffel' | 'amadeus'
  airline_code    VARCHAR(3) NOT NULL,
  airline_name    VARCHAR(100) NOT NULL,
  cabin_class     VARCHAR(10) NOT NULL,
  pricing_type    VARCHAR(10) NOT NULL DEFAULT 'CASH'   -- 'CASH' | 'POINTS' (forward-compat; v1 CASH only)
                  CHECK (pricing_type IN ('CASH', 'POINTS')),
  price_usd       NUMERIC(10, 2) NOT NULL,
  currency        VARCHAR(3) NOT NULL DEFAULT 'USD',
  points_amount   INT,                       -- NULL for CASH
  points_program  VARCHAR(40),               -- NULL for CASH
  seats_available INT,
  departure_time  TIMESTAMPTZ,
  arrival_time    TIMESTAMPTZ,
  duration_mins   INT,
  stops           INT DEFAULT 0,
  booking_url     TEXT,                      -- outbound deep link (provider-supplied or constructed)
  raw_offer       JSONB NOT NULL,            -- complete provider payload, needed by confirm_offer()
  checked_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX ON price_snapshots(route_id, checked_at DESC);
CREATE INDEX ON price_snapshots(route_id, airline_code, cabin_class);
CREATE UNIQUE INDEX ON price_snapshots(check_run_id, airline_code, cabin_class, pricing_type);
```

The `points_*` columns are nullable and unused in v1; they let an award-data provider be added later without a migration (see §15). `booking_url` is the outbound purchase link (the system never books); it comes from the provider's deep link or a constructed fallback (§6).

### `price_lows`
The running **all-time low** per route + airline + cabin. Updated whenever a new low is confirmed — not a frozen first-search baseline. Single source of truth for "is this an all-time low?": a snapshot alerts iff its price is strictly below the stored `low_usd`.

```sql
CREATE TABLE price_lows (
  id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  route_id       UUID NOT NULL REFERENCES tracked_routes(id) ON DELETE CASCADE,
  airline_code   VARCHAR(3) NOT NULL,
  cabin_class    VARCHAR(10) NOT NULL,
  low_usd        NUMERIC(10, 2) NOT NULL,    -- lowest price ever seen for this combo
  first_seen_usd NUMERIC(10, 2) NOT NULL,    -- price at first sighting (for "vs original" display)
  snapshot_id    UUID NOT NULL REFERENCES price_snapshots(id),
  updated_at     TIMESTAMPTZ DEFAULT NOW(),
  UNIQUE(route_id, airline_code, cabin_class)
);
```

`first_seen_usd` is set once on the first sighting and preserved (so the UI can show "down $130 since you started tracking"); `low_usd` drives alerting. The **first sighting** of a route+airline+cabin (no `price_lows` row yet) sets `low_usd = first_seen_usd =` the observed price and does **not** alert — there's nothing to beat yet.

### `alerts`
A record of each confirmed new all-time low that was emailed. Drives email dispatch, prevents duplicates, and provides a "past deals" history. Created only *after* `confirm_offer()` confirms availability. No in-app/unread concept — delivery is email-only.

```sql
CREATE TABLE alerts (
  id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id          UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  route_id         UUID NOT NULL REFERENCES tracked_routes(id) ON DELETE CASCADE,
  snapshot_id      UUID NOT NULL REFERENCES price_snapshots(id),
  airline_code     VARCHAR(3) NOT NULL,
  airline_name     VARCHAR(100) NOT NULL,
  cabin_class      VARCHAR(10) NOT NULL,
  previous_low_usd NUMERIC(10, 2) NOT NULL,  -- the all-time low this one beat
  new_price_usd    NUMERIC(10, 2) NOT NULL,  -- confirmed price from confirm_offer()
  drop_pct         NUMERIC(5, 2) NOT NULL,
  confirmed        BOOLEAN DEFAULT TRUE,
  seats_available  INT,
  booking_url      TEXT,                     -- outbound link included in the email
  email_sent       BOOLEAN DEFAULT FALSE,
  created_at       TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX ON alerts(route_id, created_at DESC);
CREATE INDEX ON alerts(email_sent);
```

---

## 5. Data Access (no custom CRUD API)

There is **no custom backend API** for CRUD. The React app uses the `@supabase/supabase-js` client to read and write directly, and RLS (§14) restricts every row to its owner.

| Operation | How | Notes |
|---|---|---|
| Sign up / sign in | Supabase Auth | Email + password |
| Add a route | `insert` into `tracked_routes` (incl. `min_seats`), then call check-now | CHECK constraints validate input |
| List routes | `select` from `tracked_routes` | Filtered to the user by RLS |
| View price history | `select` from `price_snapshots` | For the chart |
| View past deals | `select` from `alerts` | Historical lows that were emailed |
| Pause / delete a route | `update is_active=false` / `delete` | RLS-scoped |
| Toggle email alerts | `update` `profiles.email_alerts` | |

The only server-side entry point is the Lambda Function URL below.

### `POST {LAMBDA_FUNCTION_URL}` — "check now"
Called by the SPA immediately after a route is inserted, to fetch first prices without waiting for the next scheduled run. Authenticated by passing the user's Supabase JWT in the `Authorization: Bearer` header; the Lambda verifies it (§7) and runs a single-route check.

**Request:** `{ "route_id": "<uuid>" }`
**Response (success):** `{ "ok": true, "snapshots": <count> }`
**Response (auth/validation failure):** `{ "ok": false, "error": "..." }` with appropriate status.

The same Lambda also runs on the EventBridge schedule (4×/day) with no payload, in which case it processes all active routes.

---

## 6. Flight Data Provider (pluggable)

The flight source sits behind one Python base class, so `check.py` never knows which provider is active. Swapping providers means writing one new subclass and changing one env var.

### The interface (`provider/base.py`)

```python
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

@dataclass
class SearchParams:
    origin: str          # IATA, e.g. "AUS"
    destination: str     # IATA, e.g. "NRT"
    travel_date: str     # "YYYY-MM-DD"
    cabin_class: str     # "ECONOMY" | "BUSINESS"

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
    booking_url: str | None   # provider deep link; may be None
    raw_offer: dict           # complete payload, stored verbatim; needed by confirm_offer()

@dataclass
class Confirmation:
    available: bool
    confirmed_price_usd: float | None
    seats_available: int | None
    reason: str | None        # set when available is False

class FlightProvider(ABC):
    name: str

    @abstractmethod
    def search(self, p: SearchParams) -> list[Offer]: ...

    @abstractmethod
    def confirm_offer(self, raw_offer: dict) -> Confirmation: ...
```

`check.py` calls `search()` then, for a new low, `confirm_offer()`. `factory.py` reads `FLIGHT_PROVIDER` and returns the matching subclass.

### Implementations

**Kiwi Tequila (`kiwi.py`) — default.** Self-serve API key (header auth, no OAuth). Broad coverage including 250+ low-cost carriers. `search()` maps Tequila results into `Offer`s, using each result's `deep_link` as `booking_url`. `confirm_offer()` uses Tequila's check-flights / booking-token validation. Store the Tequila booking token / offer payload in `raw_offer`.

**Duffel (`duffel.py`) — optional, NDC.** Token auth. `search()` creates an offer request and reads offers; `confirm_offer()` re-fetches the offer by ID (Duffel offers expire, so an absent/failed fetch means "not bookable"). No consumer booking page, so `booking_url` is left empty and the fallback is used.

**Amadeus (`amadeus.py`) — legacy/fallback.** OAuth2 client-credentials, token cached in memory and refreshed ~60s before its 30-min expiry. `search()` → Flight Offers Search; `confirm_offer()` → Flight Offers Price (needs the complete original offer in `raw_offer`, else `400 MANDATORY DATA MISSING`). Excludes American Airlines, Delta, British Airways, and low-cost carriers; self-service portal being retired (see §16) — kept only for an Enterprise-contract scenario.

### Booking link (outbound, no booking in-system)
The system never books. Each snapshot carries a `booking_url` the user follows to purchase elsewhere:
- If the provider supplies a deep link (Kiwi's `deep_link`), use it.
- Otherwise `booking_url.py` builds a fallback — a Google Flights query for the route/date, or the airline's booking-search page by carrier code. Lands the user on the right route/date even if it can't pre-select the fare.

### Contract rules
- Populate `raw_offer` with whatever that provider's `confirm_offer()` needs later; `db.py` stores it as JSONB without inspecting it.
- Normalize all prices to USD on the `Offer` (request USD where possible; otherwise convert and keep the original in `raw_offer`).
- Set `booking_url` when the provider offers a deep link; else leave None and let the fallback fill it.
- A provider that can't confirm an offer returns `Confirmation(available=False, reason=...)` rather than raising, so `check.py` can skip cleanly.

### Rate limiting
Each implementation throttles its own calls (a simple token-bucket or spaced `time.sleep` is plenty at personal scale). A check makes up to 2 provider calls per route (1 search + 1 confirm on a new low).

---

## 7. The Lambda (`lambda/`)

A single Python function handles both triggers. `handler.py` inspects the event:

- **Scheduled (EventBridge), no payload** → process **all** active routes.
- **Function URL (HTTP)** → verify the Supabase JWT, read `route_id`, process that **one** route. Used for instant first prices on add.

### Core logic (`check.py`)

```
1. Resolve the set of routes (all active, or the one route_id)
2. Generate a check_run_id (UUID) for this invocation
3. For each route (small worker pool / sequential is fine at personal scale):
   a. provider.search(params)
   b. SEAT FILTER: drop every offer that does not meet route.min_seats
      (see rule below). Filtered offers are NOT stored, compared, or alerted.
   c. Insert price_snapshots for the surviving offers (raw_offer, check_run_id, provider)
   d. For each surviving airline + cabin result:
      - Read current all-time low from price_lows
      - FIRST SIGHTING (no price_lows row): insert low_usd = first_seen_usd =
        observed price; do NOT alert
      - If a low exists and new price < low_usd:
          i.   provider.confirm_offer(raw_offer)
          ii.  if not available OR confirmed seats < min_seats -> skip
               (no alert, no low update)
          iii. if available and seats OK -> update price_lows.low_usd to confirmed
               price, insert alerts row, join auth.users for email + check
               profiles.email_alerts, send via Resend
4. Log to CloudWatch: provider, routes checked, offers filtered by seats,
   first-sightings, lows beaten, alerts emailed, offers-gone, errors
```

### Seat filter rule (`min_seats`)
An offer passes only if its reported `seats_available >= route.min_seats`.
- When `min_seats == 1` (the default, "any availability"), offers with an **unknown** seat count are *included* — we don't discard data just because a provider omitted the number.
- When `min_seats >= 2`, an offer with an unknown seat count is *excluded* — we can't guarantee the requested availability, so we don't surface or alert on it.
- The filter is applied right after `search()`, so a flight below the threshold never becomes a snapshot, never sets or beats a low, and never triggers an alert. The seat count is also re-checked at confirm time (step 3d-ii) in case availability dropped between search and confirmation.

Note on provider seat data: Amadeus returns `numberOfBookableSeats` (commonly capped at 9), Kiwi exposes an availability seat count that may be absent for some fares, Duffel surfaces seat availability per offer. The unknown-handling rule above makes behavior predictable across all three.

### Function URL auth (`auth.py`)
The Function URL is public, so the handler must verify the caller. It validates the Supabase JWT (HS256, using `SUPABASE_JWT_SECRET`) from the `Authorization` header, extracts the user id (`sub`), and confirms the requested `route_id` belongs to that user before doing anything. Reject otherwise.

### Lifecycle notes
- Timeout ~5 min; 128–256 MB memory is plenty.
- The handler is short-lived; no signal handling. Keep it idempotent (the unique index on `price_snapshots` makes EventBridge retries and a double check-now safe).
- The scheduled DB activity (4×/day) doubles as the heartbeat that keeps the Supabase free project from pausing after 7 days idle.

### Route expiry
If `travel_date` is in the past, skip and set `is_active = false` (also enforced by the `tracked_routes` date CHECK on new inserts).

---

## 8. Alert System (email only)

Alerts are delivered **only by email** — no in-app notification, badge, realtime channel, or unread tracking. Email is the right fit for a background tracker you're not actively watching.

### Email (Resend)
Sent from `email.py` inside the Lambda when a confirmed new all-time low is found. The address comes from `auth.users.email`; `profiles.email_alerts` gates sending.

- Subject: `✈ New all-time low: AUS → NRT on Lufthansa — $712 (was $842)`
- Body: airline, cabin, previous low, confirmed new price, % drop, seats available, travel date, and a "Book this fare ↗" link (the snapshot's `booking_url`).
- The price has already passed `confirm_offer()`, so it was bookable at send time; the email notes the final price is confirmed on the airline/third-party site, since the system doesn't book.

**Implementation:** single `POST https://api.resend.com/emails` with `requests`. On success, set `alerts.email_sent = true`.

---

## 9. Frontend — React + Vite

### Pages & flows

**Login / Register** — Supabase Auth (email + password); store session in context; redirect to Dashboard.

**Dashboard (`/`)** — lists tracked routes (read from Supabase). Each card: route, travel date, cabin, lowest current price, all-time low, # airlines tracked. "Track new flight" CTA.

**New Search (`/search`)** — form: origin (IATA), destination (IATA), travel date, cabin toggle, and a **minimum seats** selector (1–9; default 1, labelled e.g. "Any / 2+ / 3+ …"). On submit: `insert` into `tracked_routes` (including `min_seats`) via Supabase, then call the Lambda Function URL ("check now") with the user's JWT and the new `route_id`. Show a brief loading state (~2–4s) while first prices come back; on success, redirect to RouteDetail. If check-now fails, the route is still saved and the next scheduled run will price it — surface a gentle "first prices shortly" message.

**Route Detail (`/routes/:id`)** — header (route + date + cabin + min-seats); price chart (recharts) per airline over time with the all-time low marked; current-prices table (airline, current price, all-time low, vs original, departure, stops, seats); "Book ↗" per row opening `booking_url` in a new tab; optional "past deals" list from `alerts`; Economy/Business toggle; an editable min-seats control (update `tracked_routes.min_seats`); delete/pause button. Only flights meeting the seat threshold ever appear here, since sub-threshold offers are never stored.

### State & data
React Context for the auth session; `@supabase/supabase-js` for all data via `useRoutes.js`. A tiny `checkNow.js` posts to the Function URL with the session JWT. No fetch wrapper for a custom API — there isn't one.

---

## 10. Environment Variables

### Frontend (`.env`)
```
VITE_SUPABASE_URL=
VITE_SUPABASE_ANON_KEY=
VITE_CHECK_NOW_URL=        # the Lambda Function URL
```

### Lambda (env vars / SSM Parameter Store)
```
SUPABASE_DB_URL=           # postgres://... (direct Postgres connection for psycopg)
SUPABASE_JWT_SECRET=       # to verify JWTs on the Function URL path

FLIGHT_PROVIDER=kiwi       # kiwi | duffel | amadeus
KIWI_API_KEY=
# DUFFEL_ACCESS_TOKEN=     (if provider=duffel)
# AMADEUS_CLIENT_ID= / AMADEUS_CLIENT_SECRET= / AMADEUS_BASE_URL=  (if provider=amadeus)

RESEND_API_KEY=
RESEND_FROM_EMAIL=alerts@yourdomain.com
```
The schedule lives on the EventBridge rule — `cron(0 */6 * * ? *)` fires every 6 hours (00:00, 06:00, 12:00, 18:00 UTC = 4×/day) — not in an env var.

---

## 11. Deployment & Cost

### Architecture
```
        Local machine / free static host
        ┌──────────────────────────────┐
        │  React SPA                     │
        └───────┬───────────────┬────────┘
                │ (CRUD)        │ (check now, POST + JWT)
                ↓               ↓
         Supabase (Postgres + Auth)   Lambda Function URL
                ↑                          │
                │                          │
   EventBridge ─┴─ 4×/day trigger ─→ Python price-check Lambda
                                           ├──→ Flight provider API (Kiwi / Duffel / Amadeus)
                                           └──→ Resend (email)
```
The SPA and the Lambda coordinate only through Supabase. The Lambda is the sole holder of the provider secret key.

### Lambda
- Python runtime; handler in `lambda/handler.py`.
- Triggers: EventBridge Scheduler (4×/day) + Function URL (on-demand).
- Timeout ~5 min; memory 128–256 MB.
- Dependencies via `requirements.txt`, packaged as a zip or container; `psycopg` may need the binary build or a layer.
- Secrets in Lambda env vars or SSM Parameter Store (standard tier, free).
- Defined in `infra/main.tf` and deployed with Terraform: `terraform init && terraform plan && terraform apply`. The `lambda_package.sh` script builds the Python deployment zip (handler + dependencies via `pip install -t package/`) and Terraform's `archive_file` data source uploads it. After apply, the Function URL is exposed as a Terraform output — copy it into the frontend's `VITE_CHECK_NOW_URL`.

### Terraform resources
The single `main.tf` provisions:
- `aws_iam_role` and managed-policy attachments for the Lambda execution role (basic Lambda execution + CloudWatch Logs).
- `aws_cloudwatch_log_group` for the function's logs (so Terraform owns retention).
- `aws_lambda_function` for the price-check function, with env vars wired from `variables.tf`.
- `aws_lambda_function_url` with `authorization_type = "NONE"` (the Lambda enforces auth itself by verifying the Supabase JWT — see §7).
- `aws_scheduler_schedule` (EventBridge Scheduler) firing every 6 hours, targeting the Lambda, with its own minimal IAM role.

### Terraform state
For personal use, local state (the default `terraform.tfstate` file, kept out of git) is the simplest choice. The upgrade — if you ever want to deploy from more than one machine or share with a collaborator — is a remote backend: an S3 bucket for state plus a DynamoDB table for locking. Both fit comfortably in their free tiers, but they add setup that isn't worth it for a single-developer personal project.

### Frontend
- Local: `vite dev`. Or `vite build` → host `dist/` free on Cloudflare Pages / Netlify.

### Estimated monthly cost (personal use)
| Component | Cost |
|---|---|
| Python Lambda + EventBridge + Function URL | $0 — within the permanent AWS Lambda free tier (1M requests + 400,000 GB-seconds/month); 4×/day is ~120 scheduled runs/month plus occasional check-nows |
| Supabase | $0 — free tier (500 MB DB, unlimited API requests); the scheduled Lambda keeps it from pausing. At 4×/day, snapshot growth is ~15 MB/month, so the 500 MB cap lasts years |
| Flight provider (Kiwi Tequila) | $0 — free tier |
| Resend | $0 — free tier (100/day, 3,000/month) |
| Frontend hosting | $0 (local or free static host) |
| **Total** | **~$0/month** (optional domain ~$12/yr) |

Lambda's free tier is **permanent**, not a 12-month trial — so this stays $0 indefinitely.

---

## 12. Lambda Dependencies (`requirements.txt`)

```
psycopg[binary]      # Postgres access (raw SQL)
requests             # provider HTTP calls + Resend
PyJWT                # verify Supabase JWT on the Function URL path
```
No ORM; raw SQL. Each provider's HTTP client is built on `requests`. The frontend uses `@supabase/supabase-js`, `react-router-dom`, `recharts`, and `date-fns`.

---

## 13. Key Implementation Notes for Claude Code

1. **First sighting vs. new low** — if a route+airline+cabin has no `price_lows` row, this run is the baseline: set `low_usd = first_seen_usd =` observed price and do not alert. Only alert when an existing `low_usd` is strictly beaten.

2. **Confirm before alerting** — never alert on a `search()` price alone. A new low must pass `confirm_offer()`. If it returns `available=False`, skip silently: no alert, no `low_usd` update (the low must reflect a fare that was actually bookable). This is what satisfies "still available at booking time."

3. **Re-pricing needs the raw offer** — store the full provider payload in `raw_offer`. Amadeus rejects a trimmed object (`400 MANDATORY DATA MISSING`); Duffel/Kiwi need their offer ID / token. `check.py` reads `raw_offer` back to run `confirm_offer()`.

4. **Idempotency** — tag every snapshot from one invocation with the same `check_run_id`; the unique index on `(check_run_id, airline_code, cabin_class, pricing_type)` makes retries and an overlapping check-now safe.

5. **Function URL must authenticate** — the URL is public. Verify the Supabase JWT (HS256, `SUPABASE_JWT_SECRET`), extract `sub`, and confirm the `route_id` belongs to that user before doing any work.

6. **Direct writes need DB-level guards** — since the SPA writes to `tracked_routes` directly, validation lives in `CHECK` constraints (IATA regex, future date, cabin) and access control in RLS. There's no server to validate in between.

7. **Row Level Security** — enable RLS on all tables; policy `user_id = auth.uid()` (for `profiles`, `id = auth.uid()`). The Lambda connects directly to Postgres (service path) and must still scope every query by `user_id` itself.

8. **Email is the only channel** — if `profiles.email_alerts` is off, the user gets nothing. Make that state obvious in the UI so deals aren't missed silently.

9. **Provider auth varies** — Kiwi static key (header), Duffel bearer token, Amadeus OAuth2 (cache + refresh ~60s before 30-min expiry). None leaks past the `FlightProvider` base class.

10. **check-now is best-effort** — if it fails, the route is already saved; the next scheduled run will price it. Never block the add on check-now succeeding.

11. **Seat filter is applied before everything** — drop offers below `route.min_seats` right after `search()`, so sub-threshold flights never become snapshots, never set or beat a low, and never alert. Unknown seat counts pass only when `min_seats == 1`; otherwise they're excluded. Re-check seats at confirm time, since availability can drop between search and confirmation.

---

## 14. Out of Scope (v1)

- **Booking / ticketing — deliberately excluded.** Alert-only; never books, holds, issues tickets, or handles payment. Each alert links out to the airline/third-party site. Avoids IATA/ARC accreditation and payment handling entirely. (Only the search + confirm-availability capabilities of each provider are used.)
- **In-app / realtime alerts — deliberately excluded.** Email only; no Supabase Realtime, badge, or unread tracking.
- Multi-passenger search (adults > 1)
- Round-trip tickets (one-way only in v1)
- Mobile app
- Price prediction / ML forecasting
- Seat map or ancillary fees
- OAuth login (Google, GitHub) — email/password only
- Multi-city itineraries

### Amex / award points (deferred, not designed out)
Tracking Amex Membership Rewards (or any award redemption) is **not** in v1 — cash-fare providers (Kiwi, Duffel, Amadeus) don't expose award availability or points pricing. Amex points buy flights either via the Amex Travel portal (portal points-pricing isn't a public API) or by transferring to an airline program and booking an award seat directly (award inventory is a separate, dynamic domain). Adding it later would need: a new `FlightProvider` subclass backed by an award source such as seats.aero (personal/non-commercial API; confirm licensing for any other use); the already-present `pricing_type` / `points_amount` / `points_program` columns; and a points-valuation model so a miles+fees award is comparable to a cash fare. The interface and schema accommodate this; the logic is deferred.

---

## 15. Data Source Risk & Coverage Notes

**Migration deadline.** The Amadeus for Developers self-service portal is scheduled to be decommissioned on July 17, 2026; Enterprise APIs remain via the Enterprise portal. Amadeus is therefore the *fallback* implementation, not the default. Verify this date with Amadeus before relying on it.

**Why a pluggable provider.** The `FlightProvider` base class (§6) makes any provider change touch one file. Default is Kiwi Tequila (self-serve key, broad LCC coverage); Duffel is the upgrade if NDC promotional fares matter.

**Coverage limitations to set expectations:**
- No single self-service provider sees every fare. Published GDS fares appear; many negotiated/private/NDC promo fares do not (NDC generally needs enterprise access).
- Last-minute airline-released sale fares are inconsistently covered, especially on low-cost carriers depending on the provider.
- Amadeus self-service excludes American Airlines, Delta, British Airways, and low-cost carriers; Kiwi covers far more LCCs, which is why it's the default.
- For advance trip planning this is acceptable. If catching last-minute deals were the priority, an enterprise/NDC source or multi-provider strategy would be needed.

**Multi-provider future.** `price_snapshots.provider` records the source per row, so running more than one provider concurrently (merging, deduping by physical flight) is a natural later extension the schema already supports.
