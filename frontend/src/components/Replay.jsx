import { Pause, Play } from '@phosphor-icons/react'
import { forwardRef, useEffect, useImperativeHandle, useMemo, useRef, useState } from 'react'
import { onShortcutsChange, shortcutsOn } from '../lib/shortcuts'
import { api } from '../api'
import { fmtTime } from './ui'

const range = (a, b) => (a == null ? [] : Array.from({ length: Math.max(0, (b ?? a) - a + 1) }, (_, i) => a + i))
const SENTENCE_END = /[.?!]["')\]]?$/
const BUCKETS = 96

function sentencesOf(words) {
  const idx = new Array(words.length)
  let s = 0
  words.forEach((w, i) => { idx[i] = s; if (SENTENCE_END.test(w.w)) s += 1 })
  return idx
}
const rampFor = (v) => (v == null ? 'bg-sunken' : v >= 90 ? 'bg-ramp-5' : v >= 75 ? 'bg-ramp-4' : v >= 60 ? 'bg-ramp-3' : v >= 40 ? 'bg-ramp-2' : 'bg-ramp-1')

// Transcript-first replay. Waveform with the heat strip directly underneath, filler and pause markers,
// receipt lines as markers on the timeline, and a synced transcript with focus mode. Playback position
// updates through refs; React re-renders only when the spoken word changes.
const Replay = forwardRef(function Replay({ sid, answer, active, focus, lines = [], onLine, shared, receipts = true }, ref) {
  const [keys, setKeys] = useState(shortcutsOn)
  useEffect(() => onShortcutsChange(setKeys), [])
  const audioRef = useRef(null)
  const playedRef = useRef(null)
  const playheadRef = useRef(null)
  const timeRef = useRef(null)
  const textRef = useRef(null)
  const [src, setSrc] = useState(null)
  const [vtt, setVtt] = useState(null)
  const [err, setErr] = useState('')
  const [playing, setPlaying] = useState(false)
  const [cur, setCur] = useState(-1)
  const words = useMemo(() => answer?.words || [], [answer])
  const m = answer?.measured || {}
  const duration = Math.max(answer?.duration_sec || 0, words.length ? words[words.length - 1].end : 0) || 1
  const sentence = useMemo(() => sentencesOf(words), [words])

  useEffect(() => {
    const urls = []
    setSrc(null); setVtt(null); setErr('')
    if (!answer?.id || shared) return undefined
    if (answer.has_audio) {
      api.get(`/api/interviews/${sid}/answers/${answer.id}/audio`, { responseType: 'blob' })
        .then((r) => { const u = URL.createObjectURL(r.data); urls.push(u); setSrc(u) })
        .catch(() => setErr('Audio is no longer stored for this answer (removed after the retention period). The transcript is still here.'))
    }
    api.get(`/api/interviews/${sid}/answers/${answer.id}/captions.vtt`, { responseType: 'blob' })
      .then((r) => { const u = URL.createObjectURL(r.data); urls.push(u); setVtt(u) }).catch(() => {})
    return () => urls.forEach((u) => URL.revokeObjectURL(u))
  }, [sid, answer?.id, answer?.has_audio, shared])

  // Playhead and word tracking: requestAnimationFrame while playing, refs only.
  useEffect(() => {
    if (!playing) return undefined
    let raf
    let last = -1
    const step = () => {
      const t = audioRef.current?.currentTime || 0
      const pct = `${Math.min(100, (t / duration) * 100)}%`
      if (playedRef.current) playedRef.current.style.clipPath = `inset(0 ${100 - Math.min(100, (t / duration) * 100)}% 0 0)`
      if (playheadRef.current) playheadRef.current.style.left = pct
      if (timeRef.current) timeRef.current.textContent = fmtTime(t)
      let lo = 0, hi = words.length - 1, found = -1
      while (lo <= hi) { const mid = (lo + hi) >> 1; if (words[mid].end <= t) lo = mid + 1; else { if (words[mid].start <= t) found = mid; hi = mid - 1 } }
      if (found !== last) { last = found; setCur(found) }
      raf = requestAnimationFrame(step)
    }
    raf = requestAnimationFrame(step)
    return () => cancelAnimationFrame(raf)
  }, [playing, words, duration])

  const seekTo = (t, play = true) => {
    const a = audioRef.current
    const tt = Math.max(0, Math.min(duration, t))
    if (playedRef.current) playedRef.current.style.clipPath = `inset(0 ${100 - (tt / duration) * 100}% 0 0)`
    if (playheadRef.current) playheadRef.current.style.left = `${(tt / duration) * 100}%`
    if (timeRef.current) timeRef.current.textContent = fmtTime(tt)
    if (!a || !src) return
    a.currentTime = tt
    if (play) a.play().catch(() => {})
  }
  const toggle = () => { const a = audioRef.current; if (!a || !src) return; if (a.paused) a.play().catch(() => {}); else a.pause() }
  useImperativeHandle(ref, () => ({
    seekTo, toggle,
    nudge: (s) => seekTo((audioRef.current?.currentTime || 0) + s),
    hasAudio: () => !!src,
  }))

  // Bring the active receipt line's passage into view in the transcript.
  useEffect(() => {
    if (!active?.span || active.span.i0 == null || !textRef.current) return
    const el = textRef.current.querySelector(`[data-i="${active.span.i0}"]`)
    el?.scrollIntoView({ block: 'nearest', behavior: window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })
  }, [active])

  const fillerIdx = useMemo(() => new Set((m.fillers || []).flatMap((f) => range(f.i0, f.i1))), [m.fillers])
  const activeIdx = useMemo(() => new Set((active?.evidence || []).flatMap((e) => (e.i0 != null ? range(e.i0, e.i1) : []))), [active])
  const pauses = useMemo(() => m.pause_markers || m.long_pauses || [], [m.pause_markers, m.long_pauses])
  const pauseAfter = useMemo(() => {
    const map = new Map()
    for (const p of pauses) {
      const i = words.findIndex((w) => w.end >= p.start - 0.05)
      if (i >= 0) map.set(i, p.seconds)
    }
    return map
  }, [pauses, words])

  // Heat strip: for each slice of the answer, the strongest score whose evidence covers it.
  const heat = useMemo(() => {
    const b = new Array(BUCKETS).fill(null)
    for (const l of lines) {
      if (l.score == null || l.status === 'unverified' || !l.specific) continue
      for (const e of l.evidence) {
        if (/whole answer|camera window/.test(e.label || '')) continue
        if (e.start == null || (e.start === 0 && e.end === 0)) continue
        const a = Math.floor((e.start / duration) * BUCKETS)
        const z = Math.min(BUCKETS - 1, Math.floor(((e.end || e.start) / duration) * BUCKETS))
        for (let i = Math.max(0, a); i <= z; i++) b[i] = Math.max(b[i] ?? 0, l.score)
      }
    }
    return b
  }, [lines, duration])

  // Focus mode: while playing, the spoken sentence; otherwise the active receipt line's sentences.
  const focusSet = useMemo(() => {
    if (!focus || !receipts) return null
    if (playing && cur >= 0) return new Set([sentence[cur]])
    if (activeIdx.size) return new Set([...activeIdx].map((i) => sentence[i]))
    return null
  }, [focus, receipts, playing, cur, sentence, activeIdx])

  const peaks = m.waveform || []
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-4">
        {src ? (
          <button type="button" onClick={toggle} className="grid h-9 w-9 place-items-center rounded-full bg-accent text-accent-ink transition-transform active:scale-95" aria-label={playing ? 'Pause' : 'Play'}>{playing ? <Pause size={16} weight="fill" /> : <Play size={16} weight="fill" />}</button>
        ) : <span className="eyebrow">{shared ? 'Transcript' : answer?.transcript_source === 'typed' ? 'Typed answer' : 'No audio stored'}</span>}
        <span className="num text-xs text-faint"><span ref={timeRef}>0:00</span> / {fmtTime(duration)}</span>
        {keys && <span className="ml-auto flex items-center gap-1 text-xs text-faint">{src && <><kbd className="kbd">J</kbd><kbd className="kbd">K</kbd><kbd className="kbd">L</kbd><span className="mr-2" /></>}<kbd className="kbd">F</kbd><span className={focus ? 'text-clay-ink' : ''}>focus</span></span>}
      </div>

      <div className="relative select-none">
        {peaks.length > 0 && (
          <div className="relative h-10 cursor-pointer" onClick={(e) => { const r = e.currentTarget.getBoundingClientRect(); seekTo(((e.clientX - r.left) / r.width) * duration) }}
            role="slider" tabIndex={src ? 0 : -1} aria-label="Audio position" aria-valuemin={0} aria-valuemax={Math.round(duration)} aria-valuenow={0}
            onKeyDown={(e) => { if (e.key === 'ArrowRight') { e.preventDefault(); seekTo((audioRef.current?.currentTime || 0) + 5) } if (e.key === 'ArrowLeft') { e.preventDefault(); seekTo((audioRef.current?.currentTime || 0) - 5) } }}>
            <Wave peaks={peaks} className="fill-line-strong" />
            <div ref={playedRef} className="absolute inset-0" style={{ clipPath: 'inset(0 100% 0 0)' }}><Wave peaks={peaks} className="fill-accent" /></div>
          </div>
        )}
        {receipts && <>
        <div className="mt-1 flex h-2" aria-label="Answer strength over time" role="img">
          {heat.map((v, i) => <span key={i} className={`h-full flex-1 ${rampFor(v)}`} />)}
        </div>
        <div className="relative mt-1 h-3" aria-hidden="true">
          {(m.fillers || []).map((f, i) => <span key={`f${i}`} className="absolute top-0 h-2 w-px bg-ink" style={{ left: `${(f.start / duration) * 100}%` }} />)}
          {pauses.map((p, i) => <span key={`p${i}`} className="absolute top-1 h-1 bg-line-strong" style={{ left: `${(p.start / duration) * 100}%`, width: `${Math.max(0.4, (p.seconds / duration) * 100)}%` }} />)}
        </div>
        <div className="relative h-3">
          {lines.filter((l) => l.t != null).map((l) => (
            <button key={l.key} type="button" tabIndex={-1} onClick={() => onLine?.(l)} title={`${l.label} at ${fmtTime(l.t)}`} aria-label={`${l.label} at ${fmtTime(l.t)}`}
              className={`absolute top-0 w-[3px] rounded-full ${active?.key === l.key ? 'h-3 bg-accent' : 'h-2 bg-ramp-2'}`} style={{ left: `calc(${(l.t / duration) * 100}% - 1px)` }} />
          ))}
        </div>
        {src && <span ref={playheadRef} className="pointer-events-none absolute top-0 h-10 w-px bg-accent" style={{ left: '0%' }} aria-hidden="true" />}
        <p className="mt-2 flex flex-wrap items-center gap-x-4 font-mono text-xs text-faint">
          <span className="flex items-center gap-1"><span className="h-2 w-4 rounded-sm bg-ramp-4" />strength</span><span className="flex items-center gap-1"><span className="h-2 w-px bg-ink" />filler</span><span className="flex items-center gap-1"><span className="h-1 w-4 bg-line-strong" />pause</span>
        </p>
        </>}
      </div>

      {src && (
        <audio ref={audioRef} src={src} className="sr-only" onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} onEnded={() => setPlaying(false)} crossOrigin="anonymous">
          {vtt && <track kind="captions" src={vtt} srcLang="en" label="English" default />}
        </audio>
      )}
      {err && <p className="text-sm text-muted">{err}</p>}

      <p ref={textRef} className="max-h-[28rem] overflow-y-auto pr-2 leading-relaxed" aria-label="Transcript">
        {words.length === 0 && <span className="text-muted">No words were transcribed for this answer.</span>}
        {words.map((w, i) => {
          const isCur = playing && i === cur
          const dim = focusSet && !focusSet.has(sentence[i])
          const cls = [
            'transition-colors duration-fast',
            isCur ? 'rounded-sm bg-accent text-accent-ink' : activeIdx.has(i) ? 'bg-accent-soft text-ink' : dim ? 'text-faint' : '',
            fillerIdx.has(i) ? 'underline decoration-dotted decoration-1 underline-offset-4' : '',
            src ? 'cursor-pointer' : '',
          ].join(' ')
          return (
            <span key={i}>
              <span data-i={i} className={cls} onClick={() => src && seekTo(w.start)} title={`${fmtTime(w.start)}${w.p != null ? `, recogniser confidence ${Math.round(w.p * 100)}%` : ''}`}>{w.w}</span>
              {pauseAfter.has(i) && <span className="num mx-1 border border-line px-1 text-xs text-faint">{pauseAfter.get(i).toFixed(1)}s</span>}{' '}
            </span>
          )
        })}
      </p>
    </div>
  )
})

function Wave({ peaks, className }) {
  return (
    <svg viewBox={`0 0 ${peaks.length} 100`} preserveAspectRatio="none" className={`absolute inset-0 h-full w-full ${className}`} aria-hidden="true">
      {peaks.map((p, i) => <rect key={i} x={i} y={50 - Math.max(2, p * 48)} width={0.6} height={Math.max(4, p * 96)} />)}
    </svg>
  )
}

export default Replay
