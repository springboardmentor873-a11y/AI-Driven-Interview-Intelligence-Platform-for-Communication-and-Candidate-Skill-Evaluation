import { ArrowClockwise, ArrowRight, CameraSlash, Check as CheckIcon, CircleNotch, Microphone, Warning as WarningIcon, X } from '@phosphor-icons/react'
import { motion } from 'framer-motion'
import { useEffect, useRef, useState } from 'react'
import { Magnetic, SPRING, Stagger, Tile } from '../components/Motion'
import { api } from '../api'
import { LevelMeter, Waveform } from '../components/RecordButton'
import { speechSupported } from '../lib/speech'

// Pre-flight room check: browser support, microphone level, camera preview, echo test and connection speed.
// Every failed check says exactly what to do next.
const MIC_FIX = {
  NotAllowedError: 'Microphone blocked. Click the lock icon in your address bar, allow microphone access, then press Check again.',
  NotFoundError: 'No microphone found. Plug one in, or choose it in your system sound settings, then press Check again.',
  NotReadableError: 'Another app is using your microphone (for example a video call). Close it, then press Check again.',
}
const CAM_FIX = {
  NotAllowedError: 'Camera blocked. Click the lock icon in your address bar and allow the camera, or continue without it.',
  NotFoundError: 'No camera found. You can continue without it; eye contact will not be measured.',
  NotReadableError: 'Another app is using your camera. Close it and press Check again, or continue without it.',
}

// One check: status mark, name, live mono readout. The fix text appears only when something needs doing.
function Check({ label, state, readout, detail, children }) {
  const icon = state === 'ok' ? <CheckIcon size={14} weight="bold" /> : state === 'fail' ? <X size={14} weight="bold" /> : state === 'warn' ? <WarningIcon size={14} weight="bold" /> : <CircleNotch size={14} className="animate-spin" />
  const tone = state === 'ok' ? 'bg-accent text-accent-ink' : state === 'fail' ? 'bg-danger-soft text-danger' : state === 'warn' ? 'bg-warning-soft text-warning' : 'bg-sunken text-faint'
  return (
    <Tile className="p-5" rise>
      <div className="flex items-center gap-3">
        <motion.span key={state} initial={{ scale: 0.6 }} animate={{ scale: 1 }} transition={SPRING} className={`grid h-7 w-7 place-items-center rounded-full ${tone}`} role="img" aria-label={state}>{icon}</motion.span>
        <span className="flex-1 font-medium">{label}</span>
        <span className="num text-sm text-muted">{readout}</span>
      </div>
      {children}
      {detail && (state === 'fail' || state === 'warn') && <p className="mt-3 text-sm text-muted">{detail}</p>}
    </Tile>
  )
}

