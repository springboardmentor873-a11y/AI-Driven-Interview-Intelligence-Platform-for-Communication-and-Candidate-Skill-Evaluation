import { ArrowClockwise, CheckCircle, Fingerprint, Gear, Key, PencilSimple, Play, ShieldCheck, SignIn, Trash, UserPlus, Warning } from '@phosphor-icons/react'
import { motion, useReducedMotion } from 'framer-motion'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, errorText } from '../api'
import { useAuth } from '../auth'
import { AreaSpark } from '../components/charts'
import { Counter, Delta, Rise, SPRING, Stagger, Tile } from '../components/Motion'
import { Alert, Badge, CAT_LABEL, CATS, Confirm, PageHeader, Segmented, SkeletonPage, Switch, TYPE_LABEL, fmt, fmtDate, fmtDateTime, useFetch } from '../components/ui'

const RATINGS = ['Excellent', 'Good', 'Average', 'Needs Improvement', 'Poor']
const RATING_SHORT = { 'Needs Improvement': 'Needs work' }

// Icon per audit action family, so the feed scans by shape before text.
function actionIcon(action) {
  if (action.includes('login') || action.includes('register')) return SignIn
  if (action.includes('delete') || action.includes('erase')) return Trash
  if (action.includes('password') || action.includes('locked')) return Key
  if (action.includes('override') || action.includes('setting') || action.includes('update')) return PencilSimple
  if (action.includes('sign') || action.includes('verify')) return Fingerprint
  if (action.includes('start') || action.includes('complete') || action.includes('interview')) return Play
  return Gear
}

function lastNDays(daily, n, offset = 0) {
  const out = []
  for (let i = n - 1 + offset; i >= offset; i -= 1) {
    const d = new Date(); d.setDate(d.getDate() - i)
    out.push(daily[d.toISOString().slice(0, 10)] || 0)
  }
  return out
}

export function AdminOverview() {
  const { data, loading } = useFetch(() => api.get('/api/admin/stats'))
  const feed = useFetch(() => api.get('/api/admin/activity', { params: { limit: 8 } }))
  if (loading || !data) return <SkeletonPage variant="table" />
  const days = lastNDays(data.daily_completed, 30)
  const week = days.slice(-7).reduce((a, b) => a + b, 0)
  const prevWeek = days.slice(-14, -7).reduce((a, b) => a + b, 0)
  const ratingMax = Math.max(1, ...RATINGS.map((r) => data.rating_distribution[r] || 0))

  return (
    <>
      <PageHeader title="Overview" />
      <Stagger className="grid grid-cols-12 gap-3">
        <Kpi className="lg:col-span-3" label="Users" value={data.total_users} foot={`${data.users.candidate || 0} candidates`} />
        <Tile className="col-span-12 p-6 sm:col-span-6 lg:col-span-4">
          <div className="flex items-start justify-between gap-4">
            <div>
              <p className="eyebrow">Completed, 7 days</p>
              <Counter value={week} className="num-display print-sm mt-3 block text-kpi" />
              <p className="mt-2 flex items-center gap-1 text-xs text-faint"><Delta value={week - prevWeek} />vs prior week</p>
            </div>
            <AreaSpark values={days} width={150} height={60} label="Completed per day, 30 days" />
          </div>
        </Tile>
        <Kpi className="lg:col-span-3" label="Average score" value={Math.round(data.average_score)} foot={`${data.sessions.completed || 0} interviews`} />
        <Tile className="col-span-12 p-6 sm:col-span-6 lg:col-span-2">
          <p className="eyebrow flex items-center gap-2">{data.live_now > 0 && <span className="rec-dot h-2 w-2 rounded-full bg-accent" />}Live</p>
          <Counter value={data.live_now} className="num-display print-sm mt-3 block text-kpi" />
          {data.live_now > 0 && <Link to="/recruiter/live" className="link mt-2 inline-block text-xs">Watch</Link>}
        </Tile>

        <Tile className="col-span-12 p-6 lg:col-span-8">
          <div className="flex items-baseline justify-between"><h2 className="text-lg">Completions</h2><span className="font-mono text-xs text-faint">30 days</span></div>
          <Bars values={days} />
        </Tile>

        <Tile className="col-span-12 p-6 lg:col-span-4">
          <h2 className="text-lg">Ratings</h2>
          <ul className="mt-5 space-y-3">
            {RATINGS.map((r, i) => {
              const n = data.rating_distribution[r] || 0
              return (
                <li key={r} className="grid grid-cols-[88px_1fr_32px] items-center gap-3 text-sm">
                  <span className="font-medium">{RATING_SHORT[r] || r}</span>
                  <span className="h-3 overflow-hidden rounded-full bg-ink/10">
                    <motion.span className={`block h-full rounded-full ${i < 2 ? 'bg-accent' : i === 2 ? 'bg-ramp-3' : 'bg-ramp-2'}`} initial={{ width: 0 }} animate={{ width: `${(n / ratingMax) * 100}%` }} transition={{ ...SPRING, delay: 0.1 + i * 0.04 }} />
                  </span>
                  <span className="num text-right font-semibold">{n}</span>
                </li>
              )
            })}
          </ul>
        </Tile>

        <Tile className="col-span-12 p-0 lg:col-span-7">
          <div className="flex items-baseline justify-between px-6 pt-6"><h2 className="text-lg">Activity</h2><Link to="/admin/activity" className="link text-sm">All</Link></div>
          <Feed rows={feed.data || []} />
        </Tile>

        <Tile className="col-span-12 p-6 lg:col-span-5">
          <h2 className="text-lg">By type</h2>
          <table className="mt-4 w-full text-sm">
            <tbody className="divide-y divide-line">
              {Object.entries(data.by_type).sort((a, b) => b[1].count - a[1].count).map(([t, v]) => (
                <tr key={t}><td className="py-3">{TYPE_LABEL[t]}</td><td className="num py-3 text-right text-muted">{v.count}</td><td className="num w-16 py-3 text-right font-semibold">{fmt(v.avg)}</td></tr>
              ))}
            </tbody>
          </table>
        </Tile>
      </Stagger>
    </>
  )
}

