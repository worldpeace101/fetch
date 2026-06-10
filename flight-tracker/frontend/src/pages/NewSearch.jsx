import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { supabase } from '../lib/supabase'
import { checkNow } from '../lib/checkNow'
import ClassToggle from '../components/ClassToggle'
import { useAuth } from '../hooks/useAuth'

function TripTypeToggle({ value, onChange }) {
  const btn = (v) => ({
    padding: '6px 18px',
    background: value === v ? '#333' : '#eee',
    color: value === v ? '#fff' : '#333',
    border: 'none', cursor: 'pointer', borderRadius: 4,
  })
  return (
    <div style={{ display: 'flex', gap: 8 }}>
      <button type="button" style={btn('ONE_WAY')} onClick={() => onChange('ONE_WAY')}>One-way</button>
      <button type="button" style={btn('ROUND_TRIP')} onClick={() => onChange('ROUND_TRIP')}>Round-trip</button>
    </div>
  )
}

export default function NewSearch() {
  const navigate = useNavigate()
  const session = useAuth()
  const [tripType, setTripType] = useState('ONE_WAY')
  const [origin, setOrigin] = useState('')
  const [destination, setDestination] = useState('')
  const [departureDate, setDepartureDate] = useState('')
  const [returnDate, setReturnDate] = useState('')
  const [cabinClass, setCabinClass] = useState('ECONOMY')
  const [minSeats, setMinSeats] = useState(1)
  const [error, setError] = useState(null)
  const [status, setStatus] = useState(null)
  const [loading, setLoading] = useState(false)

  async function handleSubmit(e) {
    e.preventDefault()
    setError(null)
    setStatus(null)
    setLoading(true)

    const { data, error: insertErr } = await supabase
      .from('tracked_routes')
      .insert({
        user_id: session.user.id,
        origin: origin.toUpperCase(),
        destination: destination.toUpperCase(),
        departure_date: departureDate,
        return_date: tripType === 'ROUND_TRIP' ? returnDate : null,
        cabin_class: cabinClass,
        min_seats: minSeats,
      })
      .select()
      .single()

    if (insertErr) {
      setError(insertErr.message)
      setLoading(false)
      return
    }

    setStatus('Fetching first prices…')
    try {
      await checkNow(data.id)
    } catch {
      setStatus('First prices will arrive on the next scheduled check.')
    }

    setLoading(false)
    navigate(`/routes/${data.id}`)
  }

  const iataStyle = { width: '80px', textTransform: 'uppercase' }

  return (
    <div style={{ maxWidth: 480, margin: '40px auto', fontFamily: 'sans-serif', padding: '0 16px' }}>
      <h1>Track a New Flight</h1>
      <form onSubmit={handleSubmit}>
        <div style={{ marginBottom: 12 }}>
          <label>Trip type</label><br />
          <TripTypeToggle value={tripType} onChange={setTripType} />
        </div>
        <div style={{ display: 'flex', gap: 12, marginBottom: 12 }}>
          <label>Origin (IATA)<br />
            <input value={origin} onChange={e => setOrigin(e.target.value)} maxLength={3} required style={iataStyle} placeholder="AUS" />
          </label>
          <label>Destination (IATA)<br />
            <input value={destination} onChange={e => setDestination(e.target.value)} maxLength={3} required style={iataStyle} placeholder="NRT" />
          </label>
        </div>
        <div style={{ display: 'flex', gap: 12, marginBottom: 12 }}>
          <label>Departure date<br />
            <input type="date" value={departureDate} onChange={e => setDepartureDate(e.target.value)} required />
          </label>
          {tripType === 'ROUND_TRIP' && (
            <label>Return date<br />
              <input type="date" value={returnDate} onChange={e => setReturnDate(e.target.value)}
                min={departureDate || undefined} required />
            </label>
          )}
        </div>
        <div style={{ marginBottom: 12 }}>
          <label>Cabin class</label><br />
          <ClassToggle value={cabinClass} onChange={setCabinClass} />
        </div>
        <div style={{ marginBottom: 16 }}>
          <label>Minimum seats<br />
            <select value={minSeats} onChange={e => setMinSeats(parseInt(e.target.value))}>
              <option value={1}>Any availability</option>
              {[2,3,4,5,6,7,8,9].map(n => <option key={n} value={n}>{n}+ seats</option>)}
            </select>
          </label>
        </div>
        {error && <p style={{ color: 'red' }}>{error}</p>}
        {status && <p style={{ color: '#555' }}>{status}</p>}
        <button type="submit" disabled={loading} style={{ width: '100%' }}>
          {loading ? 'Tracking…' : 'Start tracking'}
        </button>
      </form>
    </div>
  )
}
