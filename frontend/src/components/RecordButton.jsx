import { AnimatePresence, motion } from 'framer-motion'
import { useEffect, useRef } from 'react'

// The only circle in the product. Idle: an ink ring. Live: a record-red ring with a stop square.
// Presses to 0.96. Record red appears only here, on the live timer and on the live level meter.
export function RecordButton({ state, onStart, onStop, disabled }) {
  const live = state === 'recording'
  const saving = state === 'saving'
  return (
    <button type="button" onClick={live ? onStop : onStart} disabled={disabled || saving}
      aria-label={live ? 'Finish answer' : saving ? 'Saving your answer' : 'Start answer'} aria-pressed={live}
      className={`record-button relative grid h-16 w-16 shrink-0 place-items-center rounded-full border-2 transition-[transform,border-color] duration-fast ease-std active:scale-[0.96] disabled:opacity-40 ${live ? 'border-record' : 'border-ink'}`}>
      <span aria-hidden="true" className={`block transition-all duration-base ease-out ${live ? 'h-5 w-5 bg-record' : saving ? 'h-5 w-5 bg-faint' : 'h-7 w-7 rounded-full bg-ink'}`} />
    </button>
  )
}

// Labels change by crossfading in place, so the eye stays on the control.
export function MorphLabel({ text, className = '' }) {
  return (
    <span className={`relative inline-grid ${className}`}>
      <AnimatePresence mode="popLayout" initial={false}>
        <motion.span key={text} initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -4 }}
          transition={{ duration: 0.14, ease: [0.16, 1, 0.3, 1] }} className="col-start-1 row-start-1 whitespace-nowrap">
          {text}
        </motion.span>
      </AnimatePresence>
    </span>
  )
}

// Live level meter with peak hold. Values update through refs and requestAnimationFrame, never React state,
// and the loop pauses while the tab is hidden.
export function LevelMeter({ stream, live, segments = 24, readoutRef: externalReadout }) {
  const barRef = useRef(null)
  const peakRef = useRef(null)
  const readoutRef = useRef(null)
  const liveRef = useRef(live)
  liveRef.current = live
  useEffect(() => {
    if (!stream || !stream.getAudioTracks().length) return undefined
    let ctx, raf, peak = 0, peakAt = 0
    try { ctx = new (window.AudioContext || window.webkitAudioContext)() } catch { return undefined }
    const src = ctx.createMediaStreamSource(stream)
    const an = ctx.createAnalyser()
    an.fftSize = 1024
    src.connect(an)
    const buf = new Float32Array(an.fftSize)
    const draw = () => {
      raf = requestAnimationFrame(draw)
      if (document.hidden) return
      an.getFloatTimeDomainData(buf)
      let sum = 0
      for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i]
      const rms = Math.sqrt(sum / buf.length)
      const db = rms > 0 ? 20 * Math.log10(rms) : -100
      const level = Math.min(1, Math.max(0, (db + 60) / 60)) // -60 dBFS .. 0 dBFS
      const now = performance.now()
      if (level >= peak || now - peakAt > 1200) { peak = level; peakAt = now }
      if (barRef.current) {
        barRef.current.style.transform = `scaleX(${level})`
        barRef.current.dataset.live = liveRef.current ? '1' : '0'
      }
      if (peakRef.current) peakRef.current.style.left = `${peak * 100}%`
      const text = `${db < -59 ? '-inf' : db.toFixed(0)} dBFS`
      if (readoutRef.current) readoutRef.current.textContent = text
      if (externalReadout?.current) externalReadout.current.textContent = text
    }
    draw()
    return () => { cancelAnimationFrame(raf); src.disconnect(); ctx.close().catch(() => {}) }
  }, [stream, externalReadout])
  return (
    <div className="w-full">
      <div className="relative h-2 overflow-hidden bg-sunken" role="img" aria-label="Microphone level">
        <div ref={barRef} className="level-bar absolute inset-y-0 left-0 w-full origin-left bg-ink data-[live='1']:bg-record" style={{ transform: 'scaleX(0)' }} />
        <div ref={peakRef} className="absolute inset-y-0 w-px bg-ink" style={{ left: '0%' }} />
        {Array.from({ length: segments - 1 }, (_, i) => <span key={i} className="absolute inset-y-0 w-px bg-surface" style={{ left: `${((i + 1) / segments) * 100}%` }} aria-hidden="true" />)}
      </div>
      {!externalReadout && <p ref={readoutRef} className="num mt-1 text-xs text-faint">-inf dBFS</p>}
    </div>
  )
}

// Live waveform visualiser: mirrored bars from the microphone, drawn on a canvas each frame. Emerald while
// listening, record red while capturing. Pauses when the tab is hidden; still for reduced motion.
export function Waveform({ stream, live, bars = 56, height = 64, className = '' }) {
  const canvasRef = useRef(null)
  const liveRef = useRef(live)
  liveRef.current = live
  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas || !stream || !stream.getAudioTracks().length) return undefined
    let ctx, raf
    try { ctx = new (window.AudioContext || window.webkitAudioContext)() } catch { return undefined }
    const src = ctx.createMediaStreamSource(stream)
    const an = ctx.createAnalyser()
    an.fftSize = 256
    an.smoothingTimeConstant = 0.72
    src.connect(an)
    const data = new Uint8Array(an.frequencyBinCount)
    const g = canvas.getContext('2d')
    const css = getComputedStyle(document.documentElement)
    const color = (name, a) => `rgb(${css.getPropertyValue(name).trim()} / ${a})` // slop-allow: reads tokens
    const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    const draw = () => {
      raf = requestAnimationFrame(draw)
      if (document.hidden) return
      const dpr = window.devicePixelRatio || 1
      const w = canvas.clientWidth, h = canvas.clientHeight
      if (canvas.width !== w * dpr) { canvas.width = w * dpr; canvas.height = h * dpr }
      g.setTransform(dpr, 0, 0, dpr, 0, 0)
      g.clearRect(0, 0, w, h)
      an.getByteFrequencyData(data)
      const gap = 3
      const bw = (w - gap * (bars - 1)) / bars
      const fill = liveRef.current ? color('--record', 0.95) : color('--accent', 0.9)
      for (let i = 0; i < bars; i++) {
        // fold the spectrum so speech energy sits in the middle of the strip
        const k = Math.abs(i - bars / 2) / (bars / 2)
        const v = reduce ? 0.08 : data[Math.floor((1 - k) * data.length * 0.6)] / 255
        const bh = Math.max(2, v * h * (1 - k * 0.35))
        g.fillStyle = v < 0.05 ? color('--line-strong', 1) : fill
        g.beginPath()
        g.roundRect(i * (bw + gap), (h - bh) / 2, bw, bh, Math.min(bw / 2, 2))
        g.fill()
      }
    }
    draw()
    return () => { cancelAnimationFrame(raf); src.disconnect(); ctx.close().catch(() => {}) }
  }, [stream, bars])
  return <canvas ref={canvasRef} className={`block w-full ${className}`} style={{ height }} role="img" aria-label={live ? 'Recording, live audio level' : 'Microphone level'} />
}
