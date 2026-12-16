import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, errorText } from '../api'
import { EmptyTarget, Logo, Wordmark, celebrateHit } from '../components/Brand'
import ZoneArt from '../components/ZoneArt'
import { Alert, fmtDateTime } from '../components/ui'

// Public check for a SmartHire report: paste the verification code printed on the report or PDF, or drop
// the PDF itself. Spec-sheet presentation: mono hashes, a ruled table of checks, one plain result line.
export default function Verify() {
  const params = useParams()
  const [code, setCode] = useState(params.code || '')
  const [res, setRes] = useState(null)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  const check = async (e) => {
    e?.preventDefault()
    setErr(''); setRes(null); setBusy(true)
    try { const { data } = await api.get(`/api/verify/${encodeURIComponent(code.trim())}`); setRes(data); if (data.status === 'pass') celebrateHit() } catch (er) { setErr(errorText(er)) } finally { setBusy(false) }
  }
  // A link like /verify/SH12-3f9a0c1b2d4e checks straight away.
  useEffect(() => {
    if (!params.code) return
    api.get(`/api/verify/${encodeURIComponent(params.code)}`).then((r) => setRes(r.data)).catch((er) => setErr(errorText(er)))
  }, [params.code])
  const upload = async (file) => {
    if (!file) return
    setErr(''); setRes(null); setBusy(true)
    const fd = new FormData()
    fd.append('file', file)
    try { const { data } = await api.post('/api/verify/file', fd); setRes(data); if (data.code) setCode(data.code) } catch (er) { setErr(errorText(er)) } finally { setBusy(false) }
  }

  return (
    <div className="relative isolate min-h-screen bg-bg" data-surface="candidate" data-zone="recruiter">
      <ZoneArt zone="recruiter" />
      <header className="border-b-[1.5px] border-t-4 border-b-ink border-t-accent">
        <div className="mx-auto flex h-12 max-w-3xl items-center gap-2 px-4"><Link to="/" aria-label="SmartHire home"><Wordmark /></Link><span className="ml-auto text-xs text-faint">Report check</span></div>
      </header>
      <main className="mx-auto max-w-3xl space-y-8 px-4 py-12">
        <div>
                    <h1 className="mt-1 text-title">Is this report genuine?</h1>
          <p className="mt-4 max-w-prose text-lg text-muted">Enter the code on the report, or drop in the PDF.</p>
        </div>
        <form onSubmit={check} className="tile space-y-4 pt-6">
          <label htmlFor="code" className="label">Verification code</label>
          <div className="flex gap-3">
            <input id="code" className="field num text-lg" value={code} onChange={(e) => setCode(e.target.value)} placeholder="SH12-3f9a0c1b2d4e" spellCheck={false} autoComplete="off" />
            <button className="btn-primary px-7" disabled={busy || !code.trim()}>{busy ? 'Checking' : 'Check'}</button>
          </div>
          <label className="flex cursor-pointer items-center justify-between gap-4 pt-2 text-sm">
            <span>Or upload the PDF <span className="text-faint">(read in this request only, never stored)</span></span>
            <span className="btn-quiet btn-sm">Choose PDF</span>
            <input type="file" accept="application/pdf" className="sr-only" onChange={(e) => upload(e.target.files?.[0])} />
          </label>
        </form>
        <Alert>{err}</Alert>
        {res && (
          <section aria-live="polite" className="tile">
            <p className="flex items-center gap-4 border-b border-line px-4 py-4 text-lg">
              {res.status === 'pass' ? <Logo size={32} label="Verified" /> : <span className="w-12"><EmptyTarget miss size={36} /></span>}
              <span className="font-semibold">{res.status === 'pass' ? 'Pass' : res.status === 'unsigned' ? 'Not signed' : 'Fail'}</span>
              <span className="ml-3">{res.status === 'pass' ? `Unchanged since ${fmtDateTime(res.signed_at)}.` : res.status === 'unsigned' ? 'This report was never signed.' : 'This report does not match what was signed.'}</span>
            </p>
            <table className="table-dense w-full">
              <thead><tr><th>Check</th><th>Result</th><th>Detail</th></tr></thead>
              <tbody>{res.checks.map((c) => <tr key={c.name}><td>{c.name}</td><td className="font-mono text-xs">{c.ok ? 'pass' : 'fail'}</td><td className="text-muted">{c.detail}</td></tr>)}</tbody>
            </table>
            {res.changes?.length > 0 && (
              <div className="border-t border-line px-4 py-3">
                <p className="eyebrow">What changed</p>
                <ul className="mt-2 space-y-1 font-mono text-xs">{res.changes.map((c) => <li key={c}>{c}</li>)}</ul>
              </div>
            )}
            {res.digest && (
              <dl className="grid border-t border-line sm:grid-cols-[160px_1fr]">
                <dt className="eyebrow px-4 py-2">SHA-256 digest</dt><dd className="font-hash break-all px-4 py-2 text-xs sm:border-l sm:border-line">{res.digest}</dd>
                <dt className="eyebrow border-t border-line px-4 py-2">Signing key</dt><dd className="num border-t border-line px-4 py-2 text-xs sm:border-l">Ed25519, key id {res.key_id}</dd>
              </dl>
            )}
          </section>
        )}
        <p className="text-xs text-faint">Ed25519 signatures. Public key at <code>/api/verify/key</code></p>
      </main>
    </div>
  )
}
