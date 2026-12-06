import type { Run } from '../api/types'
import { formatDateTime, formatDuration } from '../format'

export function RunsList({ runs }: { runs: Run[] }) {
  if (runs.length === 0) return <p className="muted">No runs yet.</p>

  return (
    <ul className="runs">
      {runs.map((run) => (
        <li key={run.id} className="run">
          <span className={`status status-${run.status}`}>{run.status}</span>
          <span className="run-kind">{run.kind}</span>
          <time className="muted" dateTime={run.started_at}>
            {formatDateTime(run.started_at)}
            {run.finished_at && ` · ${formatDuration(run.started_at, run.finished_at)}`}
          </time>
          {run.error ? (
            <span className="run-stats error">{run.error}</span>
          ) : (
            <span className="run-stats">
              {Object.entries(run.stats)
                .map(([key, value]) => `${key.replace(/_/g, ' ')} ${value}`)
                .join(' · ')}
            </span>
          )}
        </li>
      ))}
    </ul>
  )
}
