// Design check (Paper): fails the build when the interface drifts towards generic patterns.
// Paper rules: no cards, no blur, no default purples, two typefaces, zone colours from tokens only, hard printed
// shadows from tokens only, patterns only where marked slop-allow.
// Scans source (src/**/*.{js,jsx,css}, index.html) and, if present, the built CSS in dist/.
// Run: npm run lint:design
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs'
import { join, relative } from 'node:path'

const ROOT = new URL('..', import.meta.url).pathname
const TOKENS = 'src/styles/tokens.css'
const MAX_RADIUS = 16
// Live capture only: record red and live glows.
const CAPTURE_FILES = new Set(['src/pages/InterviewRoom.jsx', 'src/components/RecordButton.jsx', 'src/pages/Preflight.jsx', 'src/components/Studio.jsx', 'src/index.css'])
const BANNED_WORDS = /\b(unlock|supercharge|seamless(ly)?|revolutioni[sz]e|ai-powered|powered by ai|game-?chang\w*|next-gen)\b/i
const EMOJI = /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\u{1F000}-\u{1F2FF}]/u

const violations = []
const add = (file, line, rule, text) => violations.push({ file, line, rule, text: text.trim().slice(0, 120) })

function walk(dir) {
  return readdirSync(dir).flatMap((n) => {
    const p = join(dir, n)
    return statSync(p).isDirectory() ? walk(p) : [p]
  })
}

const files = [...walk(join(ROOT, 'src')).filter((p) => /\.(jsx?|css)$/.test(p) && !/\.test\.jsx?$/.test(p)), join(ROOT, 'index.html')]

for (const abs of files) {
  const file = relative(ROOT, abs)
  const lines = readFileSync(abs, 'utf8').split('\n')
  lines.forEach((ln, i) => {
    const n = i + 1
    if (/slop-allow/.test(ln)) return
    if (/gradient\(|bg-gradient-|from-\w+-\d{2,3}\b.*to-\w+-\d{2,3}/.test(ln)) add(file, n, 'gradient', ln)
    if (/backdrop-blur|backdrop-filter|blur-(md|lg|xl|2xl|3xl)\b/.test(ln)) add(file, n, 'glass outside the .glass HUD class', ln)
    if (/\b(live-glow|rec-glow)\b|\b(text|bg|border|ring|fill|stroke)-record\b/.test(ln) && !CAPTURE_FILES.has(file)) add(file, n, 'live glow or record red outside capture', ln)
    if (/\b(indigo|violet|purple|fuchsia)-\d{2,3}\b/.test(ln)) add(file, n, 'default indigo or purple', ln)
    if (/\brounded-(2xl|3xl)\b/.test(ln) || [...ln.matchAll(/rounded-\[(\d+)px\]/g)].some((m) => +m[1] > MAX_RADIUS)) add(file, n, `radius over ${MAX_RADIUS}px`, ln)
    if (/\buppercase\b|letter-?spacing:\s*0\.[1-9]|tracking-(wider|widest)/i.test(ln) && file !== 'src/index.css') add(file, n, 'all-caps label', ln)
    if (/\bshadow-(sm|md|lg|xl|2xl|inner)\b|\bdrop-shadow\b/.test(ln)) add(file, n, 'soft shadow (use the printed tokens)', ln)
    if (/\btext-shadow\b/.test(ln) && file !== 'src/index.css' && !/var\(--accent/.test(ln)) add(file, n, 'text shadow outside the print classes', ln)
    if (/border-l-(4|8)\b|border-l-\[/.test(ln)) add(file, n, 'thick side border', ln)
    if (file !== TOKENS && /#[0-9a-fA-F]{3,8}\b/.test(ln) && !/href=|url\(#|&#/.test(ln) && file !== 'index.html') add(file, n, 'raw colour outside tokens', ln)
    if (file !== TOKENS && /\brgba?\((?!var\()/.test(ln)) add(file, n, 'raw colour outside tokens', ln)
    if (/font-family/.test(ln) && file !== TOKENS && !/var\(--font-(ui|display|mono|hash)\)/.test(ln)) add(file, n, 'font outside tokens', ln)
    if (file !== TOKENS && /\bInter\b|Instrument Sans|IBM Plex|Archivo|Plus Jakarta|JetBrains|font-serif|Georgia|Times New Roman|Space Grotesk|Poppins|Manrope/.test(ln)) add(file, n, 'disallowed font', ln)
    if (/font-(light|thin|extralight|black)\b/.test(ln)) add(file, n, 'font weight below 400 or above 800', ln)
    if (EMOJI.test(ln)) add(file, n, 'emoji', ln)
    if (BANNED_WORDS.test(ln) && !/BANNED_WORDS/.test(ln)) add(file, n, 'banned copy', ln)
    if (/sparkle|magic-wand|wand2?\b/i.test(ln)) add(file, n, 'sparkle or wand icon', ln)
  })
}

// Fonts are self-hosted: nothing may be loaded from a font CDN.
const html = readFileSync(join(ROOT, 'index.html'), 'utf8')
for (const m of html.matchAll(/family=([^&"]+)/g)) {
  const fam = decodeURIComponent(m[1]).split(':')[0].replace(/\+/g, ' ')
  add('index.html', 0, 'remote webfont (fonts are self-hosted)', fam)
}

// Built CSS: radius and shadow values that reach the browser.
const dist = join(ROOT, 'dist/assets')
if (existsSync(dist)) {
  for (const f of readdirSync(dist).filter((x) => x.endsWith('.css'))) {
    const css = readFileSync(join(dist, f), 'utf8')
    for (const m of css.matchAll(/border-radius:([^;}]+)/g)) {
      const v = m[1].trim()
      const px = [...v.matchAll(/([\d.]+)(px|rem)/g)].map(([, num, unit]) => (unit === 'rem' ? num * 16 : +num))
      if (px.some((p) => p > MAX_RADIUS && p < 9999)) add(`dist/assets/${f}`, 0, `built radius over ${MAX_RADIUS}px`, v)
    }
    // Patterns (dots, graph paper, stripes, contours, marker highlight) are fine; colour washes are not:
    // every gradient must have a hard stop (transparent, or a repeating pattern).
    const grads = [...css.matchAll(/(linear|radial|conic)-gradient\(([^;]*)/g)].filter((m) => !/transparent/.test(m[2]))
    if (grads.length) add(`dist/assets/${f}`, 0, 'soft gradient wash', grads[0][0].slice(0, 80))
    const shadows = new Set([...css.matchAll(/box-shadow:([^;}]+)/g)].map((m) => m[1].trim()).filter((v) => !/^none$|var\(--tw-ring|var\(--tw-shadow\)/.test(v)))
    // Only hard (zero-blur) printed shadows or the tokens
    const soft = [...shadows].filter((v) => !/^var\(--(shadow-float|shadow-primary|focus-ring|ring-field|glow-live|glow-rec)\)$/.test(v)).filter((v) => /\d+px \d+px [1-9]\d*px/.test(v))
    if (soft.length) add(`dist/assets/${f}`, 0, 'soft box shadow', soft.join(' | ').slice(0, 120))
  }
}

if (violations.length) {
  for (const v of violations) console.log(`${v.file}:${v.line}  [${v.rule}]  ${v.text}`)
  console.log(`\nDesign check: ${violations.length} violation(s).`)
  process.exit(1)
}
console.log('Design check: 0 violations.')
