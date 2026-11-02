import { formatTime } from '../lib/format'
import type { RunEvent } from '../lib/events'

function describe(e: RunEvent): string {
  switch (e.type) {
    case 'run_started':
      return `run started (${e.topology.nodes.length} nodes)`
    case 'node_started':
      return `${e.node_id} started`
    case 'tool_started':
      return `${e.node_id} called ${e.tool_name}`
    case 'tool_finished':
      return `${e.node_id} ${e.tool_name} ${e.status}${e.error ? `: ${e.error}` : ''}`
    case 'model_finished':
      return e.error ? `${e.node_id} model error: ${e.error}` : `${e.node_id} model call ended (${e.stop_reason})`
    case 'node_finished':
      return `${e.node_id} ${e.status}${e.error ? `: ${e.error}` : ''}`
    case 'node_cancelled':
      return `${e.node_id} cancelled: ${e.message}`
    case 'handoff':
      return `handoff ${e.from_node} → ${e.to_node}${e.message ? `: ${e.message}` : ''}`
    case 'run_finished':
      return `run ${e.status}, ${e.usage.totalTokens} tokens`
  }
}

const isProblem = (e: RunEvent) =>
  (e.type === 'node_finished' && e.status !== 'completed') ||
  (e.type === 'model_finished' && !!e.error) ||
  (e.type === 'tool_finished' && e.status !== 'success') ||
  e.type === 'node_cancelled' ||
  (e.type === 'run_finished' && e.status !== 'completed')

export function EventLog({ events }: { events: RunEvent[] }) {
  if (events.length === 0) return <p className="muted">No events yet.</p>
  return (
    <ol className="event-log">
      {events.map((e) => (
        <li key={e.seq} className={`event${isProblem(e) ? ' event--problem' : ''}`}>
          <time>{formatTime(e.ts)}</time> {describe(e)}
        </li>
      ))}
    </ol>
  )
}
