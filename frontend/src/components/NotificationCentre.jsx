import { useCallback, useEffect, useRef, useState } from "react";
import {
  dismissNotification,
  fetchNotificationPreferences,
  fetchNotifications,
  fetchUnreadNotificationCount,
  markNotificationRead,
  updateNotificationPreferences,
} from "../services/api";

function formatRelativeTime(isoValue) {
  if (!isoValue) return "";
  const date = new Date(isoValue);
  if (Number.isNaN(date.getTime())) return "";
  const diffSeconds = Math.floor((Date.now() - date.getTime()) / 1000);
  if (diffSeconds < 60) return "Just now";
  const diffMinutes = Math.floor(diffSeconds / 60);
  if (diffMinutes < 60) return `${diffMinutes}m ago`;
  const diffHours = Math.floor(diffMinutes / 60);
  if (diffHours < 24) return `${diffHours}h ago`;
  const diffDays = Math.floor(diffHours / 24);
  if (diffDays < 7) return `${diffDays}d ago`;
  return date.toLocaleDateString();
}

function formatFullDate(isoValue) {
  if (!isoValue) return "";
  const date = new Date(isoValue);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString();
}

function categoryMeta(category) {
  switch (String(category || "").toUpperCase()) {
    case "ASSESSMENT":
      return { label: "Assessment", className: "notif-cat--assessment" };
    case "ALERT":
      return { label: "Alert", className: "notif-cat--alert" };
    default:
      return { label: "Interview", className: "notif-cat--interview" };
  }
}

export function useNotifications(accessToken) {
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [feedback, setFeedback] = useState("");
  const [markingAll, setMarkingAll] = useState(false);
  const [busyIds, setBusyIds] = useState({});
  const [emailRemindersEnabled, setEmailRemindersEnabled] = useState(true);
  const [savingPreferences, setSavingPreferences] = useState(false);

  const busyIdsRef = useRef({});
  const markingAllRef = useRef(false);
  const notificationsRef = useRef([]);

  useEffect(() => {
    notificationsRef.current = notifications;
  }, [notifications]);

  const refreshUnreadCount = useCallback(async () => {
    if (!accessToken) return;
    try {
      const data = await fetchUnreadNotificationCount(accessToken);
      if (data && typeof data.unread_count === "number") {
        setUnreadCount(data.unread_count);
      }
    } catch {
      // Background count refresh failure is non-blocking.
    }
  }, [accessToken]);

  const refreshNotifications = useCallback(async () => {
    if (!accessToken) return;
    setLoading(true);
    setError("");
    try {
      const [listData, countData] = await Promise.all([
        fetchNotifications(accessToken),
        fetchUnreadNotificationCount(accessToken).catch(() => null),
      ]);
      const items = Array.isArray(listData) ? listData : [];
      setNotifications(items);
      if (countData && typeof countData.unread_count === "number") {
        setUnreadCount(countData.unread_count);
      } else {
        setUnreadCount(items.filter((n) => !n.is_read).length);
      }
    } catch (err) {
      setError(err?.message || "Could not load notifications.");
    } finally {
      setLoading(false);
    }
  }, [accessToken]);

  useEffect(() => {
    if (!accessToken) {
      setNotifications([]);
      setUnreadCount(0);
      return undefined;
    }
    refreshNotifications();
    fetchNotificationPreferences(accessToken)
      .then((prefs) => {
        if (prefs && typeof prefs.email_reminders_enabled === "boolean") {
          setEmailRemindersEnabled(prefs.email_reminders_enabled);
        }
      })
      .catch(() => {});
    const timer = window.setInterval(refreshUnreadCount, 30000);
    return () => window.clearInterval(timer);
  }, [accessToken, refreshNotifications, refreshUnreadCount]);

  const handleMarkRead = useCallback(
    async (notificationId) => {
      if (!accessToken || busyIdsRef.current[notificationId]) return;
      busyIdsRef.current = { ...busyIdsRef.current, [notificationId]: true };
      setBusyIds({ ...busyIdsRef.current });
      setError("");
      setFeedback("");
      try {
        const res = await markNotificationRead(notificationId, accessToken);
        const marked = typeof res?.marked_read === "number" ? res.marked_read : 1;
        setNotifications((prev) =>
          prev.map((n) => (n.id === notificationId ? { ...n, is_read: true } : n)),
        );
        setUnreadCount((prev) => Math.max(0, prev - marked));
        setFeedback("Notification marked as read.");
      } catch (err) {
        setError(err?.message || "Could not mark notification as read.");
      } finally {
        const next = { ...busyIdsRef.current };
        delete next[notificationId];
        busyIdsRef.current = next;
        setBusyIds(next);
      }
    },
    [accessToken],
  );

  const handleMarkAllRead = useCallback(async () => {
    if (!accessToken || markingAllRef.current) return;
    markingAllRef.current = true;
    setMarkingAll(true);
    setError("");
    setFeedback("");
    try {
      await markNotificationRead(null, accessToken);
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnreadCount(0);
      setFeedback("All notifications marked as read.");
    } catch (err) {
      setError(err?.message || "Could not mark all notifications as read.");
    } finally {
      markingAllRef.current = false;
      setMarkingAll(false);
    }
  }, [accessToken]);

  const handleDismiss = useCallback(
    async (notificationId) => {
      if (!accessToken || busyIdsRef.current[notificationId]) return;
      busyIdsRef.current = { ...busyIdsRef.current, [notificationId]: true };
      setBusyIds({ ...busyIdsRef.current });
      setError("");
      setFeedback("");
      try {
        const target = notificationsRef.current.find((n) => n.id === notificationId);
        const wasUnread = Boolean(target && !target.is_read);
        await dismissNotification(notificationId, accessToken);
        setNotifications((prev) => prev.filter((n) => n.id !== notificationId));
        if (wasUnread) {
          setUnreadCount((count) => Math.max(0, count - 1));
        }
        setFeedback("Notification dismissed.");
      } catch (err) {
        setError(err?.message || "Could not dismiss notification.");
      } finally {
        const next = { ...busyIdsRef.current };
        delete next[notificationId];
        busyIdsRef.current = next;
        setBusyIds(next);
      }
    },
    [accessToken],
  );

  const handleToggleEmailReminders = useCallback(
    async (nextEnabled) => {
      if (!accessToken || savingPreferences) return;
      setSavingPreferences(true);
      setError("");
      setFeedback("");
      try {
        const res = await updateNotificationPreferences(nextEnabled, accessToken);
        const updated = Boolean(res?.email_reminders_enabled);
        setEmailRemindersEnabled(updated);
        setFeedback(
          updated
            ? "Reminder emails enabled."
            : "Reminder emails disabled. In-app notifications remain active.",
        );
      } catch (err) {
        setError(err?.message || "Could not update notification preferences.");
      } finally {
        setSavingPreferences(false);
      }
    },
    [accessToken, savingPreferences],
  );

  return {
    notifications,
    unreadCount,
    loading,
    error,
    feedback,
    markingAll,
    busyIds,
    emailRemindersEnabled,
    savingPreferences,
    refreshNotifications,
    refreshUnreadCount,
    handleMarkRead,
    handleMarkAllRead,
    handleDismiss,
    handleToggleEmailReminders,
  };
}

