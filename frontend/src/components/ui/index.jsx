export function Button({
  variant = "primary",
  size = "md",
  isLoading = false,
  className = "",
  children,
  disabled,
  type = "button",
  ...props
}) {
  return (
    <button
      type={type}
      disabled={disabled || isLoading}
      className={`ui-btn ui-btn--${variant} ui-btn--${size} ${className}`.trim()}
      {...props}
    >
      {isLoading && <span className="ui-spinner" aria-hidden="true" />}
      {children}
    </button>
  );
}

export function FormField({ label, htmlFor, helper, error, children, className = "" }) {
  return (
    <div className={`ui-field ${className}`.trim()}>
      {label && (
        <label className="ui-label" htmlFor={htmlFor}>
          {label}
        </label>
      )}
      {children}
      {helper && !error && <span className="ui-helper">{helper}</span>}
      {error && (
        <span className="ui-field-error" role="alert">
          {error}
        </span>
      )}
    </div>
  );
}

export function Input({ className = "", ...props }) {
  return <input className={`ui-input ${className}`.trim()} {...props} />;
}

export function Select({ className = "", children, ...props }) {
  return (
    <select className={`ui-select ${className}`.trim()} {...props}>
      {children}
    </select>
  );
}

export function Textarea({ className = "", ...props }) {
  return <textarea className={`ui-textarea ${className}`.trim()} {...props} />;
}

export function ToggleSwitch({ checked, onChange, label, name, id }) {
  return (
    <label className="ui-toggle" htmlFor={id}>
      <input
        id={id}
        name={name}
        type="checkbox"
        checked={checked}
        onChange={onChange}
        className="ui-toggle-input"
      />
      <span className="ui-toggle-track" aria-hidden="true">
        <span className="ui-toggle-thumb" />
      </span>
      {label && <span className="ui-toggle-label">{label}</span>}
    </label>
  );
}

export function Badge({ variant = "neutral", dot = false, className = "", children }) {
  return (
    <span className={`ui-badge ui-badge--${variant} ${className}`.trim()}>
      {dot && <span className="ui-badge-dot" aria-hidden="true" />}
      {children}
    </span>
  );
}

export function SkillChip({ children, tone = "indigo" }) {
  return <span className={`ui-skill-chip ui-skill-chip--${tone}`}>{children}</span>;
}

export function StatCard({ icon, label, value, meta, accent = "indigo" }) {
  return (
    <article className={`ui-stat-card ui-stat-card--${accent}`}>
      <div className="ui-stat-top">
        <span className="ui-stat-label">{label}</span>
        {icon && <span className="ui-stat-icon" aria-hidden="true">{icon}</span>}
      </div>
      <strong className="ui-stat-value tabular-nums">{value}</strong>
      {meta && <span className="ui-stat-meta">{meta}</span>}
    </article>
  );
}

export function EmptyState({ icon, title, description, action }) {
  return (
    <div className="ui-empty-state">
      {icon && <div className="ui-empty-icon" aria-hidden="true">{icon}</div>}
      <h3>{title}</h3>
      {description && <p className="muted">{description}</p>}
      {action && <div className="ui-empty-action">{action}</div>}
    </div>
  );
}

export function Skeleton({ height = 20, width = "100%", className = "" }) {
  return (
    <span
      className={`ui-skeleton ${className}`.trim()}
      style={{ height, width }}
      aria-hidden="true"
    />
  );
}

export function ConfirmModal({
  open,
  title,
  message,
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  variant = "danger",
  onConfirm,
  onCancel,
}) {
  if (!open) return null;
  return (
    <div className="ui-modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="ui-modal-title">
      <div className="ui-modal">
        <h3 id="ui-modal-title">{title}</h3>
        <p className="muted">{message}</p>
        <div className="ui-modal-actions">
          <Button variant="secondary" onClick={onCancel}>
            {cancelLabel}
          </Button>
          <Button variant={variant} onClick={onConfirm}>
            {confirmLabel}
          </Button>
        </div>
      </div>
    </div>
  );
}
