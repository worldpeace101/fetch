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
