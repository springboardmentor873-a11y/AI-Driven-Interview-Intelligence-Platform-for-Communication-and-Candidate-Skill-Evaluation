import { useEffect, useMemo, useState } from "react";
import { motion } from "framer-motion";
import {
  ArrowLeft,
  History,
  Trophy,
  Clock3,
  FileText,
  Sparkles,
  RefreshCw,
  Download,
  Search,
  ChevronDown,
  CalendarDays,
  BrainCircuit,
} from "lucide-react";
import { useNavigate } from "react-router-dom";
import {
  getInterviewHistory,
  downloadInterviewReport,
  type InterviewHistoryItem,
} from "../services/interviewService";

const InterviewHistory = () => {
  const navigate = useNavigate();
  useEffect(() => {
    window.scrollTo({
      top: 0,
      left: 0,
      behavior: "instant",
    });
  }, []);

  const [interviews, setInterviews] = useState<InterviewHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedType, setSelectedType] = useState("all");

  const [downloadingReportId, setDownloadingReportId] =
    useState<number | null>(null);
  const [reportError, setReportError] = useState("");

  const loadHistory = async () => {
    try {
      setLoading(true);
      setError("");

      const result = await getInterviewHistory();
      setInterviews(result.interviews);
    } catch (err: any) {
      setError(
        err.response?.data?.detail ||
          err.message ||
          "Unable to load interview history."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleDownloadReport = async (sessionId: number) => {
    try {
      setDownloadingReportId(sessionId);
      setReportError("");

      await downloadInterviewReport(sessionId);
    } catch (err) {
      console.error("Report download failed:", err);
      setReportError(
        `Unable to download the report for Session #${sessionId}. Make sure its evaluation is complete.`
      );
    } finally {
      setDownloadingReportId(null);
    }
  };

  useEffect(() => {
    loadHistory();
  }, []);

  const filteredInterviews = useMemo(() => {
    return interviews.filter((interview) => {
      const search = searchQuery.toLowerCase().trim();

      const matchesSearch =
        !search ||
        interview.domain.toLowerCase().includes(search) ||
        interview.interview_type.toLowerCase().includes(search) ||
        String(interview.session_id).includes(search) ||
        interview.difficulty.toLowerCase().includes(search);

      const matchesType = selectedType === "all";

      return matchesSearch && matchesType;
    });
  }, [interviews, searchQuery, selectedType]);

  const totalInterviews = interviews.length;

  const completedInterviews = interviews.filter(
    (item) => item.status === "completed"
  );

  const totalQuestionsAnswered = interviews.reduce(
    (total, item) => total + item.submitted_count,
    0
  );

  const stats = [
    {
      title: "Total Interviews",
      value: String(totalInterviews),
      icon: FileText,
      accent: "border-l-[#0b4f8a]",
      iconBg: "bg-blue-50 text-[#0b4f8a]",
    },
    {
      title: "Completed Interviews",
      value: String(completedInterviews.length),
      icon: Trophy,
      accent: "border-l-emerald-600",
      iconBg: "bg-emerald-50 text-emerald-700",
    },
    {
      title: "Questions Answered",
      value: String(totalQuestionsAnswered),
      icon: Clock3,
      accent: "border-l-[#f4b400]",
      iconBg: "bg-amber-50 text-amber-600",
    },
  ];

  return (
    <div className="min-h-screen bg-[#eef2f6] text-slate-800">
      {/* Top JKBOSE-style Latest Update Ticker */}
      <div className="flex items-center border-b border-amber-500 bg-[#f4b400] text-slate-900">
        <div className="shrink-0 bg-[#083b68] px-4 py-2 text-[11px] font-bold uppercase tracking-wider text-white">
          Latest Update
        </div>
        <div className="flex items-center gap-2 overflow-x-auto whitespace-nowrap px-4 py-1.5 text-xs font-semibold">
          <span className="rounded-full bg-red-600 px-2 py-0.5 text-[10px] font-bold uppercase text-white">
            Records
          </span>
          <span>
            SmartHire AI Interview Archive — View completed sessions and download PDF evaluations.
          </span>
        </div>
      </div>

      {/* Portal Top Bar */}
      <header className="border-b border-slate-200 bg-[#0b4f8a] px-4 py-3.5 text-white shadow-sm sm:px-8">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4">
          <button
            type="button"
            onClick={() => navigate("/job-seeker")}
            className="inline-flex items-center gap-2 rounded bg-white/10 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-white/20"
          >
            <ArrowLeft size={15} />
            Back to Dashboard
          </button>
          <span className="text-xs font-bold uppercase tracking-wider text-amber-300">
            Candidate Progress Archive
          </span>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-6 px-4 py-7 sm:px-8">
        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          className="overflow-hidden rounded border border-slate-200 bg-white shadow-sm"
        >
          <div className="flex items-center justify-between bg-[#0b4f8a] px-5 py-2.5 text-white">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider">
              <History size={15} className="text-[#f4b400]" />
              <span>Your Progress</span>
            </div>
            <span className="rounded bg-[#f4b400] px-2.5 py-0.5 text-[10px] font-bold text-slate-950">
              ARCHIVE
            </span>
          </div>

          <div className="border-l-4 border-l-[#f4b400] p-5 sm:p-6">
            <h1 className="text-2xl font-bold text-[#0b4f8a] sm:text-3xl">
              Interview History
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Review your previous interviews and track your performance.
            </p>
          </div>
        </motion.div>

        {/* Statistics */}
        <section className="grid gap-4 sm:grid-cols-3">
          {stats.map((stat, index) => (
            <motion.div
              key={stat.title}
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: index * 0.08 }}
              className={`rounded border border-slate-200 border-l-4 ${stat.accent} bg-white p-5 shadow-sm`}
            >
              <div className="flex items-center justify-between">
                <p className="text-xs font-bold uppercase tracking-wide text-slate-500">
                  {stat.title}
                </p>
                <div className={`flex h-10 w-10 items-center justify-center rounded ${stat.iconBg}`}>
                  <stat.icon size={20} />
                </div>
              </div>

              <h2 className="mt-3 text-3xl font-bold text-[#0b4f8a]">
                {stat.value}
              </h2>
            </motion.div>
          ))}
        </section>

        {/* History Management Board */}
        <section className="overflow-hidden rounded border border-slate-200 bg-white shadow-sm">
          {/* Header */}
          <div className="flex flex-wrap items-center justify-between gap-4 bg-[#0b4f8a] px-5 py-3 text-white">
            <div>
              <h2 className="text-sm font-bold uppercase tracking-wider sm:text-base">
                All Interview History
              </h2>
              <p className="text-xs text-blue-100">
                Search and view all your interview records.
              </p>
            </div>

            <button
              type="button"
              onClick={loadHistory}
              disabled={loading}
              className="inline-flex items-center gap-1.5 rounded bg-white px-3.5 py-1.5 text-xs font-bold text-[#0b4f8a] transition hover:bg-amber-50 disabled:opacity-50"
            >
              <RefreshCw
                size={14}
                className={loading ? "animate-spin" : ""}
              />
              Refresh
            </button>
          </div>

          {/* Search and Filter */}
          <div className="grid gap-3 border-b border-slate-200 bg-slate-50 p-4 sm:grid-cols-[1fr_220px] sm:p-5">
            <div className="relative">
              <Search
                size={16}
                className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400"
              />

              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search by domain, interview type, session ID..."
                className="w-full rounded border border-slate-300 bg-white py-2.5 pl-10 pr-4 text-sm text-slate-800 outline-none transition placeholder:text-slate-400 focus:border-[#0b4f8a]"
              />
            </div>

            <div className="relative">
              <select
                value={selectedType}
                onChange={(e) => setSelectedType(e.target.value)}
                className="w-full appearance-none rounded border border-slate-300 bg-white px-3.5 py-2.5 pr-9 text-sm font-semibold text-slate-700 outline-none transition focus:border-[#0b4f8a]"
              >
                <option value="all">All Interview Types</option>
                <option value="mock">Mock Interview</option>
                <option value="recruiter">Recruiter Interview</option>
              </select>

              <ChevronDown
                size={16}
                className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-slate-400"
              />
            </div>
          </div>

          {reportError && (
            <div className="mx-5 mt-4 rounded border-l-4 border-red-600 bg-red-50 px-4 py-3 text-xs font-medium text-red-800">
              {reportError}
            </div>
          )}

          {/* Scrollable History Card */}
          <div className="p-5 sm:p-6">
            <div className="mb-4 flex items-center justify-between gap-3">
              <h3 className="text-sm font-bold uppercase tracking-wide text-slate-700">
                Interview Records
              </h3>

              <span className="rounded bg-blue-100 px-3 py-1 text-xs font-bold text-[#0b4f8a]">
                {filteredInterviews.length} Records
              </span>
            </div>

            {loading ? (
              <div className="flex h-[420px] items-center justify-center rounded border border-slate-200 bg-slate-50 text-sm text-slate-500">
                Loading your interview history...
              </div>
            ) : error ? (
              <div className="flex h-[420px] flex-col items-center justify-center rounded border border-slate-200 bg-slate-50 px-5 text-center">
                <p className="text-sm font-medium text-red-700">{error}</p>

                <button
                  type="button"
                  onClick={loadHistory}
                  className="mt-4 rounded bg-[#0b4f8a] px-5 py-2.5 text-xs font-bold uppercase tracking-wide text-white hover:bg-[#083b68]"
                >
                  Try Again
                </button>
              </div>
            ) : interviews.length === 0 ? (
              <div className="flex h-[420px] flex-col items-center justify-center rounded border border-dashed border-slate-300 bg-slate-50 px-5 text-center">
                <div className="rounded bg-blue-100 p-4 text-[#0b4f8a]">
                  <History size={32} />
                </div>

                <h3 className="mt-4 text-lg font-bold text-slate-800">
                  No Interviews Yet
                </h3>

                <p className="mt-1.5 max-w-md text-sm text-slate-500">
                  Start practicing to build your interview confidence.
                </p>

                <button
                  type="button"
                  onClick={() => navigate("/interviews/setup")}
                  className="mt-5 inline-flex items-center gap-2 rounded bg-[#0b4f8a] px-5 py-2.5 text-xs font-bold uppercase tracking-wide text-white transition hover:bg-[#083b68]"
                >
                  <Sparkles size={16} />
                  Start Your First Interview
                </button>
              </div>
            ) : filteredInterviews.length === 0 ? (
              <div className="flex h-[420px] flex-col items-center justify-center rounded border border-dashed border-slate-300 bg-slate-50 px-5 text-center">
                <Search size={28} className="text-slate-400" />
                <h3 className="mt-3 font-bold text-slate-800">
                  No Matching Interviews
                </h3>
                <p className="mt-1 text-sm text-slate-500">
                  Try another search term or filter.
                </p>
              </div>
            ) : (
              <div className="h-[420px] space-y-3 overflow-y-auto rounded border border-slate-200 bg-slate-50 p-3 sm:p-4">
                {filteredInterviews.map((interview, index) => (
                  <motion.div
                    key={interview.session_id}
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: Math.min(index * 0.03, 0.2) }}
                    className="rounded border border-slate-200 border-l-4 border-l-[#0b4f8a] bg-white p-4 shadow-sm transition hover:bg-blue-50/20 sm:p-5"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="flex min-w-0 items-start gap-3">
                        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded bg-blue-50 text-[#0b4f8a]">
                          <BrainCircuit size={20} />
                        </div>

                        <div className="min-w-0">
                          <h3 className="font-bold text-slate-900">
                            {interview.domain} · {interview.interview_type}
                          </h3>

                          <p className="mt-0.5 text-xs text-slate-500">
                            Session #{interview.session_id}
                          </p>
                        </div>
                      </div>

                      <span
                        className={`rounded px-2.5 py-0.5 text-xs font-bold capitalize ${
                          interview.status === "completed"
                            ? "bg-emerald-100 text-emerald-800"
                            : "bg-amber-100 text-amber-800"
                        }`}
                      >
                        {interview.status}
                      </span>
                    </div>

                    <div className="mt-4 grid gap-3 border-t border-slate-100 pt-3 text-sm sm:grid-cols-3">
                      <div>
                        <p className="text-[11px] font-bold uppercase text-slate-400">Difficulty</p>
                        <p className="mt-0.5 font-semibold text-slate-700">
                          {interview.difficulty}
                        </p>
                      </div>

                      <div>
                        <p className="text-[11px] font-bold uppercase text-slate-400">Questions</p>
                        <p className="mt-0.5 font-semibold text-slate-700">
                          {interview.submitted_count}/
                          {interview.question_count} answered
                        </p>
                      </div>

                      <div>
                        <p className="text-[11px] font-bold uppercase text-slate-400">Interview Date</p>
                        <p className="mt-0.5 flex items-center gap-1.5 font-semibold text-slate-700">
                          <CalendarDays size={14} className="text-slate-400" />
                          {interview.created_at
                            ? new Date(
                                interview.created_at
                              ).toLocaleDateString()
                            : "Unavailable"}
                        </p>
                      </div>
                    </div>

                    {interview.status === "completed" && (
                      <div className="mt-4 flex justify-end border-t border-slate-100 pt-3">
                        <button
                          type="button"
                          onClick={() =>
                            handleDownloadReport(interview.session_id)
                          }
                          disabled={downloadingReportId !== null}
                          className="inline-flex items-center gap-1.5 rounded bg-[#0b4f8a] px-4 py-2 text-xs font-bold text-white transition hover:bg-[#083b68] disabled:cursor-not-allowed disabled:opacity-50"
                        >
                          <Download size={14} />
                          {downloadingReportId === interview.session_id
                            ? "Generating Report..."
                            : "Download PDF Report"}
                        </button>
                      </div>
                    )}
                  </motion.div>
                ))}
              </div>
            )}
          </div>
        </section>

        <footer className="border-t border-slate-300 py-5 text-center text-xs text-slate-500">
          SmartHire AI · Interview Performance History
        </footer>
      </main>
    </div>
  );
};

export default InterviewHistory;
