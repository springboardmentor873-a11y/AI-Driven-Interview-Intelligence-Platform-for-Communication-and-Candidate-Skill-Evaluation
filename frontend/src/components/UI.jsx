import { AlertCircle, Loader2, RefreshCw, X } from "lucide-react";

export function Button({
  variant = "primary",
  size = "md",
  className = "",
  loading = false,
  disabled = false,
  children,
  type = "button",
  ...props
}) {
  const variantClasses = {
    primary: "btn-primary",
    brand: "btn-brand",
    secondary: "btn-secondary",
    quiet: "btn-quiet",
    danger: "btn-danger",
  };

  const sizeClasses = {
    sm: "text-xs px-3.5 py-1.5",
    md: "text-xs sm:text-[13px] px-4 py-2",
    lg: "text-sm px-5 py-2.5",
  };

  return (
    <button
      type={type}
      disabled={disabled || loading}
      className={`${variantClasses[variant] || variantClasses.primary} ${sizeClasses[size] || sizeClasses.md
        } ${className}`}
      {...props}
    >
      {loading && <Loader2 size={14} className="animate-spin flex-shrink-0" />}
      {children}
    </button>
  );
}

export function Card({ children, className = "", padding = "p-5 sm:p-6", hover = false, ...props }) {
  return (
    <div
      className={`bg-white border border-line rounded-2xl shadow-card ${padding} ${hover ? "transition-all duration-200 hover:border-line-strong hover:shadow-elevated" : ""
        } ${className}`}
      {...props}
    >
      {children}
    </div>
  );
}

export function Input({
  id,
  label,
  icon: Icon,
  error,
  helper,
  className = "",
  inputClassName = "",
  rightElement = null,
  ...props
}) {
  return (
    <div className={className}>
      {label && (
        <label htmlFor={id} className="field-label">
          {label}
        </label>
      )}
      <div
        className={`field-wrap ${error ? "border-red-300 focus-within:border-red-500 focus-within:shadow-none" : ""
          }`}
      >
        {Icon && <Icon size={16} className="text-ink-muted flex-shrink-0" />}
        <input id={id} className={inputClassName} {...props} />
        {rightElement}
      </div>
      {error && <p className="text-[11px] text-red-700 mt-1 font-medium">{error}</p>}
      {!error && helper && <p className="text-[11px] text-ink-secondary mt-1">{helper}</p>}
    </div>
  );
}

