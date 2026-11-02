import { useEffect, useState } from 'react'
import { listRuns } from '../lib/api'
import type { RunSummary } from '../lib/events'

/** The run list, refreshed every few seconds so new runs appear on their own. */
export function useRuns(intervalMs = 3000) {
  const [runs, setRuns] = useState<RunSummary[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    const load = () =>
      listRuns(controller.signal)
        .then((r) => {
          setRuns(r)
          setError(null)
        })
        .catch((err: Error) => {
          if (!controller.signal.aborted) setError(err.message)
        })
    load()
    const id = setInterval(load, intervalMs)
    return () => {
      controller.abort()
      clearInterval(id)
    }
  }, [intervalMs])

  return { runs, error }
}
