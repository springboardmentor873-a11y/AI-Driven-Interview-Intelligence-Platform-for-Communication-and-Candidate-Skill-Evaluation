import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'
import { useEffect, useRef, useState } from 'react'
import { Tray as TrayIcon } from '@phosphor-icons/react'
import { SPRING } from './Motion'

export const CATS = ['communication', 'confidence', 'technical', 'professionalism']
export const CAT_LABEL = { communication: 'Communication', confidence: 'Confidence', technical: 'Technical relevance', professionalism: 'Professionalism' }
export const TYPE_LABEL = { hr: 'HR', technical: 'Technical', behavioral: 'Behavioral', aptitude: 'Aptitude', mixed: 'Mixed' }
export const PARAM_LABEL = {
  speech_clarity: 'Speech clarity', grammar_quality: 'Grammar quality', filler_words: 'Filler-word frequency',
  speaking_pace: 'Speaking pace', response_completeness: 'Response completeness', eye_contact: 'Eye-contact consistency',
  facial_engagement: 'Facial engagement', response_hesitation: 'Response hesitation', speaking_confidence: 'Speaking confidence',
  attention_level: 'Attention level', technical_accuracy: 'Technical accuracy', keyword_relevance: 'Keyword relevance',
  problem_solving: 'Problem-solving ability', domain_knowledge: 'Domain knowledge', answer_completeness: 'Answer completeness',
  time_management: 'Time management', response_organization: 'Response organisation',
  professional_communication: 'Professional communication', interview_etiquette: 'Interview etiquette',
}

