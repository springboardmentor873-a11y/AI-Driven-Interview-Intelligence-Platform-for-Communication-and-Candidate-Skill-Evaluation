import { ArrowRight, CaretDown, Play } from '@phosphor-icons/react'
import { AnimatePresence, motion } from 'framer-motion'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, errorText } from '../api'
import { useAuth } from '../auth'
import { Counter, Delta, Magnetic, Rise, SPRING, Stagger } from '../components/Motion'
import { Alert, SkeletonPage, TYPE_LABEL, bandOf, fmt, fmtDate, topicLabel, useFetch } from '../components/ui'
import { dashboardSchema } from '../lib/schemas'

const greeting = () => { const h = new Date().getHours(); return h < 12 ? 'Morning' : h < 17 ? 'Afternoon' : 'Evening' }
const scoreInk = (s) => (s == null ? 'text-faint' : s >= 75 ? 'text-good' : s < 60 ? 'text-clay-ink' : 'text-ink')

export default function Dashboard() {
  const { user } = useAuth()
  const { data, loading, error, reload } = useFetch(() => api.get('/api/analytics/me'), [], { schema: dashboardSchema })
  const resumes = useFetch(() => api.get('/api/resumes'))
  if (error) return <Alert action={<button className="btn-quiet btn-sm" onClick={reload}>Retry</button>}>{errorText(error, 'Could not load your record.')}</Alert>
  if (loading || !data) return <SkeletonPage />
  const first = user.name.split(' ')[0]
  return data.total_sessions ? <Record data={data} first={first} /> : <FirstRun data={data} first={first} hasResume={!!resumes.data?.length} />
}

function StartCta({ label }) {
  return (
    <Magnetic>
      <Link to="/interviews/new" className="btn-primary px-7 py-3 text-base"><Play size={16} weight="fill" aria-hidden="true" />{label}</Link>
    </Magnetic>
  )
}

// A line chart drawn straight on the page, annotated in words instead of a legend.
function Journey({ trend }) {
  const W = 720, H = 240, pad = 24
  const pts = trend.map((t, i) => ({ x: trend.length === 1 ? W / 2 : pad + (i / (trend.length - 1)) * (W - pad * 2), o: t.overall, tech: t.technical }))
  const y = (v) => H - 30 - ((v ?? 0) / 100) * (H - 60)
  const line = (k) => pts.filter((p) => p[k] != null).map((p, i) => `${i ? 'L' : 'M'}${p.x.toFixed(1)},${y(p[k]).toFixed(1)}`).join(' ')
  const last = pts[pts.length - 1]
  const lowest = pts.reduce((m, p) => (p.o != null && (m == null || p.o < m.o) ? p : m), null)
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="mt-4 block h-auto w-full overflow-visible" role="img"
      aria-label={`Overall by round: ${trend.map((t) => fmt(t.overall)).join(', ')}`}>
      <line x1="0" x2={W} y1={H - 20} y2={H - 20} className="stroke-ink" strokeWidth="1.5" />
      {[60, 75].map((b) => <g key={b}><line x1="28" x2={W} y1={y(b)} y2={y(b)} className="stroke-ink/25" strokeDasharray="4 6" /><text x="0" y={y(b) + 4} className="fill-muted text-[12px] font-semibold">{b}</text></g>)}
      <motion.path d={line('tech')} fill="none" className="stroke-art-4" strokeWidth="2.5" strokeOpacity="0.8" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.6, delay: 0.3 }} />
      <motion.path d={line('o')} fill="none" className="stroke-accent" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.4, ease: [0.16, 1, 0.3, 1] }} />
      {pts.map((p, i) => p.o != null && <circle key={i} cx={p.x} cy={y(p.o)} r={i === pts.length - 1 ? 7 : 3.5} className={i === pts.length - 1 ? 'fill-ink' : 'fill-accent'} />)}
      {last?.o != null && <text x={last.x} y={y(last.o) - 16} textAnchor="end" className="fill-ink font-display text-[20px]">{fmt(last.o)} now</text>}
      {lowest && lowest !== last && trend.length > 2 && <text x={lowest.x} y={y(lowest.o) + 26} textAnchor="middle" className="fill-ink text-[13px] font-semibold">lowest, {fmt(lowest.o)}</text>}
      {pts[pts.length - 1]?.tech != null && <text x={W} y={y(pts[pts.length - 1].tech) + 22} textAnchor="end" className="fill-art-4 text-[13px] font-semibold">technical {fmt(pts[pts.length - 1].tech)}</text>}
      <text x="0" y={H} className="fill-faint text-[12px]">{fmtDate(trend[0]?.date)}</text>
      <text x={W} y={H} textAnchor="end" className="fill-faint text-[12px]">{fmtDate(trend[trend.length - 1]?.date)}</text>
    </svg>
  )
}

