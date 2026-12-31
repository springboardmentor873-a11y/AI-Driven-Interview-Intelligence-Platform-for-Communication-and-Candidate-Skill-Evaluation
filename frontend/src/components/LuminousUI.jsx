import { useState } from 'react';
import { motion } from 'framer-motion';
import { Sparkles, Loader2 } from 'lucide-react';

export function BrandMark({ dark = false, compact = false }) {
  return (
    <div className="inline-flex items-center gap-2.5 select-none">
      <div
        className="relative h-9 w-9 rounded-xl bg-brand-gradient flex items-center justify-center shadow-[0_6px_16px_rgba(99,91,235,0.32)] shrink-0"
      >
        <svg viewBox="0 0 24 24" className="w-5 h-5 text-white" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M12 3L4 7.5v9L12 21l8-4.5v-9L12 3z" strokeLinejoin="round" />
          <circle cx="12" cy="12" r="2.5" fill="#38BDF8" stroke="none" />
          <path d="M12 9.5V6M14.2 13.3L17.2 15M9.8 13.3L6.8 15" strokeLinecap="round" strokeOpacity="0.85" />
        </svg>
      </div>
      {!compact && (
        <div className="leading-tight">
          <span
            className={`font-display font-bold text-lg tracking-tight ${
              dark ? 'text-white' : 'text-[#20243A]'
            }`}
          >
            Interview<span className="text-[#635BEB]">AI</span>
          </span>
          <span
            className={`block text-[10px] font-medium tracking-wide uppercase ${
              dark ? 'text-[#9AA2B2]' : 'text-[#737B91]'
            }`}
          >
            SmartHire Intelligence
          </span>
        </div>
      )}
    </div>
  );
}

export function AIBadge({ children = 'AI Powered', tone = 'violet' }) {
  const tones = {
    violet: 'bg-[#F0EEFF] text-[#635BEB] border-[#DCD7FE]',
    cyan: 'bg-[#ECFAFE] text-[#0E7490] border-[#BAE6FD]',
    teal: 'bg-[#E6FAF6] text-[#128A76] border-[#A7EDE0]',
    dark: 'bg-white/10 text-[#38BDF8] border-white/15',
  };
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-semibold border ${
        tones[tone] || tones.violet
      }`}
    >
      <Sparkles className="w-3 h-3 shrink-0" />
      <span>{children}</span>
    </span>
  );
}

export function LuminousButton({
  variant = 'primary',
  loading = false,
  disabled = false,
  icon: Icon = null,
  children,
  className = '',
  ...props
}) {
  const variants = {
    primary:
      'bg-brand-gradient text-white shadow-[0_6px_18px_rgba(99,91,235,0.24)] hover:shadow-[0_10px_24px_rgba(99,91,235,0.34)] border border-transparent',
    ai:
      'bg-ai-gradient text-white shadow-[0_6px_18px_rgba(56,189,248,0.22)] hover:shadow-[0_10px_24px_rgba(99,91,235,0.32)] border border-transparent',
    secondary:
      'bg-white text-[#20243A] border border-[#E8EAF2] hover:bg-[#F7F8FC] hover:border-[#D5D9E8] shadow-xs',
    ghost:
      'bg-transparent text-[#737B91] hover:text-[#20243A] hover:bg-[#F0EEFF]/60 border border-transparent',
    danger:
      'bg-[#FFF1F3] text-[#C24554] border border-[#FBC5CC] hover:bg-[#FFE4E8]',
    dark:
      'bg-[#15172B] text-white border border-white/15 hover:bg-[#27214D]',
  };

  return (
    <motion.button
      whileHover={disabled || loading ? undefined : { y: -1 }}
      whileTap={disabled || loading ? undefined : { scale: 0.98 }}
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-xs sm:text-sm font-semibold transition-all duration-150 focus:outline-none focus:ring-2 focus:ring-[#635BEB]/35 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer ${
        variants[variant] || variants.primary
      } ${className}`}
      {...props}
    >
      {loading ? (
        <Loader2 className="w-4 h-4 animate-spin shrink-0" />
      ) : Icon ? (
        <Icon className="w-4 h-4 shrink-0" />
      ) : null}
      <span>{children}</span>
    </motion.button>
  );
}

