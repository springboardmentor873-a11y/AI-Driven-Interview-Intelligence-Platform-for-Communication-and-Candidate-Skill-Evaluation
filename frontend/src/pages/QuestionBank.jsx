import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, errorText } from '../api'
import { Alert, Badge, Empty, PageHeader, SkeletonPage, TYPE_LABEL, fmtDate, useFetch } from '../components/ui'

// Paste a job description: competencies are extracted and mapped to rubric dimensions, then a question set is
// drafted. Nothing is used until a recruiter edits and approves it, which creates an interview template.
export default function QuestionBank() {
  const list = useFetch(() => api.get('/api/recruiter/question-banks'))
  const rubric = useFetch(() => api.get('/api/rubric'))
  const [form, setForm] = useState({ title: '', jd_text: '' })
  const [bank, setBank] = useState(null)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const keys = (rubric.data?.competencies || []).map((c) => [c.key, c.name])

  const create = async (e) => {
    e.preventDefault(); setErr(''); setBusy(true)
    try { const { data } = await api.post('/api/recruiter/question-banks', form); setBank(data); list.reload() } catch (er) { setErr(errorText(er)) } finally { setBusy(false) }
  }
  const save = async () => {
    setErr('')
    try { const { data } = await api.put(`/api/recruiter/question-banks/${bank.id}`, { title: bank.title, competencies: bank.competencies, questions: bank.questions }); setBank(data); return true } catch (er) { setErr(errorText(er)); return false }
  }
  const approve = async () => {
    if (!(await save())) return
    try { const { data } = await api.post(`/api/recruiter/question-banks/${bank.id}/approve`); setBank(data); list.reload() } catch (er) { setErr(errorText(er)) }
  }
  const setQ = (i, patch) => setBank((b) => ({ ...b, questions: b.questions.map((q, j) => (j === i ? { ...q, ...patch } : q)) }))
  const locked = bank?.status === 'approved'

  return (
    <>
      <PageHeader title="Question bank" />
      {!bank && (
        <form onSubmit={create} className="panel grid gap-4 p-4 lg:grid-cols-[1fr_280px]">
          <div className="space-y-3">
            <label className="block"><span className="label">Role title</span><input required minLength={2} className="field" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="Senior data engineer" /></label>
            <label className="block"><span className="label">Job description</span><textarea required minLength={40} rows={10} className="field" value={form.jd_text} onChange={(e) => setForm({ ...form, jd_text: e.target.value })} placeholder="Paste the full job description" /></label>
            <Alert>{err}</Alert>
            <button className="btn-primary" disabled={busy}>{busy ? 'Reading the description' : 'Draft questions'}</button>
          </div>
          <aside className="text-sm text-muted">
            <p className="font-medium text-ink">Earlier banks</p>
            {list.loading ? <SkeletonPage variant="table" /> : !list.data?.length ? <p className="mt-1">None yet.</p> : (
              <ul className="mt-2 space-y-2">{list.data.map((b) => <li key={b.id}><button type="button" className="link text-left" onClick={() => setBank(b)}>{b.title}</button><span className="block text-xs">{b.status}, {fmtDate(b.created_at)}</span></li>)}</ul>
            )}
          </aside>
        </form>
      )}
      {bank && (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center gap-3">
            <input className="field max-w-md text-lg font-semibold" value={bank.title} disabled={locked} onChange={(e) => setBank({ ...bank, title: e.target.value })} aria-label="Bank title" />
            <Badge kind={locked ? 'good' : 'warn'}>{locked ? 'Approved' : 'Draft, not used yet'}</Badge>
            <span className="text-xs text-muted">Drafted by {bank.generated_by === 'rules' ? 'the built-in rule engine' : bank.generated_by}</span>
            <button className="btn-quiet btn-sm ml-auto" onClick={() => setBank(null)}>Back</button>
          </div>
          <section>
            <h2 className="mb-2 text-lg">Competencies found in the description</h2>
            {bank.competencies.length === 0 ? <p className="text-sm text-muted">No specific skills were recognised. Add questions by hand below.</p> : (
              <div className="panel overflow-x-auto"><table className="table-dense w-full"><thead><tr><th>Competency</th><th>From the description</th><th>Rubric dimension</th></tr></thead>
                <tbody>{bank.competencies.map((c, i) => <tr key={i}><td>{c.name}</td><td className="text-xs text-muted">{c.from_jd}</td>
                  <td><select className="field py-1 text-sm" disabled={locked} value={c.maps_to} onChange={(e) => setBank({ ...bank, competencies: bank.competencies.map((x, j) => (j === i ? { ...x, maps_to: e.target.value } : x)) })}>{keys.map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select></td></tr>)}</tbody></table></div>
            )}
          </section>
          <section>
            <h2 className="mb-2 text-lg">Questions</h2>
            <ol className="space-y-3">
              {bank.questions.map((q, i) => (
                <li key={i} className="panel space-y-2 p-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="num text-sm text-muted">{i + 1}</span>
                    <select className="field w-auto py-1 text-sm" disabled={locked} value={q.category} onChange={(e) => setQ(i, { category: e.target.value })} aria-label="Question type">{['technical', 'behavioral', 'hr', 'aptitude'].map((c) => <option key={c} value={c}>{TYPE_LABEL[c]}</option>)}</select>
                    <select className="field w-auto py-1 text-sm" disabled={locked} value={q.competency || ''} onChange={(e) => setQ(i, { competency: e.target.value })} aria-label="Rubric dimension">{keys.map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select>
                    {!locked && <button className="ml-auto text-xs text-muted hover:text-danger" onClick={() => setBank((b) => ({ ...b, questions: b.questions.filter((_, j) => j !== i) }))}>Remove</button>}
                  </div>
                  <textarea className="field" rows={2} disabled={locked} value={q.text} onChange={(e) => setQ(i, { text: e.target.value })} aria-label={`Question ${i + 1}`} />
                  <input className="field text-sm" disabled={locked} value={(q.expected_keywords || []).map((k) => k.split('|').join(' / ')).join(', ')} onChange={(e) => setQ(i, { expected_keywords: e.target.value.split(',').map((k) => k.split('/').map((x) => x.trim()).filter(Boolean).join('|')).filter(Boolean) })} aria-label="Key points" placeholder="Key points a strong answer covers, comma separated; use / for accepted alternatives" />
                </li>
              ))}
            </ol>
            {!locked && <button className="btn-quiet mt-3" onClick={() => setBank((b) => ({ ...b, questions: [...b.questions, { text: '', category: 'technical', competency: 'answer_completeness', expected_keywords: [] }] }))}>Add a question</button>}
          </section>
          <Alert>{err}</Alert>
          {locked ? <Alert kind="ok">Approved. It is now an interview template you can assign. <Link className="link" to="/recruiter/templates">Open templates</Link></Alert> : (
            <div className="flex gap-2"><button className="btn-quiet" onClick={save}>Save draft</button><button className="btn-primary" onClick={approve} disabled={!bank.questions.length}>Approve and create template</button></div>
          )}
        </div>
      )}
      {!bank && !list.loading && !list.data?.length && <div className="mt-6"><Empty title="No question banks yet">Paste a job description above to draft the first one.</Empty></div>}
    </>
  )
}
