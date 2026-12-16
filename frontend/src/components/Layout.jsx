import { Bell as BellIcon, Broadcast, ChartLineUp, Checks, ClockCounterClockwise, FileText, ListBullets, ListChecks, Microphone, Pulse, Scales, SignOut, Sliders, SquaresFour, Stack, UserCircle, UserGear, UsersThree } from '@phosphor-icons/react'
import { Suspense, useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import { MOD, usePoll } from '../lib/poll'
import { Logo, Wordmark } from './Brand'
import ZoneArt, { BannerArt } from './ZoneArt'
import CommandPalette from './CommandPalette'
import { TabMark } from './Motion'
import { SkeletonPage, useOnline } from './ui'

const NAV = {
  candidate: [['/dashboard', 'Home', SquaresFour], ['/interviews/new', 'Practice', Microphone], ['/history', 'History', ClockCounterClockwise], ['/resumes', 'Resumes', FileText]],
  recruiter: [['/recruiter', 'Candidates', UsersThree], ['/recruiter/review', 'Review', Checks], ['/recruiter/calibration', 'Calibration', Scales], ['/recruiter/question-bank', 'Question bank', Stack], ['/recruiter/templates', 'Templates', ListChecks], ['/recruiter/sessions', 'Sessions', Pulse], ['/recruiter/live', 'Live', Broadcast]],
  admin: [['/admin', 'Overview', ChartLineUp], ['/admin/users', 'Users', UserGear], ['/admin/settings', 'Scoring', Sliders], ['/admin/activity', 'Activity', ListBullets], ['/recruiter', 'Candidates', UsersThree], ['/recruiter/review', 'Review', Checks], ['/recruiter/calibration', 'Calibration', Scales]],
}

export function Mark({ onBand = false }) {
  return <Logo size={24} onBand={onBand} label="" />
}

export function OfflineBanner() {
  const online = useOnline()
  if (online) return null
  return (
    <div role="status" className="bg-raised px-4 py-2 text-center text-sm">
      <span className="font-semibold">Offline.</span> <span className="text-muted">Answers saved on this device.</span>
    </div>
  )
}

// Pending result: after an interview is submitted, the nav shows where the report will appear and its
// live stage, so leaving the page never loses track of it. Polls only while something is pending.
export function setPendingReport(p) {
  try { if (p) sessionStorage.setItem('pending-report', JSON.stringify(p)); else sessionStorage.removeItem('pending-report') } catch { /* storage unavailable */ }
  window.dispatchEvent(new Event('pending-report'))
}
function readPending() { try { return JSON.parse(sessionStorage.getItem('pending-report') || 'null') } catch { return null } }

function PendingReport() {
  const [p, setP] = useState(readPending)
  const [stage, setStage] = useState(null)
  useEffect(() => {
    const on = () => setP(readPending())
    window.addEventListener('pending-report', on)
    return () => window.removeEventListener('pending-report', on)
  }, [])
  usePoll(() => api.get(`/api/interviews/${p.id}/status`).then(({ data }) => {
    if (data.report_status === 'ready') { const n = { ...p, ready: true }; setPendingReport(n); setP(n); return }
    const running = data.jobs.find((j) => j.status === 'running') || data.jobs.find((j) => j.status === 'queued')
    const failed = data.jobs.find((j) => j.status === 'failed')
    setStage(failed ? 'retry' : running ? (running.stage || running.status) : 'queued')
  }).catch(() => {}), 3000, !!p && !p.ready)
  if (!p) return null
  return (
    <Link to={`/interviews/${p.id}/report`} onClick={() => p.ready && setPendingReport(null)}
      className={`pill border ${p.ready ? 'border-accent/40 bg-accent-soft text-clay-ink' : 'border-line bg-sunken text-muted'}`} aria-live="polite">
      {p.ready ? <>Report ready <span aria-hidden="true">&rarr;</span></> : <><span className="h-1.5 w-1.5 rounded-full bg-accent" style={{ animation: 'breathe 1.2s infinite' }} aria-hidden="true" /><span>{stage || 'starting'}</span></>}
    </Link>
  )
}

function Bell() {
  const [open, setOpen] = useState(false)
  const [data, setData] = useState({ unread: 0, items: [] })
  const nav = useNavigate()
  const ref = useRef(null)
  const load = () => api.get('/api/notifications').then((r) => setData(r.data)).catch(() => {})
  usePoll(load, 30000)
  useEffect(() => {
    const close = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(false) }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])
  const openItem = async (n) => {
    await api.post(`/api/notifications/${n.id}/read`).catch(() => {})
    setOpen(false); load()
    if (n.link) nav(n.link)
  }
  return (
    <div className="relative" ref={ref}>
      <button className="relative grid h-9 w-9 place-items-center rounded-full opacity-80 transition-[opacity,background-color] duration-fast hover:bg-black/5 hover:opacity-100" onClick={() => setOpen((o) => !o)} aria-expanded={open} aria-label={`Notifications, ${data.unread} unread`}>
        <BellIcon size={18} weight={open ? 'fill' : 'regular'} aria-hidden="true" />
        {data.unread > 0 && <span className="absolute right-2 top-2 h-2 w-2 rounded-full bg-art-3" aria-hidden="true" />}
      </button>
      {open && (
        <div className="pop absolute right-0 z-30 mt-2 w-80 max-w-[calc(100vw-2rem)] p-2 text-ink">
          <div className="flex items-center justify-between px-2 py-1">
            <span className="font-semibold">Inbox</span>
            {data.unread > 0 && <button className="link text-xs" onClick={() => api.post('/api/notifications/read-all').then(load)}>Mark all read</button>}
          </div>
          <ul className="max-h-80 overflow-auto">
            {data.items.length === 0 && <li className="px-2 py-4 text-sm text-muted">All caught up</li>}
            {data.items.map((n) => (
              <li key={n.id}>
                <button onClick={() => openItem(n)} className={`w-full rounded-md px-2 py-2 text-left hover:bg-sunken ${n.read ? 'text-muted' : ''}`}>
                  <span className="block text-sm font-medium">{n.title}</span>
                  {n.body && <span className="line-clamp-2 block text-xs text-muted">{n.body}</span>}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

// Which colour zone a page belongs to: the person's own practice, hiring, or running the platform.
export function zoneFor(role, pathname) {
  if (pathname.startsWith('/admin')) return 'admin'
  if (pathname.startsWith('/recruiter')) return 'recruiter'
  if (pathname.startsWith('/account')) return role === 'admin' ? 'admin' : role === 'recruiter' ? 'recruiter' : 'candidate'
  return role === 'candidate' ? 'candidate' : 'recruiter'
}

export default function Layout() {
  const { user, logout, config } = useAuth()
  const { pathname } = useLocation()
  const [menu, setMenu] = useState(false)
  const staff = user.role !== 'candidate'
  const FLAG_FOR = { '/recruiter/calibration': 'calibration', '/recruiter/question-bank': 'jd_bank' }
  const items = (NAV[user.role] || NAV.candidate).filter(([to]) => !FLAG_FOR[to] || config?.flags?.[FLAG_FOR[to]] !== false)
  const initials = user.name.split(' ').map((w) => w[0]).join('').slice(0, 2).toUpperCase()
  const zone = zoneFor(user.role, pathname)
  const banner = zone !== 'candidate'
  return (
    <div className="relative isolate min-h-screen bg-bg" data-surface={staff ? 'recruiter' : 'candidate'} data-zone={zone}>
      <ZoneArt zone={zone} />
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:bg-surface focus:px-3 focus:py-2">Skip to content</a>
      <OfflineBanner />
      <header className={`relative isolate z-20 ${banner ? 'bg-accent pb-10 text-white' : 'border-t-4 border-accent'}`}>
        {banner && <BannerArt zone={zone} />}
        <div className={`mx-auto flex h-16 items-center gap-6 px-6 ${staff ? 'max-w-[1360px]' : 'max-w-6xl'}`}>
          <Link to="/" aria-label="SmartHire home" className="flex items-center gap-2"><Wordmark onBand={banner} />{banner && <span className="hidden text-sm opacity-75 sm:inline">{zone === 'admin' ? 'Admin' : 'Hiring'}</span>}</Link>
          <nav className="hidden flex-1 self-stretch lg:flex" aria-label="Main">
            {items.map(([to, label, Icon]) => (
              <NavLink key={to} to={to} end={to === '/recruiter' || to === '/admin'}
                className={({ isActive }) => `relative flex items-center gap-2 px-3 text-sm font-medium transition-colors duration-fast ${banner ? (isActive ? 'text-white' : 'text-white/75 hover:text-white') : (isActive ? 'text-ink' : 'text-muted hover:text-ink')}`}>
                {({ isActive }) => (
                  <>
                    <Icon size={16} weight={isActive ? 'fill' : 'regular'} aria-hidden="true" />
                    {label}
                    {isActive && <TabMark id="main-nav" className={banner ? '!bg-white' : '!bg-ink'} />}
                  </>
                )}
              </NavLink>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-2">
            {!staff && <PendingReport />}
            {user.role === 'admin' && <SetupPill />}
            {staff && config?.flags?.command_palette && <span className="hidden items-center gap-1 text-xs text-ink xl:flex" title="Command palette"><span className="kbd">{MOD}</span><span className="kbd">K</span></span>}
            <Bell />
            <div className="relative">
              <button className={`flex h-9 items-center gap-2 rounded-full pl-1 pr-3 text-sm transition-colors duration-fast ${banner ? 'hover:bg-white/10' : 'hover:bg-raised'}`} onClick={() => setMenu((m) => !m)} aria-expanded={menu} aria-haspopup="menu" aria-label={`Account menu for ${user.name}`}>
                <span className={`grid h-8 w-8 place-items-center rounded-full text-[11px] font-bold ${banner ? 'bg-white text-accent' : 'bg-ink text-accent'}`} aria-hidden="true">{initials}</span>
                <span className="hidden font-medium sm:inline">{user.name.split(' ')[0]}</span>
              </button>
              {menu && (
                <div className="pop absolute right-0 z-30 mt-2 w-60 p-2 text-ink" role="menu" onMouseLeave={() => setMenu(false)}>
                  <p className="truncate px-2 pb-2 text-xs text-faint">{user.email}</p>
                  <div className="lg:hidden">
                    {items.map(([to, label, Icon]) => <Link key={to} to={to} role="menuitem" onClick={() => setMenu(false)} className="flex items-center gap-2 rounded-sm px-2 py-2 text-sm hover:bg-raised"><Icon size={16} aria-hidden="true" />{label}</Link>)}
                  </div>
                  <Link to="/account" role="menuitem" onClick={() => setMenu(false)} className="flex items-center gap-2 rounded-sm px-2 py-2 text-sm hover:bg-raised"><UserCircle size={16} aria-hidden="true" />Account</Link>
                  <button onClick={logout} role="menuitem" className="flex w-full items-center gap-2 rounded-sm px-2 py-2 text-left text-sm hover:bg-raised"><SignOut size={16} aria-hidden="true" />Sign out</button>
                </div>
              )}
            </div>
          </div>
        </div>
      </header>
      <main id="main" className={`mx-auto px-6 ${staff ? 'max-w-[1360px] py-8' : 'max-w-6xl py-10'}`}><Suspense fallback={<SkeletonPage />}><Outlet /></Suspense></main>
      <footer className={`mx-auto flex flex-wrap items-center gap-4 px-6 py-8 text-xs text-faint ${staff ? 'max-w-[1360px]' : 'max-w-6xl'}`}>
        <span className="flex items-center gap-2"><Logo size={16} animate={false} label="" />SmartHire</span>
        <Link to="/privacy" className="hover:text-ink">Privacy</Link>
        <Link to="/terms" className="hover:text-ink">Terms</Link>
        <span className="ml-auto">People decide. Scores inform.</span>
      </footer>
      <CommandPalette enabled={config?.flags?.command_palette !== false} />
    </div>
  )
}

// Admin only: production readiness as a quiet count. The checklist opens on click; nothing is shouted.
function SetupPill() {
  const [open, setOpen] = useState(false)
  const [data, setData] = useState(null)
  const ref = useRef(null)
  useEffect(() => { api.get('/api/admin/setup').then((r) => setData(r.data)).catch(() => {}) }, [])
  useEffect(() => {
    const close = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(false) }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])
  if (!data) return null
  const done = data.items.filter((i) => i.ok).length
  return (
    <div className="relative" ref={ref}>
      <button onClick={() => setOpen((o) => !o)} aria-expanded={open} className="pill border border-white/40 text-white hover:bg-white/10" aria-label={`Setup, ${done} of ${data.items.length} complete`}>
        <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><circle cx="7" cy="7" r="5.5" fill="none" stroke="rgb(var(--surface) / 0.3)" strokeWidth="2" /><circle cx="7" cy="7" r="5.5" fill="none" stroke="rgb(var(--art-3))" strokeWidth="2" strokeDasharray={`${(done / data.items.length) * 34.6} 40`} transform="rotate(-90 7 7)" strokeLinecap="round" /></svg>
        <span>Setup {done}/{data.items.length}</span>
      </button>
      {open && (
        <div className="pop absolute right-0 z-30 mt-2 w-80 p-2 text-ink">
          <ul>{data.items.map((i) => (
            <li key={i.key} className="flex items-start gap-2 rounded-sm px-2 py-2 text-sm">
              <span className={`mt-1 h-2 w-2 shrink-0 rounded-full ${i.ok ? 'bg-art-3' : 'bg-line'}`} aria-hidden="true" />
              <span><span className={i.ok ? 'text-muted' : 'font-medium'}>{i.label}</span>{!i.ok && <span className="block font-mono text-xs text-faint">{i.fix}</span>}</span>
            </li>
          ))}</ul>
        </div>
      )}
    </div>
  )
}
