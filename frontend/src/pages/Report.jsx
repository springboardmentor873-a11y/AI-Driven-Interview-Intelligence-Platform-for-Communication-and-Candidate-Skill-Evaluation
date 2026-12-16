import { ArrowCounterClockwise, CameraSlash, CaretDown, DownloadSimple, PencilSimple, Play, SealCheck, SealWarning } from '@phosphor-icons/react'
import { AnimatePresence, motion } from 'framer-motion'
import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, downloadFile, errorText } from '../api'
import { useAuth } from '../auth'
import { EvidenceList } from '../components/Evidence'
import { Counter, Magnetic, Ring, SPRING, Stagger, TabMark, Tile } from '../components/Motion'
import ProcessingStatus from '../components/ProcessingStatus'
import ZoneArt from '../components/ZoneArt'
import { Alert, CAT_LABEL, CATS, PARAM_LABEL, PageHeader, ScoreBar, SkeletonPage, TYPE_LABEL, bandOf, fmt, fmtDate, fmtDateTime } from '../components/ui'
import { reportSchema } from '../lib/schemas'
import QuestionPanel from './report/QuestionPanel'
import RecruiterPanel, { OverrideModal } from './report/RecruiterPanel'

export default function Report() {
  const { id } = useParams()
  const { user } = useAuth()
  const [state, setState] = useState({ loading: true })
  const [n, setN] = useState(0)
  const reload = useCallback(() => setN((x) => x + 1), [])
  useEffect(() => {
    let alive = true
    api.get(`/api/interviews/${id}/report`)
      .then((r) => {
        const v = reportSchema.safeParse(r.data)
        if (!alive) return
        if (v.success) setState({ data: r.data })
        else setState({ error: new Error(`Unexpected report format at ${v.error.issues[0].path.join('.')}`) })
      })
      .catch((e) => alive && setState({ error: e, processing: e.response?.status === 409 ? e.response.data : null }))
    return () => { alive = false }
  }, [id, n])
  if (state.loading) return <SkeletonPage />
  if (state.processing) {
    const none = state.processing.report_status === 'none'
    return (
      <div className="max-w-3xl">
        <PageHeader title={none ? 'Not finished' : 'Scoring'} />
        {none ? <Link className="btn-primary" to={`/interview/${id}`}><Play size={16} weight="fill" aria-hidden="true" />Continue</Link> : <Tile className="p-8"><ProcessingStatus sid={id} onReady={reload} /></Tile>}
      </div>
    )
  }
  if (state.error) return <Alert action={<button className="btn-quiet btn-sm" onClick={reload}>Retry</button>}>{errorText(state.error, state.error.message)}</Alert>
  return <ReportView data={state.data} viewer={user} reload={reload} />
}

