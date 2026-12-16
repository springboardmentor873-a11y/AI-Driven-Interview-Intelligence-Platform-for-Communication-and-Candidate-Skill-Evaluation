import { useEffect, useRef } from 'react'

// One polling primitive for the whole app. Runs `fn` every `ms` while `enabled`, pauses while the tab is
// hidden (no battery or data spent on a background tab) and fires immediately when it becomes visible.
export function usePoll(fn, ms, enabled = true) {
  const fnRef = useRef(fn)
  fnRef.current = fn
  useEffect(() => {
    if (!enabled) return undefined
    let t = null
    const run = () => { if (!document.hidden) fnRef.current() }
    const start = () => { clearInterval(t); t = setInterval(run, ms) }
    const onVis = () => { if (!document.hidden) { run(); start() } else clearInterval(t) }
    run(); start()
    document.addEventListener('visibilitychange', onVis)
    return () => { clearInterval(t); document.removeEventListener('visibilitychange', onVis) }
  }, [ms, enabled])
}

export const isMac = typeof navigator !== 'undefined' && /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent)
export const MOD = isMac ? '⌘' : 'Ctrl'
