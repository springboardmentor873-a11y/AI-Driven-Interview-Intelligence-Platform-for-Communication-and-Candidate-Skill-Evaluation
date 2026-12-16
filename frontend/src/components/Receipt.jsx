import { PencilSimple } from '@phosphor-icons/react'
import { AnimatePresence, motion } from 'framer-motion'
import { useState } from 'react'
import { CATS, PARAM_LABEL, Segmented, fmt, fmtTime } from './ui'

export const REASONS = {
  transcription_error: 'Transcription error changed the meaning', evidence_misread: 'The cited evidence was misread',
  missing_context: 'Context the scorer could not see', rubric_misapplied: 'The rubric anchor was applied incorrectly',
  technical_issue: 'Technical problem during the interview', other: 'Other (see note)',
}

const timed = (e) => e && e.start != null && !(e.start === 0 && e.end === 0)

// One receipt line per scored parameter of an answer, with the evidence that justifies it.
export function receiptLines(answer) {
  const out = []
  for (const cat of CATS) {
    for (const [k, p] of Object.entries(answer?.scores?.categories?.[cat]?.parameters || {})) {
      if (p.status === 'not_applicable') continue
      const ev = (p.evidence || []).filter((e) => e && (e.quote || e.text))
      // Whole-answer windows (pace, grammar totals, camera ratios) are not a specific moment.
      const specific = ev.filter((e) => timed(e) && !/whole answer|camera window/.test(e.label || ''))
      const first = specific[0]
      out.push({
        key: `${cat}.${k}`, cat, param: k, label: PARAM_LABEL[k] || k, score: p.score, basis: p.basis, status: p.status,
        level: p.level, claimed: p.claimed_level, runLevels: p.run_levels, evidence: ev, unmatched: p.unmatched_quotes || [],
        reason: p.reason, anchor: p.anchor, override: p.override, t: first ? first.start : null, span: first || null,
        specific: specific.length > 0,
      })
    }
  }
  return out
}

export function sortLines(lines, sort) {
  const l = [...lines]
  if (sort === 'score') return l.sort((a, b) => (a.score ?? -1) - (b.score ?? -1))
  if (sort === 'time') return l.sort((a, b) => (a.t ?? 1e9) - (b.t ?? 1e9))
  return l
}

function Status({ line }) {
  if (line.status === 'unverified') return <span className="pill mt-1 bg-danger-soft text-danger">Unverified</span>
  if (line.status === 'low_confidence') return <span className="pill mt-1 bg-warning-soft text-warning">Low confidence</span>
  if (line.status === 'overridden') return <span className="pill mt-1 bg-accent-soft text-clay-ink">Changed by recruiter</span>
  if (line.score == null) return <span className="eyebrow">Insufficient evidence</span>
  return <span className="eyebrow">{line.basis === 'judged' ? `Judged${line.level != null ? `, level ${Number(line.level).toFixed(line.level % 1 ? 1 : 0)}/5` : ''}` : 'Measured'}</span>
}

function ScoreCell({ line }) {
  if (line.status === 'overridden') {
    return (
      <span className="num flex items-baseline gap-2">
        <s className="text-faint" aria-label={`original ${line.override?.previous == null ? 'none' : fmt(line.override.previous)}`}>{line.override?.previous == null ? 'n/a' : fmt(line.override.previous)}</s>
        <span className="text-base font-semibold">{fmt(line.score)}</span>
      </span>
    )
  }
  if (line.status === 'unverified') return <span className="num text-faint" title="Not counted in any score">({line.claimed != null ? `L${Number(line.claimed).toFixed(0)}` : 'n/a'})</span>
  return <span className={`num text-base font-semibold ${line.score == null ? 'text-faint' : 'text-ink'}`}>{line.score == null ? 'n/a' : fmt(line.score)}</span>
}

const FIRST = 8

