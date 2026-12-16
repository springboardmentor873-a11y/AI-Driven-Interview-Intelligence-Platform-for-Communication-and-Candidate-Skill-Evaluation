import { ArrowRight } from '@phosphor-icons/react'
import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { errorText } from '../api'
import { Wordmark } from '../components/Brand'
import { Magnetic } from '../components/Motion'
import { homeFor, useAuth } from '../auth'
import { Alert, Segmented } from '../components/ui'

function GoogleButton({ consent = false }) {
  const { config, google } = useAuth()
  const ref = useRef(null)
  const nav = useNavigate()
  const [err, setErr] = useState('')
  useEffect(() => {
    if (!config.google_client_id) return
    const init = () => {
      window.google.accounts.id.initialize({
        client_id: config.google_client_id,
        callback: async ({ credential }) => {
          try { nav(homeFor((await google(credential, consent)).role)) } catch (e) { setErr(errorText(e)) }
        },
      })
      window.google.accounts.id.renderButton(ref.current, { theme: 'outline', size: 'large', width: 320, text: 'continue_with' })
    }
    if (window.google?.accounts) return init()
    const s = document.createElement('script')
    s.src = 'https://accounts.google.com/gsi/client'
    s.async = true
    s.onload = init
    document.head.appendChild(s)
  }, [config.google_client_id, google, nav, consent])
  if (!config.google_client_id) return null
  return (
    <div className="mt-5 space-y-2">
      <div className="flex items-center gap-3 text-xs text-muted"><span className="h-px flex-1 bg-line" />or<span className="h-px flex-1 bg-line" /></div>
      <div ref={ref} className="flex justify-center" />
      <Alert>{err}</Alert>
    </div>
  )
}

// Left half: a poster. Shapes, a voice line that keeps talking, words rising like breath, and one printed
// moment from a real report. Everything behind the words is decoration and hidden from screen readers.
const seeded = (i, n) => ((Math.sin(i * 12.9898 + n * 78.233) * 43758.5453) % 1 + 1) % 1
function voice(seed, amp, fast) {
  const pts = []
  for (let x = 0; x <= 2880; x += 6) {
    const t = ((x % 1440) / 1440) * Math.PI * 2
    const env = Math.max(0, Math.sin(t * 3 + seed)) ** 1.6 * 0.8 + Math.max(0, Math.sin(t * 7 + seed * 2)) ** 3 * 0.45 + 0.06
    pts.push(`${x ? 'L' : 'M'}${x},${(160 + Math.sin(t * fast + seed) * amp * env).toFixed(1)}`)
  }
  return pts.join(' ')
}
const WAVES = [[3.1, 130, 28, 'rgb(var(--art-4))', 0.12, 1.5, '58s'], [1.9, 80, 44, 'rgb(var(--clay-ink))', 0.25, 1.5, '40s'], [0.4, 110, 60, 'rgb(var(--accent))', 0.6, 2.5, '26s']]
  .map(([seed, amp, fast, color, op, w, dur]) => ({ d: voice(seed, amp, fast), color, op, w, dur }))
const MOTES = Array.from({ length: 26 }, (_, i) => ({
  left: `${(seeded(i, 1) * 96).toFixed(1)}%`, size: 3 + seeded(i, 2) * 7, dur: `${(14 + seeded(i, 3) * 18).toFixed(1)}s`,
  delay: `${(-seeded(i, 4) * 30).toFixed(1)}s`, dx: `${((seeded(i, 5) - 0.5) * 160).toFixed(0)}px`,
  color: ['rgb(var(--accent))', 'rgb(var(--art-4))', 'rgb(var(--art-3))', 'rgb(var(--art-2))', 'rgb(var(--ink))'][i % 5],
}))