export function PageMotion({ children, className = '' }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

export function TrendLineChart({ data = [], height = 190 }) {
  const [hoveredIdx, setHoveredIdx] = useState(null);

  if (!data || data.length === 0) {
    return (
      <div className="h-[190px] flex items-center justify-center rounded-xl bg-[#F7F8FC] border border-dashed border-[#E8EAF2] text-xs text-[#9AA2B2]">
        Complete at least one evaluated interview to unlock your trend curve.
      </div>
    );
  }

  const w = 520;
  const h = height;
  const padX = 28;
  const padY = 22;
  const plotW = w - padX * 2;
  const plotH = h - padY * 2;

  const points = data.map((d, i) => {
    const x = data.length === 1 ? padX + plotW / 2 : padX + (i / (data.length - 1)) * plotW;
    const val = Math.max(0, Math.min(100, Number(d.value || 0)));
    const y = padY + plotH - (val / 100) * plotH;
    return { ...d, x, y, val };
  });

  const polylineStr = points.map((p) => `${p.x},${p.y}`).join(' ');
  const areaStr =
    points.length > 1
      ? `${points[0].x},${padY + plotH} ${polylineStr} ${points[points.length - 1].x},${padY + plotH}`
      : '';

  return (
    <div className="relative w-full">
      <svg viewBox={`0 0 ${w} ${h}`} className="w-full h-auto overflow-visible">
        <defs>
          <linearGradient id="luminousLineGrad" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor="#635BEB" />
            <stop offset="100%" stopColor="#38BDF8" />
          </linearGradient>
          <linearGradient id="luminousAreaGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#635BEB" stopOpacity="0.22" />
            <stop offset="100%" stopColor="#635BEB" stopOpacity="0.0" />
          </linearGradient>
        </defs>

        {[0, 25, 50, 75, 100].map((tick) => {
          const y = padY + plotH - (tick / 100) * plotH;
          return (
            <g key={tick}>
              <line x1={padX} y1={y} x2={w - padX} y2={y} stroke="#E8EAF2" strokeDasharray="3 3" />
              <text x={4} y={y + 3} fontSize="10" fill="#9AA2B2" className="tabular-nums">
                {tick}
              </text>
            </g>
          );
        })}

        {areaStr && (
          <motion.polygon
            points={areaStr}
            fill="url(#luminousAreaGrad)"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.5 }}
          />
        )}

        {points.length > 1 && (
          <motion.polyline
            fill="none"
            stroke="url(#luminousLineGrad)"
            strokeWidth="3"
            strokeLinecap="round"
            strokeLinejoin="round"
            points={polylineStr}
            initial={{ pathLength: 0 }}
            animate={{ pathLength: 1 }}
            transition={{ duration: 0.7, ease: 'easeOut' }}
          />
        )}

        {points.map((p, i) => (
          <g
            key={i}
            onMouseEnter={() => setHoveredIdx(i)}
            onMouseLeave={() => setHoveredIdx(null)}
            className="cursor-pointer"
          >
            <circle
              cx={p.x}
              cy={p.y}
              r={hoveredIdx === i ? 6 : 4.5}
              fill="#FFFFFF"
              stroke="#635BEB"
              strokeWidth="2.5"
            />
            <text
              x={p.x}
              y={h - 2}
              textAnchor="middle"
              fontSize="10"
              fill="#737B91"
              className="tabular-nums"
            >
              {p.label}
            </text>
          </g>
        ))}
      </svg>

      {hoveredIdx !== null && points[hoveredIdx] && (
        <div
          className="absolute top-1 right-2 px-3 py-1.5 rounded-xl bg-[#15172B] text-white text-xs shadow-lg pointer-events-none tabular-nums"
        >
          <span className="font-semibold">{points[hoveredIdx].label}:</span>{' '}
          <span className="text-[#38BDF8] font-bold">{points[hoveredIdx].val}%</span>
          {points[hoveredIdx].sublabel ? ` (${points[hoveredIdx].sublabel})` : ''}
        </div>
      )}
    </div>
  );
}