export default function Preflight({ onDone }) {
  const [browser, setBrowser] = useState({ state: 'run' })
  const [mic, setMic] = useState({ state: 'idle' })
  const [cam, setCam] = useState({ state: 'idle' })
  const [echo, setEcho] = useState({ state: 'idle' })
  const [net, setNet] = useState({ state: 'run' })
  const [res, setRes] = useState(null)
  const [micStream, setMicStream] = useState(null)
  const [caps, setCaps] = useState('')
  const dbRef = useRef(null)
  const [heard, setHeard] = useState(false)
  const streamRef = useRef(null)
  const videoRef = useRef(null)
  const previewRef = useRef(null)
  // The preview element mounts after the camera check succeeds, so attach the stream when it appears.
  const attachVideo = (el) => { videoRef.current = el; if (el && previewRef.current && el.srcObject !== previewRef.current) el.srcObject = previewRef.current }
  const audioUrl = useRef(null)

  useEffect(() => {
    const missing = []
    if (!window.isSecureContext) missing.push('Open SmartHire over https:// (or on localhost); browsers only allow the microphone on secure pages.')
    if (!navigator.mediaDevices?.getUserMedia) missing.push('This browser cannot use a microphone. Use a recent Chrome, Edge, Firefox or Safari.')
    if (!window.MediaRecorder) missing.push('This browser cannot record audio. Use a recent Chrome, Edge, Firefox or Safari.')
    const warn = []
    if (!speechSupported) warn.push('Live captions need Chrome, Edge or Safari. You can still answer: speak and your audio is transcribed on the server, or type.')
    if (typeof indexedDB === 'undefined') warn.push('Private browsing is on, so answers are kept in memory only until they upload.')
    setCaps([window.MediaRecorder && 'rec', speechSupported && 'captions', typeof indexedDB !== 'undefined' && 'offline', window.isSecureContext && 'https'].filter(Boolean).join(' '))
    setBrowser(missing.length ? { state: 'fail', detail: missing.join(' ') } : warn.length ? { state: 'warn', detail: warn.join(' ') } : { state: 'ok', detail: 'Recording, captions and offline saving are all supported.' })
    checkNet()
    checkMedia()
    return () => streamRef.current?.getTracks().forEach((t) => t.stop())
    // Runs once when the check opens; "Check again" re-runs the media and network checks.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const checkMedia = async () => {
    streamRef.current?.getTracks().forEach((t) => t.stop())
    setMic({ state: 'run' }); setCam({ state: 'run' }); setHeard(false)
    let audioStream = null
    try {
      audioStream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })
      setMic({ state: 'warn', detail: 'Say a few words. The bar should move.' })
    } catch (e) {
      setMic({ state: 'fail', detail: MIC_FIX[e.name] || `The microphone could not start (${e.name}). Check your system sound settings, then press Check again.` })
    }
    let videoTrack = null
    try {
      const vs = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480, facingMode: 'user' } })
      videoTrack = vs.getVideoTracks()[0]
      const st = videoTrack.getSettings?.() || {}
      setRes(st.width ? `${st.width}x${st.height}` : 'on')
      setCam({ state: 'ok', detail: 'Sit at arm’s length with light in front of you, not behind.' })
    } catch (e) {
      setRes(null)
      setCam({ state: 'warn', detail: CAM_FIX[e.name] || 'The camera is not available. You can continue without it.' })
    }
    const tracks = [...(audioStream?.getTracks() || []), ...(videoTrack ? [videoTrack] : [])]
    streamRef.current = tracks.length ? new MediaStream(tracks) : null
    previewRef.current = videoTrack ? new MediaStream([videoTrack]) : null
    if (videoRef.current) videoRef.current.srcObject = previewRef.current
    setMicStream(audioStream)
    if (audioStream) meter(audioStream)
  }

  const meter = (stream) => {
    try {
      const ctx = new AudioContext()
      const an = ctx.createAnalyser(); an.fftSize = 512
      ctx.createMediaStreamSource(stream).connect(an)
      const buf = new Uint8Array(an.frequencyBinCount)
      let peakFrames = 0
      const loop = () => {
        if (!stream.active) { ctx.close(); return }
        an.getByteTimeDomainData(buf)
        let m = 0
        for (const v of buf) m = Math.max(m, Math.abs(v - 128))
        const lv = m / 128
        if (lv > 0.08 && ++peakFrames === 10) setMic({ state: 'ok', detail: 'We can hear you clearly.' })
        requestAnimationFrame(loop)
      }
      loop()
    } catch { setMic({ state: 'warn', detail: 'The level meter is not supported here, but recording should still work.' }) }
  }

  const runEcho = async () => {
    const tracks = streamRef.current?.getAudioTracks() || []
    if (!tracks.length) return
    setEcho({ state: 'run', detail: 'Recording 3 seconds. Say: "Testing, one, two, three."' })
    const chunks = []
    const r = new MediaRecorder(new MediaStream(tracks))
    r.ondataavailable = (e) => e.data.size && chunks.push(e.data)
    r.onstop = () => {
      if (audioUrl.current) URL.revokeObjectURL(audioUrl.current)
      audioUrl.current = URL.createObjectURL(new Blob(chunks, { type: r.mimeType }))
      const a = new Audio(audioUrl.current)
      a.play().catch(() => {})
      setEcho({ state: 'warn', detail: 'Playing it back now. Did you hear yourself clearly?' })
    }
    r.start()
    setTimeout(() => r.stop(), 3000)
  }

  async function checkNet() {
    setNet({ state: 'run' })
    try {
      const pings = []
      for (let i = 0; i < 3; i++) { const t0 = performance.now(); await api.get('/api/health'); pings.push(performance.now() - t0) }
      const ms = Math.round(pings.sort((a, b) => a - b)[1])
      const t0 = performance.now()
      const res = await fetch('/mediapipe/wasm/vision_wasm_internal.js', { cache: 'no-store' })
      const bytes = (await res.blob()).size
      const mbps = (bytes * 8) / 1e6 / ((performance.now() - t0) / 1000)
      const slow = ms > 600 || mbps < 1
      setNet({ state: slow ? 'warn' : 'ok', ms, mbps, detail: `About ${mbps.toFixed(1)} Mbps download.` + (slow ? ' Slow but fine: answers are saved on this device and upload in the background.' : '') })
    } catch {
      setNet({ state: 'fail', detail: 'Cannot reach the SmartHire server. Check your internet connection or VPN, then press Check again.' })
    }
  }

  const canGo = browser.state !== 'fail' && mic.state !== 'fail' && mic.state !== 'run' && mic.state !== 'idle'
  return (
    <section className="grid gap-6 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)]">
      <div>
        <h1 className="text-4xl">Room check</h1>
        <p className="mt-2 text-sm text-faint">Not recorded</p>
        <div className={`relative mt-8 overflow-hidden rounded-lg border border-line bg-sunken ${cam.state === 'ok' ? 'live-glow' : ''}`}>
          {cam.state === 'ok'
            ? <video ref={attachVideo} autoPlay muted playsInline className="aspect-video w-full -scale-x-100 object-cover" aria-label="Camera preview" />
            : <div className="grid aspect-video place-items-center text-faint"><CameraSlash size={32} aria-hidden="true" /></div>}
          {res && <span className="glass num absolute right-3 top-3 rounded-full px-3 py-1 text-xs">{res}</span>}
        </div>
        <div className="tile mt-3 px-4 py-3">
          {micStream ? <Waveform stream={micStream} live={false} height={48} /> : <p className="py-3 text-center text-sm text-faint">No microphone yet</p>}
        </div>
      </div>
      <Stagger className="flex flex-col gap-3 lg:pt-20">
        <Check label="Microphone" state={mic.state === 'idle' ? 'run' : mic.state} detail={mic.detail} readout={<span ref={dbRef}>{mic.state === 'fail' ? 'off' : ''}</span>}>
          {micStream && <span className="sr-only"><LevelMeter stream={micStream} live={false} readoutRef={dbRef} /></span>}
        </Check>
        <Check label="Camera" state={cam.state === 'idle' ? 'run' : cam.state} detail={cam.detail} readout={cam.state === 'ok' ? 'on' : cam.state === 'fail' ? 'off' : ''} />
        <Check label="Network" state={net.state === 'idle' ? 'run' : net.state} detail={net.detail} readout={net.ms != null ? `${net.ms} ms` : ''} />
        <Check label="Browser" state={browser.state} detail={browser.detail} readout={caps} />
        <Check label="Echo" state={echo.state === 'idle' ? (heard ? 'ok' : 'warn') : echo.state} detail={echo.state === 'idle' ? null : echo.detail}
          readout={echo.state !== 'run' && !(echo.state === 'warn' && !heard) ? <button className="btn-quiet btn-sm" onClick={runEcho} disabled={mic.state === 'fail'}><Microphone size={12} aria-hidden="true" />3 s test</button> : null}>
          {echo.state === 'warn' && !heard && (
            <div className="mt-3 flex items-center gap-2 text-sm"><span className="text-muted">Heard it?</span>
              <button className="btn-quiet btn-sm" onClick={() => { setHeard(true); setEcho({ state: 'ok', detail: '' }) }}>Yes</button>
              <button className="btn-quiet btn-sm" onClick={() => setEcho({ state: 'fail', detail: 'Turn volume up or use headphones, then retry.' })}>No</button>
            </div>
          )}
        </Check>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <Magnetic><button className="btn-primary px-6 py-3 text-base" disabled={!canGo} onClick={() => { streamRef.current?.getTracks().forEach((t) => t.stop()); onDone({ camera: cam.state === 'ok' }) }}>Continue<ArrowRight size={16} aria-hidden="true" /></button></Magnetic>
          <button className="btn-quiet px-4 py-3" onClick={() => { checkMedia(); checkNet() }} aria-label="Check again"><ArrowClockwise size={16} aria-hidden="true" /></button>
        </div>
      </Stagger>
    </section>
  )
}
