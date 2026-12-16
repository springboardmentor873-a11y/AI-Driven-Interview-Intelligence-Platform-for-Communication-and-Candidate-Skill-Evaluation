import { useEffect, useRef, useState } from 'react'
import { useLocation } from 'react-router-dom'

// SmartHire mark: an arrow in a target. The arrow lands once per visit, and again on real hits
// (an answer saved, a report ready, a report verified), announced with celebrateHit().
const HIT = 'smarthire:hit'
export function celebrateHit() {
  window.dispatchEvent(new Event(HIT))
}

let landedThisVisit = false

export function Logo({ size = 28, onBand = false, animate = true, label = 'SmartHire' }) {
  const [play, setPlay] = useState(() => animate && !landedThisVisit)
  const [n, setN] = useState(0)
  useEffect(() => {
    landedThisVisit = true
    if (!animate) return undefined
    const on = () => { setPlay(true); setN((x) => x + 1) }
    window.addEventListener(HIT, on)
    return () => window.removeEventListener(HIT, on)
  }, [animate])
  // Drawn on a 48 grid: one stroke weight, rings broken where the arrow passes, 45 degree arrow,
  // right-angle fletching that stays crisp at 16 px.
  return (
    <svg key={n} width={size} height={size} viewBox="0 0 48 48" className="shrink-0"
      {...(label ? { role: 'img', 'aria-label': label } : { 'aria-hidden': true })}>
      <rect width="48" height="48" rx="11" fill={onBand ? 'rgb(var(--surface))' : 'rgb(var(--ink))'} />
      <path d="M20.5 12.8 A15 15 0 1 1 12.8 20.5" fill="none" stroke={onBand ? 'rgb(var(--accent))' : 'rgb(var(--bg))'} strokeWidth="2.8" strokeLinecap="round" />
      <g style={play ? { transformOrigin: '28px 28px', animation: 'logo-pulse 0.42s 0.42s var(--ease-out) both' } : undefined}>
        <path d="M24 19.5 A8.5 8.5 0 1 1 19.5 24" fill="none" stroke="rgb(var(--art-3))" strokeWidth="2.8" strokeLinecap="round" />
        <circle cx="28" cy="28" r="2.8" fill="rgb(var(--art-3))" />
      </g>
      <g style={play ? { animation: 'logo-arrow 0.5s var(--ease-land) both' } : undefined}>
        <path d="M10 10 L26.2 26.2" stroke={onBand ? "rgb(var(--accent))" : "rgb(var(--bg))"} strokeWidth="2.8" strokeLinecap="round" />
        <path d="M10.4 6 L10.4 10.4 L6 10.4 M14.4 10 L14.4 14.4 L10 14.4" fill="none" stroke={onBand ? "rgb(var(--accent))" : "rgb(var(--bg))"} strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
      </g>
    </svg>
  )
}

export function Wordmark({ onBand = false, animate = true }) {
  return (
    <span className="flex items-center gap-2">
      <Logo size={26} onBand={onBand} animate={animate} label="" />
      <span className="wordmark text-[15px]">SmartHire</span>
    </span>
  )
}

// A thin clay streak with an arrowhead crosses under the header when the page changes. Under 300 ms,
// skipped on first load, never on in-page interactions.
export function RouteStreak() {
  const { pathname } = useLocation()
  const first = useRef(true)
  const [k, setK] = useState(0)
  useEffect(() => {
    if (first.current) { first.current = false; return }
    setK((x) => x + 1)
  }, [pathname])
  if (!k) return null
  return (
    <div key={k} aria-hidden="true" className="pointer-events-none absolute inset-x-0 -bottom-px h-[2px] overflow-hidden">
      <div className="flex h-full w-48 items-center" style={{ animation: 'streak 0.32s var(--ease-out) both' }}>
        <span className="h-px flex-1 bg-clay/70" /><svg width="7" height="6" viewBox="0 0 7 6"><path d="M0 0 L7 3 L0 6 Z" className="fill-clay" /></svg>
      </div>
    </div>
  )
}

// Fine engraved target rings, used sparingly behind headers. Decorative only.
export function Rings({ className = '', tone = 'paper', count = 7 }) {
  const stroke = tone === 'band' ? 'stroke-band-line' : 'stroke-paper-line'
  return (
    <svg viewBox="0 0 200 200" className={`pointer-events-none absolute ${className}`} aria-hidden="true">
      <g fill="none" className={stroke} strokeWidth="0.8">
        {Array.from({ length: count }, (_, i) => <circle key={i} cx="100" cy="100" r={96 - i * (88 / count) - (i % 2 ? 4 : 0)} />)}
      </g>
    </svg>
  )
}

// Empty target for empty states; `miss` rests an arrow just off the rings for soft failures.
export function EmptyTarget({ miss = false, size = 72 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 80 80" aria-hidden="true" className="mx-auto overflow-visible">
      <g fill="none" className="stroke-line-strong" strokeWidth="1.5">
        <circle cx="40" cy="40" r="34" /><circle cx="40" cy="40" r="22" /><circle cx="40" cy="40" r="10" />
      </g>
      <circle cx="40" cy="40" r="3" className="fill-line-strong" />
      {miss && (
        <g style={{ animation: 'arrow-land 0.7s var(--ease-land) both' }}>
          <line x1="-6" y1="10" x2="64" y2="6" className="stroke-clay" strokeWidth="2.2" strokeLinecap="round" />
        </g>
      )}
    </svg>
  )
}
