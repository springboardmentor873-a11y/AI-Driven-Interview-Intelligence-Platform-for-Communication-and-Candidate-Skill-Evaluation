import { useEffect, useState } from 'react'
import api from '../api/client'
import { loadAssessment } from '../api/assessment'
import { errorText } from '../api/errors'

function assessmentError(err) {
  if (!err.response && !err.request) return err.message
  if (err.response?.status === 404) return 'We could not find an assessment for this interview.'
  if (err.response?.status === 503) return 'We could not finish the assessment. Please try again.'
  return errorText(err, 'We could not load your assessment.')
}

export default function useAssessment(id, { existingOnly = false } = {}) {
  const [retryRequest, setRetryRequest] = useState(null)
  const [result, setResult] = useState(null)
  const attempt = retryRequest?.id === id ? retryRequest.attempt : 0

  useEffect(() => {
    if (id == null) return undefined
    const controller = new AbortController()
    loadAssessment(api, id, { existingOnly, retry: attempt > 0, signal: controller.signal })
      .then((report) => {
        if (!controller.signal.aborted) setResult({ id, attempt, report })
      })
      .catch((err) => {
        if (!controller.signal.aborted) setResult({ id, attempt, error: assessmentError(err) })
      })
    return () => controller.abort()
  }, [attempt, existingOnly, id])

  const current = result?.id === id && result?.attempt === attempt ? result : null
  return {
    report: current?.report,
    error: current?.error,
    loading: id != null && current == null,
    retry: () => setRetryRequest({ id, attempt: attempt + 1 }),
  }
}
