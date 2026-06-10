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
                ret_segs = ret_slc.get("segments", [])
                if ret_segs:
                    dep_s = ret_segs[0].get("departing_at")
                    arr_s = ret_segs[-1].get("arriving_at")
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
