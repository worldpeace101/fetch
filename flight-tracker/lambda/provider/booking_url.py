AIRLINE_BOOKING_SITES = {
    "LH": "https://www.lufthansa.com/us/en/search",
    "UA": "https://www.united.com/en/us/fsr/choose-flights",
    "AA": "https://www.aa.com/booking/find-flights",
    "DL": "https://www.delta.com/us/en/flight-search/book-a-flight",
    "BA": "https://www.britishairways.com/en-us/flights",
    "NH": "https://www.ana.co.jp/en/us/",
    "JL": "https://www.jal.co.jp/en/",
}

def build_fallback_url(origin: str, destination: str, travel_date: str, airline_code: str | None) -> str:
    date_compact = travel_date.replace("-", "")
    google = (
        f"https://www.google.com/flights"
        f"?hl=en#flt={origin}.{destination}.{date_compact};c:USD;e:1;sd:1;t:f"
    )
    if airline_code and airline_code in AIRLINE_BOOKING_SITES:
        return AIRLINE_BOOKING_SITES[airline_code]
    return google
