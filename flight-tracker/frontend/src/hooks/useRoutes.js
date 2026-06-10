import { useState, useEffect, useCallback } from 'react'
import { supabase } from '../lib/supabase'

export function useRoutes() {
  const [routes, setRoutes] = useState([])
  const [loading, setLoading] = useState(true)

  const load = useCallback(async () => {
    setLoading(true)
    const { data } = await supabase
      .from('tracked_routes')
      .select('*')
      .eq('is_active', true)
      .order('created_at', { ascending: false })
    setRoutes(data ?? [])
    setLoading(false)
  }, [])

  useEffect(() => { load() }, [load])
  return { routes, loading, reload: load }
}

export function useRouteDetail(routeId) {
  const [route, setRoute] = useState(null)
  const [snapshots, setSnapshots] = useState([])
  const [lows, setLows] = useState([])
  const [alerts, setAlerts] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!routeId) return
    async function load() {
      setLoading(true)
      const [{ data: r }, { data: s }, { data: l }, { data: a }] = await Promise.all([
        supabase.from('tracked_routes').select('*').eq('id', routeId).single(),
        supabase.from('price_snapshots').select('*').eq('route_id', routeId).order('checked_at', { ascending: false }),
        supabase.from('price_lows').select('*').eq('route_id', routeId),
        supabase.from('alerts').select('*').eq('route_id', routeId).order('created_at', { ascending: false }),
      ])
      setRoute(r)
      setSnapshots(s ?? [])
      setLows(l ?? [])
      setAlerts(a ?? [])
      setLoading(false)
    }
    load()
  }, [routeId])

  return { route, snapshots, lows, alerts, loading }
}
