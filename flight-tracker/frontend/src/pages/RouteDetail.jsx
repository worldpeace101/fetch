import { useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { supabase } from '../lib/supabase'
import { useRouteDetail } from '../hooks/useRoutes'
import PriceChart from '../components/PriceChart'
import ClassToggle from '../components/ClassToggle'

export default function RouteDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { route, snapshots, lows, alerts, loading } = useRouteDetail(id)
  const [minSeatsEdit, setMinSeatsEdit] = useState(null)

  if (loading) return <div style={{ padding: 40, fontFamily: 'sans-serif' }}>Loading…</div>
  if (!route) return <div style={{ padding: 40, fontFamily: 'sans-serif' }}>Route not found.</div>

  const currentMinSeats = minSeatsEdit ?? route.min_seats

  async function saveMinSeats() {
    await supabase.from('tracked_routes').update({ min_seats: currentMinSeats }).eq('id', id)
    setMinSeatsEdit(null)
  }

  async function handleDelete() {
    if (!confirm('Delete this route?')) return
    await supabase.from('tracked_routes').delete().eq('id', id)
    navigate('/')
  }

  async function handlePause() {
    await supabase.from('tracked_routes').update({ is_active: false }).eq('id', id)
    navigate('/')
  }

  const latest = {}
  for (const s of snapshots) {
    if (!latest[s.airline_code] || s.checked_at > latest[s.airline_code].checked_at) {
      latest[s.airline_code] = s
    }
  }
  const lowMap = {}
  for (const l of lows) lowMap[l.airline_code] = l

  const td = { padding: '8px 12px', borderBottom: '1px solid #eee', fontFamily: 'sans-serif' }

  return (
    <div style={{ maxWidth: 800, margin: '40px auto', fontFamily: 'sans-serif', padding: '0 16px' }}>
      <button onClick={() => navigate('/')} style={{ marginBottom: 12 }}>← Dashboard</button>

      <h1>{route.origin} → {route.destination}</h1>
      <p style={{ color: '#555' }}>
        {route.departure_date}
        {route.return_date && <> → {route.return_date} &nbsp;·&nbsp; Round-trip</>}
        {!route.return_date && <> &nbsp;·&nbsp; One-way</>}
        &nbsp;·&nbsp; {route.cabin_class} &nbsp;·&nbsp;
        Minimum {currentMinSeats} seat(s)&nbsp;
        <select value={currentMinSeats} onChange={e => setMinSeatsEdit(parseInt(e.target.value))} style={{ marginLeft: 4 }}>
          <option value={1}>Any</option>
          {[2,3,4,5,6,7,8,9].map(n => <option key={n} value={n}>{n}+</option>)}
        </select>
        {minSeatsEdit !== null && <button onClick={saveMinSeats} style={{ marginLeft: 8 }}>Save</button>}
      </p>

      <PriceChart snapshots={snapshots} lows={lows} />

      <h2>Current Prices</h2>
      {Object.keys(latest).length === 0 && <p>No prices yet — check back shortly.</p>}
      <table style={{ width: '100%', borderCollapse: 'collapse' }}>
        <thead>
          <tr>
            {['Airline','Price','All-time low','vs Original','Departure','Return dep.','Stops','Seats','Book'].map(h =>
              <th key={h} style={{ ...td, textAlign: 'left', background: '#f4f4f4' }}>{h}</th>
            )}
          </tr>
        </thead>
        <tbody>
          {Object.values(latest).map(s => {
            const low = lowMap[s.airline_code]
            const orig = low ? parseFloat(low.first_seen_usd) : null
            const lowPrice = low ? parseFloat(low.low_usd) : null
            const vsOrig = orig ? ((parseFloat(s.price_usd) - orig) / orig * 100).toFixed(1) : null
            return (
              <tr key={s.airline_code}>
                <td style={td}>{s.airline_name}</td>
                <td style={td}>${parseFloat(s.price_usd).toFixed(2)}</td>
                <td style={td}>{lowPrice ? `$${lowPrice.toFixed(2)}` : '—'}</td>
                <td style={td}>{vsOrig ? `${vsOrig}%` : '—'}</td>
                <td style={td}>{s.departure_time ? new Date(s.departure_time).toLocaleString() : '—'}</td>
                <td style={td}>{s.return_departure_time ? new Date(s.return_departure_time).toLocaleString() : '—'}</td>
                <td style={td}>{s.stops ?? '—'}</td>
                <td style={td}>{s.seats_available ?? '?'}</td>
                <td style={td}>
                  {s.booking_url
                    ? <a href={s.booking_url} target="_blank" rel="noreferrer">Book ↗</a>
                    : '—'}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>

      {alerts.length > 0 && (
        <>
          <h2>Past Deals</h2>
          {alerts.map(a => (
            <div key={a.id} style={{ border: '1px solid #ddd', borderRadius: 6, padding: 12, marginBottom: 8 }}>
              <strong>{a.airline_name}</strong> — ${parseFloat(a.new_price_usd).toFixed(2)} ({a.drop_pct}% drop from ${parseFloat(a.previous_low_usd).toFixed(2)})
              {a.booking_url && <>&nbsp;<a href={a.booking_url} target="_blank" rel="noreferrer">Book ↗</a></>}
            </div>
          ))}
        </>
      )}

      <div style={{ marginTop: 32, display: 'flex', gap: 12 }}>
        <button onClick={handlePause}>Pause monitoring</button>
        <button onClick={handleDelete} style={{ color: 'red' }}>Delete route</button>
      </div>
    </div>
  )
}
