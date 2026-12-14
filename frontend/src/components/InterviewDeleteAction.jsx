import { useState } from 'react'
import { errorText } from '../api/errors'

const actionClass = 'text-sm font-semibold text-paper/80 underline underline-offset-4 hover:text-paper disabled:opacity-60'

export default function InterviewDeleteAction({ onDelete }) {
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function confirm() {
    setBusy(true)
    setError('')
    try {
      await onDelete()
    } catch (err) {
      setError(err.response?.status === 503
        ? 'A recording could not be removed. Please try again.'
        : errorText(err, 'We could not delete this interview.'))
      setBusy(false)
    }
  }

  if (!confirming) {
    return (
      <button type='button' onClick={() => setConfirming(true)} className={actionClass}>
        Delete interview
      </button>
    )
  }

  return (
    <div className='basis-full space-y-2 rounded-xl border border-paper/20 bg-ink/50 p-3'>
      <p className='text-sm font-semibold'>Delete this interview?</p>
      <p className='text-xs font-normal text-paper/85'>This permanently deletes its answers, recordings, and assessment.</p>
      {error && <p role='alert' className='text-xs text-saffron'>{error}</p>}
      <div className='flex flex-wrap items-center gap-3'>
        <button type='button' className={actionClass} disabled={busy} onClick={() => { setConfirming(false); setError('') }}>
          Cancel
        </button>
        <button
          type='button'
          onClick={confirm}
          disabled={busy}
          className='rounded-full bg-clay px-3 py-1.5 text-xs font-semibold text-ink hover:bg-saffron disabled:opacity-70'
        >
          {busy ? 'Deleting...' : 'Delete permanently'}
        </button>
      </div>
    </div>
  )
}
