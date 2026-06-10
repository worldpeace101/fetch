import { supabase } from './supabase'

export async function checkNow(routeId) {
  const url = import.meta.env.VITE_CHECK_NOW_URL
  if (!url) throw new Error('VITE_CHECK_NOW_URL not set')

  const { data: { session } } = await supabase.auth.getSession()
  if (!session) throw new Error('Not authenticated')

  const resp = await fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${session.access_token}`,
    },
    body: JSON.stringify({ route_id: routeId }),
  })
  return resp.json()
}
