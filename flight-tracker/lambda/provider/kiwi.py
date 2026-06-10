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
