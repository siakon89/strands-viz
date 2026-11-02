import { formatDateTime, formatDuration } from '../lib/format'
import { isStuck } from '../lib/runModel'
import type { RunModel } from '../lib/runModel'
import { StatusBadge } from './StatusBadge'

interface Props {
  run: RunModel
  now: number
  stuckMs: number
  connected: boolean
}

export function RunHeader({ run, now, stuckMs, connected }: Props) {
  const stuck = Object.values(run.nodes).filter((n) => isStuck(n, now, stuckMs))
  const elapsed =
    run.status === 'running' && run.startedAt ? now - run.startedAt : (run.durationMs ?? undefined)

  return (
    <header className="run-header">
      <div className="run-header__row">
        <h1>{run.pattern ? `${run.pattern[0].toUpperCase()}${run.pattern.slice(1)} run` : 'Run'}</h1>
        <StatusBadge status={run.status} />
        {run.startedAt && <span className="muted">{formatDateTime(run.startedAt / 1000)}</span>}
        {elapsed !== undefined && <span className="muted">{formatDuration(elapsed)}</span>}
        {run.usage && <span className="muted">{run.usage.totalTokens} tokens</span>}
      </div>
      {!connected && run.status !== 'completed' && run.status !== 'failed' && (
        <p className="banner banner--warning">Connection lost. Reconnecting…</p>
      )}
      {run.status === 'incomplete' && (
        <p className="banner banner--warning">
          This run has no finish event and has been silent for a while. The process may have stopped.
        </p>
      )}
      {stuck.length > 0 && (
        <p className="banner banner--warning">
          No events for over {Math.round(stuckMs / 1000)}s from: {stuck.map((n) => n.id).join(', ')}. They may be stuck.
        </p>
      )}
    </header>
  )
}
