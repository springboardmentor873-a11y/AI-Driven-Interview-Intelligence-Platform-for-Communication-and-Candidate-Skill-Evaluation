import { CameraSlash, Check, CloudArrowUp, Flag, Keyboard, Microphone, Play, SkipForward, SpeakerHigh, SpeakerSlash } from '@phosphor-icons/react'
import { AnimatePresence, motion, MotionConfig } from 'framer-motion'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, errorText } from '../api'
import { useAuth } from '../auth'
import { celebrateHit } from '../components/Brand'
import { Mark, OfflineBanner, setPendingReport } from '../components/Layout'
import { Quiver } from '../components/Target'
import { MorphLabel, RecordButton, Waveform } from '../components/RecordButton'
import { Magnetic, Ring, SPRING } from '../components/Motion'
import { ignoreKey, onShortcutsChange, shortcutsOn } from '../lib/shortcuts'
import { Alert, Skeleton, Switch, Tray, TYPE_LABEL } from '../components/ui'
import { AnswerRecorder, pickMime, resumeUploads, setDurableStorage, submitAnswer } from '../lib/recorder'
import { playSound, setSoundsEnabled, soundsEnabled } from '../lib/sounds'
import { SpeechCapture, countWords, speak, speechSupported } from '../lib/speech'
import { VisionMeter, loadFaceLandmarker } from '../lib/vision'
import Preflight from './Preflight'
import ZoneArt from '../components/ZoneArt'

const mmss = (s) => `${Math.floor(Math.max(0, s) / 60)}:${String(Math.max(0, s) % 60).padStart(2, '0')}`
const fade = { initial: { opacity: 0, y: 8 }, animate: { opacity: 1, y: 0 }, exit: { opacity: 0, y: -8 }, transition: { duration: 0.2 } }

