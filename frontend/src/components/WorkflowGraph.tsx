import { useMemo, useState } from 'react'
import { Background, Controls, MarkerType, ReactFlow } from '@xyflow/react'
import type { Edge as FlowEdge } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { layoutNodes } from '../lib/layout'
import { isStuck, runEdges } from '../lib/runModel'
import type { RunModel } from '../lib/runModel'
import { NodeCard } from './NodeCard'
import type { NodeCardType } from './NodeCard'

const nodeTypes = { agent: NodeCard }

interface Props {
  run: RunModel
  now: number
  stuckMs: number
  selectedId: string | null
  onSelect: (id: string | null) => void
}

export function WorkflowGraph({ run, now, stuckMs, selectedId, onSelect }: Props) {
  const ids = Object.keys(run.nodes)
  const edges = useMemo(() => runEdges(run), [run])

  // Positions only change when nodes or edges do, not on every event or clock tick.
  const layoutKey = `${ids.join('|')}#${edges.map((e) => `${e.source}>${e.target}`).join('|')}`
  const [layout, setLayout] = useState(() => ({ key: layoutKey, positions: layoutNodes(ids, edges) }))
  let positions = layout.positions
  if (layout.key !== layoutKey) {
    positions = layoutNodes(ids, edges)
    setLayout({ key: layoutKey, positions })
  }

  const nodes: NodeCardType[] = ids.map((id) => ({
    id,
    type: 'agent',
    position: positions[id],
    data: { node: run.nodes[id], stuck: isStuck(run.nodes[id], now, stuckMs), now, selected: id === selectedId },
  }))

  const flowEdges: FlowEdge[] = edges.map((e) => ({
    id: e.id,
    source: e.source,
    target: e.target,
    animated: e.active,
    label: e.condition ? `if ${e.condition.name}` : e.count > 1 ? `×${e.count}` : undefined,
    className: [e.condition ? 'edge--conditional' : '', e.taken ? 'edge--taken' : ''].join(' ').trim(),
    markerEnd: { type: MarkerType.ArrowClosed },
  }))

  return (
    <div className="graph">
      <ReactFlow
        key={run.runId}
        nodes={nodes}
        edges={flowEdges}
        nodeTypes={nodeTypes}
        nodesDraggable={false}
        nodesConnectable={false}
        onNodeClick={(_, node) => onSelect(node.id)}
        onPaneClick={() => onSelect(null)}
        fitView
        fitViewOptions={{ padding: 0.25, maxZoom: 1 }}
        proOptions={{ hideAttribution: true }}
      >
        <Background />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  )
}
