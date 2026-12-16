import { fmtTime } from './ui'

// A citation into the transcript. Clicking it moves the replay to that moment.
export function EvidenceChip({ e, onJump, showQuestion }) {
  if (!e) return null
  const timed = e.start != null && !(e.start === 0 && e.end === 0)
  const label = `${showQuestion && e.question_order ? `Q${e.question_order} ` : ''}${timed ? `${fmtTime(e.start)}` : ''}`
  const body = (
    <>
      {label && <span className="num shrink-0 text-xs text-muted">{label}</span>}
      <span className="line-clamp-2 text-left">&ldquo;{e.quote}&rdquo;</span>
    </>
  )
  if (!onJump || !timed) return <span className="flex gap-2 text-sm">{body}</span>
  return (
    <button type="button" onClick={() => onJump(e.start, e.question_id)}
      className="flex gap-2 rounded-sm text-left text-sm hover:bg-accent-soft"
      aria-label={`Play from ${fmtTime(e.start)}: ${e.quote}`}>
      {body}
    </button>
  )
}

export function EvidenceList({ items, onJump, showQuestion, max = 3 }) {
  if (!items?.length) return null
  return <div className="mt-1 space-y-1 border-l-2 border-line pl-3">{items.slice(0, max).map((e, i) => <EvidenceChip key={i} e={e} onJump={onJump} showQuestion={showQuestion} />)}</div>
}
