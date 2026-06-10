import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { supabase } from '../lib/supabase'
import { useRoutes } from '../hooks/useRoutes'
import PriceCard from '../components/PriceCard'

export default function Dashboard() {
  const { routes, loading } = useRoutes()
  const [lows, setLows] = useState({})

  useEffect(() => {
    if (!routes.length) return
    const ids = routes.map(r => r.id)
    supabase
      .from('price_lows')
      .select('*')
      .in('route_id', ids)
      .then(({ data }) => {
        const map = {}
        for (const row of data ?? []) {
          if (!map[row.route_id] || row.low_usd < map[row.route_id].low_usd) {
            map[row.route_id] = row
          }
        }
        setLows(map)
      })
  }, [routes])

  async function handleSignOut() {
    await supabase.auth.signOut()
  }

  return (
    <div style={{ maxWidth: 640, margin: '40px auto', fontFamily: 'sans-serif', padding: '0 16px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h1>My Tracked Flights</h1>
        <button onClick={handleSignOut}>Sign out</button>
      </div>

      <Link to="/search">
        <button style={{ marginBottom: 20 }}>+ Track new flight</button>
      </Link>

      {loading && <p>Loading…</p>}
      {!loading && routes.length === 0 && (
        <p>No tracked flights yet. <Link to="/search">Add one →</Link></p>
      )}
      {routes.map(r => <PriceCard key={r.id} route={r} low={lows[r.id]} />)}
    </div>
  )
}
