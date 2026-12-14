import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import Icon from "../ui/Icon";
import client from "../../api/client";
import { badgeText, bellLabel, KIND_DOTS } from "../../utils/notifications";
import { timeAgo } from "../../utils/analytics";

const POLL_MS = 60000;
const SHOWN = 8;

/** The bell in the navbar: the number of unread notifications, and a short list when it is opened. */
export default function NotificationBell() {
  const navigate = useNavigate();
  const [count, setCount] = useState(0);
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState(null); // null while loading
  const [failed, setFailed] = useState(false);
  const root = useRef(null);

  const loadCount = useCallback(() => {
    client.get("/api/notifications/unread-count/").then((res) => setCount(res.data.unread_count)).catch(() => {});
  }, []);

  useEffect(() => {
    loadCount();
    const timer = setInterval(() => {
      if (document.visibilityState !== "hidden") loadCount();
    }, POLL_MS);
    return () => clearInterval(timer);
  }, [loadCount]);

  useEffect(() => {
    if (!open) return undefined;
    const onPointer = (event) => {
      if (!root.current?.contains(event.target)) setOpen(false);
    };
    const onKey = (event) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const toggle = async () => {
    const next = !open;
    setOpen(next);
    if (!next) return;
    setItems(null);
    setFailed(false);
    try {
      const { data } = await client.get("/api/notifications/", { params: { limit: SHOWN } });
      setItems(data.results);
      setCount(data.unread_count);
    } catch {
      setFailed(true);
    }
  };

  const openItem = async (item) => {
    setOpen(false);
    if (!item.read) {
      setCount((c) => Math.max(0, c - 1));
      client.post(`/api/notifications/${item.id}/read/`).catch(() => loadCount());
    }
    if (item.link) navigate(item.link);
  };

  const markAll = async () => {
    try {
      await client.post("/api/notifications/read-all/");
      setItems((list) => list && list.map((n) => ({ ...n, read: true })));
      setCount(0);
    } catch {
      loadCount();
    }
  };

  return (
    <div className="relative" ref={root}>
      <button
        type="button"
        onClick={toggle}
        aria-label={bellLabel(count)}
        aria-expanded={open}
        aria-haspopup="true"
        aria-controls="notification-panel"
        className="relative grid h-10 w-10 place-items-center rounded-full border border-white/10 bg-white/5 text-white/80 transition hover:bg-white/10 hover:text-white"
      >
        <Icon name="bell" />
        {count > 0 && (
          <span className="absolute -right-1 -top-1 grid min-w-[1.25rem] place-items-center rounded-full bg-pink-500 px-1 text-[11px] font-bold leading-5 text-white" aria-hidden="true">
            {badgeText(count)}
          </span>
        )}
      </button>

      {open && (
        <div id="notification-panel" role="region" aria-label="Notifications" className="absolute right-0 z-50 mt-2 w-[22rem] max-w-[calc(100vw-2rem)] overflow-hidden rounded-2xl border border-white/10 bg-surface shadow-card">
          <div className="flex items-center justify-between border-b border-white/10 px-4 py-3">
            <p className="text-sm font-semibold">Notifications</p>
            <button type="button" onClick={markAll} disabled={count === 0} className="text-xs font-semibold text-brand-400 hover:text-brand-500 disabled:text-white/30">
              Mark all as read
            </button>
          </div>

          <div className="max-h-[26rem] overflow-y-auto">
            {items === null && !failed && <div className="m-4 h-24 animate-pulse rounded-xl bg-white/5" aria-busy="true" aria-label="Loading notifications" />}
            {failed && <p className="px-4 py-8 text-center text-sm text-white/50">Could not load notifications.</p>}
            {items && !items.length && <p className="px-4 py-8 text-center text-sm text-white/50">You are all caught up.</p>}
            {items && items.length > 0 && (
              <ul className="divide-y divide-white/5">
                {items.map((item) => (
                  <li key={item.id}>
                    <button type="button" onClick={() => openItem(item)} className="flex w-full items-start gap-3 px-4 py-3 text-left transition hover:bg-white/5">
                      <span className={`mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full ${item.read ? "bg-white/15" : KIND_DOTS[item.kind] || "bg-pink-400"}`} aria-hidden="true" />
                      <span className="min-w-0 flex-1">
                        <span className={`block text-sm ${item.read ? "text-white/70" : "font-semibold"}`}>{item.title}</span>
                        {item.body && <span className="mt-0.5 line-clamp-2 block text-xs text-white/50">{item.body}</span>}
                        <span className="mt-1 block text-[11px] text-white/40">{timeAgo(item.created_at)}{item.read ? "" : " · unread"}</span>
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="flex items-center justify-between border-t border-white/10 px-4 py-3 text-xs font-semibold">
            <Link to="/notifications" onClick={() => setOpen(false)} className="text-brand-400 hover:text-brand-500">See all</Link>
            <Link to="/notifications/settings" onClick={() => setOpen(false)} className="text-white/60 hover:text-white">Email settings</Link>
          </div>
        </div>
      )}
    </div>
  );
}
