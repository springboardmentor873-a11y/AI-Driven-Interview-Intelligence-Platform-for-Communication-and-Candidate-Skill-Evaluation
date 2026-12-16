import { ArrowRight, Check, Copy, LinkSimple, Pause, X } from '@phosphor-icons/react'
import { useCallback, useEffect, useState } from 'react'
import { api, errorText } from '../../api'
import { Tile } from '../../components/Motion'
import { REASONS } from '../../components/Receipt'
import { Alert, Modal, fmt, fmtDateTime } from '../../components/ui'

const DECISIONS = [['advance', 'Advance', ArrowRight, 'btn-primary'], ['hold', 'Hold', Pause, 'btn-quiet'], ['reject', 'Reject', X, 'btn-danger']]

// Staff tools: decision, audit trail, share links. The suggestion never acts on its own.
export default function RecruiterPanel({ data, reload }) {
  const sid = data.session.id
  const [decide, setDecide] = useState(null)
  const [note, setNote] = useState('')
  const [err, setErr] = useState('')
  const [links, setLinks] = useState([])
  const [newLink, setNewLink] = useState(null)
  const [copied, setCopied] = useState(false)
  const [busy, setBusy] = useState(false)
  const copy = async () => { try { await navigator.clipboard.writeText(newLink.url); setCopied(true); setTimeout(() => setCopied(false), 1800) } catch { setCopied(false) } }
  const loadLinks = useCallback(() => { if (data.flags?.share_links) api.get(`/api/interviews/${sid}/share`).then((r) => setLinks(r.data)).catch(() => {}) }, [sid, data.flags])
  useEffect(() => { loadLinks() }, [loadLinks])
  const submit = async (e) => {
    e.preventDefault(); setErr(''); setBusy(true)
    try { await api.post(`/api/recruiter/interviews/${sid}/decision`, { decision: decide, note, confirm: true }); setDecide(null); setNote(''); reload() } catch (er) { setErr(errorText(er)) } finally { setBusy(false) }
  }
  const share = async (days) => {
    try { const { data: d } = await api.post(`/api/interviews/${sid}/share`, { days }); setNewLink(d); loadLinks() } catch (e) { setErr(errorText(e)) }
  }
  const r = data.recommendation
  const integrity = Object.entries(data.integrity.reduce((acc, e) => ({ ...acc, [e.type]: (acc[e.type] || 0) + 1 }), {}))

  return (
    <section className="grid grid-cols-12 gap-3" aria-label="Recruiter tools">
      <Tile className="col-span-12 p-6 lg:col-span-5" rise={false}>
        <p className="eyebrow">Suggested</p>
        {r ? <p className="mt-2 text-lg font-semibold">{r.label}</p> : <p className="mt-2 text-faint">None</p>}
        {r?.detail && <p className="mt-1 text-sm text-muted">{r.detail}</p>}
        <div className="mt-5 flex flex-wrap gap-2">
          {DECISIONS.map(([k, label, I, cls]) => <button key={k} className={`${cls} btn-sm`} onClick={() => setDecide(k)}><I size={14} aria-hidden="true" />{label}</button>)}
        </div>
        {data.decisions.length > 0 && (
          <ol className="mt-5 space-y-3 border-t border-line pt-4 text-sm">
            {data.decisions.map((d, i) => (
              <li key={i} className="flex gap-3">
                <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-accent" />
                <span><span className="font-semibold capitalize">{d.decision}</span> <span className="text-faint">{d.by}, {fmtDateTime(d.at)}</span>{d.note && <span className="block text-muted">{d.note}</span>}</span>
              </li>
            ))}
          </ol>
        )}
      </Tile>

      <Tile className="col-span-12 p-6 lg:col-span-4" rise={false}>
        <p className="eyebrow">Changes</p>
        {data.overrides.length === 0 ? <p className="mt-2 text-sm text-faint">None</p> : (
          <ul className="mt-3 space-y-3 text-sm">
            {data.overrides.map((o) => (
              <li key={o.id}>
                <span className="flex items-baseline gap-2"><span className="chip num">v{o.version}</span><span className="truncate">{o.target}</span></span>
                <span className="num mt-1 block"><s className="text-faint">{o.old_value == null ? 'n/a' : Math.round(o.old_value)}</s> <ArrowRight size={10} className="inline text-faint" aria-hidden="true" /> {Math.round(o.new_value)} <span className="font-sans text-xs text-faint">{o.by}</span></span>
                <span className="block text-xs text-muted">{REASONS[o.reason_code]}{o.note ? `. ${o.note}` : ''}</span>
              </li>
            ))}
          </ul>
        )}
        <p className="eyebrow mt-6">Signals, not scored</p>
        <p className="mt-2 text-sm text-muted">{integrity.length ? integrity.map(([k, n]) => `${n} ${k.replace('_', ' ')}`).join(', ') : 'None'}</p>
        {data.deepface && <p className="mt-1 text-xs text-faint">Expressions: {Object.keys(data.deepface.dominant_expressions || {}).join(', ')}</p>}
      </Tile>

      {data.flags?.share_links && (
        <Tile className="col-span-12 p-6 lg:col-span-3" rise={false}>
          <p className="eyebrow">Share</p>
          <div className="mt-3 flex gap-2"><button className="btn-quiet btn-sm" onClick={() => share(3)}><LinkSimple size={14} aria-hidden="true" />3 days</button><button className="btn-quiet btn-sm" onClick={() => share(14)}>14 days</button></div>
          {newLink && (
            <div className="mt-3">
              <div className="flex gap-1"><input readOnly className="field num py-1 text-xs" value={newLink.url} onFocus={(e) => e.target.select()} aria-label="Share link" />
                <button type="button" className="btn-quiet btn-sm shrink-0" onClick={copy} aria-label="Copy link" aria-live="polite">{copied ? <Check size={14} className="text-accent" /> : <Copy size={14} />}</button></div>
              <p className="mt-1 text-xs text-faint">Shown once. Expires {fmtDateTime(newLink.expires_at)}</p>
            </div>
          )}
          {links.length > 0 && (
            <ul className="mt-4 space-y-2 text-xs">
              {links.map((l) => (
                <li key={l.id} className="flex items-center justify-between gap-2">
                  <span className={l.revoked ? 'text-faint line-through' : 'text-muted'}>{fmtDateTime(l.expires_at)}, <span className="num">{l.views}</span> views</span>
                  {!l.revoked && <button className="text-faint hover:text-danger" onClick={() => api.delete(`/api/interviews/${sid}/share/${l.id}`).then(loadLinks)}>Revoke</button>}
                </li>
              ))}
            </ul>
          )}
        </Tile>
      )}

      {decide && (
        <Modal title={`${decide[0].toUpperCase() + decide.slice(1)} ${data.candidate.name}`} onClose={() => setDecide(null)}>
          <form onSubmit={submit} className="space-y-4">
            <label className="block"><span className="label">{decide === 'reject' ? 'Your reason, 10+ characters' : 'Note'}</span><textarea className="field" rows={3} value={note} onChange={(e) => setNote(e.target.value)} required={decide === 'reject'} minLength={decide === 'reject' ? 10 : 0} /></label>
            <Alert>{err}</Alert>
            <div className="flex gap-2"><button className={decide === 'reject' ? 'btn-danger' : 'btn-primary'} disabled={busy}>Confirm</button><button type="button" className="btn-quiet" onClick={() => setDecide(null)}>Cancel</button></div>
          </form>
        </Modal>
      )}
    </section>
  )
}

