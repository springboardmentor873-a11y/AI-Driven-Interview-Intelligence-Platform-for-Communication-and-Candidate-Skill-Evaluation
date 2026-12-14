import { useState } from "react";
import { Link } from "react-router-dom";
import Navbar from "../components/layout/Navbar";
import Panel from "../components/dashboard/Panel";
import { Notice } from "../components/analytics/common";
import Button from "../components/ui/Button";
import Switch from "../components/ui/Switch";
import client from "../api/client";
import { useApi } from "../hooks/useApi";
import { fieldErrors } from "../utils/analytics";

export default function NotificationSettings() {
  const [attempt, setAttempt] = useState(0);
  const { loading, failed, data } = useApi("/api/notifications/preferences/", {}, { attempt });
  const [saved, setSaved] = useState(null); // the answer to the latest change, which replaces `data`
  const [message, setMessage] = useState({ text: "", error: false });
  const [busy, setBusy] = useState(false);
  const groups = (saved || data)?.groups;

  const change = async (body) => {
    setBusy(true);
    setMessage({ text: "", error: false });
    try {
      const response = await client.patch("/api/notifications/preferences/", body);
      setSaved(response.data);
      setMessage({ text: "Saved.", error: false });
    } catch (error) {
      const detail = fieldErrors(error.response?.data).detail;
      setMessage({ text: detail || "Could not save. Check your connection and try again.", error: true });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="relative min-h-screen overflow-hidden bg-ink">
      <div className="pointer-events-none absolute left-1/2 top-0 h-[28rem] w-[60rem] -translate-x-1/2 rounded-full bg-brand-600/10 blur-3xl" />
      <Navbar />
      <main className="relative mx-auto max-w-3xl space-y-6 px-6 py-10">
        <header className="animate-fade-up">
          <Link to="/notifications" className="text-sm font-semibold text-brand-400 hover:text-brand-500">← Notifications</Link>
          <h1 className="mt-3 text-3xl font-extrabold sm:text-4xl">Email settings</h1>
          <p className="mt-2 text-white/60">Notifications always appear in the app. These switches only decide which ones are also sent to your email.</p>
        </header>

        {loading && <div className="h-56 animate-pulse rounded-3xl bg-white/5" aria-busy="true" aria-label="Loading settings" />}
        {failed && (
          <Notice icon="clock" title="Could not load your settings" note="Check your connection and try again.">
            <Button variant="solid" className="!px-5 !py-2 text-sm" onClick={() => setAttempt((a) => a + 1)}>Try again</Button>
          </Notice>
        )}
        {groups && (
          <Panel title="Send me an email for">
            <ul className="space-y-4">
              {groups.map((group) => (
                <li key={group.key} className="flex items-start justify-between gap-4 rounded-2xl border border-white/5 bg-white/[0.03] p-4">
                  <div>
                    <p className="font-semibold" id={`group-${group.key}`}>{group.label}</p>
                    <p className="mt-1 text-sm text-white/50">{group.description}</p>
                  </div>
                  <Switch checked={group.enabled} labelledBy={`group-${group.key}`} disabled={busy} onChange={(enabled) => change({ [group.key]: enabled })} />
                </li>
              ))}
            </ul>
            <div className="mt-5 flex flex-wrap items-center gap-3">
              <Button variant="ghost" className="!px-4 !py-2 text-sm" disabled={busy || groups.every((g) => !g.enabled)} onClick={() => change(Object.fromEntries(groups.map((g) => [g.key, false])))}>
                Turn all email off
              </Button>
              <span aria-live="polite" className={`text-sm ${message.error ? "text-red-300" : "text-emerald-300"}`}>{message.text}</span>
            </div>
            <p className="mt-4 text-xs text-white/40">Every email also has a “Stop all emails” link at the bottom, and the number of emails you can get in a day is limited.</p>
          </Panel>
        )}
      </main>
    </div>
  );
}
