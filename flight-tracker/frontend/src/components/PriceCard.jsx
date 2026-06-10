import { Link } from 'react-router-dom'

const cardStyle = {
  border: '1px solid #ddd', borderRadius: 8, padding: 16,
  marginBottom: 12, fontFamily: 'sans-serif', background: '#fafafa',
}

export default function PriceCard({ route, low }) {
  const lowPrice = low ? `$${parseFloat(low.low_usd).toFixed(2)}` : 'No prices yet'
  const isRoundTrip = !!route.return_date
  const dateLabel = isRoundTrip
    ? `${route.departure_date} → ${route.return_date}`
    : route.departure_date
  const tripLabel = isRoundTrip ? 'Round-trip' : 'One-way'

  return (
    <div style={cardStyle}>
      <div style={{ fontWeight: 700, fontSize: 18 }}>
        {route.origin} → {route.destination}
      </div>
      <div style={{ color: '#555', marginTop: 4 }}>
        {dateLabel} · {tripLabel} · {route.cabin_class} · {route.min_seats}+ seat(s)
      </div>
      <div style={{ marginTop: 8, fontSize: 20, color: '#2a7' }}>
        All-time low: {lowPrice}
      </div>
      <Link to={`/routes/${route.id}`} style={{ display: 'inline-block', marginTop: 8, color: '#05f' }}>
        View details →
      </Link>
    </div>
  )
}