export function ComparisonBarChart({ items = [] }) {
  const [hovered, setHovered] = useState(null);

  if (!items || items.length === 0) {
    return (
      <div className="h-[190px] flex items-center justify-center rounded-xl bg-[#F7F8FC] border border-dashed border-[#E8EAF2] text-xs text-[#9AA2B2]">
        No comparison data available yet.
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="h-44 flex items-end gap-3 px-2 pt-4 pb-1 border-b border-[#E8EAF2] bg-[#F7F8FC]/60 rounded-xl">
        {items.map((item, idx) => {
          const val = Math.max(4, Math.min(100, Number(item.value || 0)));
          const barColor =
            item.tone === 'teal'
              ? 'bg-[#20BFA5]'
              : item.tone === 'amber'
              ? 'bg-[#F5B94C]'
              : item.tone === 'violet'
              ? 'bg-[#7957E8]'
              : 'bg-brand-gradient';

          return (
            <div
              key={idx}
              onMouseEnter={() => setHovered(idx)}
              onMouseLeave={() => setHovered(null)}
              className="flex-1 h-full flex flex-col justify-end items-center gap-1.5 relative group cursor-pointer"
            >
              {hovered === idx && (
                <div className="absolute -top-2 z-10 px-2 py-1 rounded-lg bg-[#15172B] text-white text-[11px] font-semibold whitespace-nowrap shadow-md tabular-nums">
                  {item.label}: {Math.round(Number(item.value || 0))}%
                </div>
              )}
              <span className="text-[11px] font-bold text-[#20243A] tabular-nums">
                {Math.round(Number(item.value || 0))}%
              </span>
              <motion.div
                initial={{ height: 0 }}
                animate={{ height: `${Math.max(6, val * 0.78)}%` }}
                transition={{ duration: 0.45, delay: idx * 0.05 }}
                className={`w-full max-w-[44px] rounded-t-lg ${barColor} transition-opacity group-hover:opacity-90`}
              />
            </div>
          );
        })}
      </div>
      <div className="flex gap-3 px-2">
        {items.map((item, idx) => (
          <div key={idx} className="flex-1 text-center text-[11px] font-medium text-[#737B91] truncate">
            {item.label}
          </div>
        ))}
      </div>
    </div>
  );
}

export function DistributionDonutChart({ segments = [], centerLabel = '', centerValue = '' }) {
  const [hovered, setHovered] = useState(null);
  const total = segments.reduce((acc, s) => acc + Math.max(0, Number(s.value || 0)), 0);
  const radius = 52;
  const circumference = 2 * Math.PI * radius;

  if (total <= 0) {
    return (
      <div className="flex items-center justify-center h-40 text-xs text-[#9AA2B2] bg-[#F7F8FC] rounded-xl border border-dashed border-[#E8EAF2]">
        Awaiting evaluated metrics
      </div>
    );
  }

  const arcs = segments.reduce((acc, seg) => {
    const prevEnd = acc.length > 0 ? acc[acc.length - 1].end : 0;
    const val = Math.max(0, Number(seg.value || 0));
    const dash = (val / total) * circumference;
    acc.push({ seg, dash, offset: -prevEnd, end: prevEnd + dash });
    return acc;
  }, []);

  return (
    <div className="flex flex-col sm:flex-row items-center gap-5">
      <div className="relative w-36 h-36 shrink-0 flex items-center justify-center">
        <svg viewBox="0 0 132 132" className="w-full h-full -rotate-90">
          <circle cx="66" cy="66" r={radius} fill="none" stroke="#F0EEFF" strokeWidth="14" />
          {arcs.map(({ seg, dash, offset }, idx) => (
            <motion.circle
              key={idx}
              cx="66"
              cy="66"
              r={radius}
              fill="none"
              stroke={seg.color || '#635BEB'}
              strokeWidth={hovered === idx ? 17 : 14}
              strokeDasharray={`${dash} ${circumference}`}
              strokeDashoffset={offset}
              strokeLinecap="butt"
              onMouseEnter={() => setHovered(idx)}
              onMouseLeave={() => setHovered(null)}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ duration: 0.4, delay: idx * 0.08 }}
              className="cursor-pointer transition-all"
            />
          ))}
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center text-center pointer-events-none">
          <span className="text-lg font-extrabold text-[#20243A] tabular-nums">
            {hovered !== null && segments[hovered] ? segments[hovered].value : centerValue}
          </span>
          <span className="text-[10px] font-medium text-[#737B91] uppercase tracking-wider px-2 truncate max-w-[90px]">
            {hovered !== null && segments[hovered] ? segments[hovered].label : centerLabel}
          </span>
        </div>
      </div>

      <div className="flex-1 w-full space-y-2">
        {segments.map((seg, idx) => (
          <div
            key={idx}
            onMouseEnter={() => setHovered(idx)}
            onMouseLeave={() => setHovered(null)}
            className="flex items-center justify-between text-xs px-2.5 py-1.5 rounded-lg hover:bg-[#F7F8FC] transition cursor-pointer"
          >
            <div className="flex items-center gap-2">
              <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: seg.color || '#635BEB' }} />
              <span className="font-medium text-[#20243A]">{seg.label}</span>
            </div>
            <span className="font-bold text-[#737B91] tabular-nums">
              {seg.displayValue ?? `${seg.value}`}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function AnimatedNumber({ value = 0, suffix = '', decimals = 0 }) {
  const num = Number(value || 0);
  const formatted = decimals > 0 ? num.toFixed(decimals) : Math.round(num);
  return (
    <motion.span
      key={formatted}
      initial={{ opacity: 0.4, y: 4 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35 }}
      className="tabular-nums"
    >
      {formatted}
      {suffix}
    </motion.span>
  );
}

export function WorkspaceSkeleton() {
  return (
    <div className="min-h-screen bg-[#F7F8FC] flex">
      <div className="hidden lg:block w-64 bg-white border-r border-[#E8EAF2] p-5 space-y-6">
        <div className="h-9 w-40 rounded-xl luminous-shimmer" />
        <div className="space-y-2.5">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-9 rounded-xl luminous-shimmer" />
          ))}
        </div>
      </div>
      <div className="flex-1 p-6 sm:p-8 space-y-6">
        <div className="h-28 rounded-[20px] luminous-shimmer" />
        <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-36 rounded-2xl luminous-shimmer" />
          ))}
        </div>
        <div className="h-64 rounded-2xl luminous-shimmer" />
      </div>
    </div>
  );
}

