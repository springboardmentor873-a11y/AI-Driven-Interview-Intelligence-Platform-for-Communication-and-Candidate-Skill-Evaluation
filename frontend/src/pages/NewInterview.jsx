import { ArrowRight, Calculator, ChatsCircle, Code, Handshake, UsersThree } from '@phosphor-icons/react'
import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { api, errorText } from '../api'
import { Magnetic, Stagger, Tile } from '../components/Motion'
import { Alert, PageHeader, Segmented, Switch, useFetch } from '../components/ui'

const TYPES = [
  ['mixed', 'Mixed panel', 'HR, technical, stories, one aptitude', UsersThree],
  ['technical', 'Technical', 'Design and trade-offs', Code],
  ['behavioral', 'Behavioral', 'Scored on STAR', ChatsCircle],
  ['hr', 'HR', 'Motivation and goals', Handshake],
  ['aptitude', 'Aptitude', 'Reason out loud', Calculator],
]

export default function NewInterview() {
  const nav = useNavigate()
  const [params] = useSearchParams()
  const opts = useFetch(() => api.get('/api/interviews/options'))
  const resumes = useFetch(() => api.get('/api/resumes'))
  const [f, setF] = useState({ interview_type: 'mixed', domain: 'general', difficulty: 'medium', num_questions: 5, time_per_question: '', resume_id: '', adaptive: true, mode: 'practice' })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    const list = resumes.data || []
    if (!list.length) return
    const chosen = list.find((r) => String(r.id) === params.get('resume')) || list[0]
    setF((x) => ({ ...x, resume_id: String(chosen.id), domain: chosen.primary_domain || x.domain }))
  }, [resumes.data, params])

  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setErr('')
    try {
      const body = { ...f, resume_id: f.resume_id ? Number(f.resume_id) : null, time_per_question: f.time_per_question ? Number(f.time_per_question) : null, num_questions: Number(f.num_questions) }
      const { data } = await api.post('/api/interviews', body)
      nav(`/interview/${data.id}`)
    } catch (e2) { setErr(errorText(e2)); setBusy(false) }
  }
  const domains = Object.entries(opts.data?.domains || { general: 'General' })
  const ai = opts.data?.ai_provider
  const aiName = { openai: 'OpenAI', anthropic: 'Claude', groq: 'a Groq-hosted model', ollama: 'a local Ollama model' }[ai] || ai

  return (
    <form onSubmit={submit}>
      <PageHeader title="New round" />
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_380px]">
        <fieldset>
          <legend className="sr-only">Interview type</legend>
          <Stagger className="grid grid-cols-2 gap-3 md:grid-cols-3">
            {TYPES.map(([v, l, d, I], i) => {
              const on = f.interview_type === v
              return (
                <Tile key={v} as="label" className={`cursor-pointer p-6 has-[:focus-visible]:outline has-[:focus-visible]:outline-2 ${i === 0 ? 'col-span-2 md:row-span-2' : ''}`}>
                  <input type="radio" name="type" value={v} checked={on} onChange={() => setF({ ...f, interview_type: v })} className="sr-only" />
                  <span className={`grid place-items-center rounded-full transition-all duration-base ${i === 0 ? 'h-20 w-20' : 'h-12 w-12'} ${on ? 'bg-accent text-ink shadow-primary' : 'border-[1.5px] border-ink/40 text-muted'}`}><I size={i === 0 ? 34 : 20} aria-hidden="true" /></span>
                  <span className={`serif block ${i === 0 ? 'mt-10 text-5xl' : 'mt-6 text-2xl'} ${on ? 'highlight' : ''}`}>{l}</span>
                  <span className="mt-1 block text-sm text-muted">{d}</span>
                </Tile>
              )
            })}
          </Stagger>
        </fieldset>

        <div className="tile space-y-5 self-start pt-6 lg:sticky lg:top-20">
          <label className="block"><span className="label">Domain</span>
            <select id="domain" className="field" value={f.domain} onChange={(e) => setF({ ...f, domain: e.target.value })}>
              {domains.map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select></label>
          <label className="block"><span className="label">Resume</span>
            <select id="resume" className="field" value={f.resume_id} onChange={(e) => setF({ ...f, resume_id: e.target.value })}>
              <option value="">None</option>
              {(resumes.data || []).map((r) => <option key={r.id} value={r.id}>{r.candidate_name || r.filename}</option>)}
            </select></label>
          <div><span className="label">Difficulty</span>
            <Segmented name="Difficulty" value={f.difficulty} onChange={(difficulty) => setF({ ...f, difficulty })} options={[['easy', 'Easy'], ['medium', 'Medium'], ['hard', 'Hard']]} /></div>
          <div className="grid grid-cols-2 gap-3">
            <label><span className="label">Questions</span>
              <input id="n" type="number" min={1} max={15} className="field num" value={f.num_questions} onChange={(e) => setF({ ...f, num_questions: e.target.value })} /></label>
            <label><span className="label">Seconds each</span>
              <input id="t" type="number" min={30} max={600} placeholder="Auto" className="field num" value={f.time_per_question} onChange={(e) => setF({ ...f, time_per_question: e.target.value })} /></label>
          </div>
          <div><span className="label">Mode</span>
            <Segmented name="Mode" value={f.mode} onChange={(mode) => setF({ ...f, mode })} options={[['practice', 'Practice'], ['assessment', 'Assessment']]} />
            <p className="mt-2 text-xs text-faint">{f.mode === 'practice' ? 'Re-record and compare' : 'One attempt each'}</p></div>
          <Switch checked={f.adaptive} onChange={(v) => setF({ ...f, adaptive: v })} label="Follow-up questions" />
          {ai && <p className="text-xs text-faint">{ai !== 'offline' ? `Written by ${aiName}` : 'Curated bank + your resume'}</p>}
          <Alert>{err}</Alert>
          <Magnetic className="w-full"><button className="btn-primary w-full py-3 text-base" disabled={busy}>{busy ? 'Preparing' : 'Continue to camera check'}<ArrowRight size={16} aria-hidden="true" /></button></Magnetic>
        </div>
      </div>
    </form>
  )
}