function Poster() {
  return (
    <div aria-hidden="true" className="pointer-events-none absolute inset-0 -z-10 overflow-hidden">
      <div className="art-bob absolute -top-24 right-[6%] h-[22rem] w-[22rem] rounded-full bg-accent" />
      <div className="art-spin absolute -top-10 right-[calc(6%+2.5rem)] h-64 w-64 rounded-full border-2 border-dashed border-ink/25" />
      <div className="absolute -bottom-48 -right-28 h-[26rem] w-[26rem] rounded-full bg-art-4" />
      <div className="absolute bottom-32 right-64 h-16 w-32 rounded-t-full bg-art-3" />
      <div className="absolute left-[34%] top-0 h-28 w-28 bg-art-3/40" style={{ borderRadius: '0 0 7rem 0' }} />
      <div className="art-bob absolute left-[26%] top-24 h-12 w-12 rounded-full bg-art-2" style={{ animationDelay: '-3s' }} />
      <div className="art-dots absolute left-16 top-32 h-28 w-44 opacity-20" />
      <div className="absolute inset-x-0 top-[34%] h-80 overflow-hidden">
        {WAVES.map((w, i) => (
          <svg key={i} className="art-scroll absolute left-0 top-0" style={{ animationDuration: w.dur }} width="2880" height="320" viewBox="0 0 2880 320">
            <path d={w.d} fill="none" stroke={w.color} strokeOpacity={w.op} strokeWidth={w.w} strokeLinecap="round" />
          </svg>
        ))}
      </div>
      {MOTES.map((m, i) => <span key={i} className="art-mote" style={{ left: m.left, width: m.size, height: m.size, background: m.color, animationDuration: m.dur, animationDelay: m.delay, '--dx': m.dx }} />)}
    </div>
  )
}

export function Shell({ children }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-[1fr_minmax(440px,0.75fr)]" data-surface="candidate" data-zone="candidate">
      <section className="relative isolate hidden flex-col justify-between gap-12 overflow-hidden border-r-[1.5px] border-ink p-12 lg:flex">
        <Poster />
        <Wordmark />
        <div className="flex flex-wrap items-end gap-14">
          <h1 className="print flex-[1_1_18rem] text-[clamp(4.5rem,3rem+4vw,7rem)] leading-[0.9]">Practise out loud.</h1>
          <figure className="max-w-sm flex-[0_1_22rem]">
            <div className="flex items-baseline gap-4">
              <span className="num-display print text-7xl">88</span>
              <span className="serif text-2xl">Good</span>
            </div>
            <blockquote className="serif mt-4 text-2xl leading-snug">&ldquo;so I <mark className="highlight bg-transparent px-1 text-ink">rolled the change back first</mark>, then traced the cache key&rdquo;</blockquote>
            <figcaption className="mt-3 text-sm text-muted">1:12, problem solving, level 4</figcaption>
          </figure>
        </div>
        <p className="text-sm text-muted">People decide. Scores inform.</p>
      </section>
      <section className="relative flex items-center px-8 py-12 lg:px-16">
        <div className="w-full max-w-sm">
          <div className="mb-10 lg:hidden"><Wordmark /></div>
          {children}
        </div>
      </section>
    </div>
  )
}

export function LegalLinks() {
  return <p className="relative z-10 mt-10 inline-block bg-bg text-xs text-muted"><Link to="/privacy" className="hover:text-ink">Privacy</Link><span className="mx-2">|</span><Link to="/terms" className="hover:text-ink">Terms</Link></p>
}