export function Select({
  id,
  label,
  options = [],
  error,
  helper,
  className = "",
  children,
  ...props
}) {
  return (
    <div className={className}>
      {label && (
        <label htmlFor={id} className="field-label">
          {label}
        </label>
      )}
      <select
        id={id}
        className={`w-full h-11 rounded-xl border bg-white px-3.5 text-xs sm:text-[13px] text-ink-primary transition-colors focus:border-ocean-mid focus:outline-none ${error ? "border-red-300" : "border-line-strong"
          }`}
        {...props}
      >
        {children ||
          options.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
      </select>
      {error && <p className="text-[11px] text-red-700 mt-1 font-medium">{error}</p>}
      {!error && helper && <p className="text-[11px] text-ink-secondary mt-1">{helper}</p>}
    </div>
  );
}

export function Tabs({ tabs = [], activeTab, onChange, className = "" }) {
  return (
    <div
      role="tablist"
      className={`inline-flex items-center gap-1 p-1 rounded-full bg-ocean-mist border border-line ${className}`}
    >
      {tabs.map((tab) => {
        const isActive = tab.id === activeTab;
        const Icon = tab.icon;
        return (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={isActive}
            onClick={() => onChange(tab.id)}
            className={`px-3.5 py-1.5 rounded-full text-xs font-semibold transition-all inline-flex items-center gap-1.5 ${isActive
              ? "bg-ocean-deep text-white shadow-subtle"
              : "text-ink-secondary hover:text-ink-primary hover:bg-white/70"
              }`}
          >
            {Icon && <Icon size={13} />}
            <span>{tab.label}</span>
            {tab.count !== undefined && (
              <span
                className={`text-[10px] px-1.5 py-0.2 rounded-full ${isActive ? "bg-white/20 text-white" : "bg-line-subtle text-ink-secondary"
                  }`}
              >
                {tab.count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}

export function PageHeading({ eyebrow, title, description, action, badge }) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-7 pb-5 border-b border-line">
      <div className="min-w-0">
        {eyebrow && <div className="eyebrow mb-1.5">{eyebrow}</div>}
        <div className="flex items-center gap-3 flex-wrap">
          <h1 className="text-2xl sm:text-[26px] font-bold tracking-tight text-ink-primary">
            {title}
          </h1>
          {badge}
        </div>
        {description && (
          <p className="text-sm text-ink-secondary mt-1.5 max-w-2xl leading-relaxed">
            {description}
          </p>
        )}
      </div>
      {action && <div className="flex items-center gap-2.5 flex-shrink-0">{action}</div>}
    </div>
  );
}

export const PageHeader = PageHeading;

export function StatCard({ label, value, helper, icon: Icon, tone = "ocean" }) {
  const tones = {
    slate: "text-ink-secondary bg-line-subtle",
    ocean: "text-ocean-mid bg-ocean-ice/60",
    green: "text-emerald-700 bg-emerald-50",
    blue: "text-ocean-mid bg-ocean-ice/60",
    purple: "text-ocean-deep bg-ocean-ice/70",
    amber: "text-amber-700 bg-amber-50",
    blush: "text-[#8C3D31] bg-blush",
  };

  return (
    <div className="stat-card">
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-bold text-ink-secondary uppercase tracking-wider">
          {label}
        </span>
        {Icon && (
          <div
            className={`h-8 w-8 rounded-xl flex items-center justify-center flex-shrink-0 ${tones[tone] || tones.ocean
              }`}
          >
            <Icon size={16} />
          </div>
        )}
      </div>
      <div className="mt-3">
        <div className="text-2xl font-bold tracking-tight text-ink-primary">
          {value}
        </div>
        {helper && (
          <p className="text-xs text-ink-secondary mt-1.5 flex items-center gap-1.5">
            {helper}
          </p>
        )}
      </div>
    </div>
  );
}

export function SectionTitle({ title, subtitle, action }) {
  return (
    <div className="flex items-center justify-between gap-4 mb-4 flex-wrap">
      <div>
        <h2 className="text-base font-bold text-ink-primary tracking-tight">
          {title}
        </h2>
        {subtitle && <p className="text-xs text-ink-secondary mt-0.5">{subtitle}</p>}
      </div>
      {action && <div>{action}</div>}
    </div>
  );
}

export function Badge({ children, variant = "slate", icon: Icon }) {
  const variants = {
    slate: "badge-slate",
    green: "badge-green",
    blue: "badge-blue",
    purple: "badge-purple",
    amber: "badge-amber",
    red: "badge-red",
    blush: "badge-blush",
  };

  return (
    <span className={`badge ${variants[variant] || variants.slate}`}>
      {Icon && <Icon size={12} />}
      {children}
    </span>
  );
}

export const Tag = ({ children, tone = "slate" }) => (
  <Badge variant={tone === "purple" ? "purple" : tone}>{children}</Badge>
);

export function ProgressBar({ value = 0, max = 100, label, helper, tone = "ocean" }) {
  const percent = Math.min(100, Math.max(0, Math.round((value / max) * 100)));
  const fillClass =
    tone === "emerald"
      ? "bg-emerald-600"
      : tone === "amber"
        ? "bg-amber-500"
        : tone === "deep"
          ? "bg-ocean-deep"
          : "bg-ocean-mid";

  return (
    <div>
      {(label || helper) && (
        <div className="flex items-center justify-between text-xs mb-1.5 gap-2">
          {label && <span className="font-semibold text-ink-primary">{label}</span>}
          {helper && <span className="text-ink-secondary">{helper}</span>}
        </div>
      )}
      <div className="h-2 w-full bg-line-subtle rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-300 ${fillClass}`}
          style={{ width: `${percent}%` }}
        />
      </div>
    </div>
  );
}

export const Progress = ({ value = 0 }) => <ProgressBar value={value} />;

export function EmptyState({ icon: Icon, title, description, action }) {
  return (
    <div className="empty-state">
      {Icon && (
        <div className="empty-state-icon">
          <Icon size={22} />
        </div>
      )}
      <h3 className="text-sm font-bold text-ink-primary tracking-tight mb-1">
        {title}
      </h3>
      {description && (
        <p className="text-xs text-ink-secondary max-w-sm leading-relaxed mb-4">
          {description}
        </p>
      )}
      {action}
    </div>
  );
}

export function ErrorState({
  title = "Unable to load data",
  message = "Something went wrong while fetching this view. Please try again.",
  onRetry = null,
}) {
  return (
    <div
      role="alert"
      className="panel border-red-200 bg-red-50/70 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
    >
      <div className="flex items-start gap-3">
        <div className="h-9 w-9 rounded-xl bg-red-100 text-red-700 flex items-center justify-center flex-shrink-0">
          <AlertCircle size={18} />
        </div>
        <div>
          <h3 className="text-sm font-bold text-red-900">{title}</h3>
          <p className="text-xs text-red-800 mt-0.5 leading-relaxed">{message}</p>
        </div>
      </div>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          <RefreshCw size={13} />
          <span>Retry</span>
        </Button>
      )}
    </div>
  );
}

export function Skeleton({ className = "h-4 w-full" }) {
  return <div className={`animate-pulse rounded-xl bg-line-subtle ${className}`} aria-hidden="true" />;
}

export function Table({ columns = [], data = [], keyField = "id", emptyMessage = "No records found." }) {
  if (!data || data.length === 0) {
    return (
      <div className="panel text-center py-8 text-xs text-ink-secondary">
        {emptyMessage}
      </div>
    );
  }

  return (
    <div className="data-table-container">
      <table className="data-table">
        <thead>
          <tr>
            {columns.map((col) => (
              <th key={col.key} className={col.headerClassName || ""}>
                {col.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.map((row, idx) => (
            <tr key={row[keyField] ?? idx}>
              {columns.map((col) => (
                <td key={col.key} className={col.cellClassName || ""}>
                  {col.render ? col.render(row) : row[col.key]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Modal({
  isOpen,
  open,
  onClose,
  title,
  description,
  children,
  maxWidth = "max-w-md",
}) {
  const show = isOpen ?? open;
  if (!show) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-ocean-deep/35 backdrop-blur-sm">
      <div className="fixed inset-0" onClick={onClose} aria-hidden="true" />
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className={`relative bg-white rounded-2xl shadow-modal border border-line w-full ${maxWidth} p-6 z-10 max-h-[90vh] flex flex-col`}
      >
        <div className="flex items-start justify-between mb-4 flex-shrink-0 gap-3">
          <div>
            <h3 className="text-lg font-bold text-ink-primary tracking-tight">
              {title}
            </h3>
            {description && (
              <p className="text-xs text-ink-secondary mt-1 leading-relaxed">
                {description}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="icon-btn -mr-2 -mt-2 text-ink-muted hover:text-ink-primary"
          >
            <X size={18} />
          </button>
        </div>
        <div className="overflow-y-auto flex-1 pr-1">{children}</div>
      </div>
    </div>
  );
}

export function GoogleButton({ onClick, loading, label = "Continue with Google" }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={loading}
      className="btn-google"
    >
      {loading ? (
        <Loader2 className="animate-spin text-ink-secondary" size={16} />
      ) : (
        <svg className="w-4 h-4 flex-shrink-0" viewBox="0 0 24 24" aria-hidden="true">
          <path
            fill="#4285F4"
            d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
          />
          <path
            fill="#34A853"
            d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
          />
          <path
            fill="#FBBC05"
            d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.06H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.94l2.85-2.22.81-.63z"
          />
          <path
            fill="#EA4335"
            d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.06l3.66 2.84c.87-2.6 3.3-4.52 6.16-4.52z"
          />
        </svg>
      )}
      <span>{label}</span>
    </button>
  );
}