/**
 * Overlaid SVG Radar / Spider Chart comparing up to 3 candidates across 4 rubric axes.
 * candidates: [{ label, color, values: [comm, conf, tech, prof] }]
 */
export function RadarComparisonChart({ candidates = [] }) {
  const axes = ['Communication', 'Confidence', 'Technical', 'Professionalism'];
  const palette = ['#635BEB', '#38BDF8', '#20BFA5'];
  const size = 240;
  const cx = size / 2;
  const cy = size / 2;
  const maxR = 82;

  const toXY = (axisIdx, valuePct) => {
    const angle = (Math.PI * 2 * axisIdx) / axes.length - Math.PI / 2;
    const r = (Math.max(0, Math.min(100, Number(valuePct || 0))) / 100) * maxR;
    return [cx + Math.cos(angle) * r, cy + Math.sin(angle) * r];
  };

  if (!candidates || candidates.length === 0) return null;

  return (
    <div className="flex flex-col sm:flex-row items-center gap-6">
      <svg viewBox={`0 0 ${size} ${size}`} className="w-56 h-56 shrink-0">
        {[25, 50, 75, 100].map((lvl) => {
          const pts = axes.map((_, i) => toXY(i, lvl).join(',')).join(' ');
          return <polygon key={lvl} points={pts} fill="none" stroke="#E8EAF2" strokeWidth="1" />;
        })}

        {axes.map((label, i) => {
          const [ex, ey] = toXY(i, 100);
          const [lx, ly] = toXY(i, 122);
          return (
            <g key={label}>
              <line x1={cx} y1={cy} x2={ex} y2={ey} stroke="#E8EAF2" strokeDasharray="3 3" />
              <text
                x={lx}
                y={ly + 3}
                textAnchor="middle"
                fontSize="10"
                fontWeight="600"
                fill="#737B91"
              >
                {label.slice(0, 5)}
              </text>
            </g>
          );
        })}

        {candidates.slice(0, 3).map((cand, idx) => {
          const color = cand.color || palette[idx % palette.length];
          const polyPts = cand.values.map((v, i) => toXY(i, v).join(',')).join(' ');
          return (
            <motion.g
              key={cand.label}
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: 0.35, delay: idx * 0.08 }}
            >
              <polygon points={polyPts} fill={color} fillOpacity="0.16" stroke={color} strokeWidth="2.2" />
              {cand.values.map((v, i) => {
                const [px, py] = toXY(i, v);
                return <circle key={i} cx={px} cy={py} r="3.2" fill={color} />;
              })}
            </motion.g>
          );
        })}
      </svg>

      <div className="flex-1 w-full grid grid-cols-1 gap-2.5">
        {candidates.slice(0, 3).map((cand, idx) => {
          const color = cand.color || palette[idx % palette.length];
          return (
            <div key={cand.label} className="bg-white p-3.5 rounded-xl border border-[#E8EAF2] text-xs space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-2 font-bold text-[#20243A]">
                  <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: color }} />
                  {cand.label}
                </span>
                <span className="font-extrabold tabular-nums" style={{ color }}>
                  {cand.overall ?? 'Pending'}
                </span>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-1.5 text-[11px] text-[#737B91] tabular-nums">
                <span>Comm: <strong className="text-[#20243A]">{Math.round(cand.values[0])}%</strong></span>
                <span>Conf: <strong className="text-[#20243A]">{Math.round(cand.values[1])}%</strong></span>
                <span>Tech: <strong className="text-[#20243A]">{Math.round(cand.values[2])}%</strong></span>
                <span>Prof: <strong className="text-[#20243A]">{Math.round(cand.values[3])}%</strong></span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
