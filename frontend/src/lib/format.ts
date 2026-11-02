export function formatDuration(ms: number): string {
  if (ms < 1000) return `${Math.round(ms)}ms`
  const s = ms / 1000
  if (s < 60) return `${s.toFixed(1)}s`
  return `${Math.floor(s / 60)}m ${Math.round(s % 60)}s`
}

export function formatTime(tsSeconds: number): string {
  return new Date(tsSeconds * 1000).toLocaleTimeString([], { hour12: false })
}

export function formatDateTime(tsSeconds: number): string {
  return new Date(tsSeconds * 1000).toLocaleString([], { hour12: false })
}

export function formatJson(value: unknown): string {
  return typeof value === 'string' ? value : JSON.stringify(value, null, 2)
}