export const topicLabel = (s) => ({ hr: 'HR', behavioral: 'Behavioral', quantitative: 'Aptitude', dsa: 'DSA', sql: 'SQL' }[s] || (s || '').replaceAll('_', ' ').replace(/^\w/, (c) => c.toUpperCase()))
export const fmt = (s) => (s == null ? '' : Math.round(s))
export const fmtTime = (t) => (t == null ? '' : `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`)
export const fmtDate = (iso) => (iso ? new Date(iso + (iso.endsWith('Z') ? '' : 'Z')).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) : '')
export const fmtDateTime = (iso) => (iso ? new Date(iso + (iso.endsWith('Z') ? '' : 'Z')).toLocaleString(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '')

// Score meaning is carried by the number, its position on the scale and its band label, never by hue.
// Numbers stay in full ink; bars use a single-hue ramp from faint (weak) to ink (strong).
export const BAND_EDGES = [40, 60, 75, 90]
export const tone = (s) => (s == null ? 'text-faint' : 'text-ink')
export const barTone = (s) => (s >= 90 ? 'bg-ramp-5' : s >= 75 ? 'bg-ramp-4' : s >= 60 ? 'bg-ramp-3' : s >= 40 ? 'bg-ramp-2' : 'bg-ramp-1')
export const bandOf = (s) => (s == null ? null : s >= 89.5 ? 'Excellent' : s >= 74.5 ? 'Good' : s >= 59.5 ? 'Average' : s >= 39.5 ? 'Needs improvement' : 'Poor')
export const ratingKind = (r) => ({ Excellent: 'good', Good: 'good', Average: 'plain', 'Needs Improvement': 'warn', Poor: 'bad' }[r] || 'plain')

function Icon({ kind }) {
  const d = {
    error: 'M8 1.5 15 14H1L8 1.5Zm0 4.5v4m0 2v.01',
    warn: 'M8 1.5 15 14H1L8 1.5Zm0 4.5v4m0 2v.01',
    ok: 'M2.5 8.5 6 12l7.5-8',
    info: 'M8 4v.01M8 7v5',
  }[kind]
  return (
    <svg viewBox="0 0 16 16" className="mt-px h-4 w-4 shrink-0" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="square" aria-hidden="true">
      <path d={d} />
    </svg>
  )
}

export function PageHeader({ title, sub, actions, eyebrow }) {
  return (
    <div className="mb-10 flex flex-wrap items-end justify-between gap-4">
      <div>
        {eyebrow && <p className="mb-2 text-sm text-muted">{eyebrow}</p>}
        <h1 className="text-title">{title}</h1>
        {sub && <p className="mt-3 text-base text-muted">{sub}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  )
}

export function Score({ value, size = 'md', abstainText = 'Insufficient evidence' }) {
  if (value == null) return <span className="text-sm text-muted">{abstainText}</span>
  const cls = size === 'xl' ? 'text-display' : size === 'lg' ? 'text-3xl' : 'text-base'
  return <span className={`num font-semibold ${cls} ${tone(value)}`}>{fmt(value)}</span>
}

export function ScoreBar({ score, label, reason, children, compact }) {
  return (
    <div>
      {label && (
        <div className="flex items-baseline justify-between gap-3 text-sm">
          <span className="font-medium text-ink">{label}</span>
          <Score value={score} />
        </div>
      )}
      {score != null ? (
        <div className={`relative mt-2 overflow-hidden rounded-full bg-ink/10 ${compact ? 'h-2' : 'h-3'}`} role="meter" aria-valuenow={score} aria-valuemin={0} aria-valuemax={100} aria-label={`${label || 'Score'}: ${Math.round(score)} out of 100, ${bandOf(score)}`}>
          <motion.div className={`h-full rounded-full ${barTone(score)}`} initial={{ width: 0 }} animate={{ width: `${Math.max(1, score)}%` }} transition={{ ...SPRING, delay: 0.1 }} />
          {BAND_EDGES.map((e) => <span key={e} className="absolute inset-y-0 w-px bg-bg" style={{ left: `${e}%` }} aria-hidden="true" />)}
        </div>
      ) : (
        <div className="mt-2 h-2 rounded-full border border-dashed border-faint" aria-label={`${label}: insufficient evidence`} />
      )}
      {reason && <p className="mt-1 text-sm text-muted">{reason}</p>}
      {children}
    </div>
  )
}

export function Badge({ children, kind = 'plain', title }) {
  const k = { plain: 'border border-line text-muted', good: 'bg-good/10 text-good', warn: 'bg-warning-soft text-warning', bad: 'bg-danger-soft text-danger' }[kind]
  return <span title={title} className={`pill ${k}`}>{children}</span>
}

export function Skeleton({ className = 'h-4 w-full' }) {
  return <span aria-hidden="true" className={`skeleton block ${className}`} />
}

export function SkeletonPage({ variant = 'report' }) {
  return (
    <div role="status" aria-label="Loading">
      <Skeleton className="mb-2 h-8 w-72" />
      <Skeleton className="mb-8 h-4 w-96 max-w-full" />
      {variant === 'table' ? (
        <div className="panel p-4">{Array.from({ length: 8 }, (_, i) => <Skeleton key={i} className="mb-3 h-6 w-full" />)}</div>
      ) : (
        <div className="grid gap-4 md:grid-cols-[240px_1fr]">
          <div className="panel p-6"><Skeleton className="mb-4 h-16 w-24" /><Skeleton className="h-4 w-32" /></div>
          <div className="panel space-y-4 p-6">{CATS.map((c) => <Skeleton key={c} className="h-6 w-full" />)}</div>
        </div>
      )}
    </div>
  )
}

export function Empty({ title, children, action }) {
  return (
    <div className="relative px-6 py-16 text-center">
      <span className="relative mx-auto block h-20 w-24" aria-hidden="true">
        <span className="art-bob absolute left-2 top-0 h-14 w-14 rounded-full bg-accent-soft" />
        <span className="absolute bottom-0 right-2 h-10 w-16 rounded-t-full bg-accent/70" />
        <TrayIcon size={26} className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 text-ink" />
      </span>
      <p className="serif mt-4 text-2xl">{title}</p>
      {children && <p className="mx-auto mt-1 max-w-sm text-sm text-faint">{children}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function Alert({ children, kind = 'error', action }) {
  if (!children) return null
  const k = { error: 'border-danger/30 bg-danger-soft', ok: 'border-line bg-surface', warn: 'border-warning/30 bg-warning-soft', info: 'border-line bg-surface' }[kind]
  return (
    <div className={`flex flex-wrap items-start justify-between gap-2 rounded-md border px-3 py-2 text-sm text-ink ${k}`} role={kind === 'error' ? 'alert' : 'status'}>
      <span className="flex items-start gap-2"><span className={kind === 'error' ? 'text-danger' : kind === 'warn' ? 'text-warning' : 'text-ink'}><Icon kind={kind} /></span><span>{children}</span></span>{action}
    </div>
  )
}

// quiet: neutral selection for dense tables, so a column of controls does not turn into a column of emerald.
export function Segmented({ value, onChange, options, name, quiet = false }) {
  return (
    <div className="inline-flex flex-wrap gap-1 rounded-full border-[1.5px] border-ink/70 p-1" role="radiogroup" aria-label={name}
      onKeyDown={(e) => {
        const i = options.findIndex(([v]) => v === value)
        const step = e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -1 : 0
        if (!step) return
        e.preventDefault()
        const next = options[(i + step + options.length) % options.length][0]
        onChange(next)
        e.currentTarget.querySelector(`[data-value="${next}"]`)?.focus()
      }}>
      {options.map(([v, l]) => (
        <button key={v} type="button" role="radio" aria-checked={value === v} data-value={v} tabIndex={value === v ? 0 : -1} onClick={() => onChange(v)}
          className={`relative rounded-full px-3 py-1 ${quiet ? 'text-xs' : 'text-sm'} font-medium transition-colors duration-fast ${value === v ? (quiet ? 'text-ink' : 'text-accent-ink') : 'text-muted hover:text-ink'}`}>
          {value === v && <motion.span layoutId={`seg-${name}`} transition={SPRING} className={`absolute inset-0 rounded-full ${quiet ? 'bg-ink/10' : 'bg-accent'}`} aria-hidden="true" />}
          <span className="relative">{l}</span>
        </button>
      ))}
    </div>
  )
}

// Trays, not modals: one decision per tray, rising from the bottom of the current context, with its own
// height, a title and a dismiss control. Focus moves into the tray and returns to the trigger on close.
export function Tray({ title, onClose, children, wide, open = true }) {
  const ref = useRef(null)
  const reduce = useReducedMotion()
  useEffect(() => {
    if (!open) return undefined
    const prev = document.activeElement
    const k = (e) => {
      if (e.key === 'Escape') onClose()
      if (e.key === 'Tab' && ref.current) {
        const f = ref.current.querySelectorAll('button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])')
        if (!f.length) return
        const first = f[0], last = f[f.length - 1]
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus() }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus() }
      }
    }
    window.addEventListener('keydown', k)
    const t = setTimeout(() => ref.current?.querySelector('input, select, textarea, button:not([data-dismiss])')?.focus(), 30)
    return () => { window.removeEventListener('keydown', k); clearTimeout(t); prev?.focus?.() }
  }, [onClose, open])
  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50 flex items-end justify-center" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
          <motion.div className="absolute inset-0 bg-bg/70" aria-hidden="true" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            transition={{ duration: reduce ? 0 : 0.16 }} onMouseDown={onClose} />
          <motion.div ref={ref} role="dialog" aria-modal="true" aria-label={title}
            className={`relative mb-0 w-full pop rounded-b-none sm:mb-8 sm:rounded-md ${wide ? 'max-w-3xl' : 'max-w-lg'} max-h-[85vh] overflow-y-auto`}
            initial={reduce ? false : { y: 24, scale: 0.96, opacity: 0 }} animate={{ y: 0, scale: 1, opacity: 1 }} exit={reduce ? { opacity: 0 } : { y: 16, opacity: 0 }}
            transition={{ duration: reduce ? 0 : 0.18, ease: [0.16, 1, 0.3, 1] }}>
            <div className="flex items-center justify-between gap-4 border-b border-line px-5 py-3">
              <h2 className="text-base font-semibold">{title}</h2>
              <button data-dismiss className="kbd" onClick={onClose} aria-label="Close">Esc</button>
            </div>
            <div className="p-5">{children}</div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  )
}

export const Modal = Tray

// Data fetching with a small cache: requests with the same key share one network call, a cached result
// shows immediately and is refreshed in the background (no loading flash on revisits), and an optional
// zod schema validates the response so a changed payload shows an error instead of crashing the page.
const cache = new Map()
const inflight = new Map()
export function clearFetchCache() { cache.clear(); inflight.clear() }

export function useFetch(fn, deps = [], { schema } = {}) {
  const key = fn.toString() + JSON.stringify(deps)
  const [state, setState] = useState(() => (cache.has(key) ? { data: cache.get(key), loading: false, error: null } : { data: null, loading: true, error: null }))
  const [n, setN] = useState(0)
  useEffect(() => {
    let alive = true
    const fresh = n > 0
    if (cache.has(key) && !fresh) setState({ data: cache.get(key), loading: false, error: null })
    else setState((s) => ({ ...s, loading: !cache.has(key) }))
    let p = inflight.get(key)
    if (!p || fresh) {
      p = fn().then((r) => {
        const data = schema ? parseOrThrow(schema, r.data) : r.data
        cache.set(key, data)
        return data
      }).finally(() => inflight.delete(key))
      inflight.set(key, p)
    }
    p.then((data) => alive && setState({ data, loading: false, error: null }))
      .catch((e) => alive && setState({ data: null, loading: false, error: e }))
    return () => { alive = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, n])
  return { ...state, reload: () => setN((x) => x + 1) }
}

function parseOrThrow(schema, data) {
  const r = schema.safeParse(data)
  if (r.success) return data
  const issue = r.error.issues[0]
  const err = new Error(`Unexpected response at ${issue.path.join('.') || 'root'}: ${issue.message}`)
  err.validation = r.error.issues
  throw err
}

export function useOnline() {
  const [online, setOnline] = useState(typeof navigator === 'undefined' ? true : navigator.onLine)
  useEffect(() => {
    const up = () => setOnline(true)
    const down = () => setOnline(false)
    window.addEventListener('online', up)
    window.addEventListener('offline', down)
    return () => { window.removeEventListener('online', up); window.removeEventListener('offline', down) }
  }, [])
  return online
}

// On/off switch with a spring thumb. A real checkbox underneath keeps forms and screen readers working.
export function Switch({ checked, onChange, label, disabled = false, hideLabel = false }) {
  return (
    <label className={`flex w-fit cursor-pointer select-none items-center gap-3 text-sm ${disabled ? 'cursor-not-allowed opacity-50' : ''}`}>
      <input type="checkbox" role="switch" className="peer sr-only" checked={!!checked} disabled={disabled} onChange={(e) => onChange(e.target.checked)} aria-label={hideLabel ? label : undefined} />
      <span className={`relative flex h-5 w-9 shrink-0 items-center rounded-full border transition-colors duration-fast peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-accent ${checked ? 'border-accent bg-accent' : 'border-line-strong bg-sunken'}`} aria-hidden="true">
        <motion.span layout transition={SPRING} className={`mx-px h-4 w-4 rounded-full ${checked ? 'ml-auto bg-accent-ink' : 'bg-muted'}`} />
      </span>
      {!hideLabel && <span>{label}</span>}
    </label>
  )
}

// Confirmation in a tray instead of the browser's blocking confirm().
export function Confirm({ open, title, children, action = 'Delete', onConfirm, onClose, danger = true }) {
  return (
    <Tray open={open} title={title} onClose={onClose}>
      {children && <p className="text-sm text-muted">{children}</p>}
      <div className="mt-6 flex gap-2">
        <button className={danger ? 'btn-danger' : 'btn-primary'} onClick={onConfirm}>{action}</button>
        <button className="btn-quiet" data-dismiss onClick={onClose}>Cancel</button>
      </div>
    </Tray>
  )
}
