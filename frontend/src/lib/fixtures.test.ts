// Contract test: run files written by the Python plugin (fixtures, regenerate with examples/ or tests/)
// must replay into the expected UI model. Catches schema drift between strands_viz/events.py and runModel.ts.
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import type { RunEvent } from './events'
import { applyEvents, emptyRun, nodeStatus, runEdges } from './runModel'

function replay(name: string) {
  const text = readFileSync(new URL(`./fixtures/${name}.jsonl`, import.meta.url), 'utf8')
  const events = text.trim().split('\n').map((line) => JSON.parse(line) as RunEvent)
  return applyEvents(emptyRun('fixture'), events)
}

describe('fixtures written by the Python plugin', () => {
  it('graph with a tool and a conditional edge', () => {
    const run = replay('graph-tool')
    expect(run).toMatchObject({ status: 'completed', pattern: 'graph', dynamicTopology: false })
    expect(Object.values(run.nodes).map(nodeStatus)).toEqual(['completed', 'completed', 'completed'])
    const [tool] = run.nodes.research.executions[0].tools
    expect(tool).toMatchObject({ name: 'lookup', status: 'success', input: { topic: 'owls' } })
    const conditional = runEdges(run).find((e) => e.source === 'research')
    expect(conditional?.condition?.name).toBe('cond')
    expect(conditional?.taken).toBe(true)
    expect(run.nodes.write.executions[0].input).toContain('Inputs from previous nodes')
  })

  it('graph with a failing node', () => {
    const run = replay('graph-failed')
    expect(run.status).toBe('failed')
    expect(nodeStatus(run.nodes.ok)).toBe('completed')
    expect(nodeStatus(run.nodes.boom)).toBe('failed')
    expect(run.nodes.boom.executions[0].error).toContain('model exploded')
  })

  it('swarm where agents hand off back and forth', () => {
    const run = replay('swarm-pingpong')
    expect(run).toMatchObject({ status: 'completed', pattern: 'swarm', dynamicTopology: true })
    expect(run.nodes.a.executions).toHaveLength(2)
    expect(run.nodes.b.executions).toHaveLength(1)
    expect(run.dynamicEdges.map((e) => `${e.source}>${e.target}`)).toEqual(['a>b', 'b>a'])
    expect(run.nodes.a.executions[1].output).toContain('final answer')
  })

  it('real Bedrock swarm', () => {
    const run = replay('swarm-bedrock')
    expect(run.status).toBe('completed')
    expect(run.nodes.researcher.model).toContain('anthropic')
    expect(run.nodes.researcher.executions[0].tools[0].name).toBe('handoff_to_agent')
    expect(run.dynamicEdges).toHaveLength(1)
    expect(run.usage?.totalTokens).toBeGreaterThan(0)
  })
})
