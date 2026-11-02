import { graphlib, layout } from '@dagrejs/dagre'

export const NODE_WIDTH = 230
export const NODE_HEIGHT = 108

/** Left-to-right layered layout. Dagre copes with cycles (Swarm handoffs back and forth). Returns top-left positions. */
export function layoutNodes(
  ids: string[],
  edges: { source: string; target: string }[],
): Record<string, { x: number; y: number }> {
  const graph = new graphlib.Graph()
  graph.setGraph({ rankdir: 'LR', nodesep: 40, ranksep: 90, acyclicer: 'greedy' })
  graph.setDefaultEdgeLabel(() => ({}))
  for (const id of ids) graph.setNode(id, { width: NODE_WIDTH, height: NODE_HEIGHT })
  for (const { source, target } of edges) {
    if (source !== target && graph.hasNode(source) && graph.hasNode(target)) graph.setEdge(source, target)
  }
  layout(graph)
  return Object.fromEntries(
    ids.map((id) => {
      const { x, y } = graph.node(id)
      return [id, { x: x - NODE_WIDTH / 2, y: y - NODE_HEIGHT / 2 }]
    }),
  )
}
