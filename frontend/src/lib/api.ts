import type { RunEvent, RunSummary } from './events'

export async function listRuns(signal?: AbortSignal): Promise<RunSummary[]> {
  const res = await fetch('/api/runs', { signal })
  if (!res.ok) throw new Error(`GET /api/runs failed: ${res.status}`)
  return res.json()
}

export interface RunStream {
  close: () => void
}

/**
 * Replay a run and follow it live. EventSource reconnects by itself and resends Last-Event-ID,
 * so the server resumes after the last seq. The server's `end` message means: stop.
 */
export function streamRun(
  runId: string,
  handlers: {
    onEvent: (event: RunEvent) => void
    onEnd: (reason: 'finished' | 'stale') => void
    onConnection: (connected: boolean) => void
  },
): RunStream {
  const source = new EventSource(`/api/runs/${encodeURIComponent(runId)}/stream`)
  source.onopen = () => handlers.onConnection(true)
  source.onerror = () => handlers.onConnection(false)
  source.onmessage = (message) => handlers.onEvent(JSON.parse(message.data) as RunEvent)
  source.addEventListener('end', (message) => {
    source.close()
    handlers.onConnection(true)
    handlers.onEnd(JSON.parse((message as MessageEvent).data).reason)
  })
  return { close: () => source.close() }
}
