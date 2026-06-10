import uuid
import psycopg
import psycopg.rows
from psycopg.types.json import Jsonb
from provider.models import Offer

def get_connection(db_url: str):
    return psycopg.connect(db_url, row_factory=psycopg.rows.dict_row)

def get_active_routes(conn) -> list[dict]:
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM tracked_routes WHERE is_active = TRUE")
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
