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
            "departureDate": p.departure_date,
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
                return_departure_time=None,
                return_arrival_time=None,
                duration_mins=None,
                stops=len(itin.get("segments", [])) - 1,
                booking_url=build_fallback_url(p.origin, p.destination, p.departure_date, airline_code),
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
