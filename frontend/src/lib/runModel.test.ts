import { describe, expect, it } from 'vitest'
import type { RunEvent, Topology } from './events'
import { applyEvents, emptyRun, isStuck, markIncomplete, nodeStatus, runEdges, upstream } from './runModel'

let seq = 0
const T0 = 1_000 // seconds
const usage = { inputTokens: 1, outputTokens: 2, totalTokens: 3 }

function ev(partial: Record<string, unknown>, ts = T0): RunEvent {
  return { v: 1, run_id: 'r', seq: seq++, ts, ...partial } as unknown as RunEvent
}

const graphTopology: Topology = {
  nodes: [
    { id: 'a', type: 'agent', model: 'm', entry: true },
    { id: 'b', type: 'agent', model: 'm', entry: false },
  ],
  edges: [{ source: 'a', target: 'b', condition: { name: 'ok', doc: null, source: null } }],
  dynamic_edges: false,
}

const start = (topology: Topology, pattern = 'graph') =>
  ev({ type: 'run_started', pattern, orchestrator_id: null, topology, config: { node_timeout: 5 } })

describe('applyEvents', () => {
  it('builds nodes and edges from run_started', () => {
    seq = 0
    const run = applyEvents(emptyRun('r'), [start(graphTopology)])
    expect(run.status).toBe('running')
    expect(Object.keys(run.nodes)).toEqual(['a', 'b'])
    expect(nodeStatus(run.nodes.a)).toBe('pending')
    expect(run.staticEdges[0].condition?.name).toBe('ok')
  })

  it('tracks a node with a tool call through to completion', () => {
    seq = 0
    const run = applyEvents(emptyRun('r'), [
      start(graphTopology),
      ev({ type: 'node_started', node_id: 'a', input: 'hi' }, 1001),
      ev({ type: 'tool_started', node_id: 'a', tool_use_id: 't1', tool_name: 'lookup', input: { q: 1 } }, 1002),
      ev({ type: 'tool_finished', node_id: 'a', tool_use_id: 't1', tool_name: 'lookup', status: 'success', duration_s: 0.5, error: null }, 1003),
      ev({ type: 'node_finished', node_id: 'a', status: 'completed', duration_ms: 3000, usage, output: 'done', error: null }, 1004),
    ])
    const [exec] = run.nodes.a.executions
    expect(exec).toMatchObject({ status: 'completed', input: 'hi', output: 'done', durationMs: 3000 })
    expect(exec.tools).toEqual([
      expect.objectContaining({ name: 'lookup', status: 'success', durationS: 0.5, input: { q: 1 } }),
    ])
    expect(run.nodes.a.lastEventAt).toBe(1004 * 1000)
  })

  it('marks a failed node and a failed run', () => {
    seq = 0
    const run = applyEvents(emptyRun('r'), [
      start(graphTopology),
      ev({ type: 'node_started', node_id: 'b', input: null }),
      ev({ type: 'model_finished', node_id: 'b', stop_reason: null, error: 'RuntimeError: boom' }),
      ev({ type: 'node_finished', node_id: 'b', status: 'failed', error: 'RuntimeError: boom', output: null }),
      ev({ type: 'run_finished', status: 'failed', duration_ms: 9, usage }),
    ])
    expect(nodeStatus(run.nodes.b)).toBe('failed')
    expect(run.nodes.b.executions[0]).toMatchObject({ error: 'RuntimeError: boom', modelErrors: ['RuntimeError: boom'] })
    expect(run.status).toBe('failed')
  })

  it('records revisits as separate executions and grows dynamic edges from handoffs', () => {
    seq = 0
    const swarm: Topology = { nodes: graphTopology.nodes, edges: [], dynamic_edges: true }
    const run = applyEvents(emptyRun('r'), [
      start(swarm, 'swarm'),
      ev({ type: 'node_started', node_id: 'a', input: null }, 1001),
      ev({ type: 'node_finished', node_id: 'a', status: 'completed' }, 1002),
      ev({ type: 'handoff', from_node: 'a', to_node: 'b', message: 'go' }, 1002),
      ev({ type: 'node_started', node_id: 'b', input: null }, 1003),
      ev({ type: 'node_finished', node_id: 'b', status: 'completed' }, 1004),
      ev({ type: 'handoff', from_node: 'b', to_node: 'a', message: null }, 1004),
      ev({ type: 'node_started', node_id: 'a', input: null }, 1005),
    ])
    expect(run.nodes.a.executions).toHaveLength(2)
    expect(nodeStatus(run.nodes.a)).toBe('running')
    expect(run.dynamicEdges).toEqual([
      { source: 'a', target: 'b', count: 1, messages: ['go'] },
      { source: 'b', target: 'a', count: 1, messages: [] },
    ])
    const edges = runEdges(run)
    expect(edges.find((e) => e.id === 'h:b->a')).toMatchObject({ taken: true, active: true })
    expect(upstream(run, 'b').map((e) => e.source)).toEqual(['a'])
  })

  it('ignores events it has already seen (replay after reconnect)', () => {
    seq = 0
    const first = [start(graphTopology), ev({ type: 'node_started', node_id: 'a', input: null })]
    const once = applyEvents(emptyRun('r'), first)
    const twice = applyEvents(once, first)
    expect(twice).toBe(once)
    expect(twice.nodes.a.executions).toHaveLength(1)
  })

  it('does not mutate the previous state', () => {
    seq = 0
    const before = applyEvents(emptyRun('r'), [start(graphTopology), ev({ type: 'node_started', node_id: 'a', input: null })])
    applyEvents(before, [ev({ type: 'node_finished', node_id: 'a', status: 'completed' })])
    expect(nodeStatus(before.nodes.a)).toBe('running')
  })
})

describe('selectors', () => {
  it('flags a running node as stuck only after the threshold', () => {
    seq = 0
    const run = applyEvents(emptyRun('r'), [start(graphTopology), ev({ type: 'node_started', node_id: 'a', input: null })])
    expect(isStuck(run.nodes.a, T0 * 1000 + 29_000, 30_000)).toBe(false)
    expect(isStuck(run.nodes.a, T0 * 1000 + 31_000, 30_000)).toBe(true)
    expect(isStuck(run.nodes.b, T0 * 1000 + 99_000, 30_000)).toBe(false) // pending, not running
  })

  it('markIncomplete only changes a running run', () => {
    seq = 0
    const running = applyEvents(emptyRun('r'), [start(graphTopology)])
    expect(markIncomplete(running).status).toBe('incomplete')
    const done = applyEvents(running, [ev({ type: 'run_finished', status: 'completed', duration_ms: 1, usage })])
    expect(markIncomplete(done).status).toBe('completed')
  })
})
