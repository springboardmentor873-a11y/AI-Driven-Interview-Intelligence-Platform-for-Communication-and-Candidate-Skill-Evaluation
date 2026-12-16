import { useMemo } from 'react'

// Background artwork behind every page. Each zone has its own composition so the product never looks like one
// template repeated: the candidate side is warm and sunny, the hiring side is a drafting table, admin is a
// control room. Everything sits behind the content (fixed, pointer-events off, hidden from screen readers),
// and every moving piece stops when the person prefers reduced motion.

const seeded = (i, n) => ((Math.sin(i * 12.9898 + n * 78.233) * 43758.5453) % 1 + 1) % 1

function Motes({ count = 16, colors }) {
  const motes = useMemo(() => Array.from({ length: count }, (_, i) => ({
    left: `${(seeded(i, 1) * 98).toFixed(1)}%`, size: 3 + seeded(i, 2) * 7, color: colors[i % colors.length],
    dur: `${(18 + seeded(i, 3) * 22).toFixed(1)}s`, delay: `${(-seeded(i, 4) * 40).toFixed(1)}s`, dx: `${((seeded(i, 5) - 0.5) * 180).toFixed(0)}px`,
  })), [count, colors])
  // Faint, so a particle drifting behind a number never competes with it
  return motes.map((m, i) => (
    <span key={i} className="art-mote" style={{ left: m.left, width: m.size, height: m.size, background: m.color, animationDuration: m.dur, animationDelay: m.delay, '--dx': m.dx }} />
  ))
}

function Candidate() {
  return (
    <>
      <div className="art-drift absolute -right-40 -top-40 h-[30rem] w-[30rem] rounded-full bg-art-1" />
      <div className="art-spin absolute -right-64 -top-72 h-[36rem] w-[36rem] rounded-full border-2 border-dashed border-accent/25" />
      <div className="absolute right-6 top-28 h-24 w-48 rounded-t-full bg-accent/45" />
      <div className="art-drift absolute -left-48 top-[58%] h-72 w-72 bg-art-2" style={{ borderRadius: '60% 40% 55% 45%', animationDelay: '-7s' }} />
      <div className="absolute left-2 top-[82%] h-16 w-16 bg-art-3/80" style={{ borderRadius: '0 64px 0 64px' }} />
      <div className="art-dots absolute left-6 top-[36%] h-56 w-28 opacity-20" />
      <svg className="absolute inset-x-0 top-16 h-36 w-full" viewBox="0 0 1440 140" preserveAspectRatio="none">
        <path d="M0 90 C 180 20, 320 130, 520 70 S 900 10, 1100 80 S 1360 120, 1440 60" fill="none" stroke="rgb(var(--accent))" strokeOpacity="0.25" strokeWidth="2" />
        <path d="M0 112 C 220 62, 380 140, 600 96 S 980 40, 1180 104 S 1380 130, 1440 96" fill="none" stroke="rgb(var(--art-4))" strokeOpacity="0.14" strokeWidth="2" />
      </svg>
      <div className="absolute inset-0 opacity-50"><Motes colors={['rgb(var(--accent))', 'rgb(var(--art-3))', 'rgb(var(--art-4) / 0.6)', 'rgb(var(--ink) / 0.5)']} /></div>
    </>
  )
}

// Graph paper only in the side margins, so tables and charts in the content column sit on clean paper.
function Gutters() {
  return (
    <>
      <div className="art-grid absolute inset-y-0 left-0 w-[max(2rem,calc((100vw-1360px)/2))] opacity-80" />
      <div className="art-grid absolute inset-y-0 right-0 w-[max(2rem,calc((100vw-1360px)/2))] opacity-80" />
    </>
  )
}

function Recruiter() {
  // Quiet on purpose: recruiters read evidence here. Graph paper, two outlines at the edges, the colour lives in the banner.
  return (
    <>
      <Gutters />
      <div className="art-spin absolute -left-80 top-[40%] h-96 w-96 rounded-full border-2 border-dashed border-ramp-2/40" />
      <div className="absolute -bottom-40 -right-40 h-80 w-80 rounded-full border-[24px] border-art-1" />
    </>
  )
}

function Admin() {
  return (
    <>
      <Gutters />
      <div className="art-spin absolute -right-72 -top-56 h-[28rem] w-[28rem] rounded-full border-[10px] border-dotted border-art-2/10" />
      <div className="art-spin absolute -right-40 top-24 h-64 w-64 rounded-full border-2 border-dashed border-art-3/25" style={{ animationDirection: 'reverse' }} />
      <div className="absolute -bottom-32 -left-40 h-72 w-72 rounded-full border-[28px] border-art-1" />
      <div className="absolute right-3 top-[55%] flex flex-col gap-3">
        {[1.4, 2.2, 3.1, 1.8, 2.7].map((d, i) => <span key={i} className="art-blink h-2 w-2 rounded-full bg-art-3" style={{ animationDuration: `${d}s` }} />)}
      </div>
    </>
  )
}

export default function ZoneArt({ zone }) {
  return (
    <div aria-hidden="true" className="pointer-events-none fixed inset-0 -z-10 overflow-hidden">
      {zone === 'recruiter' ? <Recruiter /> : zone === 'admin' ? <Admin /> : <Candidate />}
    </div>
  )
}

// The banner behind the hiring and admin headers: an abstract composition in the zone's colours.
export function BannerArt({ zone }) {
  return (
    <div aria-hidden="true" className="pointer-events-none absolute inset-0 -z-10 overflow-hidden">
      <div className="art-dots absolute bottom-3 left-6 h-6 w-48 opacity-20 invert" />
      <div className="art-spin absolute -bottom-56 left-[40%] h-64 w-64 rounded-full border-2 border-dashed border-white/25" />
      <div className="art-slide absolute bottom-6 left-[58%] h-2 w-40 opacity-50" style={{ backgroundImage: 'repeating-linear-gradient(90deg, rgb(255 255 255 / 0.8) 0 8px, transparent 8px 16px)' }} /> {/* slop-allow: dashed bar */}
      {zone === 'admin' ? (
        <>
          <div className="absolute -right-16 -top-24 h-56 w-56 rounded-full border-[18px] border-white/10" />
          <div className="absolute bottom-4 right-[22%] h-8 w-8 rounded-full bg-art-3" />
          <div className="absolute -bottom-10 right-[8%] h-20 w-40 rounded-t-full bg-white/10" />
        </>
      ) : (
        <>
          <div className="art-bob absolute -bottom-24 right-[6%] h-44 w-44 rounded-full bg-art-2" />
          <div className="absolute bottom-3 right-[20%] h-10 w-10 rounded-full bg-art-3" />
          <div className="absolute bottom-0 left-[30%] h-0 w-0" style={{ borderLeft: '16px solid transparent', borderRight: '16px solid transparent', borderBottom: '26px solid rgb(var(--art-4))' }} />
        </>
      )}
    </div>
  )
}
