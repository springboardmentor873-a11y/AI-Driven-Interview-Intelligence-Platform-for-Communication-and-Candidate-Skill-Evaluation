
import { useEffect, useState, type FormEvent } from "react";
import { motion } from "framer-motion";
import {
  Users,
  FileText,
  PlusCircle,
  LogOut,
  BarChart3,
  ClipboardList,
  Download,
  RefreshCw,
  Bell,
} from "lucide-react";

import { useAuth } from "../context/AuthContext";

import {
  createRecruiterInterviewTemplate,
  getRecruiterInterviewSessions,
  getRecruiterPerformanceAnalytics,
  downloadRecruiterInterviewReport,
  type InterviewType,
  type Difficulty,
  type RecruiterInterviewSession,
  type RecruiterCandidateAnalytics,
  type RecruiterPerformanceAnalytics,
} from "../services/interviewService";

import {
  getNotifications,
  markNotificationAsRead,
  type NotificationItem,
} from "../services/notificationService";

const domains = [
  "Java",
  "Python",
  "C++",
  "Web Development",
  "Database",
  "Data Structures and Algorithms",
  "AI/ML",
  "General",
];

const RecruiterDashboard = () => {
  const { user, logout } = useAuth();

  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [notificationsLoading, setNotificationsLoading] = useState(true);
  const [notificationsError, setNotificationsError] = useState("");

  const [sessions, setSessions] = useState<RecruiterInterviewSession[]>([]);
  const [analytics, setAnalytics] =
    useState<RecruiterPerformanceAnalytics | null>(null);

  const [title, setTitle] = useState("");
  const [interviewType, setInterviewType] =
    useState<InterviewType>("Technical");
  const [difficulty, setDifficulty] =
    useState<Difficulty>("Beginner");
  const [domain, setDomain] = useState("Python");
  const [questionCount, setQuestionCount] = useState<5 | 10 | 15>(10);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [reportLoading, setReportLoading] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const loadDashboard = async () => {
    setLoading(true);
    setError("");

    try {
      const [sessionData, analyticsData] = await Promise.all([
        getRecruiterInterviewSessions(),
        getRecruiterPerformanceAnalytics(),
      ]);

      setSessions(sessionData.sessions);
      setAnalytics(analyticsData);
    } catch (err) {
      console.error("Recruiter dashboard loading failed:", err);
      setError("Unable to load recruiter dashboard data. Please refresh.");
    } finally {
      setLoading(false);
    }
  };

  const loadNotifications = async () => {
    try {
      setNotificationsError("");
      const data = await getNotifications();
      setNotifications(data.notifications);
    } catch (error) {
      console.error("Notification loading failed:", error);
      setNotificationsError("Unable to load notifications.");
    } finally {
      setNotificationsLoading(false);
    }
  };

  const handleMarkAsRead = async (notificationId: number) => {
    try {
      await markNotificationAsRead(notificationId);

      setNotifications((previous) =>
        previous.map((item) =>
          item.id === notificationId
            ? { ...item, is_read: true }
            : item
        )
      );
    } catch {
      setNotificationsError("Unable to update notification.");
    }
  };

  useEffect(() => {
    void loadDashboard();
    void loadNotifications();
  }, []);

  const handleCreateTemplate = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    setSaving(true);
    setError("");
    setMessage("");

    try {
      await createRecruiterInterviewTemplate({
        title: title.trim(),
        interview_type: interviewType,
        difficulty,
        domain,
        question_count: questionCount,
      });

      setTitle("");
      setMessage("Interview template created successfully.");

      await loadDashboard();
    } catch (err) {
      console.error("Template creation failed:", err);
      setError("Unable to create the interview template. Please try again.");
    } finally {
      setSaving(false);
    }
  };

  const handleDownloadReport = async (sessionId: number) => {
    setReportLoading(sessionId);
    setError("");

    try {
      await downloadRecruiterInterviewReport(sessionId);
    } catch (err) {
      console.error("Report download failed:", err);
      setError("Unable to download this candidate's report.");
    } finally {
      setReportLoading(null);
    }
  };

  const formatScore = (score: number | null | undefined) =>
    score === null || score === undefined
      ? "N/A"
      : `${score.toFixed(1)}/100`;

  const formatDate = (date: string | null) =>
    date ? new Date(date).toLocaleString() : "—";

  const averageCards = [
    {
      label: "Communication",
      value: analytics?.recruiter_averages.communication,
    },
    {
      label: "Technical Relevance",
      value: analytics?.recruiter_averages.technical_relevance,
    },
    {
      label: "Professionalism",
      value: analytics?.recruiter_averages.professionalism,
    },
    {
      label: "Overall Score",
      value: analytics?.recruiter_averages.overall,
    },
    {
      label: "Delivery Indicator",
      value: analytics?.recruiter_averages.delivery_indicator,
    },
  ];

  const renderCandidateAnalytics = (
    candidate: RecruiterCandidateAnalytics
  ) => (
    <tr
      key={candidate.candidate_id}
      className="border-t border-white/10 hover:bg-white/5"
    >
      <td className="px-4 py-4">
        <p className="font-medium">{candidate.candidate_name}</p>
        <p className="text-xs text-gray-400">{candidate.candidate_email}</p>
      </td>
      <td className="px-4 py-4 text-center">{candidate.interview_count}</td>
      <td className="px-4 py-4 text-center">
        {formatScore(candidate.average_communication)}
      </td>
      <td className="px-4 py-4 text-center">
        {formatScore(candidate.average_technical_relevance)}
      </td>
      <td className="px-4 py-4 text-center">
        {formatScore(candidate.average_professionalism)}
      </td>
      <td className="px-4 py-4 text-center font-semibold text-cyan-400">
        {formatScore(candidate.average_overall)}
      </td>
    </tr>
  );

  return (
    <div className="min-h-screen bg-[#080d1a] text-white">
      <header className="flex items-center justify-between border-b border-white/10 px-6 py-5">
        <h1 className="text-2xl font-bold text-cyan-400">SmartHire AI</h1>

        <button
          onClick={logout}
          className="flex items-center gap-2 rounded-lg bg-red-500/10 px-4 py-2 text-red-400 hover:bg-red-500/20"
        >
          <LogOut size={18} />
          Logout
        </button>
      </header>

      <main className="mx-auto max-w-7xl px-6 py-10">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
        >
          <p className="text-cyan-400">Recruiter Dashboard</p>

          <h2 className="mt-2 text-3xl font-bold">
            Welcome, {user?.full_name || "Recruiter"}!
          </h2>

          <p className="mt-2 text-gray-400">
            Create interview templates, monitor sessions and review candidate
            performance.
          </p>
        </motion.div>

        {error && (
          <div className="mt-6 rounded-lg border border-red-500/30 bg-red-500/10 p-4 text-red-300">
            {error}
          </div>
        )}

        {message && (
          <div className="mt-6 rounded-lg border border-green-500/30 bg-green-500/10 p-4 text-green-300">
            {message}
          </div>
        )}

        <div className="mt-8 flex justify-end">
          <button
            onClick={() => {
              void loadDashboard();
              void loadNotifications();
            }}
            disabled={loading}
            className="flex items-center gap-2 rounded-lg border border-white/10 px-4 py-2 text-gray-300 hover:bg-white/10 disabled:opacity-50"
          >
            <RefreshCw size={16} />
            Refresh Dashboard
          </button>
        </div>

        {/* Recruiter overview */}
        <section className="mt-6 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {[
            {
              label: "Candidate Sessions",
              value: sessions.length,
              icon: ClipboardList,
            },
            {
              label: "Candidates Evaluated",
              value: analytics?.total_candidates ?? 0,
              icon: Users,
            },
            {
              label: "Evaluated Interviews",
              value: analytics?.total_evaluated_interviews ?? 0,
              icon: BarChart3,
            },
          ].map((item) => (
            <div
              key={item.label}
              className="rounded-2xl border border-white/10 bg-white/5 p-6"
            >
              <item.icon className="mb-4 text-cyan-400" size={28} />
              <p className="text-gray-400">{item.label}</p>
              <h3 className="mt-2 text-3xl font-bold">
                {loading ? "..." : item.value}
              </h3>
            </div>
          ))}
        </section>

        {/* Recruiter notifications */}
        <section className="mt-10 rounded-2xl border border-white/10 bg-white/5 p-6">
          <div className="mb-5 flex items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <Bell className="text-cyan-400" size={25} />
              <h3 className="text-xl font-semibold">Notifications</h3>
            </div>

            <span className="rounded-full bg-cyan-500/10 px-3 py-1 text-sm text-cyan-300">
              {notifications.filter((item) => !item.is_read).length} unread
            </span>
          </div>

          {notificationsLoading ? (
            <p className="text-gray-400">Loading notifications...</p>
          ) : notificationsError ? (
            <p className="text-red-400">{notificationsError}</p>
          ) : notifications.length === 0 ? (
            <p className="text-gray-400">
              No notifications yet. Candidate interview completions will
              appear here.
            </p>
          ) : (
            <div className="max-h-80 space-y-3 overflow-y-auto">
              {notifications.map((item) => (
                <div
                  key={item.id}
                  className={`rounded-xl border p-4 ${
                    item.is_read
                      ? "border-white/10 bg-white/5"
                      : "border-cyan-400/30 bg-cyan-400/5"
                  }`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <h4 className="font-medium">{item.title}</h4>

                    {!item.is_read && (
                      <span className="shrink-0 rounded-full bg-cyan-500/10 px-2 py-1 text-xs text-cyan-300">
                        New
                      </span>
                    )}
                  </div>

                  <p className="mt-2 text-sm text-gray-400">
                    {item.message}
                  </p>

                  <div className="mt-3 flex items-center justify-between gap-3">
                    <span className="text-xs text-gray-500">
                      {item.created_at
                        ? new Date(item.created_at).toLocaleString()
                        : ""}
                    </span>

                    {!item.is_read && (
                      <button
                        type="button"
                        onClick={() => void handleMarkAsRead(item.id)}
                        className="text-sm text-cyan-400 hover:text-cyan-300"
                      >
                        Mark as read
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Create interview template */}
        <section className="mt-10 rounded-2xl border border-white/10 bg-white/5 p-6 md:p-8">
          <div className="mb-6 flex items-center gap-3">
            <PlusCircle className="text-cyan-400" size={26} />
            <div>
              <h3 className="text-xl font-semibold">
                Create Interview Template
              </h3>
              <p className="mt-1 text-sm text-gray-400">
                Candidates can select your template in their Interview Setup.
              </p>
            </div>
          </div>

          <form onSubmit={handleCreateTemplate}>
            <div className="grid gap-5 md:grid-cols-2">
              <div>
                <label className="mb-2 block text-sm text-gray-300">
                  Template Title
                </label>
                <input
                  required
                  maxLength={150}
                  value={title}
                  onChange={(event) => setTitle(event.target.value)}
                  placeholder="e.g. Python Developer Interview"
                  className="w-full rounded-lg border border-white/10 bg-[#101a2c] px-4 py-3 outline-none focus:border-cyan-400"
                />
              </div>

              <div>
                <label className="mb-2 block text-sm text-gray-300">
                  Interview Type
                </label>
                <select
                  value={interviewType}
                  onChange={(event) =>
                    setInterviewType(event.target.value as InterviewType)
                  }
                  className="w-full rounded-lg border border-white/10 bg-[#101a2c] px-4 py-3"
                >
                  {["Technical", "HR", "Behavioral", "Aptitude"].map(
                    (value) => (
                      <option key={value} value={value}>
                        {value}
                      </option>
                    )
                  )}
                </select>
              </div>

              <div>
                <label className="mb-2 block text-sm text-gray-300">
                  Difficulty
                </label>
                <select
                  value={difficulty}
                  onChange={(event) =>
                    setDifficulty(event.target.value as Difficulty)
                  }
                  className="w-full rounded-lg border border-white/10 bg-[#101a2c] px-4 py-3"
                >
                  {["Beginner", "Intermediate", "Advanced"].map((value) => (
                    <option key={value} value={value}>
                      {value}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-2 block text-sm text-gray-300">
                  Domain
                </label>
                <select
                  value={domain}
                  onChange={(event) => setDomain(event.target.value)}
                  className="w-full rounded-lg border border-white/10 bg-[#101a2c] px-4 py-3"
                >
                  {domains.map((value) => (
                    <option key={value} value={value}>
                      {value}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-2 block text-sm text-gray-300">
                  Number of Questions
                </label>
                <select
                  value={questionCount}
                  onChange={(event) =>
                    setQuestionCount(Number(event.target.value) as 5 | 10 | 15)
                  }
                  className="w-full rounded-lg border border-white/10 bg-[#101a2c] px-4 py-3"
                >
                  {[5, 10, 15].map((value) => (
                    <option key={value} value={value}>
                      {value} Questions
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <button
              type="submit"
              disabled={saving}
              className="mt-6 rounded-lg bg-cyan-500 px-6 py-3 font-semibold text-[#06101d] hover:bg-cyan-400 disabled:opacity-50"
            >
              {saving ? "Creating..." : "Create Interview Template"}
            </button>
          </form>
        </section>

        {/* Recruiter averages */}
        <section className="mt-10">
          <div className="mb-5 flex items-center gap-3">
            <BarChart3 className="text-cyan-400" size={25} />
            <h3 className="text-xl font-semibold">
              Candidate Performance Analytics
            </h3>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            {averageCards.map((item) => (
              <div
                key={item.label}
                className="rounded-xl border border-white/10 bg-white/5 p-5"
              >
                <p className="text-sm text-gray-400">{item.label}</p>
                <p className="mt-3 text-2xl font-bold text-cyan-400">
                  {loading ? "..." : formatScore(item.value)}
                </p>
              </div>
            ))}
          </div>

          <div className="mt-6 overflow-x-auto rounded-2xl border border-white/10 bg-white/5">
            <div className="border-b border-white/10 p-5">
              <h4 className="font-semibold">Compare Candidate Performance</h4>
              <p className="mt-1 text-sm text-gray-400">
                Average scores from completed evaluations under your templates.
              </p>
            </div>

            <table className="w-full min-w-[850px] text-sm">
              <thead className="bg-white/5 text-gray-300">
                <tr>
                  <th className="px-4 py-4 text-left">Candidate</th>
                  <th className="px-4 py-4">Interviews</th>
                  <th className="px-4 py-4">Communication</th>
                  <th className="px-4 py-4">Technical</th>
                  <th className="px-4 py-4">Professionalism</th>
                  <th className="px-4 py-4">Overall</th>
                </tr>
              </thead>
              <tbody>
                {analytics?.candidates.map(renderCandidateAnalytics)}
                {!loading && analytics?.candidates.length === 0 && (
                  <tr>
                    <td
                      colSpan={6}
                      className="px-4 py-8 text-center text-gray-400"
                    >
                      No completed candidate evaluations available yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>

        {/* Monitor sessions and access reports */}
        <section className="mt-10">
          <div className="mb-5 flex items-center gap-3">
            <FileText className="text-cyan-400" size={25} />
            <div>
              <h3 className="text-xl font-semibold">
                Interview Sessions and Candidate Reports
              </h3>
              <p className="mt-1 text-sm text-gray-400">
                Sessions using templates created by your recruiter account.
              </p>
            </div>
          </div>

          <div className="overflow-x-auto rounded-2xl border border-white/10 bg-white/5">
            <table className="w-full min-w-[1000px] text-sm">
              <thead className="bg-white/5 text-gray-300">
                <tr>
                  <th className="px-4 py-4 text-left">Candidate</th>
                  <th className="px-4 py-4 text-left">Template</th>
                  <th className="px-4 py-4">Interview</th>
                  <th className="px-4 py-4">Progress</th>
                  <th className="px-4 py-4">Session Status</th>
                  <th className="px-4 py-4">Evaluation</th>
                  <th className="px-4 py-4">Created</th>
                  <th className="px-4 py-4">Report</th>
                </tr>
              </thead>

              <tbody>
                {sessions.map((session) => {
                  const reportReady =
                    session.status === "completed" &&
                    session.evaluation_status === "completed";

                  return (
                    <tr
                      key={session.session_id}
                      className="border-t border-white/10 hover:bg-white/5"
                    >
                      <td className="px-4 py-4">
                        <p className="font-medium">{session.candidate_name}</p>
                        <p className="text-xs text-gray-400">
                          {session.candidate_email}
                        </p>
                      </td>

                      <td className="px-4 py-4">{session.template_title}</td>

                      <td className="px-4 py-4">
                        {session.interview_type}
                        <p className="text-xs text-gray-400">
                          {session.domain} · {session.difficulty}
                        </p>
                      </td>

                      <td className="px-4 py-4 text-center">
                        {session.submitted_count}/{session.question_count}
                      </td>

                      <td className="px-4 py-4">{session.status}</td>

                      <td className="px-4 py-4">
                        {session.evaluation_status || "Pending"}
                      </td>

                      <td className="px-4 py-4">
                        {formatDate(session.created_at)}
                      </td>

                      <td className="px-4 py-4">
                        <button
                          disabled={
                            !reportReady ||
                            reportLoading === session.session_id
                          }
                          onClick={() =>
                            void handleDownloadReport(session.session_id)
                          }
                          className="flex items-center gap-2 rounded-lg bg-cyan-500/10 px-3 py-2 text-cyan-300 hover:bg-cyan-500/20 disabled:cursor-not-allowed disabled:opacity-40"
                        >
                          <Download size={15} />
                          {reportLoading === session.session_id
                            ? "Downloading..."
                            : "Download"}
                        </button>
                      </td>
                    </tr>
                  );
                })}

                {!loading && sessions.length === 0 && (
                  <tr>
                    <td
                      colSpan={8}
                      className="px-4 py-8 text-center text-gray-400"
                    >
                      No interview sessions found for your templates yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>

        <p className="mt-8 text-sm text-gray-500">
          Account: {user?.email}
        </p>
      </main>
    </div>
  );
};

export default RecruiterDashboard;
