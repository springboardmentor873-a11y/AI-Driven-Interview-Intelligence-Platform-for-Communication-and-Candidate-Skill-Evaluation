const POLL_INTERVAL_MS = 2_000
const POLL_TIMEOUT_MS = 120_000
const REQUEST_TIMEOUT_MS = 90_000

export function canViewAssessment(session) {
  if (session?.status === 'assessed') return true
  return (session?.status === 'completed' || session?.status === 'abandoned') && session.answered_count > 0
}

function pause(signal) {
  return new Promise((resolve, reject) => {
    signal.throwIfAborted()
    const timer = setTimeout(() => {
      signal.removeEventListener('abort', cancel)
      resolve()
    }, POLL_INTERVAL_MS)

    function cancel() {
      clearTimeout(timer)
      reject(signal.reason)
    }

    signal.addEventListener('abort', cancel, { once: true })
  })
}

export async function loadAssessment(api, id, { existingOnly, retry, signal, wait = pause }) {
  const base = `/interviews/${id}`
  const options = { signal, timeout: REQUEST_TIMEOUT_MS }
  const read = async () => (await api.get(`${base}/assessment/`, options)).data
  const start = async () => (await api.post(`${base}/assess/`, null, options)).data

  let report
  if (retry && !existingOnly) {
    report = await start()
  } else {
    try {
      report = await read()
    } catch (err) {
      if (existingOnly || err.response?.status !== 404) throw err
      report = await start()
    }
  }

  const deadline = Date.now() + POLL_TIMEOUT_MS
  while (report.status === 'pending' && Date.now() < deadline) {
    await wait(signal)
    report = await read()
  }
  if (report.status === 'ready') return report
  throw new Error(report.status === 'pending'
    ? 'This assessment is taking longer than expected. Please try again.'
    : 'We could not finish the assessment. Please try again.')
}
