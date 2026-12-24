import { useState } from "react";

/**
 * Accessible SVG line chart with gridlines, hover tooltips, and legend.
 * Never fabricates data points when inputs are empty.
 */
export function TrendLineChart({
  data = [],
  valueKey = "overall_score",
  secondaryKey = null,
  primaryLabel = "Score (%)",
  secondaryLabel = "Pace",
  unit = "%",
  maxVal = 100,
  minVal = 0,
  height = 210,
  ariaLabel = "Performance trend chart",
}) {
  const [hoveredIdx, setHoveredIdx] = useState(null);

  if (!data || data.length === 0) {
    return null;
  }

  const width = 620;
  const padLeft = 40;
  const padRight = 18;
  const padTop = 18;
  const padBottom = 34;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;

  const numericValues = data
    .map((d) => Number(d[valueKey]))
    .filter((n) => Number.isFinite(n));
  const secValues = secondaryKey
    ? data.map((d) => Number(d[secondaryKey])).filter((n) => Number.isFinite(n))
    : [];

  const computedMax =
    maxVal !== null
      ? maxVal
      : Math.max(10, ...numericValues, ...secValues, 100);
  const computedMin = minVal ?? 0;
  const range = Math.max(computedMax - computedMin, 1);

  const getX = (idx) => {
    if (data.length === 1) return padLeft + plotW / 2;
    return padLeft + (idx / (data.length - 1)) * plotW;
  };
  const getY = (val) => {
    const clamped = Math.max(computedMin, Math.min(computedMax, val));
    return padTop + plotH - ((clamped - computedMin) / range) * plotH;
  };

  const primaryPoints = data
    .map((d, i) => {
      const v = d[valueKey];
      if (v === null || v === undefined || !Number.isFinite(Number(v))) return null;
      return { x: getX(i), y: getY(Number(v)), val: Number(v), idx: i, raw: d };
    })
    .filter(Boolean);

  const secondaryPoints = secondaryKey
    ? data
        .map((d, i) => {
          const v = d[secondaryKey];
          if (v === null || v === undefined || !Number.isFinite(Number(v))) return null;
          return { x: getX(i), y: getY(Number(v)), val: Number(v), idx: i, raw: d };
        })
        .filter(Boolean)
    : [];

  const buildPath = (pts) =>
    pts.map((p, idx) => `${idx === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(" ");

  const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => Math.round(computedMin + range * t));
  const hoveredPoint = hoveredIdx !== null ? primaryPoints.find((p) => p.idx === hoveredIdx) : null;

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-3 flex-wrap text-xs">
        <div className="flex items-center gap-4">
          <span className="inline-flex items-center gap-1.5 text-slate-700 font-medium">
            <span className="w-2.5 h-2.5 rounded-full bg-indigo-600 inline-block" />
            <span>{primaryLabel}</span>
          </span>
          {secondaryKey && secondaryPoints.length > 0 && (
            <span className="inline-flex items-center gap-1.5 text-slate-600 font-medium">
              <span className="w-2.5 h-2.5 rounded-full bg-emerald-600 inline-block" />
              <span>{secondaryLabel}</span>
            </span>
          )}
        </div>
        {hoveredPoint && (
          <div
            className="text-[11px] bg-slate-900 text-white px-2.5 py-1 rounded-md font-medium"
            data-testid="chart-tooltip"
          >
            {hoveredPoint.raw.label || hoveredPoint.raw.job_role || "Session"} ·{" "}
            {new Date(hoveredPoint.raw.date).toLocaleDateString()} ·{" "}
            <strong>
              {hoveredPoint.val}
              {unit}
            </strong>
          </div>
        )}
      </div>

      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="w-full h-auto overflow-visible select-none"
        role="img"
        aria-label={ariaLabel}
      >
        {/* Y-axis horizontal gridlines */}
        {ticks.map((tick) => {
          const y = getY(tick);
          return (
            <g key={tick}>
              <line
                x1={padLeft}
                x2={width - padRight}
                y1={y}
                y2={y}
                stroke="#e2e8f0"
                strokeDasharray="3 3"
              />
              <text
                x={padLeft - 8}
                y={y + 3}
                textAnchor="end"
                className="fill-slate-400 text-[10px]"
              >
                {tick}
              </text>
            </g>
          );
        })}

        {/* Primary series */}
        {primaryPoints.length >= 2 && (
          <path
            d={buildPath(primaryPoints)}
            fill="none"
            stroke="#4f46e5"
            strokeWidth="2.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        )}

        {/* Secondary series */}
        {secondaryPoints.length >= 2 && (
          <path
            d={buildPath(secondaryPoints)}
            fill="none"
            stroke="#059669"
            strokeWidth="2"
            strokeDasharray="4 3"
            strokeLinecap="round"
          />
        )}

        {/* Data points & X labels */}
        {primaryPoints.map((pt) => {
          const isHovered = hoveredIdx === pt.idx;
          const shortDate = pt.raw.date
            ? new Date(pt.raw.date).toLocaleDateString(undefined, { month: "short", day: "numeric" })
            : `#${pt.idx + 1}`;
          return (
            <g
              key={pt.idx}
              onMouseEnter={() => setHoveredIdx(pt.idx)}
              onMouseLeave={() => setHoveredIdx(null)}
              className="cursor-pointer"
            >
              <circle
                cx={pt.x}
                cy={pt.y}
                r={isHovered ? 6 : 4.2}
                fill="#4f46e5"
                stroke="#ffffff"
                strokeWidth="2"
              />
              {(data.length <= 8 || pt.idx === 0 || pt.idx === data.length - 1 || pt.idx % 2 === 0) && (
                <text
                  x={pt.x}
                  y={height - 10}
                  textAnchor="middle"
                  className="fill-slate-500 text-[10px]"
                >
                  {shortDate}
                </text>
              )}
            </g>
          );
        })}

        {secondaryPoints.map((pt) => (
          <circle
            key={`sec-${pt.idx}`}
            cx={pt.x}
            cy={pt.y}
            r={3.5}
            fill="#059669"
            stroke="#ffffff"
            strokeWidth="1.5"
          />
        ))}
      </svg>
    </div>
  );
}

