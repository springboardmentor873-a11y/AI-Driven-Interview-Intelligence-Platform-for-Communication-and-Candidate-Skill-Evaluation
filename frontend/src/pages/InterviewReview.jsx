import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import api, { errorMessage } from "../api";
import { useAuth } from "../AuthContext";
import { Chip, StatusChip, cap, fmtDate, fmtDur } from "../components/ui";

function Recording({ id, kind }) {
  const [url, setUrl] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => () => url && URL.revokeObjectURL(url), [url]);

  const load = async () => {
    setBusy(true); setError("");
    try {
      const res = await api.get(`/api/interviews/${id}/recording/${kind}`, { responseType: "blob" });
      setUrl(URL.createObjectURL(res.data));
    } catch (e) { setError("Could not load the recording."); }
    finally { setBusy(false); }
  };

  if (!url) {
    return (
      <div>
        <button onClick={load} disabled={busy} className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium hover:bg-slate-50">
          {busy ? "Loading…" : `Load ${kind} recording`}
        </button>
        {error && <p className="text-sm text-red-600 mt-2">{error}</p>}
      </div>
    );
  }
  return kind === "video"
    ? <video src={url} controls className="w-full rounded-xl bg-black" />
    : <audio src={url} controls className="w-full" />;
}

export default function InterviewReview({ session, onChange }) {
  const { user } = useAuth();
  const nav = useNavigate();
  const [error, setError] = useState("");
  const owner = session.candidate_id === user.id;
  const answers = Object.fromEntries(session.answers.map((a) => [a.question_id, a]));
  const interrupted = owner && session.status === "in_progress";

  const endSession = async () => {
    try { onChange((await api.post(`/api/interviews/${session.id}/complete`)).data); }
    catch (e) { setError(errorMessage(e)); }
  };
  const remove = async () => {
    if (!window.confirm("Delete this interview and its recordings?")) return;
    try { await api.delete(`/api/interviews/${session.id}`); nav("/interviews"); }
    catch (e) { setError(errorMessage(e)); }
  };

  return (
    <div className="max-w-3xl">
      <div className="flex flex-wrap items-center gap-2">
        <h1 className="text-2xl font-semibold">{session.interview_type === "hr" ? "HR" : cap(session.interview_type)} interview</h1>
        <StatusChip status={session.status} />
      </div>
      <div className="flex flex-wrap gap-1.5 mt-2">
        <Chip>{cap(session.difficulty)}</Chip><Chip>{cap(session.domain)}</Chip><Chip>{session.num_questions} questions</Chip>
      </div>
      <p className="text-sm text-slate-500 mt-2">
        {session.candidate_name} · {fmtDate(session.started_at || session.created_at)}
        {session.ended_at && ` · ended ${fmtDate(session.ended_at)}`}
      </p>
      {error && <p className="text-sm text-red-600 mt-3">{error}</p>}

      {interrupted && (
        <div className="mt-6 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm">
          <p>This interview was interrupted (the page was closed or reloaded), so it can't be resumed.</p>
          <button onClick={endSession} className="mt-2 text-accent font-medium">End this session</button>
        </div>
      )}

      {(session.has_video || session.has_audio) && (
        <section className="mt-6 space-y-3">
          <h2 className="font-semibold">Recordings</h2>
          {session.has_video && <Recording id={session.id} kind="video" />}
          {session.has_audio && <Recording id={session.id} kind="audio" />}
        </section>
      )}

      <section className="mt-6">
        <h2 className="font-semibold mb-3">Questions</h2>
        <ol className="space-y-3">
          {session.questions.map((q) => (
            <li key={q.id} className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="flex items-center justify-between gap-3">
                <Chip>{q.category}</Chip>
                <span className="text-xs text-slate-400">
                  {answers[q.id] ? `Answered in ${fmtDur(answers[q.id].duration_seconds)}` : `Limit ${fmtDur(q.time_limit_seconds)}`}
                </span>
              </div>
              <p className="mt-2">{q.order_index}. {q.text}</p>
            </li>
          ))}
        </ol>
      </section>

      <p className="mt-6 text-sm text-slate-400">Speech transcription, scoring and AI feedback arrive in the next milestone.</p>
      {owner && <button onClick={remove} className="mt-4 text-sm font-medium text-red-600">Delete interview</button>}
    </div>
  );
}
