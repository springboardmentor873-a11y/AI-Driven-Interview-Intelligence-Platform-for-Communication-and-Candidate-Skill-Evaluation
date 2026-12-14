
import { useEffect, useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import {
  ArrowLeft,
  Users,
  Search,
  FileText,
  Loader2,
  AlertCircle,
  BrainCircuit,
} from "lucide-react";

import {
  getAllCandidateSessions,
  type RecruiterInterviewSessionResponse,
} from "../../api/interview";

interface CandidateSummary {
  candidate_id: number;
  candidate_name: string;
  candidate_email: string;
  total_interviews: number;
  completed_interviews: number;
  scores: number[];
  average_score: number | null;
}

function RecruiterCandidates() {
  const navigate = useNavigate();

  const [sessions, setSessions] = useState<
    RecruiterInterviewSessionResponse[]
  >([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");

  useEffect(() => {
    let isMounted = true;

    const fetchCandidates = async () => {
      try {
        setLoading(true);
        setError("");

        const data = await getAllCandidateSessions();

        if (isMounted) {
          setSessions(data);
        }
      } catch (err) {
        console.error("Unable to load candidates:", err);

        if (isMounted) {
          setError("Unable to load candidates. Please try again.");
        }
      } finally {
        if (isMounted) {
          setLoading(false);
        }
      }
    };

    fetchCandidates();

    return () => {
      isMounted = false;
    };
  }, []);

  const candidateMap = sessions.reduce<Record<number, CandidateSummary>>(
    (groups, session) => {
      const id = session.candidate_id;

      if (!groups[id]) {
        groups[id] = {
          candidate_id: id,
          candidate_name: session.candidate_name,
          candidate_email: session.candidate_email,
          total_interviews: 0,
          completed_interviews: 0,
          scores: [],
          average_score: null,
        };
      }

      groups[id].total_interviews++;

      if (session.status === "completed") {
        groups[id].completed_interviews++;

        const score = session.evaluation?.overall_score;

        if (typeof score === "number") {
          groups[id].scores.push(score);
        }
      }

      return groups;
    },
    {}
  );

  const candidates = Object.values(candidateMap)
    .map((candidate) => ({
      ...candidate,
      average_score:
        candidate.scores.length > 0
          ? Number(
              (
                candidate.scores.reduce((sum, score) => sum + score, 0) /
                candidate.scores.length
              ).toFixed(1)
            )
          : null,
    }))
    .filter((candidate) => {
      const query = search.trim().toLowerCase();

      return (
        candidate.candidate_name.toLowerCase().includes(query) ||
        candidate.candidate_email.toLowerCase().includes(query)
      );
    })
    .sort((a, b) => a.candidate_name.localeCompare(b.candidate_name));

  const handleLogout = () => {
    localStorage.removeItem("access_token");
    navigate("/login", { replace: true });
  };

  return (
    <div className="min-h-screen bg-[#F8FAFC]">
      <header className="bg-[#172554] text-white px-5 sm:px-8 py-5">
        <div className="max-w-7xl mx-auto flex flex-wrap justify-between items-center gap-4">
          <div className="flex items-center gap-3">
            <BrainCircuit size={30} className="text-teal-400" />
            <h1 className="text-xl font-bold">
              SmartHire <span className="text-teal-400">AI</span>
            </h1>
          </div>

          <button
            onClick={handleLogout}
            className="text-sm text-gray-200 hover:text-white"
          >
            Logout
          </button>
        </div>
      </header>

      <main className="max-w-7xl mx-auto p-4 sm:p-8">
        <Link
          to="/recruiter/dashboard"
          className="inline-flex items-center gap-2 text-sm text-teal-700 hover:text-teal-900 font-medium mb-6"
        >
          <ArrowLeft size={17} />
          Back to Dashboard
        </Link>

        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-8">
          <div>
            <h2 className="text-2xl font-bold text-[#172554]">
              Candidates
            </h2>
            <p className="text-gray-500 mt-2">
              View candidate interview activity and performance.
            </p>
          </div>

          <div className="bg-teal-50 text-teal-800 rounded-xl px-5 py-3 flex items-center gap-3">
            <Users size={22} />
            <div>
              <p className="text-xs">Total Candidates</p>
              <p className="text-xl font-bold">
                {loading ? "..." : candidates.length}
              </p>
            </div>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-gray-100 shadow-sm p-5 sm:p-6">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-6">
            <div>
              <h3 className="text-lg font-bold text-[#172554]">
                Candidate List
              </h3>
              <p className="text-sm text-gray-500 mt-1">
                Candidates with interview records.
              </p>
            </div>

            <div className="relative w-full sm:w-72">
              <Search
                size={18}
                className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400"
              />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search name or email..."
                className="w-full border border-gray-200 rounded-lg pl-10 pr-4 py-2.5 text-sm outline-none focus:ring-2 focus:ring-teal-500"
              />
            </div>
          </div>

          {loading ? (
            <div className="py-16 flex justify-center items-center gap-3 text-gray-500">
              <Loader2 className="animate-spin" size={22} />
              Loading candidates...
            </div>
          ) : error ? (
            <div className="bg-red-50 text-red-600 rounded-lg p-5 flex items-center gap-3">
              <AlertCircle size={20} />
              {error}
            </div>
          ) : candidates.length === 0 ? (
            <div className="bg-[#F0FDFA] rounded-lg p-10 text-center">
              <Users size={38} className="text-teal-700 mx-auto" />
              <h3 className="font-semibold text-[#172554] mt-3">
                {search ? "No matching candidates" : "No Candidates Yet"}
              </h3>
              <p className="text-sm text-gray-500 mt-2">
                {search
                  ? "Try searching with another name or email."
                  : "Candidate records will appear here after interview sessions are created."}
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left">
                <thead>
                  <tr className="border-b text-sm text-gray-500">
                    <th className="py-3 pr-5">Candidate</th>
                    <th className="py-3 px-5">Total Interviews</th>
                    <th className="py-3 px-5">Completed</th>
                    <th className="py-3 px-5">Average Score</th>
                    <th className="py-3 px-5">Action</th>
                  </tr>
                </thead>

                <tbody>
                  {candidates.map((candidate) => {
                    const latestCompletedSession = sessions.find(
                      (session) =>
                        session.candidate_id === candidate.candidate_id &&
                        session.status === "completed" &&
                        session.evaluation
                    );

                    return (
                      <tr
                        key={candidate.candidate_id}
                        className="border-b last:border-0 hover:bg-gray-50"
                      >
                        <td className="py-4 pr-5">
                          <p className="font-semibold text-gray-800">
                            {candidate.candidate_name}
                          </p>
                          <p className="text-xs text-gray-500 mt-1">
                            {candidate.candidate_email}
                          </p>
                        </td>

                        <td className="py-4 px-5 text-gray-700">
                          {candidate.total_interviews}
                        </td>

                        <td className="py-4 px-5 text-gray-700">
                          {candidate.completed_interviews}
                        </td>

                        <td className="py-4 px-5 font-semibold text-green-600">
                          {candidate.average_score !== null
                            ? `${candidate.average_score}%`
                            : "Not evaluated"}
                        </td>

                        <td className="py-4 px-5">
                          {latestCompletedSession ? (
                            <button
                              onClick={() =>
                                navigate(
                                  `/recruiter/interview-report/${latestCompletedSession.id}`
                                )
                              }
                              className="inline-flex items-center gap-2 text-sm text-blue-600 hover:text-blue-800 font-medium"
                            >
                              <FileText size={16} />
                              Latest Report
                            </button>
                          ) : (
                            <span className="text-sm text-gray-400">
                              No report
                            </span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}

export default RecruiterCandidates;
