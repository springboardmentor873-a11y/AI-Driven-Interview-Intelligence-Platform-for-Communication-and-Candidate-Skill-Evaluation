import { useCallback, useEffect, useRef, useState } from 'react'
import { countWords } from '../speechCounters'

const SpeechRecognitionClass =
  typeof window !== 'undefined' ? window.SpeechRecognition || window.webkitSpeechRecognition : null

export const SPEECH_RECOGNITION_SUPPORTED = Boolean(SpeechRecognitionClass)

const ERROR_MESSAGES = {
  'not-allowed': 'Microphone access was blocked, so we cannot listen. You can still type your answer.',
  'no-speech': 'We could not hear anything. Check your microphone, or keep typing.',
  'audio-capture': 'No microphone was found. You can still type your answer.',
  network: 'The speech service could not be reached. You can still type your answer.',
}

// Speech-to-text for ONE question. When `autoStart` is true (speech recognition is
// supported and the camera/microphone are already allowed) it starts listening by
// itself as soon as the question appears. Either way, the candidate can pause or
// resume it afterwards with the mic button. While it is on, it restarts itself if the
// browser stops it (silence, internal limits) and calls onResult(text) with the
// growing transcript (final + interim) every time it changes. Always stops for good
// when the component using it unmounts (the question ended, or the candidate left
// the page).
export default function useSpeechRecognition({ onResult, autoStart = false }) {
  const [listening, setListening] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')
  const recognitionRef = useRef(null)
  const finalTextRef = useRef('')
  const shouldRunRef = useRef(false)
  const questionShownAtRef = useRef(null)
  const speechSignalsRef = useRef({ first: null, last: null, confidenceSum: 0, confidenceCount: 0 })

  useEffect(() => {
    questionShownAtRef.current ??= performance.now()
  }, [])

  const getSpeechSignals = useCallback(() => {
    const { first, last, confidenceSum, confidenceCount } = speechSignalsRef.current
    if (first === null) return {}
    const signals = {
      first_word_delay_seconds: (first - questionShownAtRef.current) / 1000,
      speaking_seconds: (last - first) / 1000,
    }
    if (confidenceCount) signals.recognition_confidence = confidenceSum / confidenceCount
    return signals
  }, [])

  const startRecognition = useCallback(() => {
    if (!SPEECH_RECOGNITION_SUPPORTED) return
    const recognition = new SpeechRecognitionClass()
    recognition.continuous = true
    recognition.interimResults = true
    recognition.lang = 'en-IN'
    const longestResult = new Map()

    // All state updates happen inside these event callbacks (asynchronous, fired by
    // the browser) rather than right after calling start() - start() only asks the
    // browser to begin, it does not mean listening has begun yet.
    recognition.onstart = () => {
      if (recognitionRef.current !== recognition) return
      longestResult.clear()
      setListening(true)
      setErrorMessage('')
    }
    recognition.onresult = (event) => {
      if (recognitionRef.current !== recognition) return
      const signals = speechSignalsRef.current
      const now = performance.now()
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const result = event.results[i]
        const { transcript, confidence } = result[0]
        const wordCount = countWords(transcript)
        // An interim result can be repeated or finalized with the same words.
        if (wordCount > (longestResult.get(i) || 0)) {
          longestResult.set(i, wordCount)
          signals.first ??= now
          signals.last = now
        }
        if (result.isFinal) {
          finalTextRef.current += transcript
          if (wordCount && Number.isFinite(confidence) && confidence >= 0 && confidence <= 1) {
            signals.confidenceSum += confidence
            signals.confidenceCount++
          }
        }
      }
      let interim = ''
      for (let i = event.results.length - 1; i >= 0 && !event.results[i].isFinal; i--) {
        interim = event.results[i][0].transcript + interim
      }
      onResult(`${finalTextRef.current}${interim}`)
    }
    recognition.onerror = (event) => {
      if (recognitionRef.current !== recognition) return
      // 'aborted' is what the browser reports when WE stop it on purpose (pause,
      // moving to the next question, pausing to restart) - not a real problem.
      if (event.error === 'aborted') return
      setErrorMessage(ERROR_MESSAGES[event.error] || 'Listening stopped unexpectedly. You can still type your answer.')
    }
    recognition.onend = () => {
      if (recognitionRef.current !== recognition) return
      setListening(false)
      // The browser stops listening after a while (silence, internal time limits).
      // Restart automatically unless the candidate paused it.
      if (shouldRunRef.current) {
        try {
          recognition.start()
        } catch {
          // a stray double-start; leave it stopped rather than loop forever
        }
      }
    }

    try {
      recognition.start()
    } catch {
      setErrorMessage('We could not start listening. You can still type your answer.')
      return
    }
    recognitionRef.current = recognition
  }, [onResult])

  // Turned on and off by the mic button (pause/resume), and also by auto-start below.
  const start = useCallback(() => {
    shouldRunRef.current = true
    startRecognition()
  }, [startRecognition])

  const stop = useCallback(() => {
    shouldRunRef.current = false
    recognitionRef.current?.stop()
  }, [])

  const toggle = useCallback(() => {
    if (shouldRunRef.current) stop()
    else start()
  }, [start, stop])

  // Lets the editable answer box become the new baseline, so speech recognised
  // after a manual edit appends onto what the candidate typed instead of replacing it.
  const setBaseText = useCallback((text) => {
    finalTextRef.current = text
  }, [])

  // Start listening by itself, once, when the question appears - but only if speech
  // recognition is supported and the camera/microphone are already allowed (autoStart).
  // Deferred with setTimeout so that React StrictMode's dev-only double-invoke of
  // effects (mount -> cleanup -> mount) cancels the first, never-fired attempt via
  // clearTimeout instead of leaving two recognisers running at once.
  useEffect(() => {
    if (!autoStart || !SPEECH_RECOGNITION_SUPPORTED) return undefined
    shouldRunRef.current = true
    const timer = setTimeout(startRecognition, 0)
    return () => {
      clearTimeout(timer)
      shouldRunRef.current = false
      recognitionRef.current?.stop()
      recognitionRef.current = null
    }
  }, [autoStart, startRecognition])

  // Stop for good when this component unmounts (the question ended, or the candidate
  // left the page) - covers a manual start too, not just the automatic one above.
  useEffect(() => () => {
    shouldRunRef.current = false
    recognitionRef.current?.stop()
    recognitionRef.current = null
  }, [])

  return {
    listening, errorMessage, getSpeechSignals, start, stop, toggle, setBaseText,
    supported: SPEECH_RECOGNITION_SUPPORTED,
  }
}