export function NotificationBell({
  notifications,
  unreadCount,
  loading,
  error,
  markingAll,
  busyIds,
  onOpenRefresh,
  onMarkRead,
  onMarkAllRead,
  onDismiss,
  onViewAll,
  activeNav,
}) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef(null);

  useEffect(() => {
    setOpen(false);
  }, [activeNav]);

  useEffect(() => {
    if (!open) return undefined;
    function handleOutside(event) {
      if (containerRef.current && !containerRef.current.contains(event.target)) {
        setOpen(false);
      }
    }
    function handleKey(event) {
      if (event.key === "Escape") {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handleOutside);
    document.addEventListener("keydown", handleKey);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      document.removeEventListener("keydown", handleKey);
    };
  }, [open]);

  function toggleOpen() {
    const next = !open;
    setOpen(next);
    if (next && typeof onOpenRefresh === "function") {
      onOpenRefresh();
    }
  }

  return (
    <div className="notif-bell-wrap" ref={containerRef}>
      <button
        type="button"
        className="notif-bell-btn"
        aria-label={
          unreadCount > 0
            ? `Notifications (${unreadCount} unread)`
            : "Notifications"
        }
        aria-expanded={open}
        aria-haspopup="dialog"
        onClick={toggleOpen}
      >
        <svg
          width="18"
          height="18"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          aria-hidden="true"
        >
          <path
            d="M15 17h5l-1.4-1.4A2 2 0 0118 14.2V11a6 6 0 10-12 0v3.2c0 .5-.2 1-.6 1.4L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
        {unreadCount > 0 && (
          <span className="notif-badge" aria-label={`${unreadCount} unread`}>
            {unreadCount > 99 ? "99+" : unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div
          className="notif-dropdown"
          role="dialog"
          aria-label="Recent notifications"
        >
          <div className="notif-dropdown-header">
            <strong>Notifications</strong>
            <div className="notif-dropdown-actions">
              {unreadCount > 0 && (
                <button
                  type="button"
                  className="text-button"
                  disabled={markingAll}
                  onClick={onMarkAllRead}
                >
                  {markingAll ? "Marking..." : "Mark all read"}
                </button>
              )}
              <button
                type="button"
                className="text-button"
                onClick={() => {
                  setOpen(false);
                  onViewAll();
                }}
              >
                View all
              </button>
            </div>
          </div>

          {error && (
            <p className="form-message error" role="alert" style={{ margin: "8px 12px" }}>
              {error}
            </p>
          )}

          {loading && notifications.length === 0 ? (
            <p className="muted notif-empty">Loading notifications...</p>
          ) : notifications.length === 0 ? (
            <p className="muted notif-empty">No notifications yet.</p>
          ) : (
            <ul className="notif-dropdown-list">
              {notifications.slice(0, 5).map((note) => {
                const cat = categoryMeta(note.category);
                const busy = Boolean(busyIds[note.id]);
                return (
                  <li
                    key={note.id}
                    className={`notif-dropdown-item${note.is_read ? "" : " notif-item--unread"}`}
                  >
                    <div className="notif-item-top">
                      <span className={`notif-cat ${cat.className}`}>{cat.label}</span>
                      <time
                        className="notif-time"
                        dateTime={note.created_at}
                        title={formatFullDate(note.created_at)}
                      >
                        {formatRelativeTime(note.created_at)}
                      </time>
                    </div>
                    <strong className="notif-item-title">{note.title}</strong>
                    <p className="notif-item-msg">{note.message}</p>
                    <div className="notif-item-actions">
                      {!note.is_read && (
                        <button
                          type="button"
                          className="text-button"
                          disabled={busy}
                          onClick={() => onMarkRead(note.id)}
                        >
                          Mark read
                        </button>
                      )}
                      <button
                        type="button"
                        className="text-button danger-button"
                        disabled={busy}
                        onClick={() => onDismiss(note.id)}
                      >
                        Dismiss
                      </button>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}

export function NotificationHistoryView({
  notifications,
  unreadCount,
  loading,
  error,
  feedback,
  markingAll,
  busyIds,
  emailRemindersEnabled = true,
  savingPreferences = false,
  onToggleEmailReminders,
  onRefresh,
  onMarkRead,
  onMarkAllRead,
  onDismiss,
  onBack,
}) {
  return (
    <section className="panel notif-history-panel" aria-label="Notification history">
      <div className="review-topbar">
        <button type="button" className="text-button review-back-btn" onClick={onBack}>
          ← Back to dashboard
        </button>
        <div className="session-controls">
          <button
            type="button"
            className="secondary-button"
            disabled={loading}
            onClick={onRefresh}
          >
            {loading ? "Refreshing..." : "Refresh"}
          </button>
          {unreadCount > 0 && (
            <button
              type="button"
              className="primary-button"
              disabled={markingAll}
              onClick={onMarkAllRead}
            >
              {markingAll ? "Marking..." : "Mark all read"}
            </button>
          )}
        </div>
      </div>

      <div className="panel-heading">
        <div>
          <p className="eyebrow">NOTIFICATION CENTRE</p>
          <h2>All notifications</h2>
        </div>
        <span className="source-badge">
          {unreadCount > 0 ? `${unreadCount} unread` : "All caught up"}
        </span>
      </div>

      {typeof onToggleEmailReminders === "function" && (
        <label className="checkbox-row" style={{ marginBottom: 12 }}>
          <input
            type="checkbox"
            checked={Boolean(emailRemindersEnabled)}
            disabled={savingPreferences}
            onChange={(event) => onToggleEmailReminders(event.target.checked)}
          />
          <span>Receive optional reminder emails (in-app notifications remain active)</span>
        </label>
      )}

      {feedback && (
        <p className="form-message success" role="status">
          {feedback}
        </p>
      )}
      {error && (
        <p className="form-message error" role="alert">
          {error}
        </p>
      )}

      {loading && notifications.length === 0 ? (
        <p className="muted">Loading notifications...</p>
      ) : notifications.length === 0 ? (
        <div className="empty-state">
          <p className="muted">No notifications yet. Interview, assessment, and platform updates will appear here.</p>
        </div>
      ) : (
        <>
          <ul className="notif-history-list">
            {notifications.map((note) => {
              const cat = categoryMeta(note.category);
              const busy = Boolean(busyIds[note.id]);
              return (
                <li
                  key={note.id}
                  className={`notif-history-item${note.is_read ? "" : " notif-item--unread"}`}
                >
                  <div className="notif-history-main">
                    <div className="notif-item-top">
                      <span className={`notif-cat ${cat.className}`}>{cat.label}</span>
                      <span className="source-badge">
                        {note.is_read ? "Read" : "Unread"}
                      </span>
                      <time
                        className="notif-time"
                        dateTime={note.created_at}
                        title={formatFullDate(note.created_at)}
                      >
                        {formatRelativeTime(note.created_at)} · {formatFullDate(note.created_at)}
                      </time>
                    </div>
                    <strong className="notif-item-title">{note.title}</strong>
                    <p className="notif-item-msg">{note.message}</p>
                  </div>
                  <div className="notif-history-actions">
                    {!note.is_read && (
                      <button
                        type="button"
                        className="secondary-button"
                        disabled={busy}
                        onClick={() => onMarkRead(note.id)}
                      >
                        Mark read
                      </button>
                    )}
                    <button
                      type="button"
                      className="text-button danger-button"
                      disabled={busy}
                      onClick={() => onDismiss(note.id)}
                    >
                      Dismiss
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
          {notifications.length >= 30 && (
            <p className="muted" style={{ marginTop: 12 }}>
              Showing your latest 30 notifications.
            </p>
          )}
        </>
      )}
    </section>
  );
}