export function OverrideModal({ sid, target, onClose, onSaved }) {
  const [v, setV] = useState(target.current != null ? Math.round(target.current) : 50)
  const [reason, setReason] = useState('')
  const [note, setNote] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const save = async (e) => {
    e.preventDefault(); setErr(''); setBusy(true)
    try {
      await api.post(`/api/recruiter/interviews/${sid}/overrides`, { answer_id: target.answer_id ?? null, target: target.target, new_value: Number(v), reason_code: reason, note })
      onSaved()
    } catch (er) { setErr(errorText(er)); setBusy(false) }
  }
  return (
    <Modal title={`Override ${target.label}`} onClose={onClose}>
      <form onSubmit={save} className="space-y-5">
        <div className="flex items-end gap-4">
          <div><span className="label">Now</span><p className="num text-3xl text-faint">{target.current == null ? 'n/a' : fmt(target.current)}</p></div>
          <ArrowRight size={20} className="mb-2 text-faint" aria-hidden="true" />
          <label className="block"><span className="label">New</span><input type="number" min={0} max={100} required className="field num w-28 text-2xl" value={v} onChange={(e) => setV(e.target.value)} /></label>
        </div>
        <fieldset><legend className="label">Reason</legend>
          <div className="grid gap-2">{Object.entries(REASONS).map(([k, l]) => (
            <label key={k} className={`flex cursor-pointer items-center gap-3 rounded-md border px-3 py-2 text-sm transition-colors ${reason === k ? 'border-accent bg-accent-soft' : 'border-line hover:border-line-strong'}`}>
              <input type="radio" name="reason" required value={k} checked={reason === k} onChange={() => setReason(k)} className="accent-[rgb(var(--accent))]" />{l}
            </label>
          ))}</div>
        </fieldset>
        <label className="block"><span className="label">Note{reason === 'other' ? '' : ', optional'}</span><textarea className="field" rows={2} value={note} onChange={(e) => setNote(e.target.value)} required={reason === 'other'} /></label>
        <Alert>{err}</Alert>
        <div className="flex gap-2"><button className="btn-primary" disabled={busy}>{busy ? 'Saving' : 'Save'}</button><button type="button" className="btn-quiet" onClick={onClose}>Cancel</button></div>
      </form>
    </Modal>
  )
}
