import { useEffect, useState } from 'react'
import { EventLog } from './components/EventLog'
import { NodePanel } from './components/NodePanel'
import { RunHeader } from './components/RunHeader'
import { RunList } from './components/RunList'
import { WorkflowGraph } from './components/WorkflowGraph'
import { useHashRoute } from './hooks/useHashRoute'
import { useNow } from './hooks/useNow'
import { useRun } from './hooks/useRun'
import { useRuns } from './hooks/useRuns'

// A running node with no events for this long is flagged as possibly stuck.
const STUCK_MS = 30_000

export default function App() {
  const { runs, error } = useRuns()
  const [runId, selectRun] = useHashRoute()
  const { run, connected } = useRun(runId)
  // The selected node belongs to the run it was picked in; another run has other nodes.
  const [selection, setSelection] = useState<{ runId: string | null; nodeId: string | null }>({ runId: null, nodeId: null })
  const nodeId = selection.runId === runId ? selection.nodeId : null
  const [tab, setTab] = useState<'node' | 'events'>('events')
  const now = useNow(run?.status === 'running')

  // Open the newest run when nothing is selected.
  useEffect(() => {
    if (!runId && runs && runs.length > 0) selectRun(runs[0].run_id)
  }, [runId, runs, selectRun])

  const pickNode = (id: string | null) => {
    setSelection({ runId, nodeId: id })
    if (id) setTab('node')
  }
  const showNode = tab === 'node' && nodeId && run

  return (
    <div className="app">
      <aside className="app__sidebar">
        <RunList runs={runs} error={error} selectedId={runId} onSelect={selectRun} />
      </aside>
      <main className="app__main">
        {run ? (
          <>
            <RunHeader run={run} now={now} stuckMs={STUCK_MS} connected={connected} />
            <WorkflowGraph run={run} now={now} stuckMs={STUCK_MS} selectedId={nodeId} onSelect={pickNode} />
          </>
        ) : (
          <p className="empty muted">Select a run.</p>
        )}
      </main>
      <aside className="app__panel">
        <div className="tabs" role="tablist">
          <button role="tab" aria-selected={tab === 'node'} className={`tab${tab === 'node' ? ' tab--active' : ''}`} onClick={() => setTab('node')}>
            Node
          </button>
          <button role="tab" aria-selected={tab === 'events'} className={`tab${tab === 'events' ? ' tab--active' : ''}`} onClick={() => setTab('events')}>
            Events{run ? ` (${run.events.length})` : ''}
          </button>
        </div>
        <div className="app__panel-body">
          {showNode ? (
            <NodePanel key={nodeId} run={run} nodeId={nodeId} now={now} stuckMs={STUCK_MS} onSelectNode={pickNode} />
          ) : tab === 'node' ? (
            <p className="muted">Click a node in the graph to see its details.</p>
          ) : (
            <EventLog events={run?.events ?? []} />
          )}
        </div>
      </aside>
    </div>
  )
}
