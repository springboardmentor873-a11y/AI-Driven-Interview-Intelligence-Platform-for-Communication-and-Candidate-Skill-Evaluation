import { ArrowCounterClockwise, CaretDown } from '@phosphor-icons/react'
import { AnimatePresence, motion } from 'framer-motion'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../../api'
import { EvidenceList } from '../../components/Evidence'
import { Ring, SPRING } from '../../components/Motion'
import Receipt, { receiptLines, sortLines } from '../../components/Receipt'
import Replay from '../../components/Replay'
import { CAT_LABEL, CATS, TYPE_LABEL, fmt } from '../../components/ui'
import { ignoreKey } from '../../lib/shortcuts'

// One answer: replay and transcript on the left, the score receipt on the right, readouts underneath.
export default function QuestionPanel({ q, index, sid, seek, staff, self, practice, onOverride, onRetry, flags, shared, overrideBy }) {
  const a = q.answer
  const panelRef = useRef(null)
  const replayRef = useRef(null)
  const [activeKey, setActiveKey] = useState(null)
  const [adhoc, setAdhoc] = useState(null)
  const [sort, setSort] = useState('rubric')
  const [focus, setFocus] = useState(false)
  const [diff, setDiff] = useState(null)
  const lines = useMemo(() => receiptLines(a), [a])
  const sorted = useMemo(() => sortLines(lines, sort), [lines, sort])
  const active = adhoc || lines.find((l) => l.key === activeKey) || null

  useEffect(() => {
    if (a?.attempts > 0) api.get(`/api/interviews/${sid}/answers/${a.id}/diff`).then((r) => setDiff(r.data)).catch(() => setDiff(null))
  }, [sid, a?.id, a?.attempts])

  const activate = useCallback((l, toggle = true) => {
    setAdhoc(null)
    setActiveKey((k) => (toggle && k === l.key ? null : l.key))
    if (l.t != null) replayRef.current?.seekTo(l.t - 2)
  }, [])
  const jumpTo = (e) => { setAdhoc({ key: 'evidence', evidence: [e], span: e }); replayRef.current?.seekTo(e.start - 2) }

  useEffect(() => {
    if (!seek) return
    setActiveKey(null)
    setAdhoc({ key: 'evidence', evidence: [seek.e], span: seek.e })
    replayRef.current?.seekTo(seek.t - 2)
  }, [seek])

  // J/K/L playback and F focus (single keys, can be switched off in Account); Up/Down between receipt lines.
  useEffect(() => {
    const onKey = (e) => {
      const tag = e.target?.tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || e.target?.isContentEditable) return
      if (document.querySelector('[role=dialog]')) return
      const k = ignoreKey(e) ? '' : e.key.toLowerCase()
      if (k === 'f' && flags.receipts !== false) { setFocus((x) => !x); return }
      if (k === 'k') { e.preventDefault(); replayRef.current?.toggle(); return }
      if (k === 'j') { replayRef.current?.nudge(-5); return }
      if (k === 'l') { replayRef.current?.nudge(5); return }
      if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && (activeKey || panelRef.current?.contains(document.activeElement))) {
        e.preventDefault()
        const i = sorted.findIndex((l) => l.key === activeKey)
        const n = sorted[e.key === 'ArrowDown' ? Math.min(sorted.length - 1, i + 1) : Math.max(0, i - 1)]
        if (n) { activate(n, false); document.getElementById(`line-${n.key}`)?.scrollIntoView({ block: 'nearest' }) }
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [sorted, activeKey, activate, flags.receipts])

  if (q.skipped || !a) {
    return <div className="tile p-6"><Heading q={q} index={index} /><p className="mt-3 text-sm text-faint">Skipped. Counts as zero for completeness.</p></div>
  }
  if (a.legacy) {
    return (
      <div className="tile p-6">
        <Heading q={q} index={index} />
        <p className="mt-3 text-sm text-faint">Scored before receipts{a.scores?.overall != null ? `, original ${fmt(a.scores.overall)}` : ''}.</p>
        {a.transcript && <p className="mt-4 leading-relaxed">{a.transcript}</p>}
      </div>
    )
  }
  const m = a.measured || {}
  const star = a.judged?.star
  const judgedLines = lines.filter((l) => l.basis === 'judged')
  const verified = judgedLines.filter((l) => l.score != null && l.status !== 'unverified').length
  const lowConf = judgedLines.filter((l) => l.status === 'low_confidence').length
  const unverified = judgedLines.filter((l) => l.status === 'unverified').length
  const scoreLog = a.provider_log?.find((e) => e.stage === 'score')
  const scorer = a.judged?.method === 'llm' ? `${scoreLog?.provider || 'model'} ${scoreLog?.model || ''}, ${a.judged.runs} runs` : 'rule engine'

  return (
    <motion.article ref={panelRef} className="tile" aria-label={`Question ${index + 1}`}
      initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={SPRING}>
      <div className="flex flex-wrap items-start justify-between gap-6 border-b border-line p-6">
        <Heading q={q} index={index} attempt={a.attempt_no} />
        <div className="flex items-center gap-4">
          {self && practice && a.status === 'scored' && <button className="btn-quiet btn-sm" onClick={() => onRetry(a.id)}><ArrowCounterClockwise size={14} aria-hidden="true" />Re-record</button>}
          {a.scores?.overall != null && <Ring value={a.scores.overall} size={64} stroke={5} label={`Answer score ${fmt(a.scores.overall)}`}><span className="num text-lg font-semibold">{fmt(a.scores.overall)}</span></Ring>}
        </div>
      </div>

      {diff && <div className="border-b border-line p-6"><DiffPanel diff={diff} /></div>}

      <div className="grid lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
        <div className="border-b border-line lg:border-b-0 lg:border-r">
          <div className="p-6 lg:sticky lg:top-16">
            {flags.replay !== false
              ? <Replay ref={replayRef} sid={sid} answer={a} active={active} focus={focus} lines={lines} onLine={(l) => activate(l, false)} shared={shared} receipts={flags.receipts !== false} />
              : <p className="leading-relaxed">{a.transcript}</p>}
            {star && (
              <div className="mt-6">
                <div className="grid grid-cols-4 gap-1">
                  {['situation', 'task', 'action', 'result'].map((k) => {
                    const on = star.parts?.[k]?.present
                    return (
                      <div key={k} className={`rounded-md px-3 py-2 ${on ? 'bg-accent-soft' : 'border border-dashed border-line-strong'}`}>
                        <p className={`text-xs font-semibold ${on ? 'text-clay-ink' : 'text-faint'}`}>{k[0].toUpperCase() + k.slice(1)}</p>
                      </div>
                    )
                  })}
                </div>
                {star.gaps?.map((g) => <p key={g.part} className="mt-2 text-sm text-muted">{g.message}</p>)}
              </div>
            )}
          </div>
        </div>
        <Receipt lines={sorted} activeKey={activeKey} onActivate={activate} onJump={jumpTo} sort={sort} setSort={setSort} overrideBy={overrideBy}
          staff={staff && flags.overrides} onOverride={(l) => onOverride({ target: l.key, answer_id: a.id, label: l.label, current: l.score })}
          footer={<>
            <p>{verified} of {judgedLines.length} judged lines verified{lowConf ? `, ${lowConf} low confidence` : ''}{unverified ? `, ${unverified} not counted` : ''}</p>
            <p>Never scored: accent, appearance, expression, age, gender</p>
            {staff && <p className="font-mono">{scorer}, rubric {a.judged?.rubric_version || 'current'}</p>}
          </>} />
      </div>

      <Readouts m={m} />

      {(a.feedback?.tips?.length > 0 || a.feedback?.model_answer) && (
        <div className="grid border-t border-line lg:grid-cols-2">
          {a.feedback?.tips?.length > 0 && (
            <div className="border-b border-line p-6 lg:border-b-0 lg:border-r">
              <h4 className="text-sm font-semibold">Next time</h4>
              <ul className="mt-3 space-y-3">{a.feedback.tips.map((t, i) => <li key={i}><p className="text-sm">{t.text}</p><EvidenceList items={t.evidence} onJump={(tt) => jumpTo(t.evidence.find((e) => e.start === tt) || { start: tt })} max={1} /></li>)}</ul>
            </div>
          )}
          {a.feedback?.model_answer && <div className="p-6"><h4 className="text-sm font-semibold">Strong answer covers</h4><p className="mt-3 max-w-prose text-sm text-muted">{a.feedback.model_answer}</p></div>}
        </div>
      )}
      {staff && (
        <details className="border-t border-line px-6 py-3 text-sm">
          <summary className="cursor-pointer text-muted">Pipeline</summary>
          <table className="table-dense mt-2 w-full text-xs">
            <thead><tr><th>Stage</th><th>Provider</th><th>Model</th><th className="text-right">Time</th></tr></thead>
            <tbody>{(a.provider_log || []).map((e) => <tr key={e.stage}><td>{e.stage}</td><td>{e.provider}{e.fallback_from?.length ? ` (after ${e.fallback_from.join(', ')})` : ''}</td><td>{e.model || ''}</td><td className="num text-right">{e.latency_ms} ms</td></tr>)}</tbody>
          </table>
          {a.followup_log?.decided && <p className="mt-2 text-muted">Follow-up asked: {a.followup_log.reason}</p>}
        </details>
      )}
    </motion.article>
  )
}

function Heading({ q, index, attempt }) {
  return (
    <div className="min-w-0 max-w-3xl">
      <p className="flex items-center gap-2 text-xs text-faint">
        <span className="num">Q{String(index + 1).padStart(2, '0')}</span>
        <span className="chip">{TYPE_LABEL[q.category] || q.category}</span>
        {q.is_followup && <span className="chip">Follow-up</span>}
        {attempt > 1 && <span className="chip">Attempt {attempt}</span>}
      </p>
      <h3 className="mt-2 text-xl leading-snug">{q.text}</h3>
    </div>
  )
}

// Four readouts up front, four more on request.
function Readouts({ m }) {
  const [more, setMore] = useState(false)
  const pace = m.wpm != null ? Math.round(m.wpm) : null
  const [lo, hi] = m.wpm_target || [130, 160]
  const all = [
    ['Pace', pace != null ? `${pace}` : 'n/a', 'wpm', pace != null && pace >= lo && pace <= hi],
    ['Fillers', m.filler_rate != null ? `${m.filler_rate}` : 'n/a', 'per 100', m.filler_rate != null && m.filler_rate <= 2],
    ['Long pauses', `${(m.long_pauses || []).length}`, '2 s+', (m.long_pauses || []).length <= 1],
    ['Length', `${m.word_count || 0}`, `words, ${Math.round(m.duration_sec || 0)} s`, null],
    ['Talk ratio', m.talk_ratio != null ? `${Math.round(m.talk_ratio * 100)}` : 'n/a', '%', null],
    ['First word', m.first_speech_sec != null ? `${m.first_speech_sec}` : 'n/a', 's', null],
    ['Pitch range', m.prosody?.pitch_variation_semitones != null ? `${m.prosody.pitch_variation_semitones}` : 'n/a', 'st, not scored', null],
    ['Clarity', m.intelligibility != null ? `${Math.round(m.intelligibility * 100)}` : 'n/a', '%, not accent', null],
  ]
  const shown = more ? all : all.slice(0, 4)
  return (
    <div className="border-t border-line">
      <dl className="grid grid-cols-2 sm:grid-cols-4">
        <AnimatePresence initial={false}>
          {shown.map(([k, v, unit, ok], i) => (
            <motion.div key={k} className={`px-6 py-4 ${i % 4 ? 'sm:border-l' : ''} ${i >= 4 ? 'border-t' : ''} border-line`}
              initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
              <dt className="flex items-center gap-2 text-xs text-faint">{ok != null && <span className={`h-1.5 w-1.5 rounded-full ${ok ? 'bg-accent' : 'bg-warning'}`} role="img" aria-label={ok ? 'in range' : 'out of range'} />}{k}</dt>
              <dd className="mt-1 flex items-baseline gap-1"><span className="num text-xl font-semibold">{v}</span><span className="text-xs text-faint">{unit}</span></dd>
            </motion.div>
          ))}
        </AnimatePresence>
      </dl>
      <button className="flex w-full items-center justify-center gap-1 border-t border-line py-2 text-xs text-muted hover:text-ink" onClick={() => setMore((x) => !x)} aria-expanded={more}>
        {more ? 'Fewer readouts' : 'All readouts'}<CaretDown size={12} className={`transition-transform ${more ? 'rotate-180' : ''}`} aria-hidden="true" />
      </button>
    </div>
  )
}

function DiffPanel({ diff }) {
  const b = diff.before
  const a = diff.after
  const rows = [
    ['Answer score', b.overall, a.overall, true, ''], ['Pace', b.metrics.wpm, a.metrics.wpm, null, ' wpm'],
    ['Fillers per 100', b.metrics.filler_rate, a.metrics.filler_rate, false, ''], ['Pauses 2 s+', b.metrics.long_pauses, a.metrics.long_pauses, false, ''],
    ['Hedges', b.metrics.hedges, a.metrics.hedges, false, ''], ['Words', b.metrics.word_count, a.metrics.word_count, null, ''],
    ...CATS.map((c) => [CAT_LABEL[c], b.categories[c], a.categories[c], true, '']),
  ]
  return (
    <div>
      <h4 className="text-sm font-semibold">Attempt {b.attempt_no} vs {a.attempt_no}</h4>
      <table className="table-dense mt-2 w-full text-sm">
        <thead><tr><th>Measure</th><th className="text-right">Before</th><th className="text-right">After</th><th className="text-right">Change</th></tr></thead>
        <tbody>{rows.map(([label, x, y, higherBetter, unit]) => {
          const d = x != null && y != null ? Math.round((y - x) * 10) / 10 : null
          const good = d == null || higherBetter == null ? null : higherBetter ? d > 0 : d < 0
          return (
            <tr key={label}>
              <td>{label}</td>
              <td className="num text-right">{x == null ? 'n/a' : `${Math.round(x * 10) / 10}${unit}`}</td>
              <td className="num text-right">{y == null ? 'n/a' : `${Math.round(y * 10) / 10}${unit}`}</td>
              <td className={`num text-right ${good == null ? '' : good ? 'text-clay-ink' : 'text-warning'}`}>{d == null ? '' : `${d > 0 ? '+' : ''}${d}`}<span className="sr-only">{good == null ? '' : good ? ' better' : ' worse'}</span></td>
            </tr>
          )
        })}</tbody>
      </table>
    </div>
  )
}