export default function Receipt({ lines, activeKey, onActivate, onJump, sort, setSort, staff, onOverride, overrideBy, footer }) {
  const [all, setAll] = useState(false)
  // Lines needing attention always show; the rest past the first eight wait behind a toggle.
  const shown = all ? lines : lines.filter((l, i) => i < FIRST || l.key === activeKey || ['unverified', 'low_confidence', 'overridden'].includes(l.status))
  return (
    <div>
      <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-2">
        <span className="text-sm font-semibold">Receipt <span className="num ml-1 font-normal text-faint">{lines.length}</span></span>
        <Segmented name="Sort receipt" value={sort} onChange={setSort} options={[['rubric', 'Rubric'], ['time', 'Time'], ['score', 'Score']]} />
      </div>
      <ul aria-label="Score receipt">
        {shown.map((l) => {
          const active = l.key === activeKey
          const quote = l.specific ? (l.span?.quote || l.span?.text) : null
          const sub = quote ? `\u201c${quote}\u201d` : l.reason
          return (
            <li key={l.key} id={`line-${l.key}`} data-active={active || undefined} className={`border-b border-line transition-colors relative ${active ? 'bg-raised before:absolute before:inset-y-0 before:left-0 before:w-0.5 before:bg-accent' : 'hover:bg-raised/50'}`}>
              <button type="button" onClick={() => onActivate(l)} aria-expanded={active} className="grid w-full grid-cols-[1fr_auto_auto] items-baseline gap-x-4 px-4 py-2 text-left"
                aria-label={`${l.label}: ${l.score == null ? (l.status === 'unverified' ? 'unverified, not counted' : 'insufficient evidence') : fmt(l.score)}${l.t != null ? `, at ${fmtTime(l.t)}` : ''}`}>
                <span className="min-w-0">
                  <span className="block text-sm">{l.label}</span>
                  {sub && !active && <span className="block truncate text-xs text-faint">{sub}</span>}
                  <Status line={l} />
                </span>
                <span className="num text-xs text-faint">{l.t != null ? fmtTime(l.t) : ''}</span>
                <ScoreCell line={l} />
              </button>
              <AnimatePresence initial={false}>
                {active && (
                  <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }}
                    transition={{ duration: 0.16, ease: [0.16, 1, 0.3, 1] }} className="overflow-hidden">
                    <div className="space-y-2 px-4 pb-3 text-sm">
                      {l.anchor && <p><span className="eyebrow mr-2">Anchor</span>{l.anchor}</p>}
                      {l.reason && <p className="text-muted">{l.reason}</p>}
                      {l.evidence.length > 0 && (
                        <ul className="space-y-1">
                          {l.evidence.slice(0, 4).map((e, i) => (
                            <li key={i}>
                              {timed(e) && onJump ? (
                                <button type="button" className="flex gap-3 text-left" onClick={() => onJump(e)} aria-label={`Play from ${fmtTime(Math.max(0, e.start - 2))}: ${e.quote || e.text}`}>
                                  <span className="num shrink-0 text-xs text-faint">{fmtTime(e.start)}</span><span>&ldquo;{e.quote || e.text}&rdquo;</span>
                                </button>
                              ) : <span className="flex gap-3"><span className="num shrink-0 text-xs text-faint">{timed(e) ? fmtTime(e.start) : ''}</span><span>&ldquo;{e.quote || e.text}&rdquo;</span></span>}
                            </li>
                          ))}
                        </ul>
                      )}
                      {l.status === 'unverified' && (
                        <div className="rounded-md border border-line bg-sunken p-2 text-xs">
                          <p>The scorer claimed level {l.claimed != null ? Number(l.claimed).toFixed(0) : 'unknown'} but its quote{l.unmatched.length > 1 ? 's do' : ' does'} not appear in the transcript, so this line is not counted.</p>
                          {l.unmatched.map((q) => <p key={q} className="mt-1 text-faint">Claimed quote: &ldquo;{q}&rdquo;</p>)}
                        </div>
                      )}
                      {l.status === 'low_confidence' && <p className="text-xs">Two independent scoring runs gave levels {(l.runLevels || []).map((x) => x ?? 'none').join(' and ')}. A person should check this line.</p>}
                      {l.status === 'overridden' && (
                        <p className="text-xs">Changed from {l.override?.previous == null ? 'n/a' : fmt(l.override.previous)} to {fmt(l.score)}{overrideBy?.(l) ? ` by ${overrideBy(l)}` : ' by a recruiter'}. Reason: {REASONS[l.override?.reason_code] || l.override?.reason_code}{l.override?.note ? `. ${l.override.note}` : ''}. Version {l.override?.version}.</p>
                      )}
                      {staff && <button type="button" className="btn-quiet btn-sm" onClick={() => onOverride(l)}><PencilSimple size={12} aria-hidden="true" />Override</button>}
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </li>
          )
        })}
      </ul>
      {lines.length > shown.length || all ? (
        <button type="button" className="w-full border-b border-line py-2 text-xs text-muted hover:text-ink" onClick={() => setAll((x) => !x)} aria-expanded={all}>
          {all ? 'Fewer lines' : `${lines.length - shown.length} more lines`}
        </button>
      ) : null}
      {footer && <div className="space-y-1 px-4 py-3 text-xs text-muted">{footer}</div>}
    </div>
  )
}
