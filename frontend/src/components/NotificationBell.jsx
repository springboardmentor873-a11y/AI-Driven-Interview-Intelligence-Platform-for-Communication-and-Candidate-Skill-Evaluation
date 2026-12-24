import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertCircle,
  Bell,
  CalendarClock,
  Check,
  CheckCheck,
  CheckCircle2,
  Info,
  RefreshCw,
} from "lucide-react";
import { notificationApi } from "../lib/api";

function formatTimestamp(ts) {
  if (!ts) return "";
  try {
    const dt = new Date(ts);
    return dt.toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "numeric",
      minute: "2-digit",
    });
  } catch {
    return "";
  }
}

export default function NotificationBell({ isCandidate = false }) {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [emailConfigured, setEmailConfigured] = useState(true);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [busyAll, setBusyAll] = useState(false);
  const panelRef = useRef(null);
  const navigate = useNavigate();

  const fetchNotifications = async (silent = false) => {
    if (!silent) setLoading(true);
    setErrorMsg("");
    try {
      const res = await notificationApi.list({ limit: 25, offset: 0 });
      setItems(res.data?.items || []);
      setUnreadCount(res.data?.unread_count ?? 0);
      if (res.data?.email_delivery_configured !== undefined) {
        setEmailConfigured(Boolean(res.data.email_delivery_configured));
      }
    } catch (err) {
      if (!silent) {
        setErrorMsg(err?.message || "Unable to load notifications.");
      }
    } finally {
      if (!silent) setLoading(false);
    }
  };

  useEffect(() => {
    fetchNotifications(true);
    const id = window.setInterval(() => {
      fetchNotifications(true);
    }, 60000);
    return () => window.clearInterval(id);
  }, []);

  useEffect(() => {
    if (!open) return undefined;
    fetchNotifications(false);
    const handleOutside = (e) => {
      if (panelRef.current && !panelRef.current.contains(e.target)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, [open]);

  const handleMarkRead = async (notif) => {
    try {
      if (!notif.is_read) {
        await notificationApi.markRead(notif.id);
        setItems((prev) =>
          prev.map((x) => (x.id === notif.id ? { ...x, is_read: true } : x))
        );
        setUnreadCount((c) => Math.max(0, c - 1));
      }
      if (notif.link_url) {
        setOpen(false);
        navigate(notif.link_url);
      }
    } catch (err) {
      setErrorMsg(err?.message || "Failed to mark notification as read.");
    }
  };

  const handleMarkAllRead = async () => {
    setBusyAll(true);
    setErrorMsg("");
    try {
      await notificationApi.markAllRead();
      setItems((prev) => prev.map((x) => ({ ...x, is_read: true })));
      setUnreadCount(0);
    } catch (err) {
      setErrorMsg(err?.message || "Failed to mark all notifications as read.");
    } finally {
      setBusyAll(false);
    }
  };

  const getKindIcon = (kind) => {
    if (kind === "evaluation_failed" || kind === "recruiter_rejected") {
      return <AlertCircle size={15} className="text-amber-600 flex-shrink-0 mt-0.5" />;
    }
    if (kind === "interview_reminder") {
      return <CalendarClock size={15} className="text-indigo-600 flex-shrink-0 mt-0.5" />;
    }
    return <CheckCircle2 size={15} className="text-emerald-600 flex-shrink-0 mt-0.5" />;
  };

  return (
    <div className="relative" ref={panelRef}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="relative icon-btn border border-slate-200 bg-white hover:bg-slate-50"
        aria-label={`Notifications (${unreadCount} unread)`}
        title="Notifications"
      >
        <Bell size={16} className="text-slate-700" />
        {unreadCount > 0 && (
          <span
            data-testid="notification-unread-badge"
            className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-indigo-600 text-white text-[10px] font-bold flex items-center justify-center shadow-sm"
          >
            {unreadCount > 99 ? "99+" : unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div
          role="dialog"
          aria-label="Notifications panel"
          className="absolute right-0 mt-2 w-80 sm:w-96 bg-white border border-slate-200 rounded-xl shadow-lg z-40 overflow-hidden"
        >
          <div className="px-4 py-3 border-b border-slate-100 flex items-center justify-between gap-2 bg-slate-50/70">
            <div>
              <h3 className="text-xs font-bold text-slate-900">Notifications</h3>
              <p className="text-[11px] text-slate-500">
                {unreadCount > 0 ? `${unreadCount} unread update(s)` : "All caught up"}
              </p>
            </div>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => fetchNotifications(false)}
                disabled={loading}
                className="icon-btn text-slate-500 hover:text-slate-900"
                aria-label="Refresh notifications"
              >
                <RefreshCw size={13} className={loading ? "animate-spin" : ""} />
              </button>
              {unreadCount > 0 && (
                <button
                  type="button"
                  onClick={handleMarkAllRead}
                  disabled={busyAll}
                  className="text-[11px] font-semibold text-indigo-600 hover:text-indigo-800 px-2 py-1 rounded hover:bg-indigo-50 flex items-center gap-1"
                >
                  <CheckCheck size={13} />
                  <span>Mark all read</span>
                </button>
              )}
            </div>
          </div>

          {!emailConfigured && (
            <div className="px-4 py-2 bg-slate-50 border-b border-slate-100 text-[11px] text-slate-500 flex items-start gap-1.5">
              <Info size={13} className="mt-0.5 flex-shrink-0 text-slate-400" />
              <span>In-app notifications are active. External email delivery is currently disabled.</span>
            </div>
          )}

          {errorMsg && (
            <div className="px-4 py-2.5 bg-red-50 text-red-700 text-xs flex items-center justify-between">
              <span>{errorMsg}</span>
              <button
                type="button"
                onClick={() => fetchNotifications(false)}
                className="font-semibold underline ml-2"
              >
                Retry
              </button>
            </div>
          )}

          <div className="max-h-80 overflow-y-auto divide-y divide-slate-100">
            {loading && items.length === 0 ? (
              <div className="py-10 text-center text-xs text-slate-500">
                Loading notifications...
              </div>
            ) : items.length === 0 ? (
              <div className="py-10 px-6 text-center text-xs text-slate-500">
                No notifications yet. Completed assessments, practice reminders, and account updates appear here.
              </div>
            ) : (
              items.map((n) => (
                <div
                  key={n.id}
                  className={`p-3.5 text-xs transition-colors ${
                    n.is_read ? "bg-white hover:bg-slate-50" : "bg-indigo-50/40 hover:bg-indigo-50/70"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div
                      onClick={() => handleMarkRead(n)}
                      className="flex items-start gap-2.5 flex-1 cursor-pointer"
                    >
                      {getKindIcon(n.kind)}
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2">
                          <span className="font-semibold text-slate-900">{n.title}</span>
                          {!n.is_read && (
                            <span className="h-1.5 w-1.5 rounded-full bg-indigo-600 flex-shrink-0" />
                          )}
                        </div>
                        <p className="text-slate-600 mt-0.5 leading-relaxed">{n.message}</p>
                        <span className="text-[10px] text-slate-400 mt-1 block">
                          {formatTimestamp(n.created_at)}
                        </span>
                      </div>
                    </div>

                    {!n.is_read && (
                      <button
                        type="button"
                        onClick={() => handleMarkRead({ ...n, link_url: null })}
                        className="icon-btn text-slate-400 hover:text-indigo-600"
                        aria-label={`Mark ${n.title} as read`}
                        title="Mark as read"
                      >
                        <Check size={13} />
                      </button>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>

          {isCandidate && (
            <div className="px-4 py-2.5 border-t border-slate-100 bg-slate-50/80 flex items-center justify-between">
              <Link
                to="/app/reminders"
                onClick={() => setOpen(false)}
                className="text-xs font-semibold text-indigo-600 hover:text-indigo-800 flex items-center gap-1.5"
              >
                <CalendarClock size={14} />
                <span>Manage Practice Reminders</span>
              </Link>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