export function ReportView({ data, viewer, reload, shared = false }) {
  const nav = useNavigate()
  const s = data.scores
  const fb = data.feedback || {}
  const staff = !shared && viewer && viewer.role !== 'candidate'
  const self = !shared && viewer && data.candidate.id === viewer.id
  const sid = data.session.id
  const [qIndex, setQIndex] = useState(0)
  const [seek, setSeek] = useState(null)
  const [override, setOverride] = useState(null)
  const [openCat, setOpenCat] = useState(null)
  const [msg, setMsg] = useState('')
  const questions = data.questions
  const current = questions[qIndex]
  const overrideBy = useCallback((line) => data.overrides?.find((o) => o.target === line.key && o.version === line.override?.version)?.by, [data.overrides])

  // Feedback citations jump to the question and the exact passage.
  const jump = (t, questionId, e) => {
    const i = questions.findIndex((q) => q.id === questionId)
    if (i >= 0) setQIndex(i)
    setSeek({ t, e: e || { start: t }, nonce: Date.now() })
    setTimeout(() => document.getElementById('question-detail')?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 50)
  }
  const pdf = async () => {
    setMsg('')
    try { await downloadFile(shared ? `/api/share/${shared}/report.pdf` : `/api/interviews/${sid}/report.pdf`, `SmartHire_report_${sid}.pdf`) } catch (e) { setMsg(errorText(e)) }
  }
  const retry = async (aid) => {
    try { await api.post(`/api/interviews/${sid}/answers/${aid}/retry`); nav(`/interview/${sid}`) } catch (e) { setMsg(errorText(e)) }
  }
  const v = data.verification

  return (
    <div className="space-y-12">
      <header className="flex flex-wrap items-end justify-between gap-6">
        <div className="min-w-0">
          <p className="flex flex-wrap items-center gap-2 text-sm text-faint">
            <span>{data.session.title}</span>
            <span className="chip">{TYPE_LABEL[data.session.interview_type] || data.session.interview_type}</span>
            <span>{fmtDate(data.session.completed_at)}</span>
          </p>
          <h1 className="mt-2 text-4xl">{self ? 'Your report' : data.candidate.name}</h1>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {v && <Verification v={v} />}
          <button className="btn-quiet" onClick={pdf}><DownloadSimple size={16} aria-hidden="true" />PDF</button>
          {self && <Magnetic><Link to="/interviews/new" className="btn-primary"><ArrowCounterClockwise size={16} aria-hidden="true" />Practise again</Link></Magnetic>}
        </div>
      </header>
      <Alert>{msg}</Alert>

      {/* Overall plus four categories. A category opens its parameter breakdown underneath. */}
      <Stagger className="grid grid-cols-12 gap-3">
        <Tile className="col-span-12 flex flex-col justify-between gap-8 p-8 lg:col-span-5">
          <div className="flex items-center gap-8">
            <Ring value={s.overall} size={184} stroke={12} label={s.overall == null ? 'Overall: not enough evidence' : `Overall ${fmt(s.overall)}`}>
              {s.overall == null ? <span className="text-sm text-faint">n/a</span> : <Counter value={Math.round(s.overall)} className="num-display text-hero" />}
            </Ring>
            <div>
              <p className="eyebrow">Overall</p>
              <p className="mt-2 text-2xl font-semibold">{s.rating || 'Not rated'}</p>
              <div className="mt-3 flex flex-wrap gap-2">
                {data.partial && s.overall != null && <span className="chip">Partial</span>}
                {data.low_confidence_count > 0 && <span className="pill bg-warning-soft text-warning">{data.low_confidence_count} to review</span>}
                {!data.vision_used && <span className="chip"><CameraSlash size={12} aria-hidden="true" />Camera off</span>}
              </div>
            </div>
          </div>
          {fb.headline && <p className="max-w-md text-lg leading-snug text-muted">{fb.headline}</p>}
        </Tile>
        <div className="col-span-12 grid grid-cols-2 gap-3 lg:col-span-7">
        {CATS.map((c) => (
          <CategoryTile key={c} c={c} score={s[c]} weight={data.weights_used?.[c] ?? data.weights?.[c] ?? 0} o={data.category_overrides?.[c]}
            open={openCat === c} onToggle={() => setOpenCat((x) => (x === c ? null : c))}
            onOverride={staff && data.flags?.overrides ? () => setOverride({ target: `category.${c}`, label: CAT_LABEL[c], current: s[c] }) : null} />
        ))}
        </div>
        <AnimatePresence initial={false}>
          {openCat && (
            <motion.div key={openCat} className="col-span-12 overflow-hidden" initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={SPRING}>
              <Tile rise={false} spotlight={false} className="p-6">
                <h3 className="text-sm font-semibold">{CAT_LABEL[openCat]}</h3>
                <div className="mt-4 grid gap-x-10 gap-y-4 md:grid-cols-2 xl:grid-cols-3">
                  {Object.entries(data.sub_scores?.[openCat] || {}).map(([k, val]) => <ScoreBar key={k} label={PARAM_LABEL[k] || k} score={val} compact />)}
                </div>
              </Tile>
            </motion.div>
          )}
        </AnimatePresence>
      </Stagger>

      {staff && <RecruiterPanel data={data} reload={reload} />}

      <Feedback fb={fb} onJump={jump} />

      <section id="question-detail" aria-labelledby="qbq-h" className="scroll-mt-24">
        <div className="mb-4 flex flex-wrap items-end justify-between gap-4">
          <h2 id="qbq-h" className="text-2xl">Answers</h2>
          <div className="flex gap-1" role="tablist" aria-label="Questions"
            onKeyDown={(e) => {
              if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return
              e.preventDefault()
              const n = (qIndex + (e.key === 'ArrowRight' ? 1 : -1) + questions.length) % questions.length
              setQIndex(n); e.currentTarget.querySelectorAll('[role=tab]')[n]?.focus()
            }}>
            {questions.map((q, i) => {
              const ov = q.answer?.scores?.overall
              const on = i === qIndex
              return (
                <button key={q.id} role="tab" aria-selected={on} tabIndex={on ? 0 : -1} onClick={() => setQIndex(i)}
                  className={`relative flex min-w-16 flex-col items-start rounded-md px-3 py-2 text-left transition-colors ${on ? 'bg-raised text-ink' : 'text-muted hover:bg-raised/50'}`}>
                  <span className="text-xs text-faint">Q{i + 1}{q.is_followup ? ' F' : ''}</span>
                  <span className="num text-lg font-semibold">{q.skipped ? 'skip' : ov == null ? 'n/a' : fmt(ov)}</span>
                  {on && <TabMark id={`q-tab-${sid}`} />}
                </button>
              )
            })}
          </div>
        </div>
        <AnimatePresence mode="wait">
          {current && <QuestionPanel key={current.id} q={current} index={qIndex} sid={sid} seek={seek} staff={staff} self={self} shared={shared}
            practice={data.session.mode === 'practice' && data.flags?.retry_diff} onOverride={setOverride} onRetry={retry} flags={data.flags || {}} overrideBy={overrideBy} />}
        </AnimatePresence>
      </section>

      <details className="tile group p-6">
        <summary className="flex cursor-pointer list-none items-center justify-between font-semibold">Rubric<CaretDown size={14} className="text-faint transition-transform group-open:rotate-180" aria-hidden="true" /></summary>
        <p className="mt-2 text-xs text-faint">Levels 1 to 5 map to 0, 25, 50, 75, 100. Unverified quotes never count.</p>
        <div className="mt-4 overflow-x-auto">
          <table className="table-dense w-full min-w-[720px] text-sm">
            <thead><tr><th>Competency</th>{[1, 2, 3, 4, 5].map((l) => <th key={l}>{l}</th>)}</tr></thead>
            <tbody>{data.rubric.map((c) => <tr key={c.key}><td className="font-medium">{c.name}</td>{[1, 2, 3, 4, 5].map((l) => <td key={l} className="align-top text-xs text-muted">{c.anchors[String(l)]}</td>)}</tr>)}</tbody>
          </table>
        </div>
      </details>
      {override && <OverrideModal sid={sid} target={override} onClose={() => setOverride(null)} onSaved={() => { setOverride(null); reload?.() }} />}
    </div>
  )
}

