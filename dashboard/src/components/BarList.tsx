import { formatCount } from '../format'

export interface Bar {
  label: string
  count: number
}

export function BarList({ bars, label }: { bars: Bar[]; label: string }) {
  if (bars.length === 0) return <p className="muted">No signals yet.</p>
  const max = Math.max(...bars.map((bar) => bar.count))

  return (
    <ul className="bars" aria-label={label}>
      {bars.map((bar) => (
        <li key={bar.label}>
          <span className="bar-label">{bar.label}</span>
          <span className="bar-track" aria-hidden="true">
            <span className="bar-fill" style={{ width: `${max ? (bar.count / max) * 100 : 0}%` }} />
          </span>
          <span className="bar-count">{formatCount(bar.count)}</span>
        </li>
      ))}
    </ul>
  )
}
