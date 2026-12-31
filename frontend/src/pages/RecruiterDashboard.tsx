import { useEffect, useState, type FormEvent } from "react";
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
  BrainCircuit,
  LayoutDashboard,
  Menu,
  X,
  BriefcaseBusiness,
  CheckCircle2,
  ShieldCheck,
} from "lucide-react";

import { useAuth } from "../context/AuthContext";

import {
  createRecruiterInterviewTemplate,
  getRecruiterInterviewSessions,
  getRecruiterPerformanceAnalytics,
  downloadRecruiterInterviewReport,
  getMyInterviewTemplates,
  updateRecruiterInterviewTemplate,
  deleteRecruiterInterviewTemplate,
  type RecruiterInterviewTemplate,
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
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [myTemplates, setMyTemplates] = useState<RecruiterInterviewTemplate[]>([]);
  const [templateSearch, setTemplateSearch] = useState("");
  const [editingTemplateId, setEditingTemplateId] = useState<number | null>(null);

 const loadDashboard = async () => {
  setLoading(true);
  setError("");

  try {
    const [sessionData, analyticsData, templateData] = await Promise.all([
      getRecruiterInterviewSessions(),
      getRecruiterPerformanceAnalytics(),
      getMyInterviewTemplates(),
    ]);

    setSessions(sessionData.sessions);
    setAnalytics(analyticsData);
    setMyTemplates(templateData.templates);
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

  const handleCreateTemplate = async (
  event: FormEvent<HTMLFormElement>
) => {
  event.preventDefault();

  setSaving(true);
  setError("");
  setMessage("");

  try {
    if (editingTemplateId !== null) {
      const currentTemplate = myTemplates.find(
        (template) => template.id === editingTemplateId
      );

      if (!currentTemplate) {
        throw new Error("Template not found.");
      }

      await updateRecruiterInterviewTemplate(editingTemplateId, {
        title: title.trim(),
        interview_type: interviewType,
        difficulty,
        domain,
        question_count: questionCount,
        is_active: currentTemplate.is_active,
      });

      setMessage("Interview template updated successfully.");
      setEditingTemplateId(null);
    } else {
      await createRecruiterInterviewTemplate({
        title: title.trim(),
        interview_type: interviewType,
        difficulty,
        domain,
        question_count: questionCount,
      });

      setMessage("Interview template created successfully.");
    }

    setTitle("");
    await loadDashboard();
  } catch (err) {
    console.error("Template save failed:", err);
    setError("Unable to save the interview template. Please try again.");
  } finally {
    setSaving(false);
  }
};

const handleEditTemplate = (template: RecruiterInterviewTemplate) => {
  setEditingTemplateId(template.id);
  setTitle(template.title);
  setInterviewType(template.interview_type);
  setDifficulty(template.difficulty);
  setDomain(template.domain);
  setQuestionCount(template.question_count as 5 | 10 | 15);
  setMessage("Editing interview template.");
  setError("");
};

const handleToggleTemplateStatus = async (
  template: RecruiterInterviewTemplate
) => {
  setError("");
  setMessage("");

  try {
    await updateRecruiterInterviewTemplate(template.id, {
      title: template.title,
      interview_type: template.interview_type,
      difficulty: template.difficulty,
      domain: template.domain,
      question_count: template.question_count as 5 | 10 | 15,
      is_active: !template.is_active,
    });

    setMessage(
      `Template ${
        template.is_active ? "deactivated" : "activated"
      } successfully.`
    );

    await loadDashboard();
  } catch (err) {
    console.error("Template status update failed:", err);
    setError("Unable to update template status.");
  }
};

const handleDeleteTemplate = async (templateId: number) => {
  if (!window.confirm("Are you sure you want to delete this template?")) {
    return;
  }

  setError("");
  setMessage("");

  try {
    await deleteRecruiterInterviewTemplate(templateId);
    setMessage("Template deleted successfully.");
    await loadDashboard();
  } catch (err) {
    console.error("Template deletion failed:", err);
    setError(
      "Unable to delete template. It may already have candidate sessions."
    );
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
      accent: "border-t-[#0f2557]",
    },
    {
      label: "Technical Relevance",
      value: analytics?.recruiter_averages.technical_relevance,
      accent: "border-t-[#8b1e24]",
    },
    {
      label: "Professionalism",
      value: analytics?.recruiter_averages.professionalism,
      accent: "border-t-emerald-700",
    },
    {
      label: "Overall Score",
      value: analytics?.recruiter_averages.overall,
      accent: "border-t-amber-600",
    },
    {
      label: "Delivery Indicator",
      value: analytics?.recruiter_averages.delivery_indicator,
      accent: "border-t-[#0f2557]",
    },
  ];

  const renderCandidateAnalytics = (
    candidate: RecruiterCandidateAnalytics
  ) => (
    <tr
      key={candidate.candidate_id}
      className="border-t border-slate-200 transition hover:bg-blue-50/40"
    >
      <td className="px-4 py-3.5">
        <p className="font-bold text-slate-900">
          {candidate.candidate_name}
        </p>
        <p className="text-xs text-slate-500">
          {candidate.candidate_email}
        </p>
      </td>
      <td className="px-4 py-3.5 text-center font-semibold text-slate-700">
        {candidate.interview_count}
      </td>
      <td className="px-4 py-3.5 text-center text-slate-700">
        {formatScore(candidate.average_communication)}
      </td>
      <td className="px-4 py-3.5 text-center text-slate-700">
        {formatScore(candidate.average_technical_relevance)}
      </td>
      <td className="px-4 py-3.5 text-center text-slate-700">
        {formatScore(candidate.average_professionalism)}
      </td>
      <td className="px-4 py-3.5 text-center font-extrabold text-[#0f2557]">
        {formatScore(candidate.average_overall)}
      </td>
    </tr>
  );

  const navItems = [
    { label: "Overview", icon: LayoutDashboard, target: "overview" },
    { label: "Notifications", icon: Bell, target: "notifications" },
    { label: "Create Template", icon: PlusCircle, target: "templates" },
    { label: "Performance Analytics", icon: BarChart3, target: "analytics" },
    { label: "Interview Sessions", icon: ClipboardList, target: "sessions" },
  ];

  const closeSidebar = () => setSidebarOpen(false);

  const unreadCount = notifications.filter((item) => !item.is_read).length;
const filteredTemplates = myTemplates.filter((template) => {
  const search = templateSearch.toLowerCase().trim();

  return (
    template.title.toLowerCase().includes(search) ||
    template.domain.toLowerCase().includes(search) ||
    template.interview_type.toLowerCase().includes(search) ||
    template.difficulty.toLowerCase().includes(search)
  );
});
  const overviewStats = [
    {
      label: "Candidate Sessions",
      value: sessions.length,
      icon: ClipboardList,
      accent: "border-t-[#0f2557] text-[#0f2557]",
    },
    {
      label: "Candidates Evaluated",
      value: analytics?.total_candidates ?? 0,
      icon: Users,
      accent: "border-t-[#8b1e24] text-[#8b1e24]",
    },
    {
      label: "Evaluated Interviews",
      value: analytics?.total_evaluated_interviews ?? 0,
      icon: CheckCircle2,
      accent: "border-t-emerald-700 text-emerald-700",
    },
  ];

  return (
    <div className="min-h-screen bg-[#f4f6f9] text-slate-900">
      {/* Mobile sidebar backdrop */}
      {sidebarOpen && (
        <button
          aria-label="Close sidebar"
          onClick={closeSidebar}
          className="fixed inset-0 z-40 bg-slate-950/60 lg:hidden"
        />
      )}

      {/* Institutional Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-[260px] flex-col border-r border-slate-300 bg-[#0f2557] text-white transition-transform duration-300 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        } lg:translate-x-0`}
      >
        <div className="flex h-20 items-center justify-between border-b-4 border-[#8b1e24] bg-[#09183a] px-5">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded border border-amber-400/40 bg-[#8b1e24]">
              <BrainCircuit size={22} />
            </div>
            <div>
              <p className="text-base font-extrabold tracking-tight">SMARTHIRE AI</p>
              <p className="text-[11px] font-medium text-blue-200">
                Recruiter Portal
              </p>
            </div>
          </div>

          <button
            onClick={closeSidebar}
            className="rounded p-1.5 text-slate-300 hover:bg-white/10 lg:hidden"
            aria-label="Close menu"
          >
            <X size={20} />
          </button>
        </div>

        <div className="px-4 pb-2 pt-6">
          <p className="border-b border-white/15 px-2 pb-1.5 text-[11px] font-bold uppercase tracking-wider text-blue-200">
            Recruiter Navigation
          </p>
        </div>

        <nav className="flex-1 space-y-1.5 overflow-y-auto px-4">
          {navItems.map((item, index) => {
            const Icon = item.icon;

            return (
              <a
                key={item.target}
                href={`#${item.target}`}
                onClick={closeSidebar}
                className={`flex items-center gap-3 rounded px-3.5 py-2.5 text-sm font-medium transition ${
                  index === 0
                    ? "bg-[#8b1e24] font-semibold text-white"
                    : "text-blue-100 hover:bg-[#8b1e24] hover:text-white"
                }`}
              >
                <Icon size={18} />
                {item.label}
              </a>
            );
          })}
        </nav>

        <div className="border-t border-white/15 bg-[#09183a] p-4">
          <div className="mb-3 flex items-center gap-3 rounded border border-white/15 bg-white/5 p-2.5">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded bg-[#8b1e24] text-sm font-bold text-white">
              {user?.full_name?.charAt(0)?.toUpperCase() || "R"}
            </div>
            <div className="min-w-0">
              <p className="truncate text-sm font-bold">
                {user?.full_name || "Recruiter"}
              </p>
              <p className="text-xs text-blue-200">Authorized Recruiter</p>
            </div>
          </div>

          <button
            onClick={logout}
            className="flex w-full items-center justify-center gap-2 rounded border border-red-400/40 bg-[#8b1e24] px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-[#70161b]"
          >
            <LogOut size={16} />
            Sign Out
          </button>
        </div>
      </aside>

      {/* Main area */}
      <div className="min-h-screen lg:pl-[260px]">
        {/* Top Institutional Header */}
        <header className="sticky top-0 z-30 flex h-20 items-center justify-between border-b-4 border-[#8b1e24] bg-white px-4 shadow-sm sm:px-7 lg:px-9">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setSidebarOpen(true)}
              className="rounded border border-slate-300 p-2 text-[#0f2557] hover:bg-slate-100 lg:hidden"
              aria-label="Open menu"
            >
              <Menu size={20} />
            </button>

            <div>
              <div className="flex items-center gap-2">
                <ShieldCheck size={16} className="text-[#8b1e24]" />
                <p className="text-base font-extrabold text-[#0f2557] sm:text-lg">
                  Recruiter Assessment &amp; Hiring Control Panel
                </p>
              </div>
              <p className="hidden text-xs text-slate-600 sm:block">
                Manage interview templates, candidate scorecards, and evaluation reports
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={() => void loadNotifications()}
              title="Refresh notifications"
              className="relative rounded border border-slate-300 bg-slate-50 p-2.5 text-[#0f2557] transition hover:border-[#0f2557] hover:bg-white"
            >
              <Bell size={18} />
              {unreadCount > 0 && (
                <span className="absolute -right-1 -top-1 flex h-4 w-4 items-center justify-center rounded-full bg-[#8b1e24] text-[10px] font-bold text-white">
                  {unreadCount}
                </span>
              )}
            </button>

            <div className="hidden items-center gap-2.5 border-l border-slate-300 pl-4 sm:flex">
              <div className="flex h-9 w-9 items-center justify-center rounded bg-[#0f2557] text-sm font-bold text-white">
                {user?.full_name?.charAt(0)?.toUpperCase() || "R"}
              </div>
              <div className="hidden xl:block">
                <p className="max-w-[160px] truncate text-sm font-bold text-slate-900">
                  {user?.full_name || "Recruiter"}
                </p>
                <p className="text-xs font-medium text-slate-500">Recruiter Panel</p>
              </div>
            </div>
          </div>
        </header>

        <main className="mx-auto max-w-[1600px] space-y-6 px-4 py-6 sm:px-7 lg:px-9">
          {/* Welcome Banner */}
          <section id="overview" className="scroll-mt-28">
            <div className="rounded-lg border border-slate-300 border-l-4 border-l-[#0f2557] bg-white p-6 shadow-sm">
              <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
                <div>
                  <div className="mb-2 inline-flex items-center gap-2 rounded bg-blue-50 px-2.5 py-0.5 text-xs font-bold uppercase tracking-wider text-[#0f2557]">
                    <BriefcaseBusiness size={14} />
                    Recruiter Workspace
                  </div>

                  <h1 className="text-2xl font-extrabold text-[#0f2557]">
                    Welcome back, {user?.full_name || "Recruiter"}!
                  </h1>

                  <p className="mt-1 text-sm text-slate-600">
                    Create standardized interview templates, monitor candidate sessions, and download official evaluation reports.
                  </p>
                </div>

                <div className="flex flex-wrap gap-3">
                  <a
                    href="#templates"
                    className="rounded bg-[#0f2557] px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-[#19387d]"
                  >
                    Create Template
                  </a>
                  <a
                    href="#sessions"
                    className="rounded border border-[#8b1e24] bg-white px-4 py-2.5 text-sm font-semibold text-[#8b1e24] transition hover:bg-red-50"
                  >
                    View Sessions
                  </a>
                </div>
              </div>
            </div>
          </section>

          {/* Messages */}
          {error && (
            <div className="rounded border border-red-300 bg-red-50 p-4 text-sm font-medium text-red-800">
              {error}
            </div>
          )}

          {message && (
            <div className="rounded border border-emerald-300 bg-emerald-50 p-4 text-sm font-medium text-emerald-800">
              {message}
            </div>
          )}

          {/* Overview Statistics */}
          <section>
            <div className="mb-4 flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
              <div>
                <h2 className="text-base font-extrabold uppercase tracking-wider text-[#0f2557]">
                  Key Recruitment Statistics
                </h2>
                <p className="text-xs text-slate-600">
                  Summary of candidate sessions and completed evaluations
                </p>
              </div>

              <button
                onClick={() => {
                  void loadDashboard();
                  void loadNotifications();
                }}
                disabled={loading}
                className="inline-flex items-center justify-center gap-2 rounded border border-slate-300 bg-white px-4 py-2 text-xs font-bold text-[#0f2557] shadow-sm transition hover:border-[#0f2557] disabled:opacity-50"
              >
                <RefreshCw
                  size={14}
                  className={loading ? "animate-spin" : ""}
                />
                Refresh Dashboard
              </button>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {overviewStats.map((item) => {
                const Icon = item.icon;

                return (
                  <div
                    key={item.label}
                    className={`rounded-lg border border-slate-300 border-t-4 bg-white p-5 shadow-sm ${item.accent}`}
                  >
                    <div className="flex items-center justify-between">
                      <p className="text-xs font-bold uppercase tracking-wider text-slate-600">
                        {item.label}
                      </p>
                      <Icon size={20} />
                    </div>

                    <p className="mt-3 text-3xl font-extrabold text-slate-900">
                      {loading ? "..." : item.value}
                    </p>
                    <p className="mt-1 text-xs text-slate-500">
                      Recruiter account total
                    </p>
                  </div>
                );
              })}
            </div>
          </section>

          {/* Notifications */}
          <section
            id="notifications"
            className="scroll-mt-28 overflow-hidden rounded-lg border border-slate-300 bg-white shadow-sm"
          >
            <div className="flex flex-col justify-between gap-3 border-b border-slate-300 bg-[#0f2557] px-5 py-3.5 text-white sm:flex-row sm:items-center">
              <div className="flex items-center gap-2.5">
                <Bell size={19} className="text-amber-300" />
                <div>
                  <h2 className="text-base font-bold">Official Notifications</h2>
                  <p className="text-xs text-blue-200">
                    Real-time updates on candidate interview completions
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-3">
                <span className="rounded bg-[#8b1e24] px-2.5 py-1 text-xs font-bold text-white">
                  {unreadCount} unread
                </span>
                <button
                  onClick={() => void loadNotifications()}
                  disabled={notificationsLoading}
                  className="inline-flex items-center gap-1.5 rounded border border-white/30 bg-white/10 px-3 py-1.5 text-xs font-semibold text-white hover:bg-white/20 disabled:opacity-50"
                >
                  <RefreshCw
                    size={13}
                    className={notificationsLoading ? "animate-spin" : ""}
                  />
                  Refresh
                </button>
              </div>
            </div>

            <div className="p-5">
              {notificationsError && (
                <p className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800">
                  {notificationsError}
                </p>
              )}

              {notificationsLoading ? (
                <p className="py-8 text-center text-sm text-slate-500">
                  Loading notifications...
                </p>
              ) : !notificationsError && notifications.length === 0 ? (
                <p className="py-8 text-center text-sm text-slate-500">
                  No notifications yet. Candidate interview completions will appear here.
                </p>
              ) : !notificationsError ? (
                <div className="max-h-[380px] space-y-2.5 overflow-y-auto pr-1">
                  {notifications.map((item) => (
                    <div
                      key={item.id}
                      className={`rounded border p-4 ${
                        item.is_read
                          ? "border-slate-200 bg-slate-50"
                          : "border-blue-300 bg-blue-50/60"
                      }`}
                    >
                      <div className="flex items-start justify-between gap-3">
                        <h4 className="font-bold text-slate-900">
                          {item.title}
                        </h4>

                        {!item.is_read && (
                          <span className="shrink-0 rounded bg-[#8b1e24] px-2 py-0.5 text-[10px] font-bold uppercase text-white">
                            New
                          </span>
                        )}
                      </div>

                      <p className="mt-1.5 text-sm leading-6 text-slate-700">
                        {item.message}
                      </p>

                      <div className="mt-2.5 flex items-center justify-between gap-3">
                        <span className="text-xs text-slate-500">
                          {item.created_at
                            ? new Date(item.created_at).toLocaleString()
                            : ""}
                        </span>

                        {!item.is_read && (
                          <button
                            type="button"
                            onClick={() => void handleMarkAsRead(item.id)}
                            className="text-xs font-bold text-[#0f2557] hover:underline"
                          >
                            Mark as read
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              ) : null}
            </div>
          </section>

          {/* Create Interview Template */}
          <section
            id="templates"
            className="scroll-mt-28 overflow-hidden rounded-lg border border-slate-300 bg-white shadow-sm"
          >
            <div className="flex items-center gap-2.5 border-b border-slate-300 bg-[#0f2557] px-5 py-3.5 text-white">
              <PlusCircle size={19} className="text-amber-300" />
              <div>
                <h2 className="text-base font-bold">
                  Create Interview Assessment Template
                </h2>
                <p className="text-xs text-blue-200">
                  Published templates appear in the Candidate Recruiter Interviews Room
                </p>
              </div>
            </div>

            <form onSubmit={handleCreateTemplate} className="p-5 sm:p-6">
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div>
                  <label className="mb-1.5 block text-xs font-bold uppercase tracking-wider text-slate-700">
                    Template Title
                  </label>
                  <input
                    required
                    maxLength={150}
                    value={title}
                    onChange={(event) => setTitle(event.target.value)}
                    placeholder="e.g. Python Developer Assessment 2026"
                    className="w-full rounded border border-slate-300 bg-slate-50 px-3.5 py-2.5 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-[#0f2557] focus:bg-white"
                  />
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-bold uppercase tracking-wider text-slate-700">
                    Interview Type
                  </label>
                  <select
                    value={interviewType}
                    onChange={(event) =>
                      setInterviewType(event.target.value as InterviewType)
                    }
                    className="w-full rounded border border-slate-300 bg-slate-50 px-3.5 py-2.5 text-sm text-slate-900 outline-none focus:border-[#0f2557] focus:bg-white"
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
                  <label className="mb-1.5 block text-xs font-bold uppercase tracking-wider text-slate-700">
                    Difficulty Level
                  </label>
                  <select
                    value={difficulty}
                    onChange={(event) =>
                      setDifficulty(event.target.value as Difficulty)
                    }
                    className="w-full rounded border border-slate-300 bg-slate-50 px-3.5 py-2.5 text-sm text-slate-900 outline-none focus:border-[#0f2557] focus:bg-white"
                  >
                    {["Beginner", "Intermediate", "Advanced"].map((value) => (
                      <option key={value} value={value}>
                        {value}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-bold uppercase tracking-wider text-slate-700">
                    Subject / Domain
                  </label>
                  <select
                    value={domain}
                    onChange={(event) => setDomain(event.target.value)}
                    className="w-full rounded border border-slate-300 bg-slate-50 px-3.5 py-2.5 text-sm text-slate-900 outline-none focus:border-[#0f2557] focus:bg-white"
                  >
                    {domains.map((value) => (
                      <option key={value} value={value}>
                        {value}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-bold uppercase tracking-wider text-slate-700">
                    Number of Questions
                  </label>
                  <select
                    value={questionCount}
                    onChange={(event) =>
                      setQuestionCount(Number(event.target.value) as 5 | 10 | 15)
                    }
                    className="w-full rounded border border-slate-300 bg-slate-50 px-3.5 py-2.5 text-sm text-slate-900 outline-none focus:border-[#0f2557] focus:bg-white"
                  >
                    {[5, 10, 15].map((value) => (
                      <option key={value} value={value}>
                        {value} Questions
                      </option>
                    ))}
                  </select>
                </div>
              </div>

            <div className="mt-5 flex flex-wrap gap-3">
  <button
    type="submit"
    disabled={saving}
    className="inline-flex items-center justify-center gap-2 rounded bg-[#8b1e24] px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-[#70161b] disabled:opacity-50"
  >
    <PlusCircle size={16} />
    {saving
      ? "Saving..."
      : editingTemplateId !== null
        ? "Update Template"
        : "Publish Interview Template"}
  </button>

  {editingTemplateId !== null && (
    <button
      type="button"
      onClick={() => {
        setEditingTemplateId(null);
        setTitle("");
        setInterviewType("Technical");
        setDifficulty("Beginner");
        setDomain("Python");
        setQuestionCount(10);
        setMessage("");
      }}
      className="rounded border border-slate-300 px-5 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-100"
    >
      Cancel Edit
    </button>
  )}
</div>
            </form>

            {/* My Interview Templates */}
            <div className="border-t border-slate-200 p-5 sm:p-6">
              <div className="mb-4">
                <h3 className="text-base font-bold text-slate-900">
                  My Interview Templates
                </h3>
                <p className="mt-1 text-sm text-slate-500">
                  Manage your published interview templates.
                </p>
              </div>

              <div className="relative mb-4">
  <input
    type="search"
    value={templateSearch}
    onChange={(event) => setTemplateSearch(event.target.value)}
    placeholder="Search templates by title, domain, type, or difficulty..."
    aria-label="Search interview templates"
    className="w-full rounded-lg border border-slate-300 bg-slate-50 px-4 py-3 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-[#0f2557] focus:bg-white focus:ring-2 focus:ring-[#0f2557]/10"
  />
</div>
              {myTemplates.length === 0 ? (
                <p className="rounded border border-dashed border-slate-300 p-5 text-center text-sm text-slate-500">
                  No interview templates created yet.
                </p>
              ) : (
                <div className="max-h-[420px] space-y-3 overflow-y-auto overscroll-contain pr-3">
                  {filteredTemplates.map((template) => (
                    <div
                      key={template.id}
                      className="flex flex-col justify-between gap-4 rounded-lg border border-slate-200 bg-slate-50 p-4 sm:flex-row sm:items-center"
                    >
                      <div>
                        <h4 className="font-semibold text-slate-900">
                          {template.title}
                        </h4>
                        <p className="mt-1 text-sm text-slate-600">
                          {template.interview_type} · {template.domain} ·{" "}
                          {template.difficulty} · {template.question_count} Questions
                        </p>
                        <span
                          className={`mt-2 inline-block rounded-full px-2.5 py-1 text-xs font-semibold ${
                            template.is_active
                              ? "bg-green-100 text-green-700"
                              : "bg-slate-200 text-slate-600"
                          }`}
                        >
                          {template.is_active ? "Active" : "Inactive"}
                        </span>
                      </div>

                      <div className="flex flex-wrap gap-2">
                        <button
                          type="button"
                          onClick={() => handleEditTemplate(template)}
                          className="rounded border border-blue-300 px-3 py-2 text-sm font-semibold text-blue-700 hover:bg-blue-50"
                        >
                          Edit
                        </button>

                        <button
                          type="button"
                          onClick={() => void handleToggleTemplateStatus(template)}
                          className="rounded border border-amber-300 px-3 py-2 text-sm font-semibold text-amber-700 hover:bg-amber-50"
                        >
                          {template.is_active ? "Deactivate" : "Activate"}
                        </button>

                        <button
                          type="button"
                          onClick={() => void handleDeleteTemplate(template.id)}
                          className="rounded border border-red-300 px-3 py-2 text-sm font-semibold text-red-700 hover:bg-red-50"
                        >
                          Delete
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

          </section>

          {/* Candidate Performance Analytics */}
          <section
            id="analytics"
            className="scroll-mt-28 overflow-hidden rounded-lg border border-slate-300 bg-white shadow-sm"
          >
            <div className="flex items-center gap-2.5 border-b border-slate-300 bg-[#0f2557] px-5 py-3.5 text-white">
              <BarChart3 size={19} className="text-amber-300" />
              <div>
                <h2 className="text-base font-bold">
                  Candidate Performance Analytics
                </h2>
                <p className="text-xs text-blue-200">
                  Average evaluation scores across your candidate interviews
                </p>
              </div>
            </div>

            <div className="p-5 sm:p-6">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
                {averageCards.map((item) => (
                  <div
                    key={item.label}
                    className={`rounded border border-slate-300 border-t-4 bg-[#f8fafc] p-4 ${item.accent}`}
                  >
                    <p className="text-xs font-bold uppercase text-slate-600">
                      {item.label}
                    </p>
                    <p className="mt-2.5 text-2xl font-extrabold text-[#0f2557]">
                      {loading ? "..." : formatScore(item.value)}
                    </p>
                  </div>
                ))}
              </div>

              <div className="mt-6 overflow-hidden rounded border border-slate-300">
                <div className="border-b border-slate-300 bg-slate-100 px-4 py-3">
                  <h3 className="text-sm font-bold text-[#0f2557]">
                    Candidate Comparative Merit Table
                  </h3>
                  <p className="text-xs text-slate-600">
                    Average scores from completed evaluations under your templates
                  </p>
                </div>

                <div className="max-h-[380px] overflow-auto">
                  <table className="w-full min-w-[850px] text-left text-sm">
                    <thead className="sticky top-0 z-10 bg-[#0f2557] text-white">
                      <tr className="text-xs font-bold uppercase tracking-wider">
                        <th className="px-4 py-3">Candidate</th>
                        <th className="px-4 py-3 text-center">Interviews</th>
                        <th className="px-4 py-3 text-center">Communication</th>
                        <th className="px-4 py-3 text-center">Technical</th>
                        <th className="px-4 py-3 text-center">Professionalism</th>
                        <th className="px-4 py-3 text-center">Overall Score</th>
                      </tr>
                    </thead>

                    <tbody className="divide-y divide-slate-200 bg-white">
                      {analytics?.candidates.map(renderCandidateAnalytics)}

                      {!loading && analytics?.candidates.length === 0 && (
                        <tr>
                          <td
                            colSpan={6}
                            className="px-4 py-10 text-center text-slate-500"
                          >
                            No completed candidate evaluations available yet.
                          </td>
                        </tr>
                      )}

                      {!loading && !analytics?.candidates && (
                        <tr>
                          <td
                            colSpan={6}
                            className="px-4 py-10 text-center text-slate-500"
                          >
                            Candidate analytics are unavailable.
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          </section>

          {/* Interview Sessions and Reports */}
          <section
            id="sessions"
            className="scroll-mt-28 overflow-hidden rounded-lg border border-slate-300 bg-white shadow-sm"
          >
            <div className="flex flex-col justify-between gap-3 border-b border-slate-300 bg-[#0f2557] px-5 py-3.5 text-white sm:flex-row sm:items-center">
              <div className="flex items-center gap-2.5">
                <FileText size={19} className="text-amber-300" />
                <div>
                  <h2 className="text-base font-bold">
                    Interview Sessions &amp; Official Candidate Reports
                  </h2>
                  <p className="text-xs text-blue-200">
                    Sessions conducted under your recruiter templates
                  </p>
                </div>
              </div>

              <button
                onClick={() => void loadDashboard()}
                disabled={loading}
                className="inline-flex items-center justify-center gap-1.5 rounded border border-white/30 bg-white/10 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-white/20 disabled:opacity-50"
              >
                <RefreshCw
                  size={14}
                  className={loading ? "animate-spin" : ""}
                />
                Refresh Sessions
              </button>
            </div>

            <div className="p-5 sm:p-6">
              <div className="overflow-hidden rounded border border-slate-300">
                <div className="max-h-[420px] overflow-auto">
                  <table className="w-full min-w-[1000px] text-left text-sm">
                    <thead className="sticky top-0 z-10 bg-slate-100 text-[#0f2557] border-b border-slate-300">
                      <tr className="text-xs font-bold uppercase tracking-wider">
                        <th className="px-4 py-3">Candidate</th>
                        <th className="px-4 py-3">Template</th>
                        <th className="px-4 py-3">Interview Details</th>
                        <th className="px-4 py-3 text-center">Progress</th>
                        <th className="px-4 py-3">Session Status</th>
                        <th className="px-4 py-3">Evaluation</th>
                        <th className="px-4 py-3">Created</th>
                        <th className="px-4 py-3">Official Report</th>
                      </tr>
                    </thead>

                    <tbody className="divide-y divide-slate-200 bg-white">
                      {sessions.map((session) => {
                        const reportReady =
                          session.status === "completed" &&
                          session.evaluation_status === "completed";

                        return (
                          <tr
                            key={session.session_id}
                            className="transition hover:bg-blue-50/40"
                          >
                            <td className="px-4 py-3.5">
                              <p className="font-bold text-slate-900">
                                {session.candidate_name}
                              </p>
                              <p className="text-xs text-slate-500">
                                {session.candidate_email}
                              </p>
                            </td>

                            <td className="px-4 py-3.5 font-medium text-slate-800">
                              {session.template_title}
                            </td>

                            <td className="px-4 py-3.5 text-slate-700">
                              <span className="font-semibold">{session.interview_type}</span>
                              <p className="text-xs text-slate-500">
                                {session.domain} · {session.difficulty}
                              </p>
                            </td>

                            <td className="px-4 py-3.5 text-center font-semibold text-slate-800">
                              {session.submitted_count}/{session.question_count}
                            </td>

                            <td className="px-4 py-3.5">
                              <span
                                className={`rounded px-2.5 py-0.5 text-xs font-bold uppercase ${
                                  session.status === "completed"
                                    ? "bg-emerald-100 text-emerald-800"
                                    : "bg-amber-100 text-amber-800"
                                }`}
                              >
                                {session.status}
                              </span>
                            </td>

                            <td className="px-4 py-3.5 font-medium text-slate-700">
                              {session.evaluation_status || "Pending"}
                            </td>

                            <td className="whitespace-nowrap px-4 py-3.5 text-xs text-slate-600">
                              {formatDate(session.created_at)}
                            </td>

                            <td className="px-4 py-3.5">
                              <button
                                disabled={
                                  !reportReady ||
                                  reportLoading === session.session_id
                                }
                                onClick={() =>
                                  void handleDownloadReport(session.session_id)
                                }
                                className="inline-flex items-center gap-1.5 rounded bg-[#0f2557] px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-[#19387d] disabled:cursor-not-allowed disabled:opacity-40"
                              >
                                <Download size={14} />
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
                            className="px-4 py-10 text-center text-slate-500"
                          >
                            No interview sessions found for your templates yet.
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          </section>

          {/* Footer */}
          <footer className="flex flex-col justify-between gap-2 border-t-2 border-slate-300 py-4 text-xs font-medium text-slate-600 sm:flex-row sm:items-center">
            <p>© {new Date().getFullYear()} SmartHire AI · Official Recruiter Workspace.</p>
            <p className="truncate">Signed in as: {user?.email || "Recruiter"}</p>
          </footer>
        </main>
      </div>
    </div>
  );
};

export default RecruiterDashboard;