function Verification({ v }) {
  const ok = v.status === 'pass'
  if (v.status === 'unsigned') return <span className="chip">Unsigned</span>
  return (
    <Link to={`/verify/${v.code}`} className={`pill border py-1 ${ok ? 'border-accent/30 bg-accent-soft text-clay-ink' : 'border-danger/30 bg-danger-soft text-danger'}`} title={ok ? `Signed ${fmtDateTime(v.signed_at)}` : 'Changed after signing'}>
      {ok ? <SealCheck size={14} weight="fill" aria-hidden="true" /> : <SealWarning size={14} weight="fill" aria-hidden="true" />}{ok ? 'Verified' : 'Changed'}
    </Link>
  )
}

function CategoryTile({ c, score, weight, o, open, onToggle, onOverride }) {
  return (
    <Tile className={`p-0 ${open ? 'border-accent/40' : ''}`} as="div">
      <div className="flex h-full flex-col p-6">
        <div className="flex items-start justify-between gap-2">
          <p className="text-sm text-muted">{CAT_LABEL[c]}</p>
          <span className="font-mono text-xs text-faint">{Math.round(weight * 100)}%</span>
        </div>
        <div className="mt-3 flex items-baseline gap-3">
          {score == null ? <span className="num-display text-kpi text-faint">n/a</span> : <Counter value={Math.round(score)} className="num-display print-sm text-kpi" />}
          {o && <s className="num text-faint" aria-label={`was ${fmt(o.ai)}`}>{fmt(o.ai) || 'n/a'}</s>}
        </div>
        {score != null && <div className="mt-3"><ScoreBar score={score} compact /></div>}
        <div className="mt-auto flex items-center justify-between pt-4">
          <button className="flex items-center gap-1 text-xs text-muted hover:text-ink" onClick={onToggle} aria-expanded={open}>
            {score == null ? 'Too little evidence' : bandOf(score)}<CaretDown size={12} className={`transition-transform ${open ? 'rotate-180' : ''}`} aria-hidden="true" />
          </button>
          {onOverride && <button className="rounded-sm p-1 text-faint hover:bg-raised hover:text-ink" onClick={onOverride} aria-label={`Override ${CAT_LABEL[c]}`}><PencilSimple size={14} aria-hidden="true" /></button>}
        </div>
      </div>
    </Tile>
  )
}

