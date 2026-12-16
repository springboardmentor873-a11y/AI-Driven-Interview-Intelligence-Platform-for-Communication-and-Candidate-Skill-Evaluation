import { Link } from 'react-router-dom'
import { api } from '../api'
import { Badge, Empty, PageHeader, SkeletonPage, TYPE_LABEL, fmt, fmtDate, ratingKind, tone, useFetch } from '../components/ui'

export default function History() {
  const { data, loading, reload } = useFetch(() => api.get('/api/interviews'))
  if (loading) return <SkeletonPage variant="table" />
  const remove = async (id) => { if (confirm('Delete this interview and its report? This cannot be undone.')) { await api.delete(`/api/interviews/${id}`); reload() } }
  return (
    <>
      <PageHeader title="History" actions={<Link to="/interviews/new" className="btn-primary">New round</Link>} />
      {!data?.length ? <Empty title="No interviews yet" action={<Link to="/interviews/new" className="btn-primary">Set up your first interview</Link>}>Sessions you start will be listed here.</Empty> : (
        <div className="panel overflow-x-auto">
          <table className="w-full min-w-[640px] text-sm">
            <thead className="text-left text-muted"><tr className="border-b border-line">
              <th className="px-4 py-3 font-medium">Interview</th><th className="px-4 py-3 font-medium">Type</th><th className="px-4 py-3 font-medium">Date</th>
              <th className="px-4 py-3 font-medium">Status</th><th className="px-4 py-3 text-right font-medium">Score</th><th className="px-4 py-3" /></tr></thead>
            <tbody className="divide-y divide-line">
              {data.map((s) => (
                <tr key={s.id}>
                  <td className="px-4 py-3 font-medium">{s.title}<span className="block text-xs font-normal text-muted">{s.question_count} questions, {s.difficulty}</span></td>
                  <td className="px-4 py-3">{TYPE_LABEL[s.interview_type]}</td>
                  <td className="px-4 py-3">{fmtDate(s.completed_at || s.created_at)}</td>
                  <td className="px-4 py-3">{s.status === 'completed' ? <Badge kind={ratingKind(s.scores.rating)}>{s.scores.rating}</Badge> : <Badge kind="warn">{s.status.replace('_', ' ')}</Badge>}</td>
                  <td className={`num px-4 py-3 text-right text-lg font-semibold ${tone(s.scores.overall)}`}>{fmt(s.scores.overall)}</td>
                  <td className="px-4 py-3 text-right whitespace-nowrap">
                    {s.status === 'completed' ? <Link className="link" to={`/interviews/${s.id}/report`}>Report</Link> : <Link className="link" to={`/interview/${s.id}`}>Continue</Link>}
                    <button className="ml-3 text-muted hover:text-danger" onClick={() => remove(s.id)} aria-label={`Delete ${s.title}`}>Delete</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
