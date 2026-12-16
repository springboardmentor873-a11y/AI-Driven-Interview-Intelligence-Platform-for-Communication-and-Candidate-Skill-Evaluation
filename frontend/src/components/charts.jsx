import { motion, useReducedMotion } from 'framer-motion'
import { CAT_LABEL, CATS, fmtDate } from './ui'

// Charts: sparklines, dot plots, strip plots and small multiples only, drawn in the single-hue ink ramp
// and labelled directly. Every chart carries a screen-reader table with the same numbers.
const BANDS = [40, 60, 75, 90]

function SrTable({ caption, cols, rows }) {
  return (
    <table className="sr-only">
      <caption>{caption}</caption>
      <thead><tr>{cols.map((h) => <th key={h}>{h}</th>)}</tr></thead>
      <tbody>{rows.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j}>{v ?? 'insufficient evidence'}</td>)}</tr>)}</tbody>
    </table>
  )
}

// Sparkline of 0-100 values; nulls leave a gap. The last value gets a dot.
export function Sparkline({ values, width = 96, height = 20, label, strong = false }) {
  const stroke = strong ? 'stroke-accent' : 'stroke-ink/70'
  const dot = strong ? 'fill-accent' : 'fill-muted'
  const pts = values.map((v, i) => (v == null ? null : [values.length === 1 ? width / 2 : (i / (values.length - 1)) * (width - 4) + 2, height - 2 - (v / 100) * (height - 4)]))
  const segs = []
  let cur = []
  pts.forEach((p) => { if (p) cur.push(p); else if (cur.length) { segs.push(cur); cur = [] } })
  if (cur.length) segs.push(cur)
  const last = [...pts].reverse().find(Boolean)
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`${label || 'Scores'}: ${values.map((v) => (v == null ? 'none' : Math.round(v))).join(', ')}`}>
      <line x1="0" x2={width} y1={height - 2 - 0.6 * (height - 4)} y2={height - 2 - 0.6 * (height - 4)} className="stroke-line" strokeDasharray="2 2" />
      {segs.map((s, i) => <polyline key={i} points={s.map((p) => p.join(',')).join(' ')} fill="none" className={stroke} strokeWidth={strong ? 2.5 : 1.75} strokeLinejoin="round" />)}
      {last && <circle cx={last[0]} cy={last[1]} r={strong ? 3.5 : 3} className={dot} />}
    </svg>
  )
}

// Trend over interviews as small multiples: one sparkline row per score, labelled directly.
export function TrendChart({ data }) {
  const rows = [['overall', 'Overall'], ...CATS.map((k) => [k, CAT_LABEL[k]])]
  return (
    <figure>
      <div aria-hidden="true" className="divide-y divide-line">
        {rows.map(([k, label]) => {
          const vals = data.map((d) => d[k])
          const last = [...vals].reverse().find((v) => v != null)
          const first = vals.find((v) => v != null)
          return (
            <div key={k} className="grid grid-cols-[140px_1fr_80px] items-center gap-4 py-2">
              <span className={`text-sm ${k === 'overall' ? 'font-semibold text-ink' : 'text-ink'}`}>{label}</span>
              <Sparkline values={vals} width={320} height={k === 'overall' ? 32 : 22} label={label} strong={k === 'overall'} />
              <span className="num text-right text-base font-semibold">{last == null ? 'n/a' : Math.round(last)}{first != null && last != null && data.length > 1 ? <span className={`ml-2 text-xs font-semibold ${last - first >= 0 ? 'text-good' : 'text-danger'}`}>{last - first >= 0 ? '+' : ''}{Math.round(last - first)}</span> : null}</span>
            </div>
          )
        })}
      </div>
      <figcaption className="mt-3 text-xs text-muted">{fmtDate(data[0]?.date)} to {fmtDate(data[data.length - 1]?.date)}</figcaption>
      <SrTable caption="Scores by interview" cols={['Interview', 'Overall', ...CATS.map((k) => CAT_LABEL[k])]} rows={data.map((r, i) => [`#${i + 1} ${fmtDate(r.date)}`, r.overall, ...CATS.map((k) => r[k])])} />
    </figure>
  )
}

