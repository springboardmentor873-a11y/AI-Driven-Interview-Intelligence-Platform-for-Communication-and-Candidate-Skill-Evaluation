import { useEffect } from "react";
import { Link } from "react-router-dom";

const ITEMS = {
  candidate: [
    ["/resumes", "My resumes"],
    ["/interview", "Start a mock interview"],
    ["/history", "Interview history"],
    ["/analytics", "Performance analytics"],
  ],
  recruiter: [
    ["/templates", "Interview templates"],
    ["/recruiter/analytics?tab=candidates", "Candidate reports"],
    ["/recruiter/analytics?tab=compare", "Compare candidates"],
  ],
  admin: [
    ["/admin/users", "Manage users"],
    ["/admin/analytics?tab=ai", "AI settings"],
    ["/admin/analytics", "Platform analytics"],
  ],
};

const ACCOUNT = [
  ["/notifications", "Notifications"],
  ["/notifications/settings", "Email settings"],
];

export default function SidePanel({ user, onClose, onLogout }) {
  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const links = (list) =>
    list.map(([to, label]) => (
      <Link key={to} to={to} onClick={onClose} className="block rounded-xl px-3 py-2.5 text-white/80 hover:bg-white/10 hover:text-white">
        {label}
      </Link>
    ));

  return (
    <div className="fixed inset-0 z-50">
      <div className="absolute inset-0 bg-black/50" onClick={onClose} />
      <aside role="dialog" aria-label="Side panel" className="absolute right-0 top-0 flex h-full w-72 max-w-[85vw] flex-col overflow-y-auto border-l border-white/10 bg-surface p-4">
        <div className="rounded-2xl bg-hero-glow p-4">
          <p className="truncate font-bold">{user.first_name || user.email}</p>
          <p className="text-sm capitalize text-white/80">{user.role}</p>
        </div>
        <nav className="mt-4 text-sm">{links(ITEMS[user.role] || [])}</nav>
        <div className="mt-3 border-t border-white/10 pt-3 text-sm">{links(ACCOUNT)}</div>
        <div className="mt-auto flex gap-2 pt-4">
          <button type="button" autoFocus onClick={onClose} className="flex-1 rounded-xl border border-white/15 py-2 text-sm">Close</button>
          <button type="button" onClick={onLogout} className="flex-1 rounded-xl bg-btn-brand py-2 text-sm font-semibold">Logout</button>
        </div>
      </aside>
    </div>
  );
}
