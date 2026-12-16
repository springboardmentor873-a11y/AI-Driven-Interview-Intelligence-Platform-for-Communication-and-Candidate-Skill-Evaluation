import { ignoreKey } from '../lib/shortcuts'
import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../auth'

const ACTIONS = {
  recruiter: [
    ['Candidates: ranking', '/recruiter', 'g c'], ['Review queue: low-confidence scores', '/recruiter/review', 'g r'],
    ['Calibration', '/recruiter/calibration', 'g k'], ['Question bank from a job description', '/recruiter/question-bank', 'g b'],
    ['Interview templates', '/recruiter/templates', 'g t'], ['All sessions', '/recruiter/sessions', 'g s'], ['Live interviews', '/recruiter/live', 'g l'],
  ],
  admin: [['Platform overview', '/admin', 'g o'], ['Users', '/admin/users', 'g u'], ['Scoring and AI providers', '/admin/settings', 'g a'], ['Activity log', '/admin/activity', 'g y']],
  candidate: [['Dashboard', '/dashboard', 'g d'], ['New interview', '/interviews/new', 'g n'], ['History', '/history', 'g h'], ['Resumes', '/resumes', 'g e']],
}

export function useShortcuts() {
  const { user } = useAuth()
  return useMemo(() => {
    if (!user) return []
    const list = user.role === 'admin' ? [...ACTIONS.admin, ...ACTIONS.recruiter] : user.role === 'recruiter' ? ACTIONS.recruiter : ACTIONS.candidate
    return [...list, ['Account', '/account', null]]
  }, [user])
}

export default function CommandPalette({ enabled = true }) {
  const actions = useShortcuts()
  const nav = useNavigate()
  const [open, setOpen] = useState(false)
  const [help, setHelp] = useState(false)
  const [q, setQ] = useState('')
  const [sel, setSel] = useState(0)
  const pending = useRef(null)
  const input = useRef(null)

  useEffect(() => {
    if (!enabled) return undefined
    const onKey = (e) => {
      const typing = ['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName) || e.target.isContentEditable
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); setOpen((o) => !o); setQ(''); setSel(0); return }
      if (typing || ignoreKey(e)) return
      if (e.key === '?') { e.preventDefault(); setHelp((h) => !h); return }
      if (e.key === '/') { const s = document.querySelector('[data-search]'); if (s) { e.preventDefault(); s.focus() } return }
      if (pending.current && Date.now() - pending.current < 1200) {
        const hit = actions.find(([, , k]) => k === `g ${e.key}`)
        pending.current = null
        if (hit) { e.preventDefault(); nav(hit[1]) }
        return
      }
      if (e.key === 'g') pending.current = Date.now()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [actions, enabled, nav])

  useEffect(() => { if (open) setTimeout(() => input.current?.focus(), 0) }, [open])
  const list = actions.filter(([label]) => label.toLowerCase().includes(q.toLowerCase()))
  const go = (path) => { setOpen(false); nav(path) }

  return (
    <>
      {open && (
        <div className="fixed inset-0 z-50 flex items-start justify-center bg-ink/40 p-4 pt-24" onMouseDown={(e) => e.target === e.currentTarget && setOpen(false)}>
          <div role="dialog" aria-modal="true" aria-label="Command palette" className="pop w-full max-w-lg overflow-hidden">
            <input ref={input} className="w-full border-b border-line bg-surface px-4 py-3 outline-none" placeholder="Go to..." value={q}
              aria-label="Search commands" role="combobox" aria-expanded="true" aria-controls="palette-list"
              onChange={(e) => { setQ(e.target.value); setSel(0) }}
              onKeyDown={(e) => {
                if (e.key === 'Escape') setOpen(false)
                if (e.key === 'ArrowDown') { e.preventDefault(); setSel((s) => Math.min(list.length - 1, s + 1)) }
                if (e.key === 'ArrowUp') { e.preventDefault(); setSel((s) => Math.max(0, s - 1)) }
                if (e.key === 'Enter' && list[sel]) go(list[sel][1])
              }} />
            <ul id="palette-list" role="listbox" className="max-h-80 overflow-auto py-1">
              {list.length === 0 && <li className="px-4 py-3 text-sm text-muted">No command matches "{q}".</li>}
              {list.map(([label, path, keys], i) => (
                <li key={path} role="option" aria-selected={i === sel}>
                  <button className={`flex w-full items-center justify-between px-4 py-2 text-left text-sm ${i === sel ? 'bg-accent-soft' : ''}`} onMouseEnter={() => setSel(i)} onClick={() => go(path)}>
                    {label}{keys && <span className="kbd">{keys}</span>}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
      {help && (
        <div className="fixed inset-0 z-50 flex items-start justify-center bg-ink/40 p-4 pt-24" onMouseDown={(e) => e.target === e.currentTarget && setHelp(false)} onKeyDown={(e) => e.key === 'Escape' && setHelp(false)}>
          <div role="dialog" aria-modal="true" aria-label="Keyboard shortcuts" className="pop w-full max-w-md p-6">
            <h2 className="mb-3 text-xl">Keyboard shortcuts</h2>
            <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 text-sm">
              <dt><span className="kbd">Ctrl</span> <span className="kbd">K</span></dt><dd>Open the command palette</dd>
              <dt><span className="kbd">?</span></dt><dd>Show this list</dd>
              <dt><span className="kbd">/</span></dt><dd>Focus search on the current page</dd>
              <dt><span className="kbd">j</span> <span className="kbd">k</span></dt><dd>Move through table rows</dd>
              <dt><span className="kbd">Enter</span></dt><dd>Open the selected row</dd>
              <dt><span className="kbd">x</span></dt><dd>Select the row for comparison</dd>
              {actions.filter((a) => a[2]).map(([label, path, keys]) => <div key={path} className="contents"><dt><span className="kbd">{keys}</span></dt><dd>{label}</dd></div>)}
            </dl>
            <button className="btn-quiet mt-4" onClick={() => setHelp(false)}>Close</button>
          </div>
        </div>
      )}
    </>
  )
}
