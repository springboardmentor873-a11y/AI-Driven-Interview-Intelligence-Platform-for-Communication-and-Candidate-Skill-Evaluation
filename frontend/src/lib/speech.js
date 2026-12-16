// Live transcription with the browser Web Speech API (Chrome, Edge, Safari).
// Each recognised phrase is timestamped relative to the start of the answer, so the server can place words on
// the timeline when no Whisper transcript is available (word times inside a phrase are then estimated).

const SR = typeof window !== 'undefined' ? window.SpeechRecognition || window.webkitSpeechRecognition : null
export const speechSupported = !!SR

export class SpeechCapture {
  constructor({ lang = 'en-IN', onUpdate } = {}) {
    this.lang = lang
    this.onUpdate = onUpdate
    this.active = false
    this.reset()
  }

  reset() {
    this.segments = []
    this.interim = ''
    this.phraseStart = null
    this.t0 = performance.now()
  }

  now() { return (performance.now() - this.t0) / 1000 }

  start(t0 = performance.now()) {
    this.t0 = t0
    if (!SR) return false
    this.active = true
    this.rec = new SR()
    this.rec.lang = this.lang
    this.rec.continuous = true
    this.rec.interimResults = true
    this.rec.onresult = (e) => {
      let interim = ''
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const r = e.results[i]
        if (this.phraseStart === null) this.phraseStart = Math.max(0, this.now() - 0.6)
        if (r.isFinal) {
          const text = r[0].transcript.trim()
          if (text) {
            this.segments.push({ text, t0: round(this.phraseStart), t1: round(this.now()), confidence: r[0].confidence || null })
          }
          this.phraseStart = null
        } else interim += r[0].transcript
      }
      this.interim = interim
      this.onUpdate?.(this.text())
    }
    // Chrome stops recognition after a silence; restart while the answer is open
    this.rec.onend = () => { if (this.active) { try { this.rec.start() } catch { /* already running */ } } }
    this.rec.onerror = (e) => { if (e.error === 'not-allowed' || e.error === 'service-not-allowed') this.active = false }
    try { this.rec.start() } catch { /* ignore */ }
    return true
  }

  text() { return [...this.segments.map((s) => s.text), this.interim].filter(Boolean).join(' ').replace(/\s+/g, ' ').trim() }

  stop() {
    this.active = false
    try { this.rec?.stop() } catch { /* ignore */ }
    if (this.interim.trim()) {
      this.segments.push({ text: this.interim.trim(), t0: round(this.phraseStart ?? this.now() - 1), t1: round(this.now()), confidence: null })
      this.interim = ''
    }
    return this.segments
  }
}

const round = (x) => Math.round(x * 100) / 100
const FILLER_RE = /\b(um+|uh+|uhm|erm?|hmm|basically|actually|literally|you know|i mean|kind of|sort of)\b/gi
export const countFillers = (t) => (t.match(FILLER_RE) || []).length
export const countWords = (t) => (t.trim() ? t.trim().split(/\s+/).length : 0)

export function speak(text, { lang = 'en-IN', onEnd } = {}) {
  if (typeof window === 'undefined' || !('speechSynthesis' in window)) { onEnd?.(); return }
  window.speechSynthesis.cancel()
  const u = new SpeechSynthesisUtterance(text)
  u.lang = lang
  u.onend = () => onEnd?.()
  u.onerror = () => onEnd?.()
  window.speechSynthesis.speak(u)
}
