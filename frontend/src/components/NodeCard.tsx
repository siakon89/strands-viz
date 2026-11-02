import { Handle, Position } from '@xyflow/react'
import type { Node, NodeProps } from '@xyflow/react'
import { formatDuration } from '../lib/format'
import { nodeStatus, sumUsage } from '../lib/runModel'
import type { NodeModel } from '../lib/runModel'
import { StatusBadge } from './StatusBadge'

export interface NodeCardData extends Record<string, unknown> {
  node: NodeModel
  stuck: boolean
  now: number
  selected: boolean
}

export type NodeCardType = Node<NodeCardData, 'agent'>

export function NodeCard({ data }: NodeProps<NodeCardType>) {
  const { node, stuck, now, selected } = data
  const status = stuck ? 'stuck' : nodeStatus(node)
  const last = node.executions[node.executions.length - 1]
  const elapsed = !last
    ? null
    : last.status === 'running'
      ? formatDuration(now - last.startedAt)
      : last.durationMs !== undefined
        ? formatDuration(last.durationMs)
        : null
  const tokens = sumUsage(node)
  const toolCount = node.executions.reduce((n, e) => n + e.tools.length, 0)

  return (
    <div className={`node-card node-card--${status}${selected ? ' node-card--selected' : ''}`}>
      <Handle type="target" position={Position.Left} />
      <div className="node-card__header">
        <span className="node-card__title" title={node.id}>
          {node.id}
        </span>
        <StatusBadge status={status} />
      </div>
      <p className="node-card__sub">
        {node.entry && <span className="chip">entry</span>}
        {node.type !== 'agent' && <span className="chip">{node.type}</span>}
        {node.executions.length > 1 && <span className="chip">×{node.executions.length}</span>}
        <span className="node-card__model" title={node.model ?? undefined}>
          {node.model ?? ''}
        </span>
      </p>
      <dl className="node-card__meta">
        <div>
          <dt>Time</dt>
          <dd>{elapsed ?? '—'}</dd>
        </div>
        <div>
          <dt>Tokens</dt>
          <dd>{tokens || '—'}</dd>
        </div>
        <div>
          <dt>Tools</dt>
          <dd>{toolCount || '—'}</dd>
        </div>
      </dl>
      <Handle type="source" position={Position.Right} />
    </div>
  )
}
