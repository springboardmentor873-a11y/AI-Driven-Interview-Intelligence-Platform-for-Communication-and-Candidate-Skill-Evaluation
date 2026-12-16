import { useEffect, useMemo, useRef, useState } from 'react'

// Target geometry. Ring edges are the rating bands, so where an arrow lands means something:
// inside the centre ring is Excellent (90+), then Good (75+), Average (60+), Needs improvement (40+),
// and the outer ring is Poor. Distance from the centre grows as the score falls.
const EDGES = [[90, 0.2], [75, 0.42], [60, 0.64], [40, 0.86], [0, 1]]
export function distanceFor(score) {
  const s = Math.max(0, Math.min(100, score))
  let prevScore = 100, prevR = 0
  for (const [edge, r] of EDGES) {
    if (s >= edge) return prevR + ((prevScore - s) / (prevScore - edge || 1)) * (r - prevR)
    prevScore = edge; prevR = r
  }
  return 1
}
const GOLDEN = 2.399963

function seen(key) {
  try { if (sessionStorage.getItem(key)) return true; sessionStorage.setItem(key, '1') } catch { /* storage unavailable */ }
  return false
}

function Rings({ R, c, play, tone = 'paper' }) {
  const radii = EDGES.map(([, r]) => r * R).reverse()
  return (
    <g fill="none">
      {radii.map((r, i) => {
        const len = 2 * Math.PI * r
        const last = i === radii.length - 1
        return (
          <circle key={r} cx={c} cy={c} r={r} strokeWidth={last ? 0 : 1.2}
            className={tone === 'band' ? 'stroke-band-line' : 'stroke-line-strong'}
            style={play ? { '--len': len, strokeDasharray: len, animation: `ring-draw 0.45s ${i * 0.09}s var(--ease-out) both` } : undefined} />
        )
      })}
      <circle cx={c} cy={c} r={EDGES[0][1] * R} className="fill-clay/15 stroke-clay" strokeWidth="1.4"
        style={play ? { '--len': 2 * Math.PI * EDGES[0][1] * R, strokeDasharray: 2 * Math.PI * EDGES[0][1] * R, animation: 'ring-draw 0.45s 0.36s var(--ease-out) both' } : undefined} />
    </g>
  )
}

// Report reveal: the rings draw, then the arrow lands where the score puts it. Once per report per visit.
export function TargetScore({ score, id, size = 148, tone = 'paper', angle = 200 }) {
  const [play] = useState(() => score != null && !seen(`landed-${id}`))
  const R = size / 2 - 4
  const c = size / 2
  if (score == null) {
    return <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true"><Rings R={R} c={c} tone={tone} /></svg>
  }
  const d = distanceFor(score) * R
  const a = (angle * Math.PI) / 180
  const x = c + d * Math.cos(a)
  const y = c + d * Math.sin(a)
  const ink = tone === 'band' ? 'stroke-band-ink' : 'stroke-ink'
  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img" className="overflow-visible"
      aria-label={`Score ${Math.round(score)}: the arrow landed ${d / R < EDGES[0][1] ? 'in the centre ring' : 'off centre'}`}>
      <Rings R={R} c={c} play={play} tone={tone} />
      <g style={play ? { animation: 'arrow-land 0.7s 0.7s var(--ease-land) both' } : undefined}>
        <line x1={x - size * 0.55} y1={y} x2={x} y2={y} className={ink} strokeWidth="2.4" strokeLinecap="round" />
        <path d={`M${x - size * 0.55 + 1} ${y} l-4 -4 M${x - size * 0.55 + 5} ${y} l-4 -4 M${x - size * 0.55 + 1} ${y} l-4 4 M${x - size * 0.55 + 5} ${y} l-4 4`} className="stroke-clay" strokeWidth="1.6" strokeLinecap="round" />
        <circle cx={x} cy={y} r="2.6" className={tone === 'band' ? 'fill-band-ink' : 'fill-ink'} />
      </g>
    </svg>
  )
}