/**
 * Horizontal comparison bars with explicit handling for unavailable (null) values.
 */
export function HorizontalBarList({ items = [], emptyText = "No measurements recorded yet." }) {
  if (!items || items.length === 0) {
    return <p className="text-xs text-slate-500 italic py-4">{emptyText}</p>;
  }

  return (
    <div className="space-y-3.5">
      {items.map((item) => {
        const isAvailable = item.value !== null && item.value !== undefined;
        const pct = isAvailable ? Math.max(0, Math.min(100, Number(item.value))) : 0;
        const toneColor =
          item.tone === "emerald"
            ? "bg-emerald-600"
            : item.tone === "amber"
              ? "bg-amber-500"
              : item.tone === "slate"
                ? "bg-slate-600"
                : "bg-indigo-600";

        return (
          <div key={item.key || item.label}>
            <div className="flex items-center justify-between text-xs mb-1 gap-2">
              <span className="font-semibold text-slate-800 truncate">{item.label}</span>
              <div className="flex items-center gap-2 flex-shrink-0">
                {item.meta && <span className="text-[11px] text-slate-500">{item.meta}</span>}
                <span
                  className={
                    isAvailable
                      ? "font-bold text-slate-900"
                      : "text-[11px] text-slate-500 italic font-medium"
                  }
                >
                  {isAvailable ? item.valueLabel || `${pct}%` : "Unavailable"}
                </span>
              </div>
            </div>
            <div className="h-2 w-full bg-slate-100 rounded-full overflow-hidden">
              {isAvailable && (
                <div
                  className={`h-full rounded-full transition-all duration-300 ${toneColor}`}
                  style={{ width: `${pct}%` }}
                />
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}

/**
 * Daily activity column chart for Admin platform monitoring.
 */
export function ActivityColumnChart({ data = [], ariaLabel = "Platform activity chart" }) {
  const [hoveredIdx, setHoveredIdx] = useState(null);

  if (!data || data.length === 0) {
    return null;
  }

  const maxCount = Math.max(
    1,
    ...data.flatMap((d) => [
      d.signups || 0,
      d.interviews_started || 0,
      d.interviews_completed || 0,
      d.resumes_uploaded || 0,
    ])
  );

  const width = 640;
  const height = 190;
  const padLeft = 32;
  const padRight = 14;
  const padTop = 16;
  const padBottom = 30;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;
  const groupW = plotW / data.length;
  const barW = Math.max(3, Math.min(10, (groupW - 6) / 3));

  const hovered = hoveredIdx !== null ? data[hoveredIdx] : null;

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-3 flex-wrap text-xs">
        <div className="flex items-center gap-4 flex-wrap">
          <span className="inline-flex items-center gap-1.5 text-slate-700">
            <span className="w-2.5 h-2.5 rounded-sm bg-slate-900 inline-block" />
            <span>Signups</span>
          </span>
          <span className="inline-flex items-center gap-1.5 text-slate-700">
            <span className="w-2.5 h-2.5 rounded-sm bg-indigo-600 inline-block" />
            <span>Interviews Started</span>
          </span>
          <span className="inline-flex items-center gap-1.5 text-slate-700">
            <span className="w-2.5 h-2.5 rounded-sm bg-emerald-600 inline-block" />
            <span>Interviews Completed</span>
          </span>
        </div>
        {hovered && (
          <div className="text-[11px] bg-slate-900 text-white px-2.5 py-1 rounded-md">
            {new Date(`${hovered.date}T00:00:00Z`).toLocaleDateString()} · Signups:{" "}
            <strong>{hovered.signups}</strong> · Started:{" "}
            <strong>{hovered.interviews_started}</strong> · Completed:{" "}
            <strong>{hovered.interviews_completed}</strong> · Resumes:{" "}
            <strong>{hovered.resumes_uploaded}</strong>
          </div>
        )}
      </div>

      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="w-full h-auto overflow-visible select-none"
        role="img"
        aria-label={ariaLabel}
      >
        {[0, 0.5, 1].map((t) => {
          const val = Math.round(maxCount * t);
          const y = padTop + plotH - t * plotH;
          return (
            <g key={t}>
              <line
                x1={padLeft}
                x2={width - padRight}
                y1={y}
                y2={y}
                stroke="#e2e8f0"
                strokeDasharray="3 3"
              />
              <text x={padLeft - 6} y={y + 3} textAnchor="end" className="fill-slate-400 text-[10px]">
                {val}
              </text>
            </g>
          );
        })}

        {data.map((d, i) => {
          const x0 = padLeft + i * groupW + (groupW - barW * 3 - 2) / 2;
          const hSignups = ((d.signups || 0) / maxCount) * plotH;
          const hStarted = ((d.interviews_started || 0) / maxCount) * plotH;
          const hCompleted = ((d.interviews_completed || 0) / maxCount) * plotH;
          const showLabel =
            data.length <= 10 || i === 0 || i === data.length - 1 || i % Math.ceil(data.length / 6) === 0;
          const labelStr = new Date(`${d.date}T00:00:00Z`).toLocaleDateString(undefined, {
            month: "short",
            day: "numeric",
          });

          return (
            <g
              key={d.date}
              onMouseEnter={() => setHoveredIdx(i)}
              onMouseLeave={() => setHoveredIdx(null)}
              className="cursor-pointer"
            >
              <rect
                x={x0}
                y={padTop + plotH - hSignups}
                width={barW}
                height={Math.max(hSignups, d.signups > 0 ? 2 : 0)}
                rx="1.5"
                fill="#0f172a"
              />
              <rect
                x={x0 + barW + 1}
                y={padTop + plotH - hStarted}
                width={barW}
                height={Math.max(hStarted, d.interviews_started > 0 ? 2 : 0)}
                rx="1.5"
                fill="#4f46e5"
              />
              <rect
                x={x0 + (barW + 1) * 2}
                y={padTop + plotH - hCompleted}
                width={barW}
                height={Math.max(hCompleted, d.interviews_completed > 0 ? 2 : 0)}
                rx="1.5"
                fill="#059669"
              />
              {showLabel && (
                <text
                  x={padLeft + i * groupW + groupW / 2}
                  y={height - 8}
                  textAnchor="middle"
                  className="fill-slate-500 text-[9.5px]"
                >
                  {labelStr}
                </text>
              )}
            </g>
          );
        })}
      </svg>
    </div>
  );
}
