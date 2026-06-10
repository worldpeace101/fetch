export default function ClassToggle({ value, onChange }) {
  const btn = (v) => ({
    padding: '6px 18px',
    background: value === v ? '#333' : '#eee',
    color: value === v ? '#fff' : '#333',
    border: 'none', cursor: 'pointer', borderRadius: 4,
  })
  return (
    <div style={{ display: 'flex', gap: 8 }}>
      <button type="button" style={btn('ECONOMY')} onClick={() => onChange('ECONOMY')}>Economy</button>
      <button type="button" style={btn('BUSINESS')} onClick={() => onChange('BUSINESS')}>Business</button>
    </div>
  )
}
