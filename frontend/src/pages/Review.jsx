import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, errorText } from '../api'
import { Alert, Empty, PageHeader, SkeletonPage, fmtDateTime, useFetch } from '../components/ui'

// Scores where two independent model runs disagreed by more than one rubric level wait here for a person.
export default function Review() {
  const { data, loading, error, reload } = useFetch(() => api.get('/api/recruiter/review'))
  const [err, setErr] = useState('')
  const [hidden, setHidden] = useState(() => new Set())
  // Optimistic: the row leaves at once; on a server error it comes back with an explanation beside it.
  const done = async (aid) => {
    setErr('')
    setHidden((h) => new Set(h).add(aid))
    try { await api.post(`/api/recruiter/answers/${aid}/reviewed`, { note: 'Reviewed in queue' }); reload() } catch (e) {
      setHidden((h) => { const n = new Set(h); n.delete(aid); return n })
      setErr(`Could not mark answer ${aid} as reviewed: ${errorText(e)}`)
    }
  }
  if (loading) return <SkeletonPage variant="table" />
  return (
    <>
      <PageHeader title="Review queue" />
      <Alert>{(error && errorText(error)) || err}</Alert>
      {!data?.filter((r) => !hidden.has(r.answer_id)).length ? <Empty title="Nothing to review">Low-confidence scores appear here. With the built-in rule engine every score is deterministic, so this stays empty until a language model is configured.</Empty> : (
        <div className="panel overflow-x-auto">
          <table className="table-dense w-full min-w-[900px]">
            <thead><tr><th>Candidate</th><th>Question</th><th>Why it is here</th><th>Updated</th><th /></tr></thead>
            <tbody>{data.filter((r) => !hidden.has(r.answer_id)).map((r) => (
              <tr key={r.answer_id}>
                <td><Link className="font-medium hover:underline" to={`/interviews/${r.session_id}/report`}>{r.candidate}</Link><span className="block text-xs text-muted">{r.title}</span></td>
                <td className="max-w-md text-sm">{r.question}</td>
                <td className="text-xs">{r.disagreements.map((d) => d.kind === 'unverified' ? `${d.competency.replaceAll('_', ' ')}: unverified, claimed level ${d.claimed_level ?? 'unknown'}, quote not in transcript` : `${d.competency.replaceAll('_', ' ')}: levels ${(d.run_levels || []).map((x) => x ?? 'none').join(' and ')}`).join('; ')}</td>
                <td className="num text-xs">{fmtDateTime(r.updated_at)}</td>
                <td className="text-right"><button className="btn-quiet btn-sm" onClick={() => done(r.answer_id)}>Mark reviewed</button></td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
    </>
  )
}
