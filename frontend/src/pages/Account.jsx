import { DownloadSimple, SignOut, Trash } from '@phosphor-icons/react'
import { useNavigate } from 'react-router-dom'
import { api, errorText } from '../api'
import { useAuth } from '../auth'
import { useEffect, useState } from 'react'
import { Alert, PageHeader, Switch } from '../components/ui'
import { onShortcutsChange, setShortcuts, shortcutsOn } from '../lib/shortcuts'

export default function Account() {
  const { user, setUser, accept, logout } = useAuth()
  const nav = useNavigate()
  const [name, setName] = useState(user.name)
  const [pw, setPw] = useState({ current_password: '', new_password: '' })
  const [del, setDel] = useState({ open: false, password: '', confirm_email: '' })
  const [msg, setMsg] = useState({})
  const [keys, setKeys] = useState(shortcutsOn)
  useEffect(() => onShortcutsChange(setKeys), [])

  const saveName = async (e) => {
    e.preventDefault()
    try { setUser((await api.put('/api/auth/me', { name })).data); setMsg({ name: 'Saved' }) } catch (er) { setMsg({ nameErr: errorText(er) }) }
  }
  const savePw = async (e) => {
    e.preventDefault()
    try { accept((await api.post('/api/auth/change-password', pw)).data); setPw({ current_password: '', new_password: '' }); setMsg({ pw: 'Changed. Other devices signed out.' }) }
    catch (er) { setMsg({ pwErr: errorText(er) }) }
  }
  const exportData = async () => {
    try {
      const { data } = await api.get('/api/auth/me/export')
      const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }))
      const a = document.createElement('a'); a.href = url; a.download = `smarthire-data-${user.id}.json`; a.click()
      setTimeout(() => URL.revokeObjectURL(url), 2000)
      setMsg({ data: 'Downloaded' })
    } catch (er) { setMsg({ dataErr: errorText(er) }) }
  }
  const signOutAll = async () => {
    await api.post('/api/auth/logout-all').catch(() => {})
    logout(); nav('/login')
  }
  const deleteAccount = async (e) => {
    e.preventDefault()
    try { await api.delete('/api/auth/me', { data: { password: del.password, confirm_email: del.confirm_email } }); logout(); nav('/login') }
    catch (er) { setMsg({ delErr: errorText(er) }) }
  }

  const initials = user.name.split(' ').map((p) => p[0]).slice(0, 2).join('')
  return (
    <>
      <PageHeader title="Account" />
      <div className="grid gap-3 lg:grid-cols-[320px_1fr]">
        <aside className="tile self-start p-6">
          <span className="grid h-16 w-16 place-items-center rounded-full bg-accent-soft font-mono text-xl text-clay-ink">{initials}</span>
          <p className="mt-4 text-xl font-semibold">{user.name}</p>
          <p className="mt-1 truncate text-sm text-muted">{user.email}</p>
          <div className="mt-4 flex flex-wrap gap-2"><span className="chip capitalize">{user.role}</span>{user.auth_provider === 'google' && <span className="chip">Google</span>}</div>
        </aside>
        <div className="space-y-3">
          <form onSubmit={saveName} className="tile flex flex-wrap items-end gap-3 p-6">
            <label className="min-w-60 flex-1"><span className="label">Display name</span><input id="n" className="field" value={name} onChange={(e) => setName(e.target.value)} minLength={2} required /></label>
            <button className="btn-primary">Save</button>
            <div className="w-full empty:hidden"><Alert kind="ok">{msg.name}</Alert><Alert>{msg.nameErr}</Alert></div>
          </form>

          <section className="tile p-6">
            <h2 className="text-lg">Keyboard</h2>
            <div className="mt-4"><Switch checked={keys} onChange={(v) => { setShortcuts(v); setKeys(v) }} label="Single-key shortcuts (J K L F Space /)" /></div>
          </section>

          <form onSubmit={savePw} className="tile space-y-4 p-6">
            <h2 className="text-lg">{user.has_password ? 'Password' : 'Set a password'}</h2>
            <div className="grid gap-3 sm:grid-cols-2">
              {user.has_password && (
                <label><span className="label">Current</span><input id="cp" type="password" autoComplete="current-password" className="field" value={pw.current_password} onChange={(e) => setPw({ ...pw, current_password: e.target.value })} required /></label>
              )}
              <label><span className="label">New</span><input id="np" type="password" autoComplete="new-password" minLength={8} className="field" value={pw.new_password} onChange={(e) => setPw({ ...pw, new_password: e.target.value })} required /></label>
            </div>
            <Alert kind="ok">{msg.pw}</Alert><Alert>{msg.pwErr}</Alert>
            <button className="btn-primary">Save password</button>
          </form>

          <section className="tile p-6">
            <h2 className="text-lg">Your data</h2>
            <div className="mt-4 flex flex-wrap gap-2">
              <button className="btn-quiet" onClick={exportData}><DownloadSimple size={16} aria-hidden="true" />Download data</button>
              <button className="btn-quiet" onClick={signOutAll}><SignOut size={16} aria-hidden="true" />Sign out everywhere</button>
            </div>
            <div className="mt-3"><Alert kind="ok">{msg.data}</Alert><Alert>{msg.dataErr}</Alert></div>
          </section>

          <section className="tile border-danger/30 p-6">
            <h2 className="text-lg">Delete account</h2>
            <p className="mt-1 text-sm text-faint">Permanent. Interviews, audio and reports go too.</p>
            {!del.open ? <button className="btn-danger mt-4" onClick={() => setDel({ ...del, open: true })}><Trash size={16} aria-hidden="true" />Delete account</button> : (
              <form onSubmit={deleteAccount} className="mt-4 space-y-3">
                {!user.has_password
                  ? <label className="block"><span className="label">Type your email</span><input id="ce" className="field" value={del.confirm_email} onChange={(e) => setDel({ ...del, confirm_email: e.target.value })} required /></label>
                  : <label className="block"><span className="label">Password</span><input id="dp" type="password" className="field" value={del.password} onChange={(e) => setDel({ ...del, password: e.target.value })} required /></label>}
                <Alert>{msg.delErr}</Alert>
                <div className="flex gap-2"><button className="btn-danger">Delete permanently</button><button type="button" className="btn-quiet" onClick={() => setDel({ open: false, password: '', confirm_email: '' })}>Cancel</button></div>
              </form>
            )}
          </section>
        </div>
      </div>
    </>
  )
}