function Kpi({ label, value, foot, className = '' }) {
  return (
    <Tile className={`col-span-12 p-6 sm:col-span-6 ${className}`}>
      <p className="eyebrow">{label}</p>
      <Counter value={value} className="num-display print-sm mt-3 block text-kpi" />
      {foot && <p className="mt-2 text-xs text-faint">{foot}</p>}
    </Tile>
  )
}

// Daily bars that grow in from the baseline, one after another; today is lit.
function Bars({ values }) {
  const reduce = useReducedMotion()
  const max = Math.max(1, ...values)
  const [hover, setHover] = useState(null)
  return (
    <div className="relative mt-6">
      <div className="flex h-44 items-end gap-1 border-b-[1.5px] border-ink" role="img" aria-label={`Completed per day: ${values.join(', ')}`}>
        {values.map((v, i) => (
          <span key={i} className="relative flex h-44 flex-1 flex-col justify-end" onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}>
            {v > 0 && <span className={`num mb-1 text-center text-[11px] font-semibold ${hover === i || i === values.length - 1 ? 'text-ink' : 'text-muted'}`}>{v}</span>}
            <motion.span
              className={`origin-bottom rounded-t-[3px] ${i === values.length - 1 ? 'bg-accent' : hover === i ? 'bg-ramp-5' : v ? 'bg-ramp-3' : 'bg-ink/10'}`}
              style={{ height: v ? Math.max(6, (v / max) * 140) : 2 }}
              initial={reduce ? false : { scaleY: 0 }} animate={{ scaleY: 1 }} transition={{ ...SPRING, delay: i * 0.012 }} />
          </span>
        ))}
      </div>
      <div className="mt-2 flex justify-between text-xs text-muted"><span>30 days ago</span><span className="font-semibold text-ink">{hover != null ? `${values[hover]} completed, day ${hover + 1}` : 'Today'}</span></div>
    </div>
  )
}

