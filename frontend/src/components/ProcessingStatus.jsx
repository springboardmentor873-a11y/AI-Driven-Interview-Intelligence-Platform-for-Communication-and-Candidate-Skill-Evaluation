import { useEffect, useState } from 'react'
import { api, errorText } from '../api'
import { usePoll } from '../lib/poll'
import { streamJob } from '../lib/sse'
import { StageRings } from './Target'
import { Alert } from './ui'

// Live pipeline status: each stage (Transcribing, Analysing, Scoring...) streams in over server-sent events.
// A failed stage can be retried from where it failed.
export default function ProcessingStatus({ sid, onReady }) {
  const [jobs, setJobs] = useState([])
  const [err, setErr] = useState('')
  const [tick, setTick] = useState(0)

  useEffect(() => {
    let alive = true
    const ctrls = []
    const load = async () => {
      try {
        const { data } = await api.get(`/api/interviews/${sid}/status`)
        if (!alive) return
        setJobs(data.jobs)
        if (data.report_status === 'ready') { onReady?.(); return }
        for (const j of data.jobs.filter((j) => j.status === 'queued' || j.status === 'running')) {
          const ctrl = new AbortController()
          ctrls.push(ctrl)
          streamJob(j.id, (p) => alive && setJobs((all) => all.map((x) => (x.id === p.id ? p : x))), { signal: ctrl.signal })
            .then(() => alive && setTick((n) => n + 1)).catch(() => {})
        }
      } catch (e) { if (alive) setErr(errorText(e)) }
    }
    load()
    return () => { alive = false; ctrls.forEach((c) => c.abort()) }
  }, [sid, tick, onReady])
  // Fallback if a proxy buffers the event stream; pauses while the tab is hidden.
  usePoll(() => setTick((n) => n + 1), 4000)

  const retry = async (id) => {
    setErr('')
    try { await api.post(`/api/jobs/${id}/retry`); setTick((n) => n + 1) } catch (e) { setErr(errorText(e)) }
  }
  const answers = jobs.filter((j) => j.kind === 'answer')
  const report = jobs.filter((j) => j.kind === 'session_report').slice(-1)[0]

  // One ring per pipeline stage, combined across answers, lit only by the stages the server reports.
  const STAGES = [['assemble', 'Audio'], ['transcribe', 'Transcript'], ['analyse', 'Delivery'], ['score', 'Scores']]
  const ringStatus = (name) => {
    const st = answers.map((j) => (j.stages || []).find((x) => x.name === name)?.status).filter(Boolean)
    if (!st.length) return 'pending'
    if (st.includes('failed')) return 'failed'
    if (st.every((x) => x === 'done' || x === 'skipped')) return 'done'
    return st.includes('running') || st.includes('done') ? 'running' : 'pending'
  }
  const reportStatus = !report ? 'pending' : report.status === 'done' ? 'done' : report.status === 'failed' ? 'failed' : report.status === 'running' ? 'running' : 'pending'
  const rings = [...STAGES.map(([n, label]) => ({ name: n, label, status: ringStatus(n) })), { name: 'report', label: 'Report', status: reportStatus }]
  const current = rings.find((r) => r.status === 'running' || r.status === 'failed')

  return (
    <div className="space-y-4" aria-live="polite">
      <div className="flex items-center gap-5">
        <StageRings stages={rings} />
        <div>
          <p className="text-lg font-semibold">{current ? (current.status === 'failed' ? `${current.label} needs a retry` : `Working on: ${current.label.toLowerCase()}`) : rings.every((r) => r.status === 'done') ? 'Done' : 'Queued'}</p>
          <ol className="mt-1 flex flex-wrap gap-x-3 text-xs text-faint">{rings.map((r) => <li key={r.name} className={r.status === 'done' ? 'text-ink' : r.status === 'running' ? 'text-clay-ink' : ''}>{r.label}</li>)}</ol>
        </div>
      </div>
      <Alert>{err}</Alert>
      <ol className="space-y-3">
        {answers.map((j, i) => <JobRow key={j.id} title={`Answer ${i + 1}`} job={j} onRetry={retry} />)}
        {report && <JobRow title="Report" job={report} onRetry={retry} />}
      </ol>
    </div>
  )
}

function JobRow({ title, job, onRetry }) {
  return (
    <li className="panel p-4">
      <div className="flex items-center justify-between gap-3">
        <span className="font-medium">{title}</span>
        <span className="num text-sm text-muted">{Math.round((job.progress || 0) * 100)}%</span>
      </div>
      <div className="mt-2 flex flex-wrap gap-2">
        {job.stages.map((s) => (
          <span key={s.name} className={`chip ${s.status === 'done' ? 'bg-accent-soft text-accent' : s.status === 'running' ? 'bg-sunken text-ink' : s.status === 'failed' ? 'bg-danger-soft text-danger' : 'text-muted'}`}>
            {s.status === 'running' && <span className="rec-dot h-2 w-2 rounded-full bg-accent" aria-hidden="true" />}
            {s.label}{s.status === 'failed' ? ' failed' : ''}
          </span>
        ))}
      </div>
      {job.status === 'failed' && (
        <div className="mt-3"><Alert action={<button className="btn-quiet btn-sm" onClick={() => onRetry(job.id)}>Retry from this stage</button>}>
          {job.error || 'This step failed.'}
        </Alert></div>
      )}
    </li>
  )
}
