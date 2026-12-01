import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import api, { errorMessage } from "../api";
import { useAuth } from "../AuthContext";
import InterviewRoom from "./InterviewRoom";
import InterviewReview from "./InterviewReview";

export default function InterviewPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const [session, setSession] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.get(`/api/interviews/${id}`).then((r) => setSession(r.data)).catch((e) => setError(errorMessage(e)));
  }, [id]);

  const onFinished = useCallback((s) => setSession(s), []);

  if (error) return <p className="text-red-600">{error}</p>;
  if (!session) return <p className="text-slate-500">Loading…</p>;
  if (session.candidate_id === user.id && session.status === "scheduled") {
    return <InterviewRoom session={session} onFinished={onFinished} />;
  }
  return <InterviewReview session={session} onChange={setSession} />;
}
