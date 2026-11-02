import type { RunStatus } from '../lib/events'
import type { NodeStatus } from '../lib/runModel'

export type DisplayStatus = NodeStatus | RunStatus | 'loading' | 'stuck'

const LABELS: Record<DisplayStatus, string> = {
  loading: 'Loading',
  pending: 'Pending',
  running: 'Running',
  completed: 'Completed',
  failed: 'Failed',
  cancelled: 'Cancelled',
  interrupted: 'Interrupted',
  incomplete: 'Incomplete',
  stuck: 'Stuck?',
}

export function StatusBadge({ status }: { status: DisplayStatus }) {
  return <span className={`badge badge--${status}`}>{LABELS[status]}</span>
}
