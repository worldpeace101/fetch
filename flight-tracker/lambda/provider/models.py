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
