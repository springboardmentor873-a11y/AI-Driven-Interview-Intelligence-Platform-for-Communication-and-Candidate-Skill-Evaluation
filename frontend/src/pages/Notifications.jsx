import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import Navbar from "../components/layout/Navbar";
import { FilterPills, Notice } from "../components/analytics/common";
import Button from "../components/ui/Button";
import client from "../api/client";
import { useApi } from "../hooks/useApi";
import { KIND_DOTS } from "../utils/notifications";
import { timeAgo } from "../utils/analytics";

const STEP = 20;
const MAX = 50;
const FILTERS = [{ value: "all", label: "All" }, { value: "unread", label: "Unread" }];

export default function Notifications() {
  const navigate = useNavigate();
  const [filter, setFilter] = useState("all");
  const [limit, setLimit] = useState(STEP);
  const [attempt, setAttempt] = useState(0);
  const [refresh, setRefresh] = useState(0);
  const [problem, setProblem] = useState("");
  const params = { limit, ...(filter === "unread" ? { unread: 1 } : {}) };
  const { loading, failed, data } = useApi("/api/notifications/", params, { attempt, refreshToken: refresh, refreshMs: 60000 });

  const act = async (request) => {
    setProblem("");
    try {
      await request();
      setRefresh((n) => n + 1);
    } catch {
      setProblem("That did not work. Check your connection and try again.");
    }
  };
  const open = async (item) => {
    if (!item.read) await act(() => client.post(`/api/notifications/${item.id}/read/`));
    if (item.link) navigate(item.link);
  };

  return (
    <div className="relative min-h-screen overflow-hidden bg-ink">
      <div className="pointer-events-none absolute left-1/2 top-0 h-[28rem] w-[60rem] -translate-x-1/2 rounded-full bg-brand-600/10 blur-3xl" />
      <Navbar />
      <main className="relative mx-auto max-w-3xl space-y-6 px-6 py-10">
        <header className="animate-fade-up">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <h1 className="text-3xl font-extrabold sm:text-4xl">Notifications</h1>
            <Link to="/notifications/settings" className="text-sm font-semibold text-brand-400 hover:text-brand-500">Email settings</Link>
          </div>
          <p className="mt-2 text-white/60">Reminders, results and alerts. Old ones are removed automatically after a few months.</p>
          <div className="mt-5 flex flex-wrap items-center gap-3">
            <FilterPills options={FILTERS} value={filter} onChange={(value) => { setFilter(value); setLimit(STEP); }} label="Show" />
            <Button variant="ghost" className="ml-auto !px-4 !py-1.5 text-sm" disabled={!data?.unread_count} onClick={() => act(() => client.post("/api/notifications/read-all/"))}>
              Mark all as read
            </Button>
          </div>
          <p role="alert" className="mt-2 text-sm text-red-300">{problem}</p>
        </header>

        {loading && <div className="h-72 animate-pulse rounded-3xl bg-white/5" aria-busy="true" aria-label="Loading notifications" />}
        {failed && (
          <Notice icon="clock" title="Could not load your notifications" note="Check your connection and try again.">
            <Button variant="solid" className="!px-5 !py-2 text-sm" onClick={() => setAttempt((a) => a + 1)}>Try again</Button>
          </Notice>
        )}
        {data && !data.results.length && (
          <Notice icon="bell" title={filter === "unread" ? "Nothing unread" : "No notifications yet"} note={filter === "unread" ? "You have read everything." : "Reminders, results and alerts will appear here."} />
        )}
        {data?.results.length > 0 && (
          <ul className="divide-y divide-white/5 rounded-3xl border border-white/10 bg-surface/80 px-2 shadow-card sm:px-4">
            {data.results.map((item) => (
              <li key={item.id} className="flex items-start gap-3 py-4">
                <span className={`mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full ${item.read ? "bg-white/15" : KIND_DOTS[item.kind] || "bg-pink-400"}`} aria-hidden="true" />
                <button type="button" onClick={() => open(item)} className="min-w-0 flex-1 text-left">
                  <span className={`block text-sm ${item.read ? "text-white/70" : "font-semibold"}`}>{item.title}</span>
                  {item.body && <span className="mt-0.5 block text-sm text-white/50">{item.body}</span>}
                  <span className="mt-1 block text-xs text-white/40">{item.kind_label} · <time dateTime={item.created_at} title={new Date(item.created_at).toLocaleString()}>{timeAgo(item.created_at)}</time>{item.read ? "" : " · unread"}</span>
                </button>
                <span className="flex shrink-0 gap-1 text-xs">
                  {!item.read && (
                    <button type="button" aria-label={`Mark "${item.title}" as read`} className="rounded-full px-2.5 py-1 text-white/60 hover:bg-white/10 hover:text-white" onClick={() => act(() => client.post(`/api/notifications/${item.id}/read/`))}>Mark read</button>
                  )}
                  <button type="button" aria-label={`Delete "${item.title}"`} className="rounded-full px-2.5 py-1 text-white/60 hover:bg-white/10 hover:text-red-300" onClick={() => act(() => client.delete(`/api/notifications/${item.id}/`))}>Delete</button>
                </span>
              </li>
            ))}
          </ul>
        )}
        {data && data.count > data.results.length && limit < MAX && (
          <div className="text-center">
            <Button variant="ghost" className="!px-5 !py-2 text-sm" onClick={() => setLimit((l) => Math.min(MAX, l + STEP))}>Show more</Button>
          </div>
        )}
        {data && data.count > MAX && limit >= MAX && <p className="text-center text-xs text-white/40">Showing your latest {MAX}.</p>}
      </main>
    </div>
  );
}
