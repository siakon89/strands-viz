import { useEffect, useMemo, useState } from 'react'
import { streamRun } from '../lib/api'
import type { RunEvent } from '../lib/events'
import { applyEvents, emptyRun, markIncomplete } from '../lib/runModel'
import type { RunModel } from '../lib/runModel'

/** Replay a run, then follow it live. Replays arrive as a burst, so events are batched once per frame. */
export function useRun(runId: string | null) {
  // The model is stored with the run id it belongs to, so switching runs never shows the previous run's data.
  const [held, setHeld] = useState<{ runId: string; run: RunModel } | null>(null)
  const [connected, setConnected] = useState(true)
  const empty = useMemo(() => (runId ? emptyRun(runId) : null), [runId])

  useEffect(() => {
    if (!runId) return

    const update = (change: (run: RunModel) => RunModel) =>
      setHeld((h) => ({ runId, run: change(h && h.runId === runId ? h.run : emptyRun(runId)) }))

    let buffer: RunEvent[] = []
    let frame = 0
    const flush = () => {
      frame = 0
      const batch = buffer
      buffer = []
      if (batch.length) update((run) => applyEvents(run, batch))
    }

    const stream = streamRun(runId, {
      onEvent: (event) => {
        buffer.push(event)
        if (!frame) frame = requestAnimationFrame(flush)
      },
      onEnd: (reason) => {
        cancelAnimationFrame(frame)
        flush()
        if (reason === 'stale') update(markIncomplete)
      },
      onConnection: setConnected,
    })
    return () => {
      stream.close()
      cancelAnimationFrame(frame)
    }
  }, [runId])

  const run = held && held.runId === runId ? held.run : empty
  return { run, connected }
}
