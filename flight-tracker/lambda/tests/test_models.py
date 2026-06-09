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
