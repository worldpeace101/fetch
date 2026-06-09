from provider.booking_url import build_fallback_url

def test_google_flights_fallback():
    url = build_fallback_url(origin="AUS", destination="NRT", travel_date="2027-01-15", airline_code=None)
    assert "google.com/flights" in url
    assert "AUS" in url
    assert "NRT" in url

def test_airline_fallback_when_code_given():
    url = build_fallback_url(origin="AUS", destination="NRT", travel_date="2027-01-15", airline_code="LH")
    assert url
    assert isinstance(url, str)

def test_unknown_airline_falls_back_to_google():
    url = build_fallback_url(origin="AUS", destination="NRT", travel_date="2027-01-15", airline_code="ZZ")
    assert "google.com/flights" in url
