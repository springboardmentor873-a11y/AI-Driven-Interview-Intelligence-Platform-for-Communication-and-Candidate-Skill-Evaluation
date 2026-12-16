// Three short, quiet sounds tied to physical moments on the candidate side: record start (a soft
// mechanical click), record stop, and answer saved. Synthesised with Web Audio, so there are no files to
// load. Off by default; the candidate turns them on in the interview room. The choice is remembered.
let ctx = null
const KEY = 'sounds'

export function soundsEnabled() {
  try { return localStorage.getItem(KEY) === '1' } catch { return false }
}
export function setSoundsEnabled(on) {
  try { localStorage.setItem(KEY, on ? '1' : '0') } catch { /* storage unavailable */ }
}

function blip(t0, from, to, dur, gain) {
  const o = ctx.createOscillator()
  const g = ctx.createGain()
  o.type = 'triangle'
  o.frequency.setValueAtTime(from, t0)
  o.frequency.exponentialRampToValueAtTime(to, t0 + dur)
  g.gain.setValueAtTime(0.0001, t0)
  g.gain.exponentialRampToValueAtTime(gain, t0 + 0.004)
  g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur)
  o.connect(g).connect(ctx.destination)
  o.start(t0)
  o.stop(t0 + dur + 0.02)
}

export function playSound(kind) {
  if (!soundsEnabled() || typeof window === 'undefined') return
  try {
    ctx = ctx || new (window.AudioContext || window.webkitAudioContext)()
    if (ctx.state === 'suspended') ctx.resume()
    const t = ctx.currentTime + 0.01
    if (kind === 'start') blip(t, 2200, 700, 0.045, 0.06)
    else if (kind === 'stop') blip(t, 900, 320, 0.06, 0.05)
    else if (kind === 'saved') { blip(t, 1300, 1100, 0.05, 0.035); blip(t + 0.07, 1750, 1500, 0.07, 0.035) }
  } catch { /* audio unavailable */ }
}