// Category profile as a dot plot per category. With several people, each person gets their own lane inside
// the row and their own shade, with a key above, so close scores never print on top of each other.
const LANE_FILLS = ['bg-accent', 'bg-art-3', 'bg-ramp-2', 'bg-art-4']
export function CategoryDots({ series }) {
  const initials = (n) => n.split(' ').map((w) => w[0]).join('').slice(0, 2).toUpperCase()
  const many = series.length > 1
  const lane = 18
  const rowH = many ? series.length * lane + 8 : 28
  return (
    <figure>
      {many && (
        <ul className="mb-3 flex flex-wrap gap-x-5 gap-y-1 text-sm" aria-hidden="true">
          {series.map((s, i) => <li key={s.name} className="flex items-center gap-2"><span className={`h-3 w-3 rounded-full ${LANE_FILLS[i % LANE_FILLS.length]}`} /><span className="font-semibold">{initials(s.name)}</span><span className="text-muted">{s.name}</span></li>)}
        </ul>
      )}
      <div aria-hidden="true" className="divide-y divide-line">
        {CATS.map((k) => (
          <div key={k} className="grid grid-cols-[140px_1fr] items-center gap-4 py-3">
            <span className="text-sm font-medium text-ink">{CAT_LABEL[k]}</span>
            <div className="relative" style={{ height: rowH }}>
              {BANDS.map((b) => <span key={b} className="absolute inset-y-0 w-px bg-ink/20" style={{ left: `${b}%` }} />)}
              {series.map((s, i) => {
                const v = s.values?.[k]
                const top = many ? 4 + i * lane : 0
                return (
                  <div key={s.name} className="absolute inset-x-0" style={{ top, height: lane }}>
                    <span className="absolute inset-x-0 top-1/2 h-px bg-ink/10" />
                    {v != null && (
                      <span className="absolute top-1/2 flex -translate-y-1/2 items-center gap-1" style={{ left: `calc(${v}% - 6px)` }}>
                        <span className={`block h-3 w-3 rounded-full border-2 border-bg ${LANE_FILLS[i % LANE_FILLS.length]}`} />
                        <span className="num text-xs font-semibold">{Math.round(v)}</span>
                      </span>
                    )}
                  </div>
                )
              })}
            </div>
          </div>
        ))}
      </div>
      <figcaption className="mt-2 text-xs text-muted">0 to 100; lines mark the bands at 40, 60, 75, 90</figcaption>
      <SrTable caption="Category scores" cols={['Name', ...CATS.map((k) => CAT_LABEL[k])]} rows={series.map((s) => [s.name, ...CATS.map((k) => s.values?.[k])])} />
    </figure>
  )
}

// Counts per category as a dot plot with direct labels.
export function DotPlot({ data, x, y, name }) {
  const max = Math.max(1, ...data.map((d) => d[y] || 0))
  return (
    <figure>
      <div aria-hidden="true" className="flex h-40 items-end gap-1 border-b-[1.5px] border-ink">
        {data.map((d) => (
          <div key={d[x]} className="relative flex h-full flex-1 flex-col items-center justify-end">
            <span className="num absolute text-sm font-semibold text-ink" style={{ bottom: `${((d[y] || 0) / max) * 120 + 16}px` }}>{d[y] || ''}</span>
            <span className="absolute h-3 w-3 rounded-full bg-accent" style={{ bottom: `${((d[y] || 0) / max) * 120}px` }} />
          </div>
        ))}
      </div>
      <div aria-hidden="true" className="mt-1 flex gap-1">{data.map((d) => <span key={d[x]} className="flex-1 truncate text-center text-xs text-muted">{d[x]}</span>)}</div>
      <SrTable caption={name || y} cols={[x, y]} rows={data.map((d) => [d[x], d[y]])} />
    </figure>
  )
}

export function Distribution({ values, height = 28, label }) {
  // Strip plot of scores 0-100 for one question: each mark is a candidate.
  return (
    <svg viewBox="0 0 200 20" width="100%" height={height} role="img" aria-label={`${label}: ${values.map((v) => Math.round(v)).join(', ')}`}>
      <line x1="0" x2="200" y1="10" y2="10" className="stroke-ink/20" strokeWidth="1.5" />
      {BANDS.map((b) => <line key={b} x1={b * 2} x2={b * 2} y1="3" y2="17" className="stroke-ink/30" />)}
      {values.map((v, i) => <circle key={i} cx={Math.max(4, Math.min(196, v * 2))} cy="10" r="4" className="fill-accent stroke-bg" strokeWidth="1.5" />)}
    </svg>
  )
}

// Emerald area sparkline for KPI tiles: a line that draws itself in, a faint fill, and a lit end point.
export function AreaSpark({ values, width = 160, height = 44, label }) {
  const reduce = useReducedMotion()
  const vals = values.filter((v) => v != null)
  if (vals.length < 2) return null
  const lo = Math.max(0, Math.min(...vals) - 8), hi = Math.min(100, Math.max(...vals) + 8)
  const pts = vals.map((v, i) => [(i / (vals.length - 1)) * (width - 6) + 3, height - 3 - ((v - lo) / Math.max(1, hi - lo)) * (height - 8)])
  const d = pts.map((p, i) => `${i ? 'L' : 'M'}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(' ')
  const end = pts[pts.length - 1]
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`${label || 'Trend'}: ${vals.map(Math.round).join(', ')}`} className="overflow-visible">
      <path d={`${d} L${end[0]},${height} L${pts[0][0]},${height} Z`} className="fill-accent/10" />
      <motion.path d={d} fill="none" className="stroke-accent" strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round"
        initial={reduce ? false : { pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.1, ease: [0.16, 1, 0.3, 1] }} />
      <circle cx={end[0]} cy={end[1]} r="6" className="fill-accent/20" />
      <circle cx={end[0]} cy={end[1]} r="2.75" className="fill-accent" />
    </svg>
  )
}
