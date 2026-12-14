import { useCallback, useEffect, useRef, useState } from 'react'
import { addFaceFrame, classifyFaceFrame, emptyFaceCounts, FACE_ANALYSIS, summarizeFaceCounts } from '../faceMetrics'

const UNAVAILABLE = 'Experimental camera analysis is unavailable. You can keep answering as usual.'

function closeLandmarker(landmarker) {
  try {
    landmarker?.close()
  } catch {
    // The browser may already have released the camera analysis runtime.
  }
}

export default function useFaceAnalysis({ interviewId, active, questionId, stream }) {
  const [optedInFor, setOptedInFor] = useState(null)
  const [failedFor, setFailedFor] = useState(null)
  const videoRef = useRef(null)
  const landmarkerRef = useRef(null)
  const questionRef = useRef(null)
  const enabled = interviewId != null && optedInFor === interviewId

  const setEnabled = (value) => {
    setOptedInFor(value ? interviewId : null)
    setFailedFor(null)
  }

  const fail = useCallback(() => {
    questionRef.current = null
    setFailedFor(interviewId)
    setOptedInFor(null)
  }, [interviewId])

  useEffect(() => {
    if (!enabled || !active || !stream) return undefined
    let closed = false
    async function load() {
      try {
        const { loadFaceLandmarker } = await import('../loadFaceLandmarker')
        if (closed) return
        const landmarker = await loadFaceLandmarker()
        if (closed) closeLandmarker(landmarker)
        else landmarkerRef.current = landmarker
      } catch {
        if (!closed) fail()
      }
    }

    load()
    return () => {
      closed = true
      closeLandmarker(landmarkerRef.current)
      landmarkerRef.current = null
    }
  }, [active, enabled, fail, stream])

  useEffect(() => {
    if (!enabled || !active || !stream || questionId == null) return undefined
    const question = { id: questionId, counts: emptyFaceCounts() }
    questionRef.current = question
    let lastTime = null

    const timer = window.setInterval(() => {
      const video = videoRef.current
      const landmarker = landmarkerRef.current
      if (document.hidden || !landmarker || !video?.videoWidth || video.readyState < HTMLMediaElement.HAVE_CURRENT_DATA) return
      if (video.currentTime === lastTime) return
      if (question.counts.analysed >= FACE_ANALYSIS.maxFrames) {
        window.clearInterval(timer)
        return
      }
      try {
        lastTime = video.currentTime
        // The preview is mirrored by CSS only. MediaPipe receives the original video pixels.
        const frame = classifyFaceFrame(landmarker.detectForVideo(video, performance.now()))
        addFaceFrame(question.counts, frame)
      } catch {
        window.clearInterval(timer)
        fail()
      }
    }, FACE_ANALYSIS.intervalMs)

    return () => {
      window.clearInterval(timer)
      if (questionRef.current === question) questionRef.current = null
    }
  }, [active, enabled, fail, questionId, stream])

  function metricsForAnswer(id) {
    const question = questionRef.current
    return enabled && question?.id === id ? summarizeFaceCounts(question.counts) : null
  }

  return { enabled, setEnabled, videoRef, metricsForAnswer, error: failedFor === interviewId ? UNAVAILABLE : '' }
}
