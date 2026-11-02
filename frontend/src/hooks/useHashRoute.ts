import { useCallback, useEffect, useState } from 'react'

const PREFIX = '#/runs/'

const read = (): string | null =>
  window.location.hash.startsWith(PREFIX) ? decodeURIComponent(window.location.hash.slice(PREFIX.length)) : null

/** The selected run id lives in the URL hash, so a run can be linked and survives a reload. */
export function useHashRoute(): [string | null, (runId: string) => void] {
  const [runId, setRunId] = useState(read)
  useEffect(() => {
    const onChange = () => setRunId(read())
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])
  const select = useCallback((id: string) => {
    window.location.hash = `${PREFIX}${encodeURIComponent(id)}`
  }, [])
  return [runId, select]
}