export function Login() {
  const { login, config } = useAuth()
  const nav = useNavigate()
  const [f, setF] = useState({ email: '', password: '' })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setErr('')
    try { nav(homeFor((await login(f.email, f.password)).role)) } catch (e2) { setErr(errorText(e2)) } finally { setBusy(false) }
  }
  const demo = (email, password) => setF({ email, password })
  return (
    <Shell>
      <h1 className="text-5xl">Sign in</h1>
      <p className="mt-2 text-sm text-muted">New? <Link to="/register" className="link">Create account</Link></p>
      <form onSubmit={submit} className="mt-6 space-y-4">
        <div><label className="label" htmlFor="email">Email</label>
          <input id="email" type="email" required autoComplete="email" className="field" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></div>
        <div><label className="label" htmlFor="pw">Password</label>
          <input id="pw" type="password" required autoComplete="current-password" className="field" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} /></div>
        <Alert>{err}</Alert>
        <div className="flex items-center justify-between pt-2">
          <Magnetic><button className="btn-primary px-6" disabled={busy}>{busy ? 'Signing in' : 'Sign in'}<ArrowRight size={16} aria-hidden="true" /></button></Magnetic>
          <Link to="/forgot-password" className="text-sm text-muted hover:text-ink">Forgot password</Link>
        </div>
      </form>
      <GoogleButton />
      {config.demo && (
        <div className="mt-10 flex flex-wrap items-center gap-2 text-sm">
          <span className="text-faint">Try as</span>
          {[['Candidate', 'candidate@smarthire.ai', 'Candidate@123'], ['Recruiter', 'recruiter@smarthire.ai', 'Recruiter@123'], ['Admin', 'admin@smarthire.ai', 'Admin@123']].map(([l, e, p]) => (
            <button key={l} type="button" className={`chip hover:border-ink hover:text-ink ${f.email === e ? 'border-ink bg-accent-soft text-ink' : ''}`} onClick={() => demo(e, p)}>{l}</button>
          ))}
        </div>
      )}
      <LegalLinks />
    </Shell>
  )
}

export function Register() {
  const { register, config } = useAuth()
  const nav = useNavigate()
  const [f, setF] = useState({ name: '', email: '', password: '', role: 'candidate', consent: false })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setErr('')
    try { nav(homeFor((await register(f)).role)) } catch (e2) { setErr(errorText(e2)) } finally { setBusy(false) }
  }
  return (
    <Shell>
      <h1 className="text-5xl">Create account</h1>
      <p className="mt-2 text-sm text-muted">Registered? <Link to="/login" className="link">Sign in</Link></p>
      <form onSubmit={submit} className="mt-6 space-y-4">
        {config.allow_recruiter_signup !== false && (
          <div><span className="label">I am</span>
            <Segmented name="Account type" value={f.role} onChange={(role) => setF({ ...f, role })} options={[['candidate', 'Practising'], ['recruiter', 'Hiring']]} /></div>
        )}
        <div><label className="label" htmlFor="name">Full name</label>
          <input id="name" required minLength={2} className="field" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></div>
        <div><label className="label" htmlFor="email">Email</label>
          <input id="email" type="email" required className="field" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></div>
        <div><label className="label" htmlFor="pw">Password</label>
          <input id="pw" type="password" required minLength={8} autoComplete="new-password" className="field" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} aria-describedby="pw-hint" />
          <p id="pw-hint" className="mt-1 font-mono text-xs text-faint">8+ chars, letters and numbers</p></div>
        <label className="flex items-start gap-3 text-sm">
          <input type="checkbox" required className="mt-1 h-4 w-4 accent-[rgb(var(--accent))]" checked={f.consent} onChange={(e) => setF({ ...f, consent: e.target.checked })} />
          <span className="text-muted">I agree to the <Link to="/privacy" className="link" target="_blank">privacy notice</Link> and <Link to="/terms" className="link" target="_blank">terms</Link>, including scoring of my resume, voice and on-device face signals.</span>
        </label>
        <Alert>{err}</Alert>
        <Magnetic><button className="btn-primary px-6" disabled={busy || !f.consent}>{busy ? 'Creating' : 'Create account'}<ArrowRight size={16} aria-hidden="true" /></button></Magnetic>
      </form>
      {f.consent ? <GoogleButton consent /> : config.google_client_id && <p className="mt-5 text-xs text-faint">Agree first to use Google</p>}
      <LegalLinks />
    </Shell>
  )
}
