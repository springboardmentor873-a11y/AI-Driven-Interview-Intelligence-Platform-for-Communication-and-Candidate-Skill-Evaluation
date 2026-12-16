import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, errorText } from '../api'
import { Alert, Empty, PageHeader, SkeletonPage, fmtDate, useFetch } from '../components/ui'

export function ResumeCard({ r, onDelete }) {
  return (
    <article className="panel p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="text-lg font-semibold">{r.candidate_name || r.filename}</h3>
          <p className="text-sm text-muted">{r.filename}, uploaded {fmtDate(r.created_at)}{r.parser !== 'offline' ? `, enriched by ${r.parser}` : ''}</p>
        </div>
        <div className="flex gap-2">
          <Link to={`/interviews/new?resume=${r.id}`} className="btn-primary">Interview on this resume</Link>
          {onDelete && <button className="btn-danger" onClick={() => onDelete(r.id)}>Delete</button>}
        </div>
      </div>
      <p className="mt-3 max-w-[75ch]">{r.summary}</p>
      <dl className="mt-4 grid gap-x-8 gap-y-1 text-sm sm:grid-cols-3">
        <div><dt className="text-muted">Experience</dt><dd className="num font-medium">{r.experience_years ? `${r.experience_years} years` : 'Not detected'}</dd></div>
        <div><dt className="text-muted">Strongest match</dt><dd className="font-medium capitalize">{r.primary_domain?.replaceAll('_', ' ') || 'General'}</dd></div>
        <div><dt className="text-muted">Skills found</dt><dd className="num font-medium">{Object.values(r.skills || {}).flat().length}</dd></div>
      </dl>
      <div className="mt-5 grid gap-5 md:grid-cols-2">
        <div>
          <h4 className="font-semibold">Skills and technologies</h4>
          <div className="mt-2 space-y-2">
            {Object.entries(r.skills || {}).map(([cat, items]) => (
              <div key={cat}>
                <p className="text-xs text-muted">{cat}</p>
                <div className="mt-1 flex flex-wrap gap-2">{items.map((s) => <span key={s} className=" bg-accent-soft px-3 py-1 text-xs text-accent">{s}</span>)}</div>
              </div>
            ))}
          </div>
        </div>
        <div className="space-y-4">
          <div>
            <h4 className="font-semibold">Experience</h4>
            {r.experience?.length ? <ul className="mt-2 space-y-1 text-sm">{r.experience.map((e, i) => <li key={i}>{e.title}<span className="text-muted">{e.period ? `, ${e.period}` : ''}</span></li>)}</ul> : <p className="mt-1 text-sm text-muted">No dated roles found. Add month and year ranges such as "Jan 2022 to Present".</p>}
          </div>
          <div>
            <h4 className="font-semibold">Education</h4>
            {r.education?.length ? <ul className="mt-2 space-y-1 text-sm">{r.education.map((e, i) => <li key={i}>{e.degree}{e.institution ? `, ${e.institution}` : ''}<span className="text-muted">{[e.year, e.grade].filter(Boolean).length ? `, ${[e.year, e.grade].filter(Boolean).join(', ')}` : ''}</span></li>)}</ul> : <p className="mt-1 text-sm text-muted">No degrees detected.</p>}
          </div>
        </div>
      </div>
    </article>
  )
}

export default function Resumes() {
  const { data, loading, reload } = useFetch(() => api.get('/api/resumes'))
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [drag, setDrag] = useState(false)
  const upload = async (file) => {
    if (!file) return
    setBusy(true); setErr('')
    const fd = new FormData(); fd.append('file', file)
    try { await api.post('/api/resumes', fd); reload() } catch (e) { setErr(errorText(e)) } finally { setBusy(false) }
  }
  const del = async (id) => { if (confirm('Delete this resume?')) { await api.delete(`/api/resumes/${id}`); reload() } }
  return (
    <>
      <PageHeader title="Resumes" />
      <label
        onDragOver={(e) => { e.preventDefault(); setDrag(true) }} onDragLeave={() => setDrag(false)}
        onDrop={(e) => { e.preventDefault(); setDrag(false); upload(e.dataTransfer.files[0]) }}
        className={`flex cursor-pointer flex-col items-center justify-center border-2 border-dashed px-6 py-10 text-center ${drag ? 'border-accent bg-accent-soft' : 'border-line bg-surface'}`}>
        <span className="text-lg font-semibold">{busy ? 'Reading your resume' : 'Drop your resume here, or choose a file'}</span>
        <span className="mt-1 text-sm text-muted">PDF, DOCX or TXT, up to 8 MB. Text-based PDFs work best.</span>
        <input type="file" accept=".pdf,.docx,.txt" className="sr-only" disabled={busy} onChange={(e) => upload(e.target.files[0])} />
      </label>
      <div className="mt-3"><Alert>{err}</Alert></div>
      <div className="mt-6 space-y-5">
        {loading ? <SkeletonPage variant="table" /> : data?.length ? data.map((r) => <ResumeCard key={r.id} r={r} onDelete={del} />) : <Empty title="No resume yet">Without a resume you still get great questions, just not ones about your projects.</Empty>}
      </div>
    </>
  )
}
