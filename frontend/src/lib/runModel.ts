import type { RunEvent, RunStatus, TopologyEdge, TopologyNode, Usage } from './events'

export type NodeStatus = 'pending' | 'running' | 'completed' | 'failed' | 'cancelled'

export interface ToolCall {
  id: string | null
  name: string
  input: unknown
  startedAt: number // ms epoch
  endedAt?: number
  status: 'running' | string
  durationS?: number | null
  error?: string | null
}

/** One run of a node. A node can execute more than once (Swarm handoffs back and forth, Graph cycles). */
export interface Execution {
  startedAt: number
  endedAt?: number
  status: NodeStatus
  input: string | null
  output: string | null
  error: string | null
  durationMs?: number
  usage?: Usage
  tools: ToolCall[]
  modelErrors: string[]
}

export interface NodeModel extends TopologyNode {
  executions: Execution[]
  lastEventAt?: number // ms epoch, any event for this node
}

export interface HandoffEdge {
  source: string
  target: string
  count: number
  messages: string[]
}

export interface RunModel {
  runId: string
  status: RunStatus | 'loading'
  pattern: 'graph' | 'swarm' | null
  config: Record<string, number>
  startedAt?: number
  endedAt?: number
  durationMs?: number | null
  usage?: Usage
  nodes: Record<string, NodeModel>
  staticEdges: TopologyEdge[]
  dynamicEdges: HandoffEdge[]
  dynamicTopology: boolean
  events: RunEvent[]
  lastSeq: number
  lastEventAt?: number
}

export function emptyRun(runId: string): RunModel {
  return {
    runId,
    status: 'loading',
    pattern: null,
    config: {},
    nodes: {},
    staticEdges: [],
    dynamicEdges: [],
    dynamicTopology: false,
    events: [],
    lastSeq: -1,
  }
}

const placeholder = (id: string): NodeModel => ({ id, type: 'agent', model: null, entry: false, executions: [] })

/** Apply a batch of events. Events at or below `lastSeq` (replays after a reconnect) are ignored. */
export function applyEvents(prev: RunModel, batch: RunEvent[]): RunModel {
  const fresh = batch.filter((e) => e.seq > prev.lastSeq)
  if (fresh.length === 0) return prev

  const next: RunModel = {
    ...prev,
    nodes: { ...prev.nodes },
    dynamicEdges: [...prev.dynamicEdges],
    events: prev.events.concat(fresh),
  }
  const cloned = new Set<string>()

  // Copy a node (and its executions) once per batch, then mutate the copy.
  const touch = (id: string): NodeModel => {
    if (!cloned.has(id)) {
      const node = next.nodes[id] ?? placeholder(id)
      next.nodes[id] = { ...node, executions: node.executions.map((e) => ({ ...e, tools: [...e.tools] })) }
      cloned.add(id)
    }
    return next.nodes[id]
  }
  const current = (node: NodeModel): Execution | undefined => node.executions[node.executions.length - 1]

  for (const event of fresh) {
    const at = event.ts * 1000
    next.lastSeq = event.seq
    next.lastEventAt = at

    switch (event.type) {
      case 'run_started':
        next.status = 'running'
        next.pattern = event.pattern
        next.config = event.config ?? {}
        next.startedAt = at
        next.dynamicTopology = event.topology.dynamic_edges
        next.staticEdges = event.topology.edges
        next.nodes = Object.fromEntries(event.topology.nodes.map((n) => [n.id, { ...n, executions: [] }]))
        cloned.clear()
        break

      case 'node_started': {
        const node = touch(event.node_id)
        node.executions.push({
          startedAt: at,
          status: 'running',
          input: event.input,
          output: null,
          error: null,
          tools: [],
          modelErrors: [],
        })
        node.lastEventAt = at
        break
      }

      case 'tool_started': {
        const node = touch(event.node_id)
        current(node)?.tools.push({
          id: event.tool_use_id,
          name: event.tool_name,
          input: event.input,
          startedAt: at,
          status: 'running',
        })
        node.lastEventAt = at
        break
      }

      case 'tool_finished': {
        const node = touch(event.node_id)
        const tool = current(node)?.tools.find(
          (t) => t.status === 'running' && (event.tool_use_id ? t.id === event.tool_use_id : t.name === event.tool_name),
        )
        if (tool) {
          tool.status = event.status
          tool.endedAt = at
          tool.durationS = event.duration_s
          tool.error = event.error
        }
        node.lastEventAt = at
        break
      }

      case 'model_finished': {
        const node = touch(event.node_id)
        if (event.error) current(node)?.modelErrors.push(event.error)
        node.lastEventAt = at
        break
      }

      case 'node_finished': {
        const node = touch(event.node_id)
        const exec = current(node)
        if (exec) {
          exec.status = event.status === 'completed' ? 'completed' : 'failed'
          exec.endedAt = at
          exec.durationMs = event.duration_ms
          exec.usage = event.usage
          exec.output = event.output ?? null
          exec.error = event.error ?? null
        }
        node.lastEventAt = at
        break
      }

      case 'node_cancelled': {
        const node = touch(event.node_id)
        const exec = current(node)
        if (exec) {
          exec.status = 'cancelled'
          exec.endedAt = at
          exec.error = event.message
        }
        node.lastEventAt = at
        break
      }

      case 'handoff': {
        const i = next.dynamicEdges.findIndex((e) => e.source === event.from_node && e.target === event.to_node)
        const edge = i >= 0 ? next.dynamicEdges[i] : { source: event.from_node, target: event.to_node, count: 0, messages: [] }
        next.dynamicEdges[i >= 0 ? i : next.dynamicEdges.length] = {
          ...edge,
          count: edge.count + 1,
          messages: event.message ? [...edge.messages, event.message] : edge.messages,
        }
        break
      }

      case 'run_finished':
        next.status = (event.status as RunStatus) ?? 'completed'
        next.endedAt = at
        next.durationMs = event.duration_ms
        next.usage = event.usage
        break
    }
  }
  return next
}

