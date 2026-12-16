// Server-sent events over fetch, sending the session cookie and the request header.
import { CSRF_HEADERS } from '../api'

export async function streamJob(jobId, onProgress, { signal } = {}) {
  const base = import.meta.env.VITE_API_URL || ''
  const res = await fetch(`${base}/api/jobs/${jobId}/events`, {
    headers: CSRF_HEADERS, credentials: 'include', signal,
  })
  if (!res.ok || !res.body) throw new Error(`Status stream unavailable (${res.status})`)
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buf = ''
  let last = null
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buf += decoder.decode(value, { stream: true })
    const events = buf.split('\n\n')
    buf = events.pop()
    for (const ev of events) {
      const dataLine = ev.split('\n').find((l) => l.startsWith('data: '))
      if (!dataLine) continue
      last = JSON.parse(dataLine.slice(6))
      onProgress(last)
    }
  }
  return last
}