// Consistency as a shot group: every answer is a hit. Distance from the centre is the answer's score;
// direction only separates the hits. A tight group means consistent answers. Hits below 60 are clay.
export function ShotGroup({ shots, id, size = 132, onShot, kind = 'answers' }) {
  const [play] = useState(() => !seen(`group-${id}`))
  const R = size / 2 - 4
  const c = size / 2
  const pts = useMemo(() => shots.filter((s) => s.score != null).map((s, i) => {
    const d = distanceFor(s.score) * R
    const a = i * GOLDEN + 0.6
    return { ...s, x: c + d * Math.cos(a), y: c + d * Math.sin(a) }
  }), [shots, R, c])
  const scores = pts.map((p) => p.score)
  const mean = scores.length ? scores.reduce((x, y) => x + y, 0) / scores.length : 0
  const sd = scores.length > 1 ? Math.sqrt(scores.reduce((x, y) => x + (y - mean) ** 2, 0) / scores.length) : 0
  const drift = pts.filter((p) => p.score < mean - 12)
  return (
    <figure className="flex flex-wrap items-center gap-4">
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img" className="shrink-0 overflow-visible"
        aria-label={`Answers by score: ${pts.map((p) => `${p.label} ${Math.round(p.score)}`).join(', ')}`}>
        <Rings R={R} c={c} />
        {pts.map((p, i) => (
          <circle key={p.key} cx={p.x} cy={p.y} r={4} tabIndex={onShot ? 0 : undefined}
            className={`${p.score < 60 ? 'fill-clay' : 'fill-ink'} ${onShot ? 'cursor-pointer' : ''}`}
            style={{ transformBox: 'fill-box', transformOrigin: 'center', ...(play ? { animation: `shot-pop 0.32s ${0.15 + i * 0.12}s var(--ease-out) both` } : {}) }}
            onClick={() => onShot?.(p)} onKeyDown={(e) => e.key === 'Enter' && onShot?.(p)}>
            <title>{`${p.label}: ${Math.round(p.score)}`}</title>
          </circle>
        ))}
      </svg>
      <figcaption className="min-w-[11rem] flex-1 text-sm leading-relaxed">
        {pts.length < 2 ? 'One shot so far. The group forms with more.' : kind === 'rounds' ? (() => {
          const firstS = pts[0].score, lastS = pts[pts.length - 1].score, diff = Math.round(lastS - firstS)
          return <><span className="font-semibold">{diff > 4 ? 'Moving in.' : diff < -4 ? 'Drifting out.' : 'Holding steady.'}</span> Your latest round landed {Math.abs(diff)} points {diff >= 0 ? 'closer than' : 'further out than'} your first.</>
        })() : (
          <>
            <span className="font-semibold">{sd < 8 ? 'Tight group.' : sd < 15 ? 'Loose group.' : 'Scattered.'}</span>{' '}
            {drift.length ? <>{drift.map((p) => p.label).join(', ')} drifted <span className="text-clay-ink">({drift.map((p) => Math.round(p.score)).join(', ')})</span>.</> : 'No answer fell far behind the others.'}
          </>
        )}
        <span className="mt-1 block text-xs text-faint">Closer to the centre is a higher score. Rings mark the bands.</span>
      </figcaption>
    </figure>
  )
}

// Interview progress as a quiver: one arrow per question. The arrow for an answer just saved flies out.
export function Quiver({ total, answered }) {
  const prev = useRef(answered)
  const [leaving, setLeaving] = useState(null)
  useEffect(() => {
    if (answered > prev.current) setLeaving(answered - 1)
    prev.current = answered
    const t = setTimeout(() => setLeaving(null), 700)
    return () => clearTimeout(t)
  }, [answered])
  const n = Math.max(total, 1)
  const gap = Math.min(10, 120 / n)
  const w = n * gap + 18
  return (
    <svg width={w} height="34" viewBox={`0 0 ${w} 34`} role="img" aria-label={`${answered} of ${total} answered`} className="overflow-visible">
      <path d={`M4 18 h${w - 8} l-4 16 h${-(w - 16)} z`} className="fill-ink" />
      {Array.from({ length: n }, (_, i) => {
        const x = 9 + i * gap
        if (i < answered && i !== leaving) return null
        return (
          <g key={i} style={i === leaving ? { animation: 'quiver-out 0.6s var(--ease-out) both', transformOrigin: `${x}px 20px` } : undefined}>
            <line x1={x} y1="21" x2={x} y2="4" className={i === leaving ? 'stroke-clay' : 'stroke-ink'} strokeWidth="1.8" strokeLinecap="round" />
            <path d={`M${x - 2.6} 6.5 L${x} 1 L${x + 2.6} 6.5 Z`} className={i === leaving ? 'fill-clay' : 'fill-ink'} />
          </g>
        )
      })}
    </svg>
  )
}

// Processing: one ring per pipeline stage, lit only by the stage events the server actually sends.
export function StageRings({ stages, size = 96 }) {
  const c = size / 2
  const step = (c - 6) / Math.max(stages.length, 1)
  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true" className="shrink-0 overflow-visible">
      {stages.map((s, i) => {
        const r = c - 4 - i * step
        const cls = s.status === 'done' ? 'stroke-ink' : s.status === 'running' ? 'stroke-clay' : s.status === 'failed' ? 'stroke-danger' : 'stroke-line'
        return (
          <g key={s.name}>
            <circle cx={c} cy={c} r={r} fill="none" className={cls} strokeWidth={s.status === 'done' ? 3 : 2} strokeDasharray={s.status === 'failed' ? '3 3' : undefined} />
            {s.status === 'running' && <circle cx={c} cy={c} r={r} fill="none" className="stroke-clay" strokeWidth="1.5" style={{ transformOrigin: 'center', transformBox: 'fill-box', animation: 'ring-ping 1.4s ease-out infinite' }} />}
          </g>
        )
      })}
      <circle cx={c} cy={c} r="3" className={stages.every((s) => s.status === 'done') ? 'fill-clay' : 'fill-line-strong'} />
    </svg>
  )
}