function Feed({ rows, dense = false }) {
  if (!rows.length) return <p className="px-6 py-10 text-sm text-faint">Quiet so far.</p>
  return (
    <ol className={dense ? '' : 'mt-3'}>
      {rows.map((a) => {
        const I = actionIcon(a.action)
        return (
          <li key={a.id} className="flex items-center gap-4 border-t border-line px-6 py-3 first:border-t-0">
            <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-sunken text-muted"><I size={14} aria-hidden="true" /></span>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm"><span className="font-medium">{a.action.replaceAll('_', ' ')}</span>{a.detail && !a.erased && <span className="text-muted"> {a.detail}</span>}</span>
              <span className="block truncate text-xs text-faint">{a.user || 'system'}</span>
            </span>
            <time className="shrink-0 text-xs text-faint">{fmtDateTime(a.created_at)}</time>
            {dense && <span className="hidden w-28 shrink-0 font-mono text-xs text-faint lg:block">{a.hash}</span>}
          </li>
        )
      })}
    </ol>
  )
}

export function AdminUsers() {
  const { user: me } = useAuth()
  const [search, setSearch] = useState('')
  const [role, setRole] = useState('')
  const { data, loading, reload } = useFetch(() => api.get('/api/admin/users', { params: { search, ...(role ? { role } : {}) } }), [search, role])
  const [nu, setNu] = useState(null)
  const [del, setDel] = useState(null)
  const [err, setErr] = useState('')
  const patch = async (u, body) => { setErr(''); try { await api.patch(`/api/admin/users/${u.id}`, body); reload() } catch (e) { setErr(errorText(e)) } }
  const remove = async () => {
    const u = del; setDel(null); setErr('')
    try { await api.delete(`/api/admin/users/${u.id}`); reload() } catch (e) { setErr(errorText(e)) }
  }
  const create = async (e) => { e.preventDefault(); setErr(''); try { await api.post('/api/admin/users', nu); setNu(null); reload() } catch (er) { setErr(errorText(er)) } }
  const counts = (data || []).reduce((m, u) => ({ ...m, [u.role]: (m[u.role] || 0) + 1 }), {})

  return (
    <>
      <PageHeader title="Users" actions={<button className="btn-primary" onClick={() => setNu({ name: '', email: '', password: '', role: 'recruiter' })}><UserPlus size={16} aria-hidden="true" />Add user</button>} />
      {nu && (
        <motion.form onSubmit={create} className="tile mb-4 grid gap-3 p-5 md:grid-cols-[1fr_1fr_1fr_auto]" initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} transition={SPRING}>
          <input required className="field" placeholder="Full name" value={nu.name} onChange={(e) => setNu({ ...nu, name: e.target.value })} aria-label="Full name" />
          <input required type="email" className="field" placeholder="Email" value={nu.email} onChange={(e) => setNu({ ...nu, email: e.target.value })} aria-label="Email" />
          <input required minLength={8} type="password" className="field" placeholder="Temporary password" value={nu.password} onChange={(e) => setNu({ ...nu, password: e.target.value })} aria-label="Temporary password" />
          <Segmented name="New user role" value={nu.role} onChange={(r) => setNu({ ...nu, role: r })} options={[['recruiter', 'Recruiter'], ['admin', 'Admin'], ['candidate', 'Candidate']]} />
          <div className="flex gap-2 md:col-span-4"><button className="btn-primary">Create</button><button type="button" className="btn-quiet" onClick={() => setNu(null)}>Cancel</button></div>
        </motion.form>
      )}
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <input className="field max-w-xs" placeholder="Search" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Search users" data-search />
        <Segmented name="Filter by role" value={role} onChange={setRole} options={[['', 'All'], ['candidate', 'Candidates'], ['recruiter', 'Recruiters'], ['admin', 'Admins']]} />
        <span className="ml-auto font-mono text-xs text-faint">{data?.length ?? 0} shown{role ? '' : `, ${counts.admin || 0} admin`}</span>
      </div>
      <Alert>{err}</Alert>
      {loading && !data ? <SkeletonPage variant="table" /> : (
        <div className="tile mt-3 overflow-x-auto">
          <table className="table-dense w-full min-w-[820px] text-sm">
            <thead><tr><th>User</th><th>Role</th><th className="text-right">Sessions</th><th>Joined</th><th>Last seen</th><th>Access</th><th><span className="sr-only">Delete</span></th></tr></thead>
            <tbody>
              {data?.map((u) => (
                <tr key={u.id} className={u.is_active ? '' : 'opacity-50'}>
                  <td>
                    <span className="flex items-center gap-3">
                      <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-accent-soft font-mono text-xs text-clay-ink">{u.name.split(' ').map((p) => p[0]).slice(0, 2).join('')}</span>
                      <span className="min-w-0"><span className="block font-medium">{u.name}</span><span className="block truncate text-xs text-faint">{u.email}</span></span>
                    </span>
                  </td>
                  <td>{u.id === me.id ? <Badge>{u.role}</Badge> : <Segmented quiet name={`Role for ${u.name}`} value={u.role} onChange={(r) => patch(u, { role: r })} options={[['candidate', 'Cand.'], ['recruiter', 'Recr.'], ['admin', 'Admin']]} />}</td>
                  <td className="num text-right">{u.sessions}</td>
                  <td className="text-muted">{fmtDate(u.created_at)}</td>
                  <td className="text-muted">{fmtDate(u.last_login) || 'Never'}</td>
                  <td>{u.id === me.id ? <span className="text-xs text-faint">You</span> : <Switch checked={u.is_active} onChange={(on) => patch(u, { is_active: on })} label={u.is_active ? 'Active' : 'Off'} />}</td>
                  <td className="text-right">{u.id !== me.id && <button className="rounded-sm p-2 text-faint hover:bg-danger-soft hover:text-danger" onClick={() => setDel(u)} aria-label={`Delete ${u.name}`}><Trash size={16} aria-hidden="true" /></button>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Confirm open={!!del} title={`Delete ${del?.name || ''}?`} onClose={() => setDel(null)} onConfirm={remove}>
        Interviews, resumes and recordings go too.
      </Confirm>
    </>
  )
}

export function AdminSettings() {
  const { data, loading } = useFetch(() => api.get('/api/admin/settings'))
  const ai = useFetch(() => api.get('/api/admin/ai-status'))
  const health = useFetch(() => api.get('/api/admin/health-check'))
  const [w, setW] = useState(null)
  const [iv, setIv] = useState(null)
  const [aiCfg, setAiCfg] = useState(null)
  const [msg, setMsg] = useState({})
  useEffect(() => { if (data) { setW(data.scoring_weights); setIv(data.interview); setAiCfg(data.ai) } }, [data])
  if (loading || !w) return <SkeletonPage variant="table" />
  const total = CATS.reduce((s, k) => s + Number(w[k] || 0), 0)
  const pct = (k) => (total ? Math.round((w[k] / total) * 100) : 0)
  const save = async (key, value) => {
    setMsg({})
    try { await api.put(`/api/admin/settings/${key}`, value); setMsg({ [key]: 'Saved' }) } catch (e) { setMsg({ [key + 'Err']: errorText(e) }) }
  }
  const SHADES = ['bg-accent', 'bg-ramp-4', 'bg-ramp-3', 'bg-ramp-2']

  return (
    <>
      <PageHeader title="Scoring" />
      <Stagger className="grid grid-cols-12 gap-3">
        <Tile className="col-span-12 p-6 lg:col-span-7">
          <div className="flex items-baseline justify-between"><h2 className="text-lg">Weights</h2><span className="font-mono text-xs text-faint">next interview on</span></div>
          <div className="mt-5 flex h-3 overflow-hidden rounded-full" aria-hidden="true">
            {CATS.map((k, i) => <motion.span key={k} className={`${SHADES[i]} h-full border-r-2 border-surface last:border-r-0`} animate={{ width: `${pct(k)}%` }} transition={SPRING} />)}
          </div>
          <div className="mt-6 grid gap-5 sm:grid-cols-2">
            {CATS.map((k, i) => (
              <label key={k} className="block">
                <span className="flex items-center justify-between text-sm"><span className="flex items-center gap-2"><span className={`h-2 w-2 rounded-full ${SHADES[i]}`} />{CAT_LABEL[k]}</span><span className="num text-lg font-semibold">{pct(k)}%</span></span>
                <input type="range" min={0} max={0.6} step={0.05} value={w[k]} onChange={(e) => setW({ ...w, [k]: Number(e.target.value) })} className="mt-2 w-full accent-[rgb(var(--accent))]" aria-label={`${CAT_LABEL[k]} weight`} />
              </label>
            ))}
          </div>
          <div className="mt-6 flex flex-wrap items-center gap-2">
            <button className="btn-primary" onClick={() => save('scoring_weights', w)}>Save</button>
            <button className="btn-quiet" onClick={() => setW({ communication: 0.3, confidence: 0.25, technical: 0.3, professionalism: 0.15 })}><ArrowClockwise size={14} aria-hidden="true" />Default</button>
            <Saved ok={msg.scoring_weights} err={msg.scoring_weightsErr} />
          </div>
        </Tile>

        <Tile className="col-span-12 flex flex-col p-6 lg:col-span-5">
          <h2 className="text-lg">Interview</h2>
          <div className="mt-5 space-y-5">
            <div><Switch checked={iv.adaptive_followups} onChange={(on) => setIv({ ...iv, adaptive_followups: on })} label="Follow-ups on thin answers" /></div>
            <div><Switch checked={aiCfg.use_llm_grading} onChange={(on) => setAiCfg({ ...aiCfg, use_llm_grading: on })} label="Model grading" /></div>
            <div className="grid grid-cols-2 gap-3">
              <label className="block text-sm text-muted">Max follow-ups<input type="number" min={0} max={5} className="field num mt-1" value={iv.max_followups} onChange={(e) => setIv({ ...iv, max_followups: Number(e.target.value) })} /></label>
              <label className="block text-sm text-muted">Seconds each<input type="number" min={30} max={600} className="field num mt-1" value={iv.default_time_per_question} onChange={(e) => setIv({ ...iv, default_time_per_question: Number(e.target.value) })} /></label>
            </div>
          </div>
          <div className="mt-auto flex flex-wrap items-center gap-2 pt-6">
            <button className="btn-primary" onClick={async () => { await save('interview', iv); await save('ai', aiCfg) }}>Save</button>
            <Saved ok={msg.interview || msg.ai} err={msg.interviewErr || msg.aiErr} />
          </div>
        </Tile>

        {ai.data && (
          <Tile className="col-span-12 p-6 lg:col-span-7">
            <h2 className="text-lg">Engines</h2>
            <dl className="mt-4 grid gap-x-8 sm:grid-cols-2">
              {[
                ['Language', ai.data.llm.active === 'rules' ? 'Rule engine' : ai.data.llm.model || ai.data.llm.active, ai.data.llm.chain.join(' › ')],
                ['Speech', ai.data.stt.active, ai.data.stt.order.join(' › ')],
                ['Voice activity', ai.data.vad.active],
                ['Prosody', ai.data.prosody.active],
                ['Camera', ai.data.vision.active],
                ['Email', ai.data.email === 'smtp' ? 'SMTP' : 'Server log'],
              ].map(([k, v, sub]) => (
                <div key={k} className="flex items-baseline justify-between gap-4 border-t border-line py-3">
                  <dt className="text-sm text-muted">{k}</dt>
                  <dd className="text-right text-sm"><span className="font-medium">{v}</span>{sub && <span className="block font-mono text-xs text-faint">{sub}</span>}</dd>
                </div>
              ))}
            </dl>
          </Tile>
        )}

        <Tile className="col-span-12 p-6 lg:col-span-5">
          <h2 className="text-lg">Features</h2>
          <ul className="mt-4 flex flex-wrap gap-2">
            {Object.entries(ai.data?.flags || {}).map(([k, v]) => (
              <li key={k} className={`pill border ${v ? 'border-accent/30 bg-accent-soft text-clay-ink' : 'border-line text-faint'}`}>
                {v ? <CheckCircle size={12} weight="fill" aria-hidden="true" /> : <span className="h-2 w-2 rounded-full border border-line-strong" aria-hidden="true" />}{k.replaceAll('_', ' ')}
              </li>
            ))}
          </ul>
          {health.data && (
            <dl className="mt-6 grid grid-cols-2 gap-3 text-sm">
              <div className="well p-3"><dt className="text-xs text-faint">Storage</dt><dd className="mt-1 flex items-center gap-2 font-medium">{health.data.storage.ok ? <CheckCircle size={14} weight="fill" className="text-accent" aria-hidden="true" /> : <Warning size={14} className="text-warning" aria-hidden="true" />}{health.data.storage.backend}</dd></div>
              <div className="well p-3"><dt className="text-xs text-faint">Environment</dt><dd className="mt-1 font-medium">{health.data.environment}</dd></div>
            </dl>
          )}
        </Tile>
      </Stagger>
    </>
  )
}

function Saved({ ok, err }) {
  if (err) return <span className="text-sm text-danger" role="alert">{err}</span>
  if (!ok) return null
  return <motion.span className="flex items-center gap-1 text-sm text-clay-ink" role="status" initial={{ opacity: 0, x: -4 }} animate={{ opacity: 1, x: 0 }} transition={SPRING}><CheckCircle size={14} weight="fill" aria-hidden="true" />{ok}</motion.span>
}

function VerifyRecords() {
  const [res, setRes] = useState(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const run = async () => {
    setBusy(true); setErr('')
    try { const { data } = await api.post('/api/admin/verify-records'); setRes(data) } catch (e) { setErr(errorText(e)) } finally { setBusy(false) }
  }
  return (
    <Tile className="col-span-12 p-6 lg:col-span-4" spotlight={false}>
      <div className="flex items-center gap-3">
        <span className={`grid h-10 w-10 place-items-center rounded-full ${res ? (res.ok ? 'bg-accent-soft text-clay-ink' : 'bg-danger-soft text-danger') : 'bg-sunken text-muted'}`}><ShieldCheck size={20} aria-hidden="true" /></span>
        <div className="flex-1"><h2 className="text-lg">Integrity</h2><p className="font-mono text-xs text-faint">SHA-256 chain</p></div>
        <button className="btn-quiet btn-sm" onClick={run} disabled={busy}>{busy ? 'Checking' : 'Verify'}</button>
      </div>
      <Alert>{err}</Alert>
      {res && (
        <motion.dl className="mt-5 grid grid-cols-2 gap-3" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
          <div className="well p-3"><dt className="text-xs text-faint">Result</dt><dd className={`mt-1 font-semibold ${res.ok ? 'text-clay-ink' : 'text-danger'}`}>{res.ok ? 'Intact' : 'Broken'}</dd></div>
          <div className="well p-3"><dt className="text-xs text-faint">Entries</dt><dd className="num mt-1 font-semibold">{res.checked}</dd></div>
          <div className="well col-span-2 p-3"><dt className="text-xs text-faint">Head</dt><dd className="num mt-1 truncate text-sm">{res.head ? res.head.slice(0, 24) : 'n/a'}</dd></div>
          {!res.ok && <div className="col-span-2 text-sm text-danger">Breaks at #{res.first_broken.id}, {res.first_broken.action.replaceAll('_', ' ')}</div>}
        </motion.dl>
      )}
    </Tile>
  )
}

export function AdminActivity() {
  const [scope, setScope] = useState('')
  const { data, loading } = useFetch(() => api.get('/api/admin/activity', { params: { limit: 200 } }))
  const { config } = useAuth()
  const rows = (data || []).filter((a) => !scope || (scope === 'auth' ? /login|register|password|locked|logout/.test(a.action) : scope === 'scores' ? /override|score|decision|report/.test(a.action) : /setting|user|delete|role/.test(a.action)))
  return (
    <>
      <PageHeader title="Activity" actions={<Segmented name="Activity filter" value={scope} onChange={setScope} options={[['', 'All'], ['auth', 'Sign-ins'], ['scores', 'Scores'], ['admin', 'Admin']]} />} />
      <Stagger className="grid grid-cols-12 gap-3">
        <Rise className={`col-span-12 ${config?.flags?.trust !== false ? 'lg:col-span-8' : ''}`}>
          <Tile rise={false} className="p-0">
            {loading && !data ? <div className="p-6"><SkeletonPage variant="table" /></div> : <Feed rows={rows} dense />}
          </Tile>
        </Rise>
        {config?.flags?.trust !== false && <VerifyRecords />}
      </Stagger>
    </>
  )
}