const FB_TABS = [['strengths', 'Went well'], ['weaknesses', 'Held back'], ['next', 'Next']]

// Feedback behind three tabs instead of one long wall; each point links to the moment it is based on.
function Feedback({ fb, onJump }) {
  const [tab, setTab] = useState('strengths')
  const counts = { strengths: fb.strengths?.length || 0, weaknesses: fb.weaknesses?.length || 0, next: (fb.suggestions?.length || 0) + (fb.practice_recommendations?.length || 0) }
  return (
    <section className="tile" aria-labelledby="fb-h">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-line px-6">
        <h2 id="fb-h" className="py-4 text-lg">Feedback</h2>
        <div className="flex" role="tablist" aria-label="Feedback">
          {FB_TABS.map(([k, l]) => (
            <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={`relative px-4 py-4 text-sm transition-colors ${tab === k ? 'text-ink' : 'text-muted hover:text-ink'}`}>
              {l}<span className="num ml-2 text-xs text-faint">{counts[k]}</span>
              {tab === k && <TabMark id="fb-tab" className="inset-x-0 bottom-0" />}
            </button>
          ))}
        </div>
      </div>
      <AnimatePresence mode="wait">
        <motion.div key={tab} className="p-6" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.18 }}>
          {tab === 'next' ? (
            <div className="grid gap-8 lg:grid-cols-[1.4fr_1fr]">
              <Points items={fb.suggestions} onJump={onJump} empty="Nothing to add" />
              <div className="space-y-6">
                {fb.practice_recommendations?.length > 0 && (
                  <ol className="space-y-3">{fb.practice_recommendations.map((p, i) => <li key={p} className="flex gap-3 text-sm"><span className="num grid h-6 w-6 shrink-0 place-items-center rounded-full bg-accent-soft text-xs text-clay-ink">{i + 1}</span><span className="pt-px">{p}</span></li>)}</ol>
                )}
                {fb.learning_resources?.length > 0 && (
                  <ul className="flex flex-wrap gap-2">{fb.learning_resources.map((r) => <li key={r.name}>{r.url ? <a className="chip hover:border-line-strong hover:text-ink" href={r.url} target="_blank" rel="noreferrer">{r.name}</a> : <span className="chip">{r.name}</span>}</li>)}</ul>
                )}
              </div>
            </div>
          ) : <Points items={fb[tab]} onJump={onJump} empty={tab === 'strengths' ? 'Nothing above 75 yet' : 'Nothing below 60'} />}
        </motion.div>
      </AnimatePresence>
    </section>
  )
}

function Points({ items, onJump, empty }) {
  if (!items?.length) return <p className="text-sm text-faint">{empty}</p>
  return (
    <ul className="grid gap-6 md:grid-cols-2">
      {items.map((it, i) => (
        <li key={i} className="border-l border-line pl-4">
          <p>{it.text}</p>
          <EvidenceList items={it.evidence} onJump={(t, qid) => onJump(t, qid, it.evidence?.find((e) => e.start === t))} showQuestion max={2} />
        </li>
      ))}
    </ul>
  )
}

export function SharedReport() {
  const { token } = useParams()
  const [state, setState] = useState({ loading: true })
  useEffect(() => { api.get(`/api/share/${token}`).then((r) => setState({ data: r.data })).catch((e) => setState({ error: e })) }, [token])
  return (
    <div className="relative isolate min-h-screen bg-bg" data-surface="candidate" data-zone="recruiter">
      <ZoneArt zone="recruiter" />
      <main id="main" className="mx-auto max-w-6xl px-6 py-10">
        {state.loading ? <SkeletonPage /> : state.error ? <Alert>{errorText(state.error)}</Alert> : <ReportView data={state.data} shared={token} />}
      </main>
    </div>
  )
}
