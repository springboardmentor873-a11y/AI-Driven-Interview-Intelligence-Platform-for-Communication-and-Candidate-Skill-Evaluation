import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { usePoll } from '../lib/poll'
import { ignoreKey } from '../lib/shortcuts'
import { api, errorText } from '../api'
import { CategoryDots, Distribution, Sparkline, TrendChart } from '../components/charts'
import { Counter, Delta, Ring, Stagger, Tile } from '../components/Motion'
import { Scales } from '@phosphor-icons/react'
import { Alert, Badge, CAT_LABEL, CATS, Empty, PageHeader, Score, ScoreBar, Segmented, SkeletonPage, TYPE_LABEL, fmt, fmtDate, fmtDateTime, ratingKind, tone, useFetch } from '../components/ui'
import { ResumeCard } from './Resumes'

export function Candidates() {
  const [search, setSearch] = useState('')
  const [q, setQ] = useState('')
  const [band, setBand] = useState('')
  const [sel, setSel] = useState([])
  const [cursor, setCursor] = useState(0)
  const nav = useNavigate()
  const { data, loading, error } = useFetch(() => api.get('/api/recruiter/candidates', { params: { search: q } }), [q])
  useEffect(() => { const t = setTimeout(() => setQ(search), 250); return () => clearTimeout(t) }, [search])
  const rows = (data || []).filter((c) => !band || (band === 'good' ? c.average >= 75 : band === 'mid' ? c.average >= 60 && c.average < 75 : c.average < 60))
  const toggle = (id) => setSel((s) => (s.includes(id) ? s.filter((x) => x !== id) : s.length < 4 ? [...s, id] : s))
  useEffect(() => {
    const onKey = (e) => {
      if (!rows.length || ['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName)) return
      const single = !ignoreKey(e)
      if ((single && e.key === 'j') || e.key === 'ArrowDown') { e.preventDefault(); setCursor((c) => Math.min(rows.length - 1, c + 1)) }
      if ((single && e.key === 'k') || e.key === 'ArrowUp') { e.preventDefault(); setCursor((c) => Math.max(0, c - 1)) }
      if (single && e.key === 'x') toggle(rows[cursor].id)
      if (e.key === 'Enter') nav(`/recruiter/candidates/${rows[cursor].id}`)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  })
  if (loading && !data) return <SkeletonPage variant="table" />
  return (
    <>
      <PageHeader title="Candidates" sub="Best average first"
        actions={<button className="btn-primary" disabled={sel.length < 2} onClick={() => nav(`/recruiter/compare?ids=${sel.join(',')}`)}><Scales size={16} aria-hidden="true" />Compare{sel.length ? ` ${sel.length}` : ''}</button>} />
      {data?.length > 0 && (() => {
        const avgs = data.map((c) => c.average).filter((x) => x != null).sort((x, y) => x - y)
        const median = avgs.length ? avgs[Math.floor(avgs.length / 2)] : null
        return (
          <Stagger className="mb-6 grid grid-cols-12 gap-3">
            <Tile className="col-span-6 p-6 lg:col-span-3"><p className="eyebrow">Candidates</p><Counter value={data.length} className="num-display print-sm mt-3 block text-kpi" /></Tile>
            <Tile className="col-span-6 p-6 lg:col-span-3"><p className="eyebrow">Median</p><Counter value={median == null ? null : Math.round(median)} className="num-display print-sm mt-3 block text-kpi" /></Tile>
            <Tile className="col-span-12 flex items-center justify-between gap-6 p-6 lg:col-span-6">
              <div><p className="eyebrow">75 and above</p><Counter value={avgs.filter((x) => x >= 75).length} className="num-display print-sm mt-3 block text-kpi" /></div>
              <Distribution values={avgs} height={56} label="Average score spread" />
            </Tile>
          </Stagger>
        )
      })()}
      <div className="mb-3 flex flex-wrap items-center gap-3">
        <input className="field max-w-xs" placeholder="Search" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Search candidates" data-search />
        <Segmented name="Score band" value={band} onChange={setBand} options={[['', 'All'], ['good', '75+'], ['mid', '60 to 74'], ['low', 'Under 60']]} />
        <span className="ml-auto font-mono text-xs text-faint">{rows.length}/{data?.length || 0}</span>
      </div>
      <Alert>{error && errorText(error)}</Alert>
      {!rows.length ? <Empty title="No matches" /> : (
        <div className="tile max-h-[70vh] overflow-auto">
          <table className="table-dense w-full min-w-[900px]">
            <thead><tr>
              <th className="w-8"><span className="sr-only">Select</span></th><th>Rank</th><th>Candidate</th>
              {CATS.map((c) => <th key={c} className="text-right">{CAT_LABEL[c].split(' ')[0]}</th>)}
              <th className="text-right">Average</th><th className="text-right">Best</th><th>Latest, by question</th><th>Interviews</th></tr></thead>
            <tbody>
              {rows.map((c, i) => (
                <tr key={c.id} aria-selected={i === cursor} onClick={() => setCursor(i)} className={`cursor-default ${sel.includes(c.id) ? 'bg-accent-soft/60' : ''}`}>
                  <td><input type="checkbox" aria-label={`Select ${c.name}`} className="h-4 w-4 accent-[rgb(var(--accent))]" checked={sel.includes(c.id)} onChange={() => toggle(c.id)} /></td>
                  <td className="num">{c.rank}</td>
                  <td><Link className="font-medium hover:underline" to={`/recruiter/candidates/${c.id}`}>{c.name}</Link>
                    <span className="block text-xs text-muted">{c.email}{c.primary_domain ? `, ${c.primary_domain.replaceAll('_', ' ')}` : ''}{c.experience_years ? `, ${c.experience_years} yrs` : ''}</span></td>
                  {CATS.map((k) => <td key={k} className="text-right"><Score value={c[k]} abstainText="n/a" /></td>)}
                  <td className="text-right"><span className="inline-flex items-center gap-2"><span className="h-1 w-12 overflow-hidden rounded-full bg-sunken"><span className="block h-full rounded-full bg-accent" style={{ width: `${c.average || 0}%` }} /></span><span className="num font-semibold">{fmt(c.average)}</span></span></td>
                  <td className="num text-right">{fmt(c.best)}</td>
                  <td>{c.spark?.length ? <Sparkline values={c.spark} label={`${c.name}, latest interview by question`} /> : <span className="text-xs text-faint">n/a</span>}</td>
                  <td className="text-xs">{c.sessions}<span className="block text-muted">last {fmtDate(c.last_interview)}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}

export function CandidateDetail() {
  const { id } = useParams()
  const { data, loading, error } = useFetch(() => api.get(`/api/recruiter/candidates/${id}`), [id])
  const audit = useFetch(() => api.get(`/api/recruiter/candidates/${id}/audit`), [id])
  if (loading) return <SkeletonPage />
  if (error) return <Alert>{errorText(error)}</Alert>
  const a = data.analytics
  return (
    <>
      <PageHeader title={data.candidate.name} sub={data.candidate.email} actions={<Link to={`/recruiter/compare?ids=${id}`} className="btn-quiet"><Scales size={16} aria-hidden="true" />Compare</Link>} />
      {a.total_sessions > 0 && (
        <Stagger className="grid grid-cols-12 gap-3">
          <Tile className="col-span-12 flex items-center gap-6 p-6 lg:col-span-4">
            <Ring value={a.averages.overall} size={120} stroke={8}><Counter value={a.averages.overall == null ? null : Math.round(a.averages.overall)} className="num-display text-4xl" /></Ring>
            <div><p className="eyebrow">Average</p><p className="mt-1 font-semibold">{a.total_sessions} round{a.total_sessions === 1 ? '' : 's'}</p>{a.improvement != null && <p className="mt-1 flex items-center gap-1 text-xs text-faint"><Delta value={a.improvement} />since first</p>}</div>
          </Tile>
          <Tile className="col-span-12 space-y-4 p-6 lg:col-span-4">{CATS.map((c) => <ScoreBar key={c} label={CAT_LABEL[c]} score={a.averages[c]} compact />)}</Tile>
          <Tile className="col-span-12 p-6 lg:col-span-4">
            <p className="eyebrow">Watch</p>
            {a.weak_area_prediction.length ? <ul className="mt-3 space-y-2">{a.weak_area_prediction.slice(0, 4).map((w) => <li key={w.key} className="flex justify-between text-sm"><span>{w.area}</span><span className="num text-muted">{fmt(w.recent_average)}</span></li>)}</ul> : <p className="mt-3 text-sm text-faint">Nothing flagged</p>}
          </Tile>
          {a.trend.length > 1 && <Tile className="col-span-12 p-6"><h2 className="mb-4 text-lg">Trend</h2><TrendChart data={a.trend} /></Tile>}
        </Stagger>
      )}
      <h2 className="mb-2 mt-6 text-xl">Interviews</h2>
      <div className="tile overflow-x-auto">
        <table className="table-dense w-full min-w-[640px]">
          <thead><tr><th>Interview</th><th>Type</th><th>Date</th><th>Status</th><th className="text-right">Overall</th></tr></thead>
          <tbody>
            {data.sessions.length === 0 && <tr><td colSpan={5} className="text-muted">No interviews yet.</td></tr>}
            {data.sessions.map((s) => (
              <tr key={s.id}>
                <td>{s.report_status === 'ready' ? <Link className="font-medium hover:underline" to={`/interviews/${s.id}/report`}>{s.title}</Link> : s.title}</td>
                <td>{TYPE_LABEL[s.interview_type]}</td><td>{fmtDate(s.completed_at || s.created_at)}</td>
                <td>{s.report_status === 'ready' ? <Badge kind={ratingKind(s.scores.rating)}>{s.scores.rating || 'Partial'}</Badge> : <Badge kind="warn">{s.report_status === 'processing' ? 'scoring' : s.status.replace('_', ' ')}</Badge>}</td>
                <td className="text-right"><Score value={s.scores.overall} abstainText="n/a" /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {data.resume && <><h2 className="mb-2 mt-6 text-xl">Latest resume</h2><ResumeCard r={data.resume} /></>}
      <h2 className="mb-2 mt-6 text-xl">Audit trail</h2>
      <div className="tile max-h-96 overflow-auto">
        <table className="table-dense w-full min-w-[640px] text-sm">
          <thead><tr><th>When</th><th>Who</th><th>Action</th><th>Detail</th></tr></thead>
          <tbody>{(audit.data || []).map((r, i) => <tr key={i}><td className="num whitespace-nowrap text-xs">{fmtDateTime(r.at)}</td><td>{r.who}{r.role ? <span className="text-xs text-muted"> ({r.role})</span> : ''}</td><td>{r.action.replaceAll('_', ' ')}</td><td className="text-xs text-muted">{r.detail}</td></tr>)}</tbody>
        </table>
      </div>
    </>
  )
}

export function Compare() {
  const [params] = useSearchParams()
  const ids = params.get('ids') || ''
  const { data, loading } = useFetch(() => api.get('/api/recruiter/compare', { params: { ids } }), [ids])
  if (loading) return <SkeletonPage variant="table" />
  if (!data?.length) return <Empty title="Nothing to compare">Select candidates on the ranking page.</Empty>
  const rows = [
    ['Overall average', (c) => fmt(c.averages.overall), (c) => c.averages.overall],
    ...CATS.map((k) => [CAT_LABEL[k], (c) => fmt(c.averages[k]), (c) => c.averages[k]]),
    ['Best score', (c) => fmt(c.best), (c) => c.best],
    ['Improvement since first', (c) => (c.improvement == null ? 'n/a' : `${c.improvement > 0 ? '+' : ''}${c.improvement}`), (c) => c.improvement],
    ['Sessions', (c) => c.sessions, null],
    ['Experience', (c) => (c.experience_years ? `${c.experience_years} yrs` : 'n/a'), null],
    ['Top skills', (c) => c.top_skills.join(', ') || 'n/a', null],
    ['Watch areas', (c) => c.weak_areas.join(', ') || 'None flagged', null],
  ]
  return (
    <>
      <PageHeader title="Compare" actions={<Link to="/recruiter" className="btn-quiet">Ranking</Link>} />
      <div className="sheet lg:grid-cols-[1fr_1.4fr]">
        <section className="panel p-4"><CategoryDots series={data.map((c) => ({ name: c.name, values: c.averages }))} /></section>
        <section className="panel overflow-x-auto">
          <table className="w-full text-sm">
            <thead><tr className="border-b border-line text-left"><th className="px-4 py-3 font-medium text-muted" />{data.map((c) => <th key={c.id} className="px-4 py-3"><Link to={`/recruiter/candidates/${c.id}`} className="link text-base">{c.name}</Link></th>)}</tr></thead>
            <tbody className="divide-y divide-line">
              {rows.map(([label, show, val]) => {
                const best = val ? Math.max(...data.map((c) => val(c) ?? -Infinity)) : null
                return (
                  <tr key={label}><td className="px-4 py-3 text-muted">{label}</td>
                    {data.map((c) => <td key={c.id} className={`num px-4 py-3 ${val && val(c) === best && best !== -Infinity ? 'font-semibold text-accent' : ''}`}>{show(c)}</td>)}</tr>
                )
              })}
            </tbody>
          </table>
        </section>
      </div>
    </>
  )
}

const BLANK = { name: '', description: '', interview_type: 'technical', domain: 'general', difficulty: 'medium', num_questions: 5, time_per_question: 150, custom: '' }

export function Templates() {
  const { data, loading, reload } = useFetch(() => api.get('/api/recruiter/templates'))
  const opts = useFetch(() => api.get('/api/interviews/options'))
  const [f, setF] = useState(null)
  const [assign, setAssign] = useState(null)
  const [msg, setMsg] = useState({})

  const save = async (e) => {
    e.preventDefault()
    const body = { ...f, num_questions: Number(f.num_questions), time_per_question: Number(f.time_per_question),
      custom_questions: f.custom.split('\n').map((t) => t.trim()).filter(Boolean).map((text) => ({ text })) }
    try { f.id ? await api.put(`/api/recruiter/templates/${f.id}`, body) : await api.post('/api/recruiter/templates', body); setF(null); setMsg({}); reload() }
    catch (er) { setMsg({ err: errorText(er) }) }
  }
  const doAssign = async (e) => {
    e.preventDefault()
    try {
      await api.post(`/api/recruiter/templates/${assign.id}/assign`, { candidate_email: assign.email, message: assign.message || '', scheduled_at: assign.when ? new Date(assign.when).toISOString() : null })
      setMsg({ ok: `Assigned "${assign.name}" to ${assign.email}. They have been notified.` }); setAssign(null)
    } catch (er) { setMsg({ aerr: errorText(er) }) }
  }
  const del = async (t) => { if (confirm(`Delete template "${t.name}"?`)) { await api.delete(`/api/recruiter/templates/${t.id}`); reload() } }
  const domains = Object.entries(opts.data?.domains || {})

  return (
    <>
      <PageHeader title="Templates" actions={<button className="btn-primary" onClick={() => setF({ ...BLANK })}>New template</button>} />
      <Alert kind="ok">{msg.ok}</Alert>
      {f && (
        <form onSubmit={save} className="panel mb-6 mt-3 grid gap-4 p-5 md:grid-cols-2">
          <div className="md:col-span-2"><label className="label" htmlFor="tn">Name</label><input id="tn" required className="field" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} placeholder="Backend engineer, first round" /></div>
          <div><span className="label">Type</span><Segmented name="Type" value={f.interview_type} onChange={(v) => setF({ ...f, interview_type: v })} options={Object.entries(TYPE_LABEL)} /></div>
          <div><span className="label">Difficulty</span><Segmented name="Difficulty" value={f.difficulty} onChange={(v) => setF({ ...f, difficulty: v })} options={[['easy', 'Easy'], ['medium', 'Medium'], ['hard', 'Hard']]} /></div>
          <div><label className="label" htmlFor="td">Domain</label><select id="td" className="field" value={f.domain} onChange={(e) => setF({ ...f, domain: e.target.value })}>{domains.map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label" htmlFor="tq">Questions</label><input id="tq" type="number" min={1} max={15} className="field" value={f.num_questions} onChange={(e) => setF({ ...f, num_questions: e.target.value })} /></div>
            <div><label className="label" htmlFor="tt">Seconds each</label><input id="tt" type="number" min={30} max={600} className="field" value={f.time_per_question} onChange={(e) => setF({ ...f, time_per_question: e.target.value })} /></div>
          </div>
          <div className="md:col-span-2"><label className="label" htmlFor="tc">Your own questions, one per line (optional)</label>
            <textarea id="tc" rows={4} className="field" value={f.custom} onChange={(e) => setF({ ...f, custom: e.target.value })} placeholder="How would you design rate limiting for our public API?" /></div>
          <div className="md:col-span-2"><Alert>{msg.err}</Alert></div>
          <div className="flex gap-2 md:col-span-2"><button className="btn-primary">{f.id ? 'Save template' : 'Create template'}</button><button type="button" className="btn-quiet" onClick={() => setF(null)}>Cancel</button></div>
        </form>
      )}
      {loading ? <SkeletonPage variant="table" /> : !data?.length ? <Empty title="No templates yet">Create a template to send the same structured round to every candidate.</Empty> : (
        <ul className="mt-3 grid gap-4 md:grid-cols-2">
          {data.map((t) => (
            <li key={t.id} className="panel p-5">
              <h3 className="text-lg font-semibold">{t.name}</h3>
              <p className="text-sm text-muted">{TYPE_LABEL[t.interview_type]}, {opts.data?.domains?.[t.domain] || t.domain}, {t.difficulty}, {t.num_questions} questions of {t.time_per_question}s</p>
              {t.custom_questions?.length > 0 && <p className="mt-2 text-sm">{t.custom_questions.length} custom question{t.custom_questions.length > 1 ? 's' : ''}</p>}
              {assign?.id === t.id ? (
                <form onSubmit={doAssign} className="mt-4 space-y-3 border-t border-line pt-4">
                  <input type="email" required className="field" placeholder="candidate@email.com" value={assign.email || ''} onChange={(e) => setAssign({ ...assign, email: e.target.value })} aria-label="Candidate email" />
                  <label className="block text-sm">Schedule (optional)<input type="datetime-local" className="field mt-1" value={assign.when || ''} onChange={(e) => setAssign({ ...assign, when: e.target.value })} /></label>
                  <input className="field" placeholder="Note to the candidate (optional)" value={assign.message || ''} onChange={(e) => setAssign({ ...assign, message: e.target.value })} aria-label="Note" />
                  <Alert>{msg.aerr}</Alert>
                  <div className="flex gap-2"><button className="btn-primary">Assign and notify</button><button type="button" className="btn-quiet" onClick={() => setAssign(null)}>Cancel</button></div>
                </form>
              ) : (
                <div className="mt-4 flex flex-wrap gap-2">
                  <button className="btn-primary" onClick={() => { setMsg({}); setAssign({ id: t.id, name: t.name }) }}>Assign to candidate</button>
                  <button className="btn-quiet" onClick={() => setF({ ...t, custom: (t.custom_questions || []).map((c) => c.text || c).join('\n') })}>Edit</button>
                  <button className="btn-danger" onClick={() => del(t)}>Delete</button>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </>
  )
}

export function Sessions() {
  const [status, setStatus] = useState('')
  const { data, loading } = useFetch(() => api.get('/api/recruiter/sessions', { params: status ? { status } : {} }), [status])
  return (
    <>
      <PageHeader title="Sessions" />
      <div className="mb-4 max-w-xl"><Segmented name="Status" value={status} onChange={setStatus} options={[['', 'All'], ['completed', 'Completed'], ['in_progress', 'In progress'], ['scheduled', 'Scheduled'], ['created', 'Not started']]} /></div>
      {loading ? <SkeletonPage variant="table" /> : (
        <div className="panel divide-y divide-line">
          {!data?.length && <p className="p-4 text-sm text-muted">No sessions with this status.</p>}
          {data?.map((s) => (
            <div key={s.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
              <span><span className="font-medium">{s.candidate}</span><span className="ml-2 text-sm text-muted">{s.title}, {fmtDate(s.completed_at || s.scheduled_at || s.created_at)}</span></span>
              {s.status === 'completed' ? <Link className="flex items-center gap-3" to={`/interviews/${s.id}/report`}><Badge kind={ratingKind(s.scores.rating)}>{s.scores.rating}</Badge><span className={`num text-lg font-semibold ${tone(s.scores.overall)}`}>{fmt(s.scores.overall)}</span></Link> : <Badge kind="warn">{s.status.replace('_', ' ')}</Badge>}
            </div>
          ))}
        </div>
      )}
    </>
  )
}

export function LiveMonitor() {
  const [rows, setRows] = useState(null)
  usePoll(() => api.get('/api/recruiter/live').then((r) => setRows(r.data)).catch(() => setRows([])), 5000)
  return (
    <>
      <PageHeader title="Live now" />
      {rows === null ? <SkeletonPage variant="table" /> : rows.length === 0 ? <Empty title="Nobody live" /> : (
        <ul className="sheet md:grid-cols-2">
          {rows.map((r) => (
            <li key={r.session_id} className="panel p-5">
              <div className="flex items-center justify-between"><span className="text-lg font-semibold">{r.candidate}</span>
                <span className="flex items-center gap-2 text-sm"><span className="rec-dot h-2 w-2 rounded-full bg-warning" />question {r.question_index}</span></div>
              <p className="text-sm text-muted">{r.title}</p>
              <p className="mt-3 text-sm">{r.question_text}</p>
              <dl className="mt-4 grid grid-cols-3 gap-3 text-sm">
                <div><dt className="text-muted">Eye contact</dt><dd className="num font-semibold">{r.eye_contact == null ? 'n/a' : `${Math.round(r.eye_contact * 100)}%`}</dd></div>
                <div><dt className="text-muted">On camera</dt><dd className="font-semibold">{r.face_present == null ? 'n/a' : r.face_present ? 'Yes' : 'No'}</dd></div>
                <div><dt className="text-muted">Words</dt><dd className="num font-semibold">{r.words_so_far}</dd></div>
              </dl>
            </li>
          ))}
        </ul>
      )}
    </>
  )
}
