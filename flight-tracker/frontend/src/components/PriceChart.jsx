import { LineChart, Line, XAxis, YAxis, Tooltip, Legend, ResponsiveContainer, ReferenceLine } from 'recharts'
import { format } from 'date-fns'

export default function PriceChart({ snapshots, lows }) {
  const lowByAirline = {}
  for (const l of lows) lowByAirline[l.airline_code] = parseFloat(l.low_usd)

  const byDate = {}
  for (const s of snapshots) {
    const day = format(new Date(s.checked_at), 'MM/dd')
    if (!byDate[day]) byDate[day] = { date: day }
    const key = s.airline_code
    if (!byDate[day][key] || s.price_usd < byDate[day][key]) {
      byDate[day][key] = parseFloat(s.price_usd)
    }
  }
  const data = Object.values(byDate).reverse()

  const airlines = [...new Set(snapshots.map(s => s.airline_code))]
  const colors = ['#2563eb', '#16a34a', '#dc2626', '#d97706', '#7c3aed']

  if (!data.length) return <p>No price history yet.</p>

  return (
    <ResponsiveContainer width="100%" height={280}>
      <LineChart data={data}>
        <XAxis dataKey="date" />
        <YAxis tickFormatter={v => `$${v}`} />
        <Tooltip formatter={v => `$${v}`} />
        <Legend />
        {airlines.map((a, i) => (
          <Line key={a} type="monotone" dataKey={a} stroke={colors[i % colors.length]}
                dot={false} name={a} connectNulls />
        ))}
        {airlines.map((a, i) =>
          lowByAirline[a]
            ? <ReferenceLine key={`low-${a}`} y={lowByAirline[a]} stroke={colors[i % colors.length]}
                strokeDasharray="4 2" label={{ value: `${a} low`, position: 'insideTopRight', fontSize: 11 }} />
            : null
        )}
      </LineChart>
    </ResponsiveContainer>
  )
}
