import { useState } from "react";
import Panel from "../dashboard/Panel";
import { Metric, Notice, Skeleton } from "../analytics/common";
import Button from "../ui/Button";
import client from "../../api/client";
import { useApi } from "../../hooks/useApi";
import { emailProblemHelp } from "../../utils/notifications";
import { timeAgo } from "../../utils/analytics";

const STEPS = [
  "Use a Gmail account for the platform and turn on 2-Step Verification for it (Google Account, Security).",
  "In the same Security page, open App passwords and create one called SmartHire. Google shows a 16-letter password once.",
  "In backend/.env (never in the code, never in chat) set EMAIL_HOST_USER to the Gmail address and EMAIL_HOST_PASSWORD to the App Password, without spaces. Set FRONTEND_URL and PUBLIC_API_URL to the real addresses of the app and the API.",
  "Restart the backend and the notification scheduler, then press Send test email below.",
];

export default function EmailTab({ attempt, onRetry }) {
  const [refresh, setRefresh] = useState(0);
  const { loading, failed, data } = useApi("/api/admin/settings/email/", {}, { attempt, refreshToken: refresh, refreshMs: 30000 });
  const [test, setTest] = useState(null);

  const runTest = async () => {
    setTest({ running: true });
    try {
      const { data: result } = await client.post("/api/admin/settings/email/test/");
      setTest({ result });
      setRefresh((n) => n + 1);
    } catch (error) {
      setTest({ problem: error.response?.status === 429 ? "That is enough tests for now. Try again in an hour." : "Could not run the test. Try again." });
    }
  };

  if (loading) return <Skeleton />;
  if (failed) {
    return (
      <Notice icon="clock" title="Could not load the email status" note="Check your connection and try again.">
        <Button variant="solid" className="!px-5 !py-2 text-sm" onClick={onRetry}>Try again</Button>
      </Notice>
    );
  }

  const { stats } = data;
  return (
    <div className="space-y-6">
      <Panel title="Email setup" delay={40}>
        {data.configured ? (
          <p className="flex items-center gap-2 text-sm"><span className="h-2.5 w-2.5 rounded-full bg-emerald-400" />Sending through {data.host}:{data.port}{data.uses_tls ? " with TLS" : ""} as {data.account}.</p>
        ) : (
          <p className="rounded-2xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-200" role="status">
            Email is not set up, so emails are only printed in the server log and nobody receives them. Notifications still appear in the app.
          </p>
        )}
        <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
          <div><dt className="text-xs text-white/40">Emails come from</dt><dd className="mt-0.5">{data.from_address}</dd></div>
          <div><dt className="text-xs text-white/40">Links in emails open</dt><dd className="mt-0.5">{data.app_url}</dd></div>
          <div><dt className="text-xs text-white/40">Most emails one person can get a day</dt><dd className="mt-0.5">{data.daily_limit_per_person}</dd></div>
        </dl>
        <div className="mt-5 flex flex-wrap items-center gap-3">
          <Button variant="solid" className="!px-6 !py-2.5 text-sm" disabled={test?.running} onClick={runTest}>{test?.running ? "Sending…" : "Send test email"}</Button>
          <span className="text-xs text-white/40">Sends one email to your own address.</span>
        </div>
        {(test?.result || test?.problem) && (
          <div role="status" className={`mt-4 rounded-2xl border px-4 py-3 text-sm ${test.result?.ok ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-200" : "border-amber-500/30 bg-amber-500/10 text-amber-200"}`}>
            <p>{test.problem || emailProblemHelp(test.result)}</p>
            {test.result && !test.result.ok && test.result.message && <p className="mt-1 break-words font-mono text-xs opacity-80">{test.result.message}</p>}
            {test.result?.ok && !data.configured && <p className="mt-1 text-xs opacity-80">It was printed in the server log, because email is not set up yet.</p>}
          </div>
        )}
        <details className="mt-5 text-sm text-white/60">
          <summary className="cursor-pointer font-semibold text-brand-400">How to set up Gmail</summary>
          <ol className="mt-3 list-decimal space-y-2 pl-5">{STEPS.map((step) => <li key={step}>{step}</li>)}</ol>
          <p className="mt-3 text-xs text-white/40">The password is read only by the server. It is never shown here and cannot be changed from this page. Gmail allows about 500 emails a day.</p>
        </details>
      </Panel>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Metric label="Waiting to send" value={stats.waiting} note={stats.retrying ? `${stats.retrying} being retried` : "sent by the scheduler"} />
        <Metric label="Sent (24 hours)" value={stats.sent_last_24_hours} />
        <Metric label="Failed (24 hours)" value={stats.failed_last_24_hours} tone={stats.failed_last_24_hours ? "text-red-300" : "text-white"} note="gave up after 5 tries" />
        <Metric label="Scheduler" value={stats.waiting > 20 ? "Check it" : "OK"} tone={stats.waiting > 20 ? "text-amber-300" : "text-emerald-300"} note="runs every minute" />
      </div>

      <Panel title="Recent problems" delay={120}>
        {data.recent_problems.length ? (
          <ul className="space-y-2 text-sm">
            {data.recent_problems.map((p, index) => (
              <li key={`${p.at}-${index}`} className="rounded-2xl border border-white/5 bg-white/[0.03] px-4 py-3">
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <span>To {p.to} · {p.attempts} {p.attempts === 1 ? "try" : "tries"} · <span className={p.status === "failed" ? "text-red-300" : "text-amber-300"}>{p.status === "failed" ? "gave up" : "will retry"}</span></span>
                  {p.at && <time dateTime={p.at} className="text-xs text-white/50">{timeAgo(p.at)}</time>}
                </div>
                <p className="mt-1 break-words font-mono text-xs text-white/50">{p.error}</p>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-white/50">No email problems on record.</p>
        )}
        <p className="mt-4 text-xs text-white/40">Emails are sent by a background task (<code>notifications_tick</code>) that runs every minute. If “Waiting to send” keeps growing, that task is not running.</p>
      </Panel>
    </div>
  );
}
