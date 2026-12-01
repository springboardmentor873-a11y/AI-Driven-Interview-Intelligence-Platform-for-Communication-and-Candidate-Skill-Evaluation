export const STATUS_STYLE = {
  scheduled: "bg-slate-100 text-slate-700",
  in_progress: "bg-amber-100 text-amber-800",
  completed: "bg-green-100 text-green-700",
  cancelled: "bg-red-100 text-red-700",
};

export const StatusChip = ({ status }) => (
  <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${STATUS_STYLE[status] || STATUS_STYLE.scheduled}`}>
    {status.replace("_", " ")}
  </span>
);

export const Chip = ({ children }) => (
  <span className="rounded-full bg-accent/10 text-accent px-2.5 py-0.5 text-xs font-medium">{children}</span>
);

export const fmtDate = (d) => (d ? new Date(d).toLocaleString([], { dateStyle: "medium", timeStyle: "short" }) : "");
export const fmtDur = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
export const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
export const label = (s) => cap(s.replace(/_/g, " "));