function Record({ data, first }) {
  const a = data.averages
  const trend = data.trend
  const last = trend[trend.length - 1]
  const prev = trend.length > 1 ? trend[trend.length - 2] : null
  const focus = data.weak_area_prediction

  return (
    <Stagger className="space-y-20">
      {/* The one number that matters, printed on the page */}
      <Rise as="section" className="flex flex-wrap items-center gap-x-14 gap-y-6">
        {last?.overall != null && (
          <Link to={`/interviews/${last.session_id}/report`} className="relative grid h-60 w-60 shrink-0 place-items-center" aria-label={`Latest round ${fmt(last.overall)}, open report`}>
            <span className="art-ripple" aria-hidden="true" /><span className="art-ripple" aria-hidden="true" style={{ animationDelay: '-1.7s' }} /><span className="art-ripple" aria-hidden="true" style={{ animationDelay: '-3.4s' }} />
            <Counter value={Math.round(last.overall)} className="num-display print relative text-hero" />
          </Link>
        )}
        <div className="min-w-0 flex-1">
          <p className="text-muted">{greeting()}, {first}. Your latest round</p>
          <h1 className="mt-2 text-title">{last?.title}</h1>
          <p className="mt-4 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted">
            <span className="highlight px-1 font-semibold text-ink">{bandOf(last?.overall)}</span>
            <span>{TYPE_LABEL[last?.type]}</span><span>{fmtDate(last?.date)}</span>
            {prev?.overall != null && last?.overall != null && <span className="flex items-center gap-1"><Delta value={last.overall - prev.overall} />on last time</span>}
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-6">
            <StartCta label="New round" />
            <Link to={`/interviews/${last.session_id}/report`} className="link font-semibold">Read the report</Link>
          </div>
        </div>
      </Rise>

      {/* Three numbers on one rule, sized below the headline score */}
      <Rise as="section" aria-label="Your numbers" className="data flex flex-wrap border-t-[1.5px] border-ink pb-2">
        <div className="flex flex-[2_1_320px] items-end gap-8 pr-8 pt-6">
          <div><p className="text-sm text-muted">Average</p><Counter value={Math.round(a.overall ?? 0)} className="num-display print-sm mt-1 block text-kpi" /></div>
          {data.improvement != null && trend.length > 1 && <p className="pb-2 text-sm text-muted"><Delta value={data.improvement} className="text-sm" /> since your first round</p>}
        </div>
        <div className="flex-[1_1_140px] border-l border-line px-8 pt-6"><p className="text-sm text-muted">Best</p><Counter value={Math.round(data.best_score ?? 0)} className="num-display print-sm mt-1 block text-kpi" /></div>
        <div className="flex-[1_1_140px] border-l border-line pl-8 pt-6"><p className="text-sm text-muted">Rounds</p><Counter value={data.total_sessions} className="num-display print-sm mt-1 block text-kpi" /></div>
      </Rise>

      {data.pending_sessions.length > 0 && <Pending rows={data.pending_sessions} />}

      <Rise as="section" className="flex flex-wrap items-center gap-14">
        <div className="data min-w-0 flex-[999_1_520px]">
          <div className="flex items-baseline justify-between"><h2 className="text-3xl">How you are moving</h2><Link to="/history" className="link text-sm">History</Link></div>
          {trend.length > 1 ? <Journey trend={trend} /> : <p className="mt-6 text-muted">Your line starts after round two.</p>}
        </div>
        <Focus focus={focus} />
      </Rise>

      <Rise as="section" className="data grid gap-14 lg:grid-cols-[1.3fr_1fr]">
        <div>
          <h2 className="text-3xl">Recent rounds</h2>
          <ul className="mt-4">
            {trend.slice(-5).reverse().map((s) => (
              <li key={s.session_id}>
                <Link to={`/interviews/${s.session_id}/report`} className="group flex items-baseline gap-6 border-b border-line py-4">
                  <span className={`num-display w-14 text-4xl ${scoreInk(s.overall)}`}>{fmt(s.overall)}</span>
                  <span className="serif min-w-0 flex-1 truncate text-xl group-hover:underline group-hover:decoration-accent group-hover:decoration-2 group-hover:underline-offset-4">{s.title}</span>
                  <span className="hidden text-sm text-faint sm:block">{fmtDate(s.date)}</span>
                </Link>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h2 className="text-3xl">By topic</h2>
          <ul className="mt-6 space-y-5">
            {data.skill_wise.slice(0, 5).map((s) => (
              <li key={s.skill} className="flex items-center gap-4">
                <span className="w-32 truncate text-sm font-medium">{topicLabel(s.skill)}</span>
                <span className="relative h-3 flex-1 rounded-full bg-ink/10"><motion.span className="absolute inset-y-0 left-0 rounded-full bg-accent" initial={{ width: 0 }} animate={{ width: `${s.score}%` }} transition={SPRING} /></span>
                <span className="num w-8 text-right font-semibold">{fmt(s.score)}</span>
              </li>
            ))}
          </ul>
        </div>
      </Rise>
    </Stagger>
  )
}

// What to work on next, printed inside an ink shape with an orbit around it; the rest opens on request.
function Focus({ focus }) {
  const [more, setMore] = useState(false)
  const top = focus[0]
  return (
    <div className="relative mx-auto grid aspect-square w-full max-w-[19rem] flex-[1_1_260px] place-items-center">
      <span className="absolute inset-0 bg-ink" style={{ borderRadius: '58% 42% 50% 50% / 48% 56% 44% 52%' }} aria-hidden="true" />
      <span className="art-spin absolute -inset-4 rounded-full border-2 border-dashed border-accent/70" aria-hidden="true" />
      <div className="relative px-8 text-center text-bg">
        <p className="text-sm opacity-80">Focus next</p>
        {top ? (
          <>
            <p className="num-display mt-1 text-6xl text-accent" style={{ textShadow: '0.04em 0.04em 0 rgb(var(--accent-2))' }}>{fmt(top.projected_next)}</p>
            <p className="serif mt-2 text-xl leading-tight">{top.area}</p>
            <AnimatePresence>
              {more && (
                <motion.ul initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} exit={{ opacity: 0, height: 0 }} className="mt-3 space-y-1 overflow-hidden text-sm opacity-90">
                  {focus.slice(1, 4).map((w) => <li key={w.key}>{w.area} <span className="num opacity-70">{fmt(w.projected_next)}</span></li>)}
                </motion.ul>
              )}
            </AnimatePresence>
            {focus.length > 1 && (
              <button className="mt-3 inline-flex items-center gap-1 text-sm text-accent hover:underline" onClick={() => setMore((m) => !m)} aria-expanded={more}>
                {more ? 'Less' : `${focus.length - 1} more`}<CaretDown size={12} className={more ? 'rotate-180' : ''} aria-hidden="true" />
              </button>
            )}
          </>
        ) : <p className="serif mt-3 text-xl">Nothing below 70. Go harder.</p>}
      </div>
    </div>
  )
}

// Unfinished rounds as sentences, not boxes. Two show; the rest wait behind a toggle.
function Pending({ rows }) {
  const [all, setAll] = useState(false)
  const shown = all ? rows : rows.slice(0, 2)
  return (
    <Rise as="section" aria-label="Unfinished rounds" className="data space-y-3">
      {shown.map((s) => (
        <p key={s.id} className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <span className={`highlight px-1 text-sm font-bold ${s.status === 'in_progress' ? 'text-clay-ink' : 'text-good'}`}>{s.status === 'in_progress' ? 'Paused' : 'Assigned'}</span>
          <span className="serif text-xl">{s.title}</span>
          {s.total > 0 && (
            <span className="flex gap-1" role="img" aria-label={`${s.answered} of ${s.total} answered`}>
              {Array.from({ length: s.total }, (_, i) => <span key={i} className={`h-2 w-2 rounded-full border-[1.5px] border-ink ${i < s.answered ? 'bg-ink' : ''}`} />)}
            </span>
          )}
          <span className="text-sm text-faint">{fmtDate(s.scheduled_at || s.created_at)}</span>
          <Link to={`/interview/${s.id}`} className="link inline-flex items-center gap-1 font-semibold">{s.status === 'in_progress' ? 'Resume' : 'Begin'}<ArrowRight size={14} aria-hidden="true" /></Link>
        </p>
      ))}
      {rows.length > 2 && <button className="text-sm text-muted underline-offset-4 hover:underline" onClick={() => setAll((x) => !x)} aria-expanded={all}>{all ? 'Fewer' : `${rows.length - 2} more unfinished`}</button>}
    </Rise>
  )
}

function FirstRun({ first, hasResume, data }) {
  const steps = [
    { title: 'Add your resume', to: '/resumes', done: hasResume },
    { title: 'Run a round', to: '/interviews/new', done: false },
    { title: 'Read the report', to: null, done: false },
  ]
  return (
    <Stagger className="space-y-16">
      <Rise as="section" className="max-w-3xl pt-8">
        <p className="text-muted">{greeting()}, {first}</p>
        <h1 className="mt-3 text-[clamp(3.5rem,2.5rem+4vw,6.5rem)] leading-[0.92]">Your first round<span className="text-accent">.</span></h1>
        <div className="mt-10 flex items-center gap-6"><StartCta label="Start" /><span className="text-sm text-muted">About ten minutes</span></div>
      </Rise>
      <Rise as="ol" className="grid border-t-[1.5px] border-ink sm:grid-cols-3">
        {steps.map((s, i) => {
          const body = (
            <span className="flex items-baseline gap-4 py-6 pr-6">
              <span className={`num-display text-4xl ${s.done ? 'text-good' : 'print-sm'}`}>{i + 1}</span>
              <span className={`serif text-xl ${s.done ? 'text-muted line-through decoration-accent' : ''}`}>{s.title}</span>
            </span>
          )
          return <li key={s.title} className={i ? 'sm:border-l sm:border-line sm:pl-6' : ''}>{s.to && !s.done ? <Link to={s.to} className="block hover:underline hover:decoration-accent">{body}</Link> : body}</li>
        })}
      </Rise>
      {data.pending_sessions.length > 0 && <Pending rows={data.pending_sessions} />}
    </Stagger>
  )
}
