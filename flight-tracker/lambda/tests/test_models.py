from provider.models import SearchParams, Offer, Confirmation
from datetime import datetime

def test_search_params_fields():
    p = SearchParams(origin="AUS", destination="NRT", departure_date="2027-01-15", cabin_class="ECONOMY")
    assert p.origin == "AUS"
    assert p.destination == "NRT"

def test_offer_defaults():
    o = Offer(
        airline_code="LH", airline_name="Lufthansa", cabin_class="ECONOMY",
        price_usd=712.0, currency="USD", seats_available=4,
        departure_time=None, arrival_time=None,
        return_departure_time=None, return_arrival_time=None,
        duration_mins=None, stops=0, booking_url=None, raw_offer={"id": "abc"}
    )
    assert o.price_usd == 712.0
    assert o.stops == 0

def test_confirmation_unavailable():
    c = Confirmation(available=False, confirmed_price_usd=None, seats_available=None, reason="sold out")
    assert not c.available
    assert c.reason == "sold out"

def test_search_params_has_return_date():
    p = SearchParams(origin="AUS", destination="NRT", departure_date="2027-01-15",
                     return_date="2027-01-22", cabin_class="ECONOMY")
    assert p.return_date == "2027-01-22"

def test_search_params_one_way_return_date_none():
    p = SearchParams(origin="AUS", destination="NRT", departure_date="2027-01-15",
                     return_date=None, cabin_class="ECONOMY")
    assert p.return_date is None

def test_offer_has_return_times():
    o = Offer(
        airline_code="LH", airline_name="Lufthansa", cabin_class="ECONOMY",
        price_usd=1240.0, currency="USD", seats_available=2,
        departure_time=None, arrival_time=None,
        return_departure_time=None, return_arrival_time=None,
        duration_mins=None, stops=0, booking_url=None, raw_offer={}
    )
    assert o.return_departure_time is None
