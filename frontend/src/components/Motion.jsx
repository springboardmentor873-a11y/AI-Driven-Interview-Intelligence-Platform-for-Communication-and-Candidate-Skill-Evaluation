import { animate, motion, useInView, useMotionValue, useReducedMotion, useSpring } from 'framer-motion'
import { forwardRef, useEffect, useRef } from 'react'

// Motion primitives. One spring for the whole product; every primitive falls back to no motion when the
// person prefers reduced motion.
export const SPRING = { type: 'spring', stiffness: 380, damping: 30 }

const container = { hidden: {}, show: { transition: { staggerChildren: 0.045, delayChildren: 0.02 } } }
const item = { hidden: { opacity: 0, y: 10 }, show: { opacity: 1, y: 0, transition: SPRING } }

// Staggered entrance for a group of tiles. Children wrap themselves in <Rise>.
export function Stagger({ as = 'div', className = '', children, ...rest }) {
  const reduce = useReducedMotion()
  const M = motion[as] || motion.div
  return <M className={className} variants={container} initial={reduce ? false : 'hidden'} animate="show" {...rest}>{children}</M>
}
export const Rise = forwardRef(function Rise({ as = 'div', className = '', children, ...rest }, ref) {
  const M = motion[as] || motion.div
  return <M ref={ref} className={className} variants={item} {...rest}>{children}</M>
})

// A block of the page. No card: it opens with a rule (the .tile class) and rises in with the stagger.
// `bare` drops the rule for blocks that sit inside artwork or a coloured shape.
export const Tile = forwardRef(function Tile({ as = 'section', className = '', rise = true, bare = false, spotlight, children, ...rest }, ref) { // eslint-disable-line no-unused-vars
  const M = rise ? (motion[as] || motion.section) : as
  const props = rise ? { variants: item } : {}
  return <M ref={ref} className={`${bare ? 'relative' : 'tile'} ${className}`} {...props} {...rest}>{children}</M>
})

// Number that counts up to its value the first time it scrolls into view.
export function Counter({ value, decimals = 0, className = '', suffix = '' }) {
  const ref = useRef(null)
  const inView = useInView(ref, { once: true, margin: '-10% 0px' })
  const reduce = useReducedMotion()
  useEffect(() => {
    const el = ref.current
    if (!el || value == null) return undefined
    const fmt = (v) => `${Number(v).toFixed(decimals)}${suffix}`
    if (reduce || !inView) { el.textContent = inView || reduce ? fmt(value) : fmt(0); return undefined }
    const c = animate(0, value, { duration: 0.9, ease: [0.16, 1, 0.3, 1], onUpdate: (v) => { el.textContent = fmt(v) } })
    return () => c.stop()
  }, [value, decimals, inView, reduce, suffix])
  if (value == null) return <span className={className}>n/a</span>
  const final = `${Number(value).toFixed(decimals)}${suffix}`
  // Screen readers get the final value once; the counting digits are hidden from them.
  return <span className={`num ${className}`}><span ref={ref} aria-hidden="true">{final}</span><span className="sr-only">{final}</span></span>
}

// Trend delta: "+12" in emerald, "-4" in muted. Never colour alone: the sign carries the meaning.
export function Delta({ value, unit = '', className = '' }) {
  if (value == null || Number.isNaN(value)) return null
  const up = value >= 0
  return <span className={`num text-xs font-semibold ${up ? 'text-good' : 'text-danger'} ${className}`}>{up ? '+' : '−'}{Math.abs(Math.round(value))}{unit}</span>
}

// The primary call to action leans gently toward the cursor (6 px at most).
export function Magnetic({ children, className = '', strength = 0.18 }) {
  const reduce = useReducedMotion()
  const x = useSpring(useMotionValue(0), { stiffness: 380, damping: 30 })
  const y = useSpring(useMotionValue(0), { stiffness: 380, damping: 30 })
  if (reduce) return <span className={`inline-flex ${className}`}>{children}</span>
  const move = (e) => {
    const r = e.currentTarget.getBoundingClientRect()
    x.set(Math.max(-6, Math.min(6, (e.clientX - r.left - r.width / 2) * strength)))
    y.set(Math.max(-6, Math.min(6, (e.clientY - r.top - r.height / 2) * strength)))
  }
  return (
    <motion.span className={`inline-flex ${className}`} style={{ x, y }} onMouseMove={move} onMouseLeave={() => { x.set(0); y.set(0) }}>
      {children}
    </motion.span>
  )
}

// Radial progress ring drawn with pathLength. Value 0-100.
export function Ring({ value, size = 120, stroke = 8, children, label, tone = 'accent' }) {
  const reduce = useReducedMotion()
  const r = (size - stroke) / 2
  const v = value == null ? 0 : Math.max(0, Math.min(100, value)) / 100
  return (
    <div className="relative inline-grid shrink-0 place-items-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="-rotate-90" role={label ? 'img' : undefined} aria-label={label} aria-hidden={label ? undefined : true}>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" className="stroke-ink/10" strokeWidth={stroke} />
        {value != null && (
          <motion.circle cx={size / 2} cy={size / 2} r={r} fill="none" strokeWidth={stroke} strokeLinecap="round"
            className={tone === 'accent' ? 'stroke-accent' : tone === 'muted' ? 'stroke-faint' : 'stroke-ink'}
            initial={reduce ? { pathLength: v } : { pathLength: 0 }} animate={{ pathLength: v }} transition={{ duration: reduce ? 0 : 1, ease: [0.16, 1, 0.3, 1], delay: 0.15 }} />
        )}
      </svg>
      <div className="absolute inset-0 grid place-items-center text-center">{children}</div>
    </div>
  )
}

// Underline that slides between tabs (shared layoutId).
export function TabMark({ id, className = '' }) {
  return <motion.span layoutId={id} transition={SPRING} className={`absolute inset-x-2 -bottom-px h-[3px] rounded-full bg-accent ${className}`} aria-hidden="true" />
}
