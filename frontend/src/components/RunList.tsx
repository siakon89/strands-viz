import { formatDateTime, formatDuration } from '../lib/format'
import type { RunSummary } from '../lib/events'
import { StatusBadge } from './StatusBadge'

interface Props {
  runs: RunSummary[] | null
  error: string | null
  selectedId: string | null
  onSelect: (runId: string) => void
}

export function RunList({ runs, error, selectedId, onSelect }: Props) {
  return (
    <nav className="run-list" aria-label="Runs">
      <h2>Runs</h2>
      {error && (
        <p className="run-list__error">
          Cannot reach the server. Is <code>strands-viz serve</code> running?
        </p>
      )}
      {runs && runs.length === 0 && !error && (
        <div className="empty">
          <p>No runs yet. Add the plugin to a Graph or Swarm and run it:</p>
          <pre>{'from strands_viz import VizPlugin\n\nGraph(..., plugins=[VizPlugin()])'}</pre>
        </div>
      )}
      <ul>
        {runs?.map((run) => (
          <li key={run.run_id}>
            <button
              className={`run-item${run.run_id === selectedId ? ' run-item--selected' : ''}`}
              onClick={() => onSelect(run.run_id)}
            >
              <span className="run-item__top">
                <span>{formatDateTime(run.started_at)}</span>
                <StatusBadge status={run.status} />
              </span>
              <span className="run-item__meta">
                {run.pattern ?? 'run'} · {run.node_count} nodes
                {run.duration_ms != null && ` · ${formatDuration(run.duration_ms)}`}
                {run.total_tokens != null && ` · ${run.total_tokens} tokens`}
              </span>
            </button>
          </li>
        ))}
      </ul>
    </nav>
  )
}
