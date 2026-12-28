import { Link } from "react-router-dom";
import Navbar from "../components/layout/Navbar";
import { useApi } from "../hooks/useApi";

export default function History() {
  const { data, loading, failed } = useApi("/api/interviews/sessions/");

  return (
    <div className="min-h-screen bg-ink">
      <Navbar />
      <main className="mx-auto max-w-4xl px-6 py-10">
        <h1 className="text-3xl font-extrabold">Interview history</h1>
        {loading && <p className="mt-6 text-white/50">Loading...</p>}
        {failed && <p className="mt-6 text-red-400">Could not load your interviews.</p>}
        {data?.length === 0 && <p className="mt-6 text-white/50">No interviews yet.</p>}
        <div className="mt-6 space-y-3">
          {data?.map((s) => (
            <Link key={s.id} to={`/interview/${s.id}`} className="block rounded-2xl border border-white/10 bg-surface px-5 py-4">
              <p className="font-semibold capitalize">{s.template_title || `${s.interview_type} interview`}</p>
              <p className="mt-1 text-sm capitalize text-white/50">
                {new Date(s.created_at).toLocaleDateString()} · {s.difficulty} · {s.status.replace("_", " ")} · {s.answered_count}/{s.question_total} answered
              </p>
            </Link>
          ))}
        </div>
      </main>
    </div>
  );
}
