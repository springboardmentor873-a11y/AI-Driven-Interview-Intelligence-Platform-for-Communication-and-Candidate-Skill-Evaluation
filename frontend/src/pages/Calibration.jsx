import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, errorText } from '../api'
import { Distribution } from '../components/charts'
import { Alert, CAT_LABEL, CATS, Empty, PageHeader, Score, SkeletonPage, useFetch } from '../components/ui'

// Compare candidates on the same rubric, see how each question spreads scores, and find questions that do not
// separate candidates (everyone scores about the same).
export default function Calibration() {
  const [tpl, setTpl] = useState('')
  const { data, loading, error } = useFetch(() => api.get('/api/recruiter/calibration', { params: tpl ? { template_id: tpl } : {} }), [tpl])
  if (loading && !data) return <SkeletonPage variant="table" />
  if (error) return <Alert>{errorText(error)}</Alert>
  const comps = Object.entries(data.competencies)
  const flagged = data.questions.filter((q) => q.flag)
  return (
    <>
      <PageHeader title="Calibration" />
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <label className="text-sm" htmlFor="tpl">Interview template</label>
        <select id="tpl" className="field w-auto" value={tpl} onChange={(e) => setTpl(e.target.value)}>
          <option value="">All completed interviews</option>
          {data.templates.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
        </select>
        <span className="text-sm text-muted">{data.candidates.length} interview{data.candidates.length === 1 ? '' : 's'}</span>
      </div>
      {!data.candidates.length ? <Empty title="Nothing to calibrate yet">Calibration needs completed interviews. Interviews built from the same template give the most useful comparison.</Empty> : (
        <>
          {flagged.length > 0 && <Alert kind="warn">{flagged.length} question{flagged.length > 1 ? 's are' : ' is'} not separating candidates. Consider replacing {flagged.length > 1 ? 'them' : 'it'} in the template.</Alert>}
          <section className="mt-4">
            <h2 className="mb-2 text-lg">Rubric scores by candidate</h2>
            <div className="panel max-h-[60vh] overflow-auto">
              <table className="table-dense w-full min-w-[1000px]">
                <thead><tr><th>Candidate</th><th className="text-right">Overall</th>{CATS.map((c) => <th key={c} className="text-right">{CAT_LABEL[c].split(' ')[0]}</th>)}{comps.map(([k, n]) => <th key={k} className="text-right">{n}</th>)}</tr></thead>
                <tbody>{data.candidates.map((c) => (
                  <tr key={c.session_id}>
                    <td><Link className="font-medium hover:underline" to={`/interviews/${c.session_id}/report`}>{c.candidate}</Link></td>
                    <td className="text-right"><Score value={c.overall} abstainText="n/a" /></td>
                    {CATS.map((k) => <td key={k} className="text-right"><Score value={c.categories[k]} abstainText="n/a" /></td>)}
                    {comps.map(([k]) => <td key={k} className="text-right"><Score value={c.competencies[k]} abstainText="n/a" /></td>)}
                  </tr>
                ))}</tbody>
              </table>
            </div>
          </section>
          <section className="mt-6">
            <h2 className="mb-2 text-lg">Score spread per question</h2>
            <p className="mb-2 text-sm text-muted">Each dot is one candidate&apos;s technical-relevance score on that question. Tick marks show the 40, 60, 75 and 90 band edges.</p>
            <div className="panel overflow-x-auto">
              <table className="table-dense w-full min-w-[900px]">
                <thead><tr><th>Question</th><th className="text-right">n</th><th className="text-right">Mean</th><th className="text-right">Spread</th><th className="w-64">Distribution</th><th>Signal</th></tr></thead>
                <tbody>{data.questions.map((q) => (
                  <tr key={q.question}>
                    <td className="max-w-md text-sm">{q.question}</td>
                    <td className="num text-right">{q.n}</td>
                    <td className="num text-right">{q.mean ?? 'n/a'}</td>
                    <td className="num text-right">{q.spread ?? 'n/a'}</td>
                    <td><Distribution values={q.scores.map((s) => s.score)} label={q.question} /></td>
                    <td className="text-xs">{q.flag ? <span className="text-warning">{q.flag}</span> : q.n >= 3 ? <span className="text-muted">Separates candidates</span> : <span className="text-muted">Needs 3 or more answers</span>}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </>
  )
}