/** The stream ended without `run_finished`: the process probably died. */
export function markIncomplete(run: RunModel): RunModel {
  return run.status === 'running' ? { ...run, status: 'incomplete' } : run
}

// ---- selectors -------------------------------------------------------------

export function nodeStatus(node: NodeModel): NodeStatus {
  return node.executions[node.executions.length - 1]?.status ?? 'pending'
}

/** Running node with no event for `thresholdMs`. Derived from `now`, never stored. */
export function isStuck(node: NodeModel, now: number, thresholdMs: number): boolean {
  return nodeStatus(node) === 'running' && node.lastEventAt !== undefined && now - node.lastEventAt > thresholdMs
}

export interface RunEdge {
  id: string
  source: string
  target: string
  condition: TopologyEdge['condition']
  dynamic: boolean
  count: number // handoffs seen (dynamic edges)
  messages: string[]
  taken: boolean // target started after source finished
  active: boolean // taken and target still running
}

export function runEdges(run: RunModel): RunEdge[] {
  const taken = (source: string, target: string) => {
    const from = run.nodes[source]?.executions ?? []
    const to = run.nodes[target]?.executions ?? []
    return to.some((t) => from.some((f) => f.endedAt !== undefined && t.startedAt >= f.endedAt))
  }
  const make = (e: Omit<RunEdge, 'taken' | 'active' | 'id'>): RunEdge => {
    const isTaken = taken(e.source, e.target)
    const target = run.nodes[e.target]
    return {
      ...e,
      id: `${e.dynamic ? 'h' : 's'}:${e.source}->${e.target}`,
      taken: isTaken,
      active: isTaken && !!target && nodeStatus(target) === 'running',
    }
  }
  return [
    ...run.staticEdges.map((e) => make({ ...e, dynamic: false, count: 0, messages: [] })),
    ...run.dynamicEdges.map((e) => make({ ...e, condition: null, dynamic: true })),
  ]
}

export function upstream(run: RunModel, id: string): RunEdge[] {
  return runEdges(run).filter((e) => e.target === id)
}

export function downstream(run: RunModel, id: string): RunEdge[] {
  return runEdges(run).filter((e) => e.source === id)
}

export function sumUsage(node: NodeModel): number {
  return node.executions.reduce((sum, e) => sum + (e.usage?.totalTokens ?? 0), 0)
}
