import pytest
from unittest.mock import MagicMock, patch
from provider.models import Offer, Confirmation
from check import filter_offers_by_seats, process_route

def _make_offer(price=500.0, seats=5, airline="LH"):
    return Offer(
        airline_code=airline, airline_name="Lufthansa", cabin_class="ECONOMY",
        price_usd=price, currency="USD", seats_available=seats,
        departure_time=None, arrival_time=None,
        return_departure_time=None, return_arrival_time=None,
        duration_mins=None,
        stops=0, booking_url="https://example.com", raw_offer={"booking_token": "tok"}
    )

def _make_route(min_seats=1, departure_date="2027-01-15", return_date=None):
    return {
        "id": "route-1", "user_id": "user-1",
        "origin": "AUS", "destination": "NRT",
        "departure_date": departure_date,
        "return_date": return_date,
        "cabin_class": "ECONOMY", "min_seats": min_seats,
    }

# --- seat filter ---

def test_filter_drops_below_min_seats():
    offers = [_make_offer(seats=1), _make_offer(seats=3)]
    result = filter_offers_by_seats(offers, min_seats=2)
    assert len(result) == 1
    assert result[0].seats_available == 3

def test_filter_min_seats_1_includes_unknown():
    offer = _make_offer(seats=None)
    result = filter_offers_by_seats([offer], min_seats=1)
    assert len(result) == 1

def test_filter_min_seats_2_excludes_unknown():
    offer = _make_offer(seats=None)
    result = filter_offers_by_seats([offer], min_seats=2)
    assert len(result) == 0

# --- first sighting ---

def test_first_sighting_no_alert():
    conn = MagicMock()
    provider = MagicMock()
    provider.name = "kiwi"
    provider.search.return_value = [_make_offer(price=500.0)]

    with patch("check.insert_snapshot", return_value="snap-1"), \
         patch("check.get_price_low", return_value=None), \
         patch("check.insert_price_low") as mock_insert_low, \
         patch("check.insert_alert") as mock_alert, \
         patch("check.get_user_email_alerts", return_value=True), \
         patch("check.get_user_email", return_value="user@example.com"):
        process_route(conn, provider, _make_route(), "run-1", email_fn=MagicMock())

    mock_insert_low.assert_called_once()
    mock_alert.assert_not_called()

def test_existing_low_not_beaten_no_alert():
    conn = MagicMock()
    provider = MagicMock()
    provider.name = "kiwi"
    provider.search.return_value = [_make_offer(price=600.0)]

    existing_low = {"id": "low-1", "low_usd": 500.0}

    with patch("check.insert_snapshot", return_value="snap-1"), \
         patch("check.get_price_low", return_value=existing_low), \
         patch("check.insert_alert") as mock_alert:
        process_route(conn, provider, _make_route(), "run-1", email_fn=MagicMock())

    mock_alert.assert_not_called()

def test_new_low_triggers_confirm_then_alert():
    conn = MagicMock()
    provider = MagicMock()
    provider.name = "kiwi"
    provider.search.return_value = [_make_offer(price=400.0)]
    provider.confirm_offer.return_value = Confirmation(
        available=True, confirmed_price_usd=395.0, seats_available=4, reason=None
    )

    existing_low = {"id": "low-1", "low_usd": 500.0}
    email_fn = MagicMock(return_value=True)

    with patch("check.insert_snapshot", return_value="snap-1"), \
         patch("check.get_price_low", return_value=existing_low), \
         patch("check.update_price_low") as mock_update, \
         patch("check.insert_alert", return_value="alert-1") as mock_alert, \
         patch("check.mark_alert_emailed") as mock_mark, \
         patch("check.get_user_email_alerts", return_value=True), \
         patch("check.get_user_email", return_value="user@example.com"):
        process_route(conn, provider, _make_route(), "run-1", email_fn=email_fn)

    provider.confirm_offer.assert_called_once()
    mock_update.assert_called_once_with(conn, "low-1", 395.0, "snap-1")
    mock_alert.assert_called_once()
    email_fn.assert_called_once()
    mock_mark.assert_called_once_with(conn, "alert-1")

def test_confirm_unavailable_no_alert():
    conn = MagicMock()
    provider = MagicMock()
    provider.name = "kiwi"
    provider.search.return_value = [_make_offer(price=400.0)]
    provider.confirm_offer.return_value = Confirmation(
        available=False, confirmed_price_usd=None, seats_available=None, reason="sold out"
    )

    existing_low = {"id": "low-1", "low_usd": 500.0}

    with patch("check.insert_snapshot", return_value="snap-1"), \
         patch("check.get_price_low", return_value=existing_low), \
         patch("check.update_price_low") as mock_update, \
         patch("check.insert_alert") as mock_alert:
        process_route(conn, provider, _make_route(), "run-1", email_fn=MagicMock())

    mock_update.assert_not_called()
    mock_alert.assert_not_called()

def test_confirm_seat_recheck_excludes_when_min_seats_2():
    conn = MagicMock()
    provider = MagicMock()
    provider.name = "kiwi"
    provider.search.return_value = [_make_offer(price=400.0, seats=3)]
    provider.confirm_offer.return_value = Confirmation(
        available=True, confirmed_price_usd=395.0, seats_available=1, reason=None
    )

    existing_low = {"id": "low-1", "low_usd": 500.0}

    with patch("check.insert_snapshot", return_value="snap-1"), \
         patch("check.get_price_low", return_value=existing_low), \
         patch("check.insert_alert") as mock_alert:
        process_route(conn, provider, _make_route(min_seats=2), "run-1", email_fn=MagicMock())

    mock_alert.assert_not_called()

def test_round_trip_route_passes_return_date_to_provider():
    conn = MagicMock()
    provider = MagicMock()
    provider.name = "kiwi"
    provider.search.return_value = []

    with patch("check.insert_snapshot", return_value="snap-1"), \
         patch("check.get_price_low", return_value=None):
        process_route(conn, provider, _make_route(return_date="2027-01-22"), "run-1", email_fn=MagicMock())

    call_args = provider.search.call_args[0][0]
    assert call_args.return_date == "2027-01-22"
    assert call_args.departure_date == "2027-01-15"
