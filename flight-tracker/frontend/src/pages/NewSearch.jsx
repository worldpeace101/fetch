import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { supabase } from '../lib/supabase'
import { checkNow } from '../lib/checkNow'
import ClassToggle from '../components/ClassToggle'

export default function NewSearch() {
  const navigate = useNavigate()
  const [origin, setOrigin] = useState('')
  const [destination, setDestination] = useState('')
  const [travelDate, setTravelDate] = useState('')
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
        origin: origin.toUpperCase(),
        destination: destination.toUpperCase(),
        travel_date: travelDate,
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
        <div style={{ display: 'flex', gap: 12, marginBottom: 12 }}>
          <label>Origin (IATA)<br />
            <input value={origin} onChange={e => setOrigin(e.target.value)} maxLength={3} required style={iataStyle} placeholder="AUS" />
          </label>
          <label>Destination (IATA)<br />
            <input value={destination} onChange={e => setDestination(e.target.value)} maxLength={3} required style={iataStyle} placeholder="NRT" />
          </label>
        </div>
        <div style={{ marginBottom: 12 }}>
          <label>Travel date<br />
            <input type="date" value={travelDate} onChange={e => setTravelDate(e.target.value)} required />
          </label>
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