export default function InterviewRoom() {
  const { id } = useParams()
  const nav = useNavigate()
  const { config } = useAuth()
  const flags = config?.flags || {}
  useEffect(() => { setDurableStorage(flags.resumable_upload !== false) }, [flags.resumable_upload])
  const [phase, setPhase] = useState('loading')
  const [session, setSession] = useState(null)
  const [error, setError] = useState('')
  const [question, setQuestion] = useState(null)
  const [progress, setProgress] = useState({ answered: 0, total: 0 })
  const [rec, setRec] = useState('idle') // idle | recording | saving
  const [caption, setCaption] = useState('')
  const [typing, setTyping] = useState(!speechSupported)
  const [typed, setTyped] = useState('')
  const [timeLeft, setTimeLeft] = useState(0)
  const [upload, setUpload] = useState({ pending: 0, failures: 0 })
  const [note, setNote] = useState('')
  const [opts, setOpts] = useState({ camera: true, saveVideo: false, tts: true, lang: 'en-IN' })
  const [resumeInfo, setResumeInfo] = useState(null)
  const [vision, setVision] = useState('off')
  const [notes, setNotes] = useState({})
  const [sounds, setSounds] = useState(soundsEnabled)
  const [confirmEnd, setConfirmEnd] = useState(false)
  const [stream, setStream] = useState(null)
  const elapsedRef = useRef(null)
  const remainRef = useRef(null)

  const streamRef = useRef(null)
  const videoRef = useRef(null)
  const meterRef = useRef(null)
  // Each question mounts a fresh preview element (the question slides in), so the camera stream and the
  // on-device vision meter are re-attached whenever a new <video> appears.
  const attachVideo = useCallback((el) => {
    videoRef.current = el
    if (!el) return
    if (streamRef.current && el.srcObject !== streamRef.current) el.srcObject = streamRef.current
    if (meterRef.current) meterRef.current.video = el
  }, [])
  const speechRef = useRef(null)
  const recorderRef = useRef(null)
  const answerRef = useRef(null)
  const startRef = useRef(0)
  const tickRef = useRef(null)
  const fullRec = useRef({ rec: null, chunks: [] })
  const finishRef = useRef(null)
  const finishAnswerRef = useRef(null)
  const savingRef = useRef(false)
  const typedRef = useRef('')
  typedRef.current = typed

  // ---------- load ----------
  useEffect(() => {
    let alive = true
    api.get(`/api/interviews/${id}`).then(({ data }) => {
      if (!alive) return
      if (data.report_status === 'ready' && !data.resume_answer && data.questions.every((q) => q.answered)) { nav(`/interviews/${id}/report`, { replace: true }); return }
      if (data.report_status === 'processing') { nav(`/interviews/${id}/report`, { replace: true }); return }
      setSession(data)
      setResumeInfo(data.resume_answer)
      let done = false
      try { done = sessionStorage.getItem('preflight-ok') === '1' } catch { /* private mode */ }
      setPhase(flags.preflight === false || done ? (data.consented ? 'ready' : 'consent') : 'preflight')
    }).catch((e) => { setError(errorText(e)); setPhase('error') })
    return () => { alive = false }
  }, [id, nav, flags.preflight])

  const report = useCallback((type, detail = '') => {
    api.post(`/api/interviews/${id}/integrity`, { type, question_id: answerRef.current?.question_id ?? null, detail }).catch(() => {})
  }, [id])

  // ---------- media ----------
  const openMedia = useCallback(async (camera) => {
    if (streamRef.current) return streamRef.current
    try {
      streamRef.current = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true },
        video: camera ? { width: 640, height: 480, facingMode: 'user' } : false,
      })
    } catch {
      streamRef.current = await navigator.mediaDevices.getUserMedia({ audio: true }).catch(() => null)
    }
    if (streamRef.current && videoRef.current) videoRef.current.srcObject = streamRef.current
    setStream(streamRef.current)
    return streamRef.current
  }, [])

  useEffect(() => () => {
    clearInterval(tickRef.current)
    meterRef.current?.stop()
    speechRef.current?.stop()
    window.speechSynthesis?.cancel()
    streamRef.current?.getTracks().forEach((t) => t.stop())
  }, [])

  useEffect(() => { if (videoRef.current && streamRef.current) videoRef.current.srcObject = streamRef.current })

  // Tab switches are recorded for information only; the candidate was told on the consent screen.
  useEffect(() => {
    if (phase !== 'question') return undefined
    const onVis = () => { if (document.visibilityState === 'hidden') report('tab_hidden') }
    document.addEventListener('visibilitychange', onVis)
    return () => document.removeEventListener('visibilitychange', onVis)
  }, [phase, report])

  // Heartbeat for the recruiter's live view (aggregate numbers only, no video)
  useEffect(() => {
    if (phase !== 'question') return undefined
    const t = setInterval(() => {
      const m = meterRef.current
      api.post(`/api/interviews/${id}/live`, {
        question_index: progress.answered + 1, question_text: (question?.text || '').slice(0, 160),
        eye_contact: m?.present ? m.eye / m.present : null, face_present: m?.last.face ?? null,
        words_so_far: countWords(caption),
      }).catch(() => {})
    }, 5000)
    return () => clearInterval(t)
  }, [phase, id, progress.answered, question, caption])

  // ---------- consent ----------
  const giveConsent = async () => {
    setError('')
    try {
      await api.post(`/api/interviews/${id}/consent`, { accepted: true, camera: opts.camera })
      setPhase('ready')
    } catch (e) { setError(errorText(e)) }
  }

  // ---------- question flow ----------
  const begin = async () => {
    setError('')
    try {
      const stream = await openMedia(opts.camera)
      if (!stream) setTyping(true)
      if (opts.camera && stream?.getVideoTracks().length) {
        setVision('loading')
        loadFaceLandmarker().then((lm) => {
          meterRef.current = new VisionMeter(lm, videoRef.current, { onSignal: report })
          meterRef.current.start(4)
          setVision('ready')
        }).catch(() => setVision('failed'))
      }
      if (opts.saveVideo && stream && window.MediaRecorder) {
        try {
          const r = new MediaRecorder(stream, { mimeType: pickMime('video') || undefined })
          r.ondataavailable = (e) => e.data.size && fullRec.current.chunks.push(e.data)
          r.start(2000)
          fullRec.current.rec = r
        } catch { /* recording is optional */ }
      }
      const { data } = await api.post(`/api/interviews/${id}/start`)
      setProgress({ answered: data.answered, total: data.total })
      if (!data.next_question) { finishRef.current?.(); return }
      setQuestion(data.next_question)
      setPhase('question')
      prepareQuestion(data.next_question)
    } catch (e) { setError(errorText(e)) }
  }

  const prepareQuestion = (q) => {
    setRec('idle'); setCaption(''); setTyped(''); setNote('')
    setTimeLeft(q.time_limit_sec)
    if (elapsedRef.current) elapsedRef.current.textContent = '0:00'
    if (remainRef.current) { remainRef.current.textContent = mmss(q.time_limit_sec); remainRef.current.dataset.urgent = '0' }
    if (opts.tts) speak(q.text, { lang: opts.lang })
  }

  const startAnswer = async () => {
    setError('')
    window.speechSynthesis?.cancel()
    try {
      const { data } = await api.post(`/api/interviews/${id}/questions/${question.id}/attempt`)
      answerRef.current = { id: data.answer_id, question_id: question.id }
      if (resumeInfo && resumeInfo.answer_id === data.answer_id) {
        const { uploader } = await resumeUploads(id, data.answer_id, setUpload)
        uploader.drain()
        setResumeInfo(null)
      }
      meterRef.current?.reset()
      startRef.current = performance.now()
      if (!typing && streamRef.current) {
        recorderRef.current = new AnswerRecorder({ sid: id, aid: data.answer_id, stream: streamRef.current, onChange: setUpload })
        await recorderRef.current.start()
        speechRef.current = new SpeechCapture({ lang: opts.lang, onUpdate: setCaption })
        speechRef.current.start(startRef.current)
      }
      setRec('recording')
      playSound('start')
      clearInterval(tickRef.current)
      let lastLeft = null
      // The elapsed timer and remaining time update through refs, not React state.
      tickRef.current = setInterval(() => {
        const el = Math.floor((performance.now() - startRef.current) / 1000)
        const left = question.time_limit_sec - el
        if (elapsedRef.current) elapsedRef.current.textContent = mmss(el)
        if (remainRef.current) {
          remainRef.current.textContent = `${mmss(left)} left`
          remainRef.current.dataset.urgent = left <= 15 ? '1' : '0'
        }
        if (left !== lastLeft) { lastLeft = left; if (left === 15 || left <= 0) setTimeLeft(left) }
        if (left <= 0) finishAnswerRef.current?.()
      }, 200)
    } catch (e) { setError(errorText(e)) }
  }

  const finishAnswer = async (skip = false) => {
    if (savingRef.current) return
    savingRef.current = true
    clearInterval(tickRef.current)
    setRec('saving')
    if (!skip) playSound('stop')
    const duration = Math.min(3600, (performance.now() - startRef.current) / 1000)
    const segments = speechRef.current?.stop() || []
    const manifest = (await recorderRef.current?.stop()) || {}
    try {
      if (!answerRef.current) {
        const { data } = await api.post(`/api/interviews/${id}/questions/${question.id}/attempt`)
        answerRef.current = { id: data.answer_id, question_id: question.id }
      }
      const visionSnap = meterRef.current && vision === 'ready' ? meterRef.current.snapshot() : { frames: 0 }
      const body = { manifest: skip ? {} : manifest, duration_sec: duration, vision: visionSnap,
        browser_segments: skip || typing ? [] : segments, typed_text: typing && !skip ? typedRef.current : null }
      const res = await submitAnswer(id, answerRef.current.id, body, recorderRef.current?.uploader)
      recorderRef.current = null
      answerRef.current = null
      setProgress({ answered: res.answered, total: res.total })
      if (!skip) { playSound('saved'); celebrateHit() }
      if (res.followup_added) setNote('The interviewer has one follow-up question on that answer.')
      if (res.next_question) { setQuestion(res.next_question); prepareQuestion(res.next_question) } else finishRef.current?.()
    } catch (e) {
      setError(errorText(e, 'Your answer is saved on this device but has not uploaded yet. Check your connection, then press Finish answer again.'))
      setRec('recording')
    } finally {
      savingRef.current = false
    }
  }
  finishAnswerRef.current = finishAnswer

  const finish = async () => {
    setPhase('finishing')
    clearInterval(tickRef.current)
    try {
      const fr = fullRec.current.rec
      if (fr && fr.state !== 'inactive') {
        const blob = await new Promise((res) => { fr.onstop = () => res(new Blob(fullRec.current.chunks, { type: 'video/webm' })); fr.stop() })
        const fd = new FormData(); fd.append('file', blob, `session_${id}.webm`)
        await api.post(`/api/interviews/${id}/recording`, fd).catch(() => {})
      }
      await api.post(`/api/interviews/${id}/complete`)
      streamRef.current?.getTracks().forEach((t) => t.stop())
      setPendingReport({ id: Number(id), title: session?.title })
      // One considered moment for a rare event: every answered question marks itself complete, then the report opens.
      setPhase('complete')
      setTimeout(() => nav(`/interviews/${id}/report`), window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ? 300 : 1600)
    } catch (e) { setError(errorText(e)); setPhase('question') }
  }
  finishRef.current = finish

  // Space starts and finishes an answer (a single-key shortcut, so it follows the Account setting).
  const [keys, setKeys] = useState(shortcutsOn)
  useEffect(() => onShortcutsChange(setKeys), [])
  const recKeyRef = useRef(null)
  recKeyRef.current = { phase, rec, typing, start: startAnswer, stop: () => finishAnswer(false) }
  useEffect(() => {
    const onKey = (e) => {
      const r = recKeyRef.current
      if (e.code !== 'Space' || ignoreKey(e) || r.phase !== 'question' || document.querySelector('[role=dialog]')) return
      if (e.target?.tagName === 'BUTTON') return
      e.preventDefault()
      if (r.rec === 'idle') r.start()
      else if (r.rec === 'recording') r.stop()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  // ---------- render ----------
  if (phase === 'loading') return <Shell><Skeleton className="mb-3 h-8 w-64" /><Skeleton className="h-40 w-full" /></Shell>
  if (phase === 'error') return <Shell><Alert>{error}</Alert><Link className="link mt-4 inline-block" to="/dashboard">Back to dashboard</Link></Shell>

  const practice = session?.mode === 'practice'
  const note_ = question ? notes[question.id] || '' : ''

  return (
    <MotionConfig reducedMotion="user">
      <Shell title={session?.title} sub={[TYPE_LABEL[session?.interview_type], session?.difficulty, practice ? 'practice' : null].filter(Boolean).join(' · ')}
        progress={phase === 'question' || phase === 'complete' ? { answered: progress.answered, total: progress.total, label: `Question ${Math.min(progress.answered + 1, progress.total)} of ${progress.total}`, done: phase === 'complete' } : null}
        recording={rec === 'recording'}>
        <AnimatePresence mode="wait">
          {phase === 'preflight' && (
            <motion.div key="pre" {...fade}>
              <Preflight onDone={(o) => { try { sessionStorage.setItem('preflight-ok', '1') } catch { /* ignore */ } setOpts((x) => ({ ...x, camera: o.camera })); setPhase(session?.consented ? 'ready' : 'consent') }} />
            </motion.div>
          )}

          {phase === 'consent' && (
            <motion.section key="consent" {...fade} className="grid gap-10 lg:grid-cols-[1fr_400px]">
              <div>
                <h1 className="text-4xl">Before we record</h1>
                <p className="mt-6 max-w-prose leading-relaxed text-muted">{session.consent_text}</p>
                <ul className="mt-6 space-y-3 text-sm">
                  <li className="flex gap-3"><Check size={16} className="mt-px shrink-0 text-accent" aria-hidden="true" />A person makes every decision</li>
                  <li className="flex gap-3"><Check size={16} className="mt-px shrink-0 text-accent" aria-hidden="true" />Every score shows its evidence</li>
                  <li className="flex gap-3"><Check size={16} className="mt-px shrink-0 text-accent" aria-hidden="true" />Tab switches are noted, never scored</li>
                </ul>
              </div>
              <div className="tile space-y-5 self-start p-6">
                <Switch checked={opts.camera} onChange={(v) => setOpts({ ...opts, camera: v })} label="Camera signals on this device" />
                <Switch checked={opts.saveVideo} onChange={(v) => setOpts({ ...opts, saveVideo: v })} label="Save a video to my account" />
                <Alert>{error}</Alert>
                <div className="flex flex-wrap gap-2 pt-2">
                  <Magnetic><button className="btn-primary px-6" onClick={giveConsent}>I agree, continue</button></Magnetic>
                  <Link to="/dashboard" className="btn-quiet">Leave</Link>
                </div>
              </div>
            </motion.section>
          )}

          {phase === 'ready' && (
            <motion.section key="ready" {...fade} className="grid gap-10 lg:grid-cols-[1fr_400px]">
              <div>
                <h1 className="text-hero leading-none">{progress.answered ? 'Welcome back.' : 'Ready.'}</h1>
                {resumeInfo && <p className="mt-6 flex items-center gap-2 text-sm text-clay-ink"><CloudArrowUp size={16} aria-hidden="true" />Last answer recovered from this device</p>}
                {progress.total > 0 && <p className="mt-6 text-sm text-muted">{progress.total} questions{progress.answered ? `, ${progress.answered} done` : ""}</p>}
              </div>
              <div className="tile space-y-5 self-start p-6">
                <Switch checked={opts.tts} onChange={(v) => setOpts({ ...opts, tts: v })} label="Read questions aloud" />
                <Switch checked={sounds} onChange={(v) => { setSounds(v); setSoundsEnabled(v); if (v) playSound('saved') }} label="Soft sounds" />
                <label className="flex items-center justify-between gap-3 text-sm">Accent
                  <select className="field w-auto py-1" value={opts.lang} onChange={(e) => setOpts({ ...opts, lang: e.target.value })}>
                    <option value="en-IN">English (India)</option><option value="en-US">English (US)</option><option value="en-GB">English (UK)</option>
                  </select></label>
                <Alert>{error}</Alert>
                <Magnetic className="pt-2"><button className="btn-primary px-6 py-3 text-base" onClick={begin}><Play size={16} weight="fill" aria-hidden="true" />Begin</button></Magnetic>
              </div>
            </motion.section>
          )}

          {phase === 'question' && question && (
            <motion.section key={`q${question.id}`} initial={{ opacity: 0, x: 24 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -24 }} transition={SPRING}
              className="grid gap-6 pb-32 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
              {/* Left: the question and what you are saying */}
              <div className="flex flex-col gap-6">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="chip">{TYPE_LABEL[question.category]}</span>
                    {question.is_followup && <span className="pill bg-accent-soft text-clay-ink">Follow-up</span>}
                  </div>
                  <h1 className="mt-4 text-3xl leading-snug" aria-live="polite">{question.text}</h1>
                  {note && <p className="mt-3 text-sm text-muted">{note}</p>}
                </div>
                {practice && (rec === 'idle' ? (
                  <textarea id="notes" rows={2} className="field text-sm" value={note_} onChange={(e) => setNotes((n) => ({ ...n, [question.id]: e.target.value }))} placeholder="Notes, not saved" aria-label="Notes before you answer, not saved" />
                ) : note_ && <p className="whitespace-pre-wrap border-l border-line pl-3 text-sm text-muted">{note_}</p>)}
                {typing ? (
                  <textarea id="typed" aria-label="Your answer" className="field min-h-48 flex-1 leading-relaxed" value={typed} onChange={(e) => setTyped(e.target.value)} disabled={rec !== 'recording'}
                    placeholder={rec === 'recording' ? 'Type your answer' : 'Start, then type'} />
                ) : (
                  <div className="tile min-h-40 flex-1 p-6" aria-live="polite" aria-label="Live captions">
                    <p className="eyebrow">Captions</p>
                    <p className={`mt-3 leading-relaxed ${rec === 'recording' ? 'text-ink' : 'text-faint'}`}>{rec === 'recording' ? (caption || 'Listening') : 'Appear as you speak'}</p>
                  </div>
                )}
                {(upload.pending > 0 || upload.failures > 0) && (
                  <p className="font-mono text-xs text-muted" role="status">{upload.failures ? `Retrying, ${upload.pending} part${upload.pending > 1 ? 's' : ''} kept on device` : 'Uploading'}</p>
                )}
                <Alert>{error}</Alert>
              </div>

              {/* Right: camera with a glow while live, timer and waveform */}
              <div className="flex flex-col gap-3">
                <div className={`relative overflow-hidden rounded-lg border border-line bg-sunken transition-[box-shadow] duration-base ${rec === 'recording' ? 'rec-glow' : stream ? 'live-glow' : ''}`}>
                  {streamRef.current?.getVideoTracks().length ? (
                    <video ref={attachVideo} autoPlay muted playsInline className="aspect-[4/3] w-full -scale-x-100 object-cover" aria-label="Your camera preview" />
                  ) : <div className="grid aspect-[4/3] place-items-center text-faint"><CameraSlash size={28} aria-hidden="true" /></div>}
                  <div className="glass absolute left-3 top-3 flex items-center gap-2 rounded-full px-3 py-1">
                    {rec === 'recording' && <span className="rec-dot h-2 w-2 rounded-full bg-record" aria-hidden="true" />}
                    <span ref={elapsedRef} className="num text-sm font-semibold">0:00</span>
                  </div>
                  <span ref={remainRef} className="glass num absolute right-3 top-3 rounded-full px-3 py-1 text-xs text-muted data-[urgent='1']:text-warning" aria-live={timeLeft <= 15 ? 'polite' : 'off'}>{mmss(question.time_limit_sec)}</span>
                  {vision === 'failed' && <span className="glass absolute bottom-3 left-3 rounded-full px-3 py-1 text-xs text-muted">Eye contact off</span>}
                </div>
                <div className="tile px-4 py-3">
                  {!typing && stream ? <Waveform stream={stream} live={rec === 'recording'} height={56} /> : <p className="py-4 text-center text-sm text-faint">{typing ? 'Typing' : 'No microphone'}</p>}
                </div>
              </div>

              {/* Floating control bar */}
              <div className="pointer-events-none fixed inset-x-0 bottom-6 z-30 flex justify-center px-4">
                <div className="glass pointer-events-auto flex items-center gap-4 rounded-full py-2 pl-2 pr-4" style={{ boxShadow: 'var(--shadow-float)' }}>
                  <RecordButton state={rec} onStart={startAnswer} onStop={() => finishAnswer(false)} />
                  <div className="min-w-32">
                    <p className="text-sm font-semibold"><MorphLabel text={rec === 'recording' ? 'Finish' : rec === 'saving' ? 'Saving' : 'Start answer'} /></p>
                    {keys && rec !== 'saving' && <p className="flex items-center gap-1 text-xs text-faint"><kbd className="kbd">Space</kbd></p>}
                  </div>
                  <span className="h-8 w-px bg-line" aria-hidden="true" />
                  {rec !== 'saving' && <button className="flex items-center gap-1 rounded-full px-3 py-2 text-sm text-muted hover:bg-raised hover:text-ink" onClick={() => finishAnswer(true)}><SkipForward size={16} aria-hidden="true" />Skip</button>}
                  {speechSupported && rec === 'idle' && <button className="flex items-center gap-1 rounded-full px-3 py-2 text-sm text-muted hover:bg-raised hover:text-ink" onClick={() => setTyping((t) => !t)}>{typing ? <Microphone size={16} aria-hidden="true" /> : <Keyboard size={16} aria-hidden="true" />}{typing ? 'Speak' : 'Type'}</button>}
                  <button className={`grid h-9 w-9 place-items-center rounded-full ${sounds ? 'text-ink' : 'text-faint'} hover:bg-raised`} onClick={() => { setSounds(!sounds); setSoundsEnabled(!sounds) }} aria-pressed={sounds} aria-label="Sounds">{sounds ? <SpeakerHigh size={16} /> : <SpeakerSlash size={16} />}</button>
                  {progress.answered > 0 && rec === 'idle' && <button className="flex items-center gap-1 rounded-full px-3 py-2 text-sm text-muted hover:bg-raised hover:text-ink" onClick={() => setConfirmEnd(true)}><Flag size={16} aria-hidden="true" />End</button>}
                </div>
              </div>
              <Tray open={confirmEnd} title="End now?" onClose={() => setConfirmEnd(false)}>
                <p className="text-sm text-muted">{progress.total - progress.answered} unanswered will count as skipped.</p>
                <div className="mt-5 flex gap-3">
                  <button className="btn-primary" onClick={() => { setConfirmEnd(false); finish() }}>End and see report</button>
                  <button className="btn-quiet" onClick={() => setConfirmEnd(false)}>Keep going</button>
                </div>
              </Tray>
            </motion.section>
          )}

          {phase === 'complete' && (
            <motion.section key="complete" {...fade} className="flex items-center gap-8">
              <Ring value={100} size={120} stroke={8}><Check size={36} className="text-accent" aria-hidden="true" /></Ring>
              <div><h1 className="text-4xl">All {progress.total} in.</h1><p className="mt-2 text-muted">Scoring now</p></div>
            </motion.section>
          )}

          {phase === 'finishing' && (
            <motion.section key="fin" {...fade} className="space-y-4">
              <h1 className="text-4xl">Wrapping up</h1>
              <Skeleton className="h-1 w-full" />
            </motion.section>
          )}
        </AnimatePresence>
      </Shell>
    </MotionConfig>
  )
}

function Shell({ children, title, sub, progress, recording }) {
  return (
    <div className="relative isolate min-h-screen bg-bg" data-surface="candidate" data-zone="candidate">
      <ZoneArt zone="candidate" />
      <OfflineBanner />
      <header className="sticky top-0 z-20 border-b-[1.5px] border-t-4 border-b-ink border-t-accent bg-bg">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-6 py-3">
          <div className="flex min-w-0 items-center gap-3">
            <Mark />
            <div className="min-w-0">
              <p className="truncate font-semibold">{title || 'Interview'}</p>
              {sub && <p className="text-xs text-faint">{sub}</p>}
            </div>
          </div>
          {progress && (
            <div className="hidden flex-1 items-center justify-center gap-3 md:flex" role="progressbar" aria-valuenow={progress.answered} aria-valuemin={0} aria-valuemax={progress.total} aria-label={progress.label}>
              <Quiver total={progress.total} answered={progress.done ? progress.total : progress.answered} />
              <span className="num text-xs text-faint">{progress.done ? progress.total : Math.min(progress.answered + 1, progress.total)}/{progress.total}</span>
            </div>
          )}
          {recording ? <span className="flex items-center gap-2 text-xs font-semibold text-record"><span className="rec-dot h-2 w-2 rounded-full bg-record" aria-hidden="true" />Recording</span>
            : <Link to="/dashboard" className="text-sm text-muted hover:text-ink">Save and leave</Link>}
        </div>
      </header>
      <main id="main" className="mx-auto max-w-6xl px-6 py-10">{children}</main>
    </div>
  )
}
