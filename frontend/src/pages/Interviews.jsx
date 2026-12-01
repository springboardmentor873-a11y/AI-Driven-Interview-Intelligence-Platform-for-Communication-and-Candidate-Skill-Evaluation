import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { errorMessage } from "../api";
import { useAuth } from "../AuthContext";
import { StatusChip, Chip, fmtDate, cap } from "../components/ui";

export default function Interviews() {
  const { user } = useAuth();
  const staff = user.role !== "candidate";
  const [list, setList] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/api/interviews").then((r) => setList(r.data)).catch((e) => setError(errorMessage(e)));
  }, []);

  const action = (s) => (s.status === "scheduled" && !staff ? "Start" : s.status === "in_progress" && !staff ? "Resume" : "Review");

  return (
    <>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-semibold">{staff ? "Interview sessions" : "My interviews"}</h1>
          <p className="text-slate-500">{staff ? "All candidate sessions." : "Your mock interview history."}</p>
        </div>
        {!staff && <Link to="/interviews/new" className="rounded-lg bg-accent text-white px-4 py-2 text-sm font-medium hover:bg-accent-dark">New interview</Link>}
      </div>
      {error && <p className="text-sm text-red-600 mb-3">{error}</p>}
      {list && list.length === 0 && (
        <p className="text-slate-500">{staff ? "No sessions yet." : "You haven't taken an interview yet. Start your first one."}</p>
      )}
      <ul className="space-y-3">
        {(list || []).map((s) => (
          <li key={s.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-medium">{s.interview_type === "hr" ? "HR" : cap(s.interview_type)} interview</span>
                <StatusChip status={s.status} />
              </div>
              <div className="flex flex-wrap gap-1.5 mt-1.5">
                <Chip>{cap(s.difficulty)}</Chip><Chip>{cap(s.domain)}</Chip><Chip>{s.num_questions} questions</Chip>
              </div>
              <p className="text-xs text-slate-400 mt-1.5">
                {staff && `${s.candidate_name} · `}{fmtDate(s.created_at)}
              </p>
            </div>
            <Link to={`/interviews/${s.id}`} className="text-accent text-sm font-medium">{action(s)}</Link>
          </li>
        ))}
      </ul>
    </>
  );
}
