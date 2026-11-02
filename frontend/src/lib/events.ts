// Mirrors src/strands_viz/events.py (schema version 1). Keep in sync.

export interface Usage {
  inputTokens: number
  outputTokens: number
  totalTokens: number
}

export interface EdgeCondition {
  name: string
  doc: string | null
  source: string | null
}

export interface TopologyNode {
  id: string
  type: 'agent' | 'graph' | 'swarm'
  model: string | null
  entry: boolean
}

export interface TopologyEdge {
  source: string
  target: string
  condition: EdgeCondition | null
}

export interface Topology {
  nodes: TopologyNode[]
  edges: TopologyEdge[]
  dynamic_edges: boolean
}

interface Base {
  v: number
  run_id: string
  seq: number
  ts: number // unix seconds
}

export type RunEvent =
  | (Base & {
      type: 'run_started'
      pattern: 'graph' | 'swarm'
      orchestrator_id: string | null
      topology: Topology
      config: Record<string, number>
    })
  | (Base & { type: 'node_started'; node_id: string; input: string | null })
  | (Base & {
      type: 'tool_started'
      node_id: string
      tool_use_id: string | null
      tool_name: string
      input: unknown
    })
  | (Base & {
      type: 'tool_finished'
      node_id: string
      tool_use_id: string | null
      tool_name: string
      status: string
      duration_s: number | null
      error: string | null
    })
  | (Base & { type: 'model_finished'; node_id: string; stop_reason: string | null; error: string | null })
  | (Base & {
      type: 'node_finished'
      node_id: string
      status: string
      duration_ms?: number
      usage?: Usage
      output?: string | null
      error?: string | null
    })
  | (Base & { type: 'node_cancelled'; node_id: string; message: string })
  | (Base & { type: 'handoff'; from_node: string; to_node: string; message: string | null })
  | (Base & { type: 'run_finished'; status: string; duration_ms: number | null; usage: Usage })

export type RunStatus = 'running' | 'completed' | 'failed' | 'interrupted' | 'incomplete'

export interface RunSummary {
  run_id: string
  pattern: 'graph' | 'swarm' | null
  status: RunStatus
  started_at: number
  ended_at: number | null
  duration_ms: number | null
  node_count: number
  total_tokens: number | null
}
