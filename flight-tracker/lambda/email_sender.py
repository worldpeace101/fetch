import os
import requests

RESEND_URL = "https://api.resend.com/emails"

def send_alert_email(to_email: str, route: dict, alert: dict) -> bool:
    api_key = os.environ["RESEND_API_KEY"]
    from_email = os.environ.get("RESEND_FROM_EMAIL", "alerts@example.com")

    origin = route["origin"]
    dest = route["destination"]
    airline = alert["airline_name"]
    cabin = alert["cabin_class"].capitalize()
    new_price = alert["new_price_usd"]
    prev_price = alert["previous_low_usd"]
    drop_pct = alert["drop_pct"]
    seats = alert.get("seats_available")
    travel_date = str(route["travel_date"])
    booking_url = alert.get("booking_url", "")

    subject = f"✈ New all-time low: {origin} → {dest} on {airline} — ${new_price:.2f} (was ${prev_price:.2f})"
    seats_line = f"{seats} seat(s) available" if seats else "Seat availability not confirmed"
    html_body = f"""
<h2>New All-Time Low Fare Found!</h2>
<p><strong>Route:</strong> {origin} &rarr; {dest}</p>
<p><strong>Airline:</strong> {airline}</p>
<p><strong>Cabin:</strong> {cabin}</p>
<p><strong>Travel Date:</strong> {travel_date}</p>
<p><strong>New Price:</strong> ${new_price:.2f} &nbsp; <em>({drop_pct:.1f}% below previous low of ${prev_price:.2f})</em></p>
<p><strong>Seats:</strong> {seats_line}</p>
<p>This price was confirmed live at alert time. The final price shown at checkout may differ.</p>
<p><a href="{booking_url}">Book this fare &rarr;</a></p>
"""
    payload = {
        "from": from_email,
        "to": [to_email],
        "subject": subject,
        "html": html_body,
    }
    resp = requests.post(RESEND_URL, json=payload,
                         headers={"Authorization": f"Bearer {api_key}"}, timeout=15)
    return resp.status_code == 200
