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
