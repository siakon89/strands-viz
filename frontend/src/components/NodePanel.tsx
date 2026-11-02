import { useState } from 'react'
import type { ReactNode } from 'react'
import { formatDuration, formatJson } from '../lib/format'
import { downstream, isStuck, nodeStatus, upstream } from '../lib/runModel'
import type { Execution, RunEdge, RunModel, ToolCall } from '../lib/runModel'
import { StatusBadge } from './StatusBadge'

interface Props {
  run: RunModel
  nodeId: string
  now: number
  stuckMs: number
  onSelectNode: (id: string) => void
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="panel-section">
      <h3>{title}</h3>
      {children}
    </section>
  )
}

function CodeBlock({ text }: { text: string }) {
  return <pre className="code">{text}</pre>
}

function Dependencies({ title, edges, side, onSelect }: { title: string; edges: RunEdge[]; side: 'source' | 'target'; onSelect: (id: string) => void }) {
  return (
    <Section title={title}>
      {edges.length === 0 ? (
        <p className="muted">None{side === 'source' ? ' (entry point or no handoff yet)' : ''}</p>
      ) : (
        <ul className="deps">
          {edges.map((e) => (
            <li key={e.id}>
              <button className="link" onClick={() => onSelect(e[side])}>
                {e[side]}
              </button>
              {e.dynamic && <span className="chip">handoff ×{e.count}</span>}
              {e.condition && (
                <details>
                  <summary>
                    condition <code>{e.condition.name}</code>
                  </summary>
                  {e.condition.doc && <p>{e.condition.doc}</p>}
                  {e.condition.source && <CodeBlock text={e.condition.source} />}
                  <p className="muted">Edge conditions are code, so the rule is shown as written.</p>
                </details>
              )}
              {e.messages.length > 0 && (
                <details>
                  <summary>handoff message{e.messages.length > 1 ? 's' : ''}</summary>
                  {e.messages.map((m, i) => (
                    <p key={i}>{m}</p>
                  ))}
                </details>
              )}
            </li>
          ))}
        </ul>
      )}
    </Section>
  )
}

function Tool({ tool }: { tool: ToolCall }) {
  const failed = tool.status !== 'running' && tool.status !== 'success'
  return (
    <li className={`tool${failed ? ' tool--failed' : ''}`}>
      <details>
        <summary>
          <code>{tool.name}</code> <span className="muted">{tool.status}</span>
          {tool.durationS != null && <span className="muted"> · {formatDuration(tool.durationS * 1000)}</span>}
        </summary>
        <p className="muted">Arguments</p>
        <CodeBlock text={formatJson(tool.input)} />
        {tool.error && (
          <>
            <p className="muted">Error</p>
            <CodeBlock text={tool.error} />
          </>
        )}
      </details>
    </li>
  )
}

function ExecutionView({ exec, now }: { exec: Execution; now: number }) {
  const duration = exec.status === 'running' ? now - exec.startedAt : exec.durationMs
  return (
    <>
      <dl className="facts">
        <div>
          <dt>Duration</dt>
          <dd>{duration !== undefined ? formatDuration(duration) : '—'}</dd>
        </div>
        <div>
          <dt>Input tokens</dt>
          <dd>{exec.usage?.inputTokens ?? '—'}</dd>
        </div>
        <div>
          <dt>Output tokens</dt>
          <dd>{exec.usage?.outputTokens ?? '—'}</dd>
        </div>
      </dl>
      {(exec.error || exec.modelErrors.length > 0) && (
        <Section title="Error">
          {exec.error && <CodeBlock text={exec.error} />}
          {exec.modelErrors
            .filter((m) => m !== exec.error)
            .map((m, i) => (
              <CodeBlock key={i} text={m} />
            ))}
        </Section>
      )}
      <Section title={`Tool calls (${exec.tools.length})`}>
        {exec.tools.length === 0 ? (
          <p className="muted">No tool calls.</p>
        ) : (
          <ul className="tools">
            {exec.tools.map((t, i) => (
              <Tool key={t.id ?? i} tool={t} />
            ))}
          </ul>
        )}
      </Section>
      <Section title="Input">{exec.input ? <CodeBlock text={exec.input} /> : <p className="muted">Not recorded.</p>}</Section>
      <Section title="Output">
        {exec.output ? (
          <CodeBlock text={exec.output} />
        ) : (
          <p className="muted">
            {exec.status === 'running' ? 'Not finished yet.' : 'Empty. A Swarm agent that hands off ends without text; see the handoff message.'}
          </p>
        )}
      </Section>
    </>
  )
}

export function NodePanel({ run, nodeId, now, stuckMs, onSelectNode }: Props) {
  const node = run.nodes[nodeId]
  const [chosen, setChosen] = useState<number | null>(null)
  if (!node) return <p className="muted">Node not found.</p>

  const status = isStuck(node, now, stuckMs) ? 'stuck' : nodeStatus(node)
  const index = Math.min(chosen ?? node.executions.length - 1, node.executions.length - 1)
  const exec = node.executions[index]

  return (
    <div className="node-panel">
      <div className="node-panel__title">
        <h2>{node.id}</h2>
        <StatusBadge status={status} />
      </div>
      <dl className="facts">
        <div>
          <dt>Type</dt>
          <dd>{node.type}</dd>
        </div>
        <div>
          <dt>Model</dt>
          <dd>{node.model ?? '—'}</dd>
        </div>
        <div>
          <dt>Entry point</dt>
          <dd>{node.entry ? 'yes' : 'no'}</dd>
        </div>
      </dl>

      <Dependencies title="Upstream" edges={upstream(run, nodeId)} side="source" onSelect={onSelectNode} />
      <Dependencies title="Downstream" edges={downstream(run, nodeId)} side="target" onSelect={onSelectNode} />

      {node.executions.length > 1 && (
        <div className="executions" role="tablist" aria-label="Executions">
          {node.executions.map((e, i) => (
            <button
              key={i}
              role="tab"
              aria-selected={i === index}
              className={`tab${i === index ? ' tab--active' : ''}`}
              onClick={() => setChosen(i)}
            >
              Run {i + 1} <StatusBadge status={e.status} />
            </button>
          ))}
        </div>
      )}
      {exec ? <ExecutionView exec={exec} now={now} /> : <p className="muted">This node has not run yet.</p>}
    </div>
  )
}
