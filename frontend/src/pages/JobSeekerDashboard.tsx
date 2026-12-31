import {
  getNotifications,
  markNotificationAsRead,
  type NotificationItem,
} from "../services/notificationService";
import {
  getCandidatePerformanceAnalytics,
  type CandidatePerformanceAnalytics,
} from "../services/interviewService";
import { useEffect, useState, type ChangeEvent } from "react";
import { useNavigate } from "react-router-dom";
import {
  FileText,
  UserRound,
  Bell,
  LogOut,
  Upload,
  Trash2,
  BrainCircuit,
  ArrowRight,
  Sparkles,
  ScanSearch,
  BriefcaseBusiness,
  LoaderCircle,
  GraduationCap,
  Code2,
  LayoutDashboard,
  Menu,
  X,
  ChartNoAxesCombined,
  Clock,
  ShieldCheck,
} from "lucide-react";

import { useAuth } from "../context/AuthContext";

import {
  uploadResume,
  getMyResumes,
  deleteResume,
  parseResume,
  type ParsedResume,
} from "../services/resumeService";

type Resume = Awaited<ReturnType<typeof getMyResumes>>[number];

const JobSeekerDashboard = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const [resumes, setResumes] = useState<Resume[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [parsingResumeId, setParsingResumeId] = useState<number | null>(null);
  const [parsedResume, setParsedResume] = useState<ParsedResume | null>(null);

  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [notificationsLoading, setNotificationsLoading] = useState(true);
  const [notificationsError, setNotificationsError] = useState("");

  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [analytics, setAnalytics] =
    useState<CandidatePerformanceAnalytics | null>(null);

  const [analyticsLoading, setAnalyticsLoading] = useState(true);
  const [analyticsError, setAnalyticsError] = useState("");

  const loadResumes = async () => {
    try {
      setError("");
      const data = await getMyResumes();
      setResumes(data);
    } catch {
      setError("Unable to load resumes.");
    } finally {
      setLoading(false);
    }
  };

  const loadAnalytics = async () => {
    try {
      setAnalyticsError("");
      const data = await getCandidatePerformanceAnalytics();
      setAnalytics(data);
    } catch {
      setAnalyticsError("Unable to load performance analytics.");
    } finally {
      setAnalyticsLoading(false);
    }
  };

  const loadNotifications = async () => {
    try {
      setNotificationsError("");
      const data = await getNotifications();
      setNotifications(data.notifications);
    } catch {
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
    loadResumes();
  }, []);

  useEffect(() => {
    loadAnalytics();
  }, []);

  useEffect(() => {
    loadNotifications();
  }, []);

  useEffect(() => {
    const handleScroll = (event: Event) => {
      const target = event.target;

      if (
        target instanceof Element &&
        target.closest(".notification-dropdown")
      ) {
        return;
      }

      setNotificationsOpen(false);
    };

    window.addEventListener("scroll", handleScroll, true);

    return () => {
      window.removeEventListener("scroll", handleScroll, true);
    };
  }, []);

  const handleUpload = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = "";

    if (!file) return;

    const extension = file.name.split(".").pop()?.toLowerCase();

    if (!["pdf", "docx"].includes(extension || "")) {
      setError("Only PDF and DOCX files are allowed.");
      return;
    }

    if (file.size > 5 * 1024 * 1024) {
      setError("File size must not exceed 5 MB.");
      return;
    }

    try {
      setUploading(true);
      setError("");
      setMessage("");
      setParsedResume(null);

      await uploadResume(file);

      setMessage("Resume uploaded successfully!");
      await loadResumes();
    } catch (err: any) {
      setError(
        err.response?.data?.detail ||
          "Resume upload failed. Please try again."
      );
    } finally {
      setUploading(false);
    }
  };

  const handleParse = async (resumeId: number) => {
    try {
      setParsingResumeId(resumeId);
      setError("");
      setMessage("");
      setParsedResume(null);

      const result = await parseResume(resumeId);

      setParsedResume(result);
      setMessage("Resume analyzed successfully!");
    } catch (err: any) {
      const detail =
        err.response?.data?.detail ||
        err.response?.data?.message ||
        err.message;

      setError(
        typeof detail === "string"
          ? detail
          : "Resume parsing failed. Please try again."
      );
    } finally {
      setParsingResumeId(null);
    }
  };

  const handleDelete = async (resumeId: number) => {
    try {
      setError("");
      setMessage("");

      await deleteResume(resumeId);

      if (parsedResume?.resume_id === resumeId) {
        setParsedResume(null);
      }

      setMessage("Resume deleted successfully!");
      await loadResumes();
    } catch {
      setError("Unable to delete resume.");
    }
  };

  const unreadCount = notifications.filter((item) => !item.is_read).length;

  const navigationItems = [
    { label: "Overview", href: "#overview", icon: LayoutDashboard },
    { label: "Performance", href: "#performance", icon: ChartNoAxesCombined },
    { label: "My Resumes", href: "#resumes", icon: FileText },
    { label: "Interview History", href: "/interviews/history", icon: Clock },
  ];

  const [isAIInterviewOpen, setIsAIInterviewOpen] = useState(false);

  const Sidebar = () => (
    <aside className="flex h-full flex-col border-r border-slate-300 bg-[#0f2557] text-white">
      <div className="flex h-20 items-center gap-3 border-b-4 border-[#8b1e24] bg-[#09183a] px-5">
        <div className="flex h-10 w-10 items-center justify-center rounded border border-amber-400/40 bg-[#8b1e24] text-white">
          <BrainCircuit size={22} />
        </div>
        <div>
          <h1 className="text-base font-extrabold tracking-tight">SMARTHIRE AI</h1>
          <p className="text-[11px] font-medium text-blue-200">Candidate Portal</p>
        </div>
      </div>

      <div className="px-4 pt-6">
        <p className="mb-2.5 border-b border-white/15 pb-1.5 px-2 text-[11px] font-bold uppercase tracking-wider text-blue-200">
          Candidate Navigation
        </p>
        <nav className="space-y-1.5">
          {navigationItems.map((item) => {
            const isHistory = item.label === "Interview History";

            return (
              <button
                key={item.label}
                onClick={() => {
                  setMobileMenuOpen(false);

                  if (isHistory) {
                    navigate(item.href);
                  } else {
                    document.querySelector(item.href)?.scrollIntoView({
                      behavior: "smooth",
                    });
                  }
                }}
                className="flex w-full items-center gap-3 rounded px-3 py-2.5 text-left text-sm font-medium text-blue-100 transition hover:bg-[#8b1e24] hover:text-white"
              >
                <item.icon size={18} />
                {item.label}
              </button>
            );
          })}

          {/* AI Interview Dropdown */}
          <button
            onClick={() => setIsAIInterviewOpen(!isAIInterviewOpen)}
            className="flex w-full items-center justify-between rounded px-3 py-2.5 text-left text-sm font-medium text-blue-100 transition hover:bg-[#8b1e24] hover:text-white"
          >
            <span className="flex items-center gap-3">
              <BrainCircuit size={18} />
              AI Interview
            </span>
            <span className="text-xs font-bold">{isAIInterviewOpen ? "▲" : "▼"}</span>
          </button>

          {isAIInterviewOpen && (
            <div className="ml-4 space-y-1 border-l-2 border-amber-400/60 pl-3">
              <button
                onClick={() => {
                  setMobileMenuOpen(false);
                  navigate("/interviews/setup");
                }}
                className="w-full rounded px-3 py-2 text-left text-xs font-semibold text-blue-200 transition hover:bg-white/10 hover:text-white"
              >
                Mock Interview
              </button>

              <button
                onClick={() => {
                  setMobileMenuOpen(false);
                  navigate("/recruiter-interviews");
                }}
                className="w-full rounded px-3 py-2 text-left text-xs font-semibold text-blue-200 transition hover:bg-white/10 hover:text-white"
              >
                Recruiter Interview
              </button>
            </div>
          )}
        </nav>
      </div>

      <div className="mt-auto border-t border-white/15 bg-[#09183a] p-4">
        <div className="mb-3 flex items-center gap-3 rounded border border-white/15 bg-white/5 p-2.5">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded bg-[#8b1e24] text-sm font-bold text-white">
            {(user?.full_name || "U").charAt(0).toUpperCase()}
          </div>
          <div className="min-w-0">
            <p className="truncate text-sm font-bold text-white">
              {user?.full_name || "User"}
            </p>
            <p className="truncate text-xs text-blue-200">Registered Candidate</p>
          </div>
        </div>

        <button
          onClick={logout}
          className="flex w-full items-center justify-center gap-2 rounded border border-red-400/40 bg-[#8b1e24] px-3 py-2.5 text-sm font-semibold text-white transition hover:bg-[#70161b]"
        >
          <LogOut size={16} />
          Logout
        </button>
      </div>
    </aside>
  );

  return (
    <div className="min-h-screen bg-[#f4f6f9] text-slate-900">
      <div className="flex min-h-screen">
        <div className="hidden w-64 shrink-0 lg:block">
          <div className="fixed left-0 top-0 h-screen w-64">
            <Sidebar />
          </div>
        </div>

        {mobileMenuOpen && (
          <div className="fixed inset-0 z-50 lg:hidden">
            <button
              aria-label="Close navigation"
              onClick={() => setMobileMenuOpen(false)}
              className="absolute inset-0 bg-slate-950/60"
            />
            <div className="relative h-full w-72 max-w-[85vw]">
              <button
                onClick={() => setMobileMenuOpen(false)}
                className="absolute right-3 top-5 z-10 rounded p-1.5 text-white hover:bg-white/10"
                aria-label="Close menu"
              >
                <X size={20} />
              </button>
              <Sidebar />
            </div>
          </div>
        )}

        <div className="min-w-0 flex-1">
          {/* Official Institutional Top Header */}
          <header className="sticky top-0 z-30 border-b-4 border-[#8b1e24] bg-white shadow-sm">
            <div className="flex h-20 items-center justify-between px-4 md:px-8">
              <div className="flex items-center gap-3">
                <button
                  onClick={() => setMobileMenuOpen(true)}
                  className="rounded border border-slate-300 p-2 text-[#0f2557] hover:bg-slate-100 lg:hidden"
                  aria-label="Open menu"
                >
                  <Menu size={21} />
                </button>
                <div>
                  <div className="flex items-center gap-2">
                    <ShieldCheck size={16} className="text-[#8b1e24]" />
                    <p className="text-base font-extrabold text-[#0f2557] sm:text-lg">
                      Candidate Examination &amp; Assessment Dashboard
                    </p>
                  </div>
                  <p className="hidden text-xs text-slate-600 sm:block">
                    SmartHire AI · Official Candidate Workspace &amp; Resume Verification
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-3">
                <div className="relative">
                  <button
                    type="button"
                    onClick={() => setNotificationsOpen((previous) => !previous)}
                    className="relative rounded border border-slate-300 bg-slate-50 p-2.5 text-[#0f2557] transition hover:border-[#0f2557] hover:bg-white"
                    aria-label="Notifications"
                    aria-expanded={notificationsOpen}
                  >
                    <Bell size={18} />

                    {unreadCount > 0 && (
                      <span className="absolute -right-1.5 -top-1.5 flex h-5 min-w-5 items-center justify-center rounded-full bg-[#8b1e24] px-1 text-[10px] font-bold text-white ring-2 ring-white">
                        {unreadCount}
                      </span>
                    )}
                  </button>

                  {notificationsOpen && (
                    <div className="notification-dropdown absolute right-0 top-full z-50 mt-2 w-[min(360px,calc(100vw-2rem))] rounded-lg border border-slate-300 bg-white p-4 shadow-xl">
                      <div className="mb-3 flex items-center justify-between border-b border-slate-200 pb-2.5">
                        <h3 className="text-sm font-bold text-[#0f2557]">
                          Official Notifications
                        </h3>
                        <span className="rounded bg-red-50 px-2.5 py-0.5 text-xs font-bold text-[#8b1e24]">
                          {unreadCount} unread
                        </span>
                      </div>

                      {notificationsLoading ? (
                        <p className="py-5 text-center text-sm text-slate-500">
                          Loading notifications...
                        </p>
                      ) : notificationsError ? (
                        <p className="py-5 text-center text-sm text-red-700">
                          {notificationsError}
                        </p>
                      ) : notifications.length === 0 ? (
                        <p className="py-5 text-center text-sm text-slate-500">
                          No notifications yet.
                        </p>
                      ) : (
                        <div className="max-h-80 space-y-2.5 overflow-y-auto overscroll-contain pr-1">
                          {notifications.map((item) => (
                            <div
                              key={item.id}
                              className={`rounded border p-3 ${
                                item.is_read
                                  ? "border-slate-200 bg-slate-50"
                                  : "border-blue-300 bg-blue-50/70"
                              }`}
                            >
                              <div className="flex items-start justify-between gap-2">
                                <h4 className="text-sm font-bold text-slate-900">
                                  {item.title}
                                </h4>

                                {!item.is_read && (
                                  <span className="rounded bg-[#8b1e24] px-2 py-0.5 text-[10px] font-bold uppercase text-white">
                                    New
                                  </span>
                                )}
                              </div>

                              <p className="mt-1.5 text-xs leading-relaxed text-slate-700">
                                {item.message}
                              </p>

                              {!item.is_read && (
                                <button
                                  type="button"
                                  onClick={() => handleMarkAsRead(item.id)}
                                  className="mt-2 text-xs font-bold text-[#0f2557] hover:underline"
                                >
                                  Mark as read
                                </button>
                              )}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </div>

                <div className="hidden items-center gap-2.5 border-l border-slate-300 pl-4 sm:flex">
                  <div className="flex h-9 w-9 items-center justify-center rounded bg-[#0f2557] text-sm font-bold text-white">
                    {(user?.full_name || "U").charAt(0).toUpperCase()}
                  </div>
                  <div className="max-w-44">
                    <p className="truncate text-sm font-bold text-slate-900">
                      {user?.full_name || "User"}
                    </p>
                    <p className="text-xs font-medium text-slate-500">Candidate ID</p>
                  </div>
                </div>
              </div>
            </div>
          </header>

          <main className="mx-auto max-w-[1500px] space-y-6 p-4 md:p-7">
            {/* Overview Header Panel */}
            <section id="overview" className="scroll-mt-28 space-y-5">
              <div className="flex flex-col justify-between gap-4 rounded-lg border border-slate-300 bg-white p-5 shadow-sm md:flex-row md:items-center md:p-6">
                <div>
                  <span className="inline-block rounded bg-blue-50 px-2.5 py-0.5 text-xs font-bold uppercase tracking-wider text-[#0f2557]">
                    Candidate Workspace
                  </span>
                  <h2 className="mt-1.5 text-2xl font-extrabold text-[#0f2557]">
                    Welcome back, {user?.full_name || "User"}!
                  </h2>
                  <p className="mt-1 text-sm text-slate-600">
                    Manage your resumes, attend scheduled recruiter interviews, and review performance scorecards.
                  </p>
                </div>

                <button
                  onClick={() => navigate("/interviews")}
                  className="inline-flex items-center justify-center gap-2 rounded bg-[#0f2557] px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-[#19387d]"
                >
                  <BrainCircuit size={18} />
                  Start AI Interview
                  <ArrowRight size={16} />
                </button>
              </div>

              {/* Action Banners Grid */}
              <div className="grid gap-5 lg:grid-cols-2">
                {/* Recruiter Interviews Box */}
                <div className="flex flex-col justify-between rounded-lg border border-slate-300 border-t-4 border-t-[#8b1e24] bg-white p-6 shadow-sm">
                  <div>
                    <div className="mb-3 inline-flex items-center gap-2 rounded bg-red-50 px-3 py-1 text-xs font-bold uppercase tracking-wider text-[#8b1e24]">
                      <BriefcaseBusiness size={14} />
                      Recruiter Interviews
                    </div>

                    <h3 className="text-xl font-bold text-slate-900">
                      Explore Recruiter Opportunities
                    </h3>

                    <p className="mt-2 text-sm leading-relaxed text-slate-600">
                      Participate in official assessments created by recruiters and showcase your verified skills.
                    </p>

                    <div className="mt-4 flex flex-wrap gap-4 text-xs font-semibold text-slate-700">
                      <span className="flex items-center gap-1.5">
                        <BriefcaseBusiness size={14} className="text-[#8b1e24]" />
                        Recruiter Created
                      </span>
                      <span className="flex items-center gap-1.5">
                        <Sparkles size={14} className="text-[#0f2557]" />
                        Recruitment Interviews
                      </span>
                    </div>
                  </div>

                  <div className="mt-5 border-t border-slate-200 pt-4">
                    <button
                      type="button"
                      onClick={() => navigate("/recruiter-interviews")}
                      className="inline-flex items-center gap-2 rounded bg-[#8b1e24] px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-[#70161b]"
                    >
                      View Recruiter Interviews
                      <ArrowRight size={16} />
                    </button>
                  </div>
                </div>

                {/* Smart Interview Practice Box */}
                <div className="flex flex-col justify-between rounded-lg border border-slate-300 border-t-4 border-t-[#0f2557] bg-white p-6 shadow-sm">
                  <div>
                    <div className="mb-3 inline-flex items-center gap-2 rounded bg-blue-50 px-3 py-1 text-xs font-bold uppercase tracking-wider text-[#0f2557]">
                      <Sparkles size={14} />
                      Smart Interview Practice
                    </div>

                    <h3 className="text-xl font-bold text-slate-900">
                      Prepare for Your Next Interview
                    </h3>

                    <p className="mt-2 text-sm leading-relaxed text-slate-600">
                      Practice technical, HR, behavioral, and aptitude rounds with configurable difficulty and AI evaluation.
                    </p>

                    <div className="mt-4 flex flex-wrap gap-4 text-xs font-semibold text-slate-700">
                      <span className="flex items-center gap-1.5">
                        <Sparkles size={14} className="text-[#0f2557]" />
                        Multiple Interview Types
                      </span>
                      <span className="flex items-center gap-1.5">
                        <Sparkles size={14} className="text-[#8b1e24]" />
                        Flexible Difficulty
                      </span>
                    </div>
                  </div>

                  <div className="mt-5 border-t border-slate-200 pt-4">
                    <button
                      onClick={() => navigate("/interviews/setup")}
                      className="inline-flex items-center gap-2 rounded bg-[#0f2557] px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-[#19387d]"
                    >
                      Start AI Mock Interview
                      <ArrowRight size={16} />
                    </button>
                  </div>
                </div>
              </div>
            </section>

            {/* Performance Section */}
            <section
              id="performance"
              className="scroll-mt-28 overflow-hidden rounded-lg border border-slate-300 bg-white shadow-sm"
            >
              <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-300 bg-[#0f2557] px-5 py-4 text-white">
                <div className="flex items-center gap-3">
                  <ChartNoAxesCombined size={21} className="text-amber-300" />
                  <div>
                    <h3 className="text-base font-bold sm:text-lg">
                      Performance Overview &amp; Scorecard
                    </h3>
                    <p className="text-xs text-blue-200">
                      Track your AI interview performance and score history
                    </p>
                  </div>
                </div>

                <button
                  onClick={loadAnalytics}
                  disabled={analyticsLoading}
                  className="rounded border border-white/30 bg-white/10 px-3.5 py-1.5 text-xs font-semibold text-white transition hover:bg-white/20 disabled:opacity-50"
                >
                  {analyticsLoading ? "Loading..." : "Refresh Data"}
                </button>
              </div>

              <div className="p-5 md:p-6">
                {analyticsLoading ? (
                  <p className="py-10 text-center text-sm text-slate-600">
                    Loading performance analytics...
                  </p>
                ) : analyticsError ? (
                  <p className="py-10 text-center text-sm font-medium text-red-700">
                    {analyticsError}
                  </p>
                ) : !analytics || analytics.total_evaluated_interviews === 0 ? (
                  <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-8 text-center">
                    <BrainCircuit size={28} className="mx-auto text-[#0f2557]" />
                    <p className="mt-3 font-bold text-slate-900">
                      No evaluated interviews yet.
                    </p>
                    <p className="mt-1 text-sm text-slate-600">
                      Complete an AI mock interview to generate your official performance scorecard.
                    </p>
                    <button
                      onClick={() => navigate("/interviews")}
                      className="mt-4 rounded bg-[#0f2557] px-4 py-2 text-sm font-semibold text-white hover:bg-[#19387d]"
                    >
                      Start an Interview
                    </button>
                  </div>
                ) : (
                  <div className="grid min-w-0 gap-7 xl:grid-cols-2">
                    {/* LEFT SIDE - PERFORMANCE ANALYTICS */}
                    <div className="min-w-0">
                      <div className="mb-4 flex items-center gap-2 border-b border-slate-200 pb-2">
                        <ChartNoAxesCombined size={18} className="text-[#0f2557]" />
                        <h4 className="text-sm font-bold uppercase tracking-wider text-[#0f2557]">
                          Performance Analytics Summary
                        </h4>
                      </div>

                      <div className="grid gap-3.5 sm:grid-cols-2">
                        {[
                          {
                            title: "Evaluated Interviews",
                            value: analytics.total_evaluated_interviews,
                            icon: FileText,
                          },
                          {
                            title: "Average Overall Score",
                            value: analytics.average_overall_score,
                            icon: ChartNoAxesCombined,
                          },
                          {
                            title: "Communication",
                            value: analytics.average_communication_score,
                            icon: UserRound,
                          },
                          {
                            title: "Technical Relevance",
                            value: analytics.average_technical_relevance_score,
                            icon: Code2,
                          },
                          {
                            title: "Professionalism",
                            value: analytics.average_professionalism_score,
                            icon: BriefcaseBusiness,
                          },
                          {
                            title: "Experimental Delivery Indicator",
                            value: analytics.average_experimental_delivery_indicator,
                            icon: BrainCircuit,
                          },
                        ].map((metric) => (
                          <div
                            key={metric.title}
                            className="rounded border border-slate-300 bg-[#f8fafc] p-4"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <p className="text-xs font-bold uppercase text-slate-600">
                                {metric.title}
                              </p>
                              <metric.icon size={17} className="shrink-0 text-[#8b1e24]" />
                            </div>

                            <h4 className="mt-3 text-2xl font-extrabold text-[#0f2557]">
                              {metric.value === null
                                ? "N/A"
                                : metric.title === "Evaluated Interviews"
                                  ? metric.value
                                  : `${metric.value}/100`}
                            </h4>
                          </div>
                        ))}
                      </div>

                      {/* PERFORMANCE LEVEL BARS */}
                      <div className="mt-5 rounded border border-slate-300 bg-white p-4 sm:p-5">
                        <h4 className="mb-4 border-b border-slate-200 pb-2 text-xs font-bold uppercase tracking-wider text-slate-800">
                          Parameter Proficiency Breakdown
                        </h4>

                        <div className="space-y-4">
                          {[
                            {
                              title: "Communication",
                              value: analytics.average_communication_score,
                            },
                            {
                              title: "Technical Relevance",
                              value: analytics.average_technical_relevance_score,
                            },
                            {
                              title: "Professionalism",
                              value: analytics.average_professionalism_score,
                            },
                            {
                              title: "Experimental Delivery Indicator",
                              value: analytics.average_experimental_delivery_indicator,
                            },
                          ].map((metric) => {
                            const score =
                              metric.value === null || metric.value === undefined
                                ? null
                                : Math.max(0, Math.min(100, Number(metric.value)));

                            const grade =
                              score === null
                                ? "Not enough data"
                                : score < 40
                                  ? "Needs Improvement"
                                  : score < 60
                                    ? "Fair"
                                    : score < 75
                                      ? "Good"
                                      : score < 90
                                        ? "Very Good"
                                        : "Excellent";

                            const barColor =
                              score === null
                                ? "bg-slate-300"
                                : score < 40
                                  ? "bg-red-600"
                                  : score < 60
                                    ? "bg-orange-600"
                                    : score < 75
                                      ? "bg-amber-600"
                                      : score < 90
                                        ? "bg-[#0f2557]"
                                        : "bg-emerald-700";

                            const messageColor =
                              score === null
                                ? "text-slate-500"
                                : score < 40
                                  ? "text-red-700"
                                  : score < 60
                                    ? "text-orange-700"
                                    : score < 75
                                      ? "text-amber-700"
                                      : score < 90
                                        ? "text-[#0f2557]"
                                        : "text-emerald-700";

                            return (
                              <div key={metric.title}>
                                <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
                                  <span className="text-xs font-bold text-slate-800">
                                    {metric.title}
                                  </span>

                                  <div className="flex items-center gap-2">
                                    <span className="text-xs font-extrabold text-slate-900">
                                      {score === null ? "N/A" : `${metric.value}/100`}
                                    </span>
                                    <span className={`text-xs font-bold ${messageColor}`}>
                                      ({grade})
                                    </span>
                                  </div>
                                </div>

                                <div className="h-2.5 w-full overflow-hidden rounded-sm bg-slate-200">
                                  <div
                                    className={`h-full transition-all duration-500 ${barColor}`}
                                    style={{
                                      width: score === null ? "0%" : `${score}%`,
                                    }}
                                  />
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    </div>

                    {/* RIGHT SIDE - INTERVIEW SCORE HISTORY */}
                    <div className="min-w-0">
                      <div className="mb-4 flex items-center gap-2 border-b border-slate-200 pb-2">
                        <Clock size={18} className="text-[#8b1e24]" />
                        <h4 className="text-sm font-bold uppercase tracking-wider text-[#0f2557]">
                          Interview Score History
                        </h4>
                      </div>

                      <div className="max-h-[520px] space-y-3 overflow-y-auto overscroll-contain pr-1">
                        {analytics.score_history.length === 0 ? (
                          <div className="rounded border border-dashed border-slate-300 bg-slate-50 p-7 text-center">
                            <Clock size={26} className="mx-auto text-slate-400" />
                            <p className="mt-3 text-sm text-slate-600">
                              No interview score history available.
                            </p>
                          </div>
                        ) : (
                          [...analytics.score_history].reverse().map((item) => (
                            <div
                              key={item.session_id}
                              className="rounded border border-slate-300 bg-[#f8fafc] p-4"
                            >
                              <div className="flex flex-wrap items-center justify-between gap-3">
                                <div className="min-w-0">
                                  <p className="font-bold text-slate-900">
                                    {item.interview_type} - {item.domain}
                                  </p>
                                  <p className="mt-0.5 text-xs font-medium text-slate-500">
                                    Date:{" "}
                                    {item.date
                                      ? new Date(item.date).toLocaleDateString()
                                      : "Date unavailable"}
                                  </p>
                                </div>

                                <p className="shrink-0 rounded bg-white px-2.5 py-1 text-base font-extrabold text-[#0f2557] border border-slate-300">
                                  {item.overall_score === null
                                    ? "N/A"
                                    : `${item.overall_score}/100`}
                                </p>
                              </div>

                              <div className="mt-3 h-2 overflow-hidden rounded-sm bg-slate-200">
                                <div
                                  className="h-full bg-[#0f2557] transition-all"
                                  style={{
                                    width: `${Math.max(
                                      0,
                                      Math.min(100, item.overall_score ?? 0)
                                    )}%`,
                                  }}
                                />
                              </div>
                            </div>
                          ))
                        )}
                      </div>
                    </div>
                  </div>
                )}
              </div>
            </section>

            {/* Resumes Section */}
            <section
              id="resumes"
              className="scroll-mt-28 overflow-hidden rounded-lg border border-slate-300 bg-white shadow-sm"
            >
              <div className="flex items-center gap-3 border-b border-slate-300 bg-[#0f2557] px-5 py-4 text-white">
                <FileText size={21} className="text-amber-300" />
                <div>
                  <h3 className="text-base font-bold sm:text-lg">
                    Resume Repository &amp; AI Parsing
                  </h3>
                  <p className="text-xs text-blue-200">
                    Upload, manage, and extract structured credentials from your resume
                  </p>
                </div>
              </div>

              <div className="p-5 md:p-6">
                <label className="flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed border-[#0f2557]/40 bg-slate-50 p-7 text-center transition hover:border-[#0f2557] hover:bg-blue-50/40">
                  <div className="flex h-12 w-12 items-center justify-center rounded border border-slate-300 bg-white text-[#0f2557] shadow-sm">
                    {uploading ? (
                      <LoaderCircle size={24} className="animate-spin" />
                    ) : (
                      <Upload size={24} />
                    )}
                  </div>
                  <span className="mt-3 text-sm font-bold text-slate-900">
                    {uploading ? "Uploading Document..." : "Click to Upload Official Resume"}
                  </span>
                  <span className="mt-1 text-xs font-medium text-slate-600">
                    Supported Formats: PDF or DOCX (Maximum Size: 5 MB)
                  </span>
                  <input
                    type="file"
                    accept=".pdf,.docx"
                    className="hidden"
                    disabled={uploading}
                    onChange={handleUpload}
                  />
                </label>

                {message && (
                  <p className="mt-4 rounded border border-emerald-300 bg-emerald-50 px-4 py-2.5 text-sm font-medium text-emerald-800">
                    {message}
                  </p>
                )}

                {error && (
                  <p className="mt-4 rounded border border-red-300 bg-red-50 px-4 py-2.5 text-sm font-medium text-red-800">
                    {error}
                  </p>
                )}

                <div className="mt-6">
                  <div className="mb-3 flex items-center justify-between border-b border-slate-200 pb-2">
                    <h4 className="text-sm font-bold uppercase tracking-wider text-[#0f2557]">
                      Uploaded Documents
                    </h4>
                    <span className="rounded bg-slate-100 px-2.5 py-0.5 text-xs font-bold text-slate-700 border border-slate-300">
                      {resumes.length} file(s)
                    </span>
                  </div>

                  {loading ? (
                    <p className="text-sm text-slate-600">Loading resumes...</p>
                  ) : resumes.length === 0 ? (
                    <div className="rounded border border-dashed border-slate-300 p-7 text-center">
                      <FileText className="mx-auto text-slate-400" size={28} />
                      <p className="mt-2 text-sm text-slate-600">
                        No resumes uploaded yet.
                      </p>
                    </div>
                  ) : (
                    <div className="space-y-2.5">
                      {resumes.map((resume) => (
                        <div
                          key={resume.id}
                          className="flex flex-col justify-between gap-3 rounded border border-slate-300 bg-[#f8fafc] p-4 sm:flex-row sm:items-center"
                        >
                          <div className="flex min-w-0 items-center gap-3">
                            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded border border-slate-300 bg-white text-[#0f2557]">
                              <FileText size={20} />
                            </div>
                            <div className="min-w-0">
                              <p className="truncate font-bold text-slate-900">
                                {resume.original_filename}
                              </p>
                              <p className="mt-0.5 text-xs font-medium text-slate-500">
                                {resume.file_type} · Uploaded:{" "}
                                {new Date(resume.uploaded_at).toLocaleDateString()}
                              </p>
                            </div>
                          </div>

                          <div className="flex shrink-0 items-center gap-2">
                            <button
                              onClick={() => handleParse(resume.id)}
                              disabled={parsingResumeId !== null || uploading}
                              className="flex items-center gap-2 rounded bg-[#0f2557] px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-[#19387d] disabled:cursor-not-allowed disabled:opacity-50"
                            >
                              {parsingResumeId === resume.id ? (
                                <>
                                  <LoaderCircle size={15} className="animate-spin" />
                                  Analyzing...
                                </>
                              ) : (
                                <>
                                  <ScanSearch size={15} />
                                  Analyze Resume
                                </>
                              )}
                            </button>

                            <button
                              onClick={() => handleDelete(resume.id)}
                              disabled={parsingResumeId !== null}
                              className="rounded border border-red-300 bg-red-50 p-2 text-[#8b1e24] transition hover:bg-red-100 disabled:opacity-50"
                              title="Delete resume"
                            >
                              <Trash2 size={17} />
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {parsedResume && (
                  <div className="mt-7 space-y-6 border-t-2 border-[#0f2557] pt-6">
                    <div className="flex items-center gap-3">
                      <div className="flex h-10 w-10 items-center justify-center rounded bg-[#0f2557] text-white">
                        <BrainCircuit size={21} />
                      </div>
                      <div>
                        <h3 className="text-base font-extrabold text-[#0f2557]">
                          AI Resume Extraction Report
                        </h3>
                        <p className="text-xs font-medium text-slate-600">
                          Document: {parsedResume.filename}
                        </p>
                      </div>
                    </div>

                    <div className="grid gap-4 sm:grid-cols-2">
                      <div className="rounded border border-slate-300 bg-slate-50 p-4">
                        <p className="text-xs font-bold uppercase text-slate-600">
                          Extracted Characters
                        </p>
                        <h4 className="mt-1.5 text-2xl font-extrabold text-[#0f2557]">
                          {parsedResume.character_count.toLocaleString()}
                        </h4>
                      </div>
                      <div className="rounded border border-slate-300 bg-slate-50 p-4">
                        <p className="text-xs font-bold uppercase text-slate-600">
                          Technical Skills Identified
                        </p>
                        <h4 className="mt-1.5 text-2xl font-extrabold text-[#8b1e24]">
                          {parsedResume.skills.length}
                        </h4>
                      </div>
                    </div>

                    <div>
                      <h4 className="mb-3 flex items-center gap-2 border-b border-slate-200 pb-2 text-sm font-bold uppercase tracking-wider text-[#0f2557]">
                        <Sparkles className="text-[#8b1e24]" size={17} />
                        Technical Skills
                      </h4>
                      {parsedResume.skills.length === 0 ? (
                        <p className="text-sm text-slate-600">
                          No technical skills were identified in this resume.
                        </p>
                      ) : (
                        <div className="grid gap-3 sm:grid-cols-2">
                          {parsedResume.skills.map((skill, index) => (
                            <div
                              key={`${skill.name}-${index}`}
                              className="rounded border border-slate-300 bg-[#f8fafc] p-3.5"
                            >
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <span className="font-bold text-[#0f2557]">
                                  {skill.name}
                                </span>
                                <span className="rounded border border-slate-300 bg-white px-2 py-0.5 text-xs font-medium text-slate-600">
                                  {skill.category.replace(/_/g, " ")}
                                </span>
                              </div>
                              <p className="mt-1.5 text-xs leading-relaxed text-slate-700">
                                <span className="font-semibold">Evidence:</span> {skill.evidence}
                              </p>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>

                    <div>
                      <h4 className="mb-3 flex items-center gap-2 border-b border-slate-200 pb-2 text-sm font-bold uppercase tracking-wider text-[#0f2557]">
                        <GraduationCap className="text-emerald-700" size={18} />
                        Academic Qualifications
                      </h4>
                      {parsedResume.education.length === 0 ? (
                        <p className="text-sm text-slate-600">
                          No education details were identified in this resume.
                        </p>
                      ) : (
                        <div className="space-y-3">
                          {parsedResume.education.map((education, index) => (
                            <div
                              key={`${education.institution}-${index}`}
                              className="rounded border border-slate-300 bg-[#f8fafc] p-4"
                            >
                              <h5 className="font-bold text-slate-900">
                                {education.degree}
                              </h5>
                              <p className="mt-0.5 text-sm font-medium text-slate-700">
                                {education.field_of_study}
                              </p>
                              <p className="mt-1 text-xs font-semibold text-[#0f2557]">
                                {education.institution}
                              </p>
                              <div className="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-xs text-slate-600">
                                <span>
                                  <strong>Duration:</strong> {education.start_year} -{" "}
                                  {education.graduation_year}
                                </span>
                                {education.cgpa_or_percentage && (
                                  <span>
                                    <strong>CGPA / Percentage:</strong>{" "}
                                    {education.cgpa_or_percentage}
                                  </span>
                                )}
                              </div>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>

                    <div>
                      <h4 className="mb-3 flex items-center gap-2 border-b border-slate-200 pb-2 text-sm font-bold uppercase tracking-wider text-[#0f2557]">
                        <Code2 className="text-[#0f2557]" size={18} />
                        Technologies &amp; Tools
                      </h4>
                      {parsedResume.technologies.length === 0 ? (
                        <p className="text-sm text-slate-600">
                          No technologies were identified in this resume.
                        </p>
                      ) : (
                        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                          {parsedResume.technologies.map((technology, index) => (
                            <div
                              key={`${technology.name}-${index}`}
                              className="rounded border border-slate-300 bg-[#f8fafc] p-3.5"
                            >
                              <p className="font-bold text-slate-900">
                                {technology.name}
                              </p>
                              <span className="mt-1.5 inline-block rounded border border-slate-300 bg-white px-2.5 py-0.5 text-xs text-slate-600">
                                {technology.category}
                              </span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>

                    <div>
                      <h4 className="mb-3 flex items-center gap-2 border-b border-slate-200 pb-2 text-sm font-bold uppercase tracking-wider text-[#0f2557]">
                        <BriefcaseBusiness className="text-[#8b1e24]" size={18} />
                        Work Experience &amp; Internships
                      </h4>
                      {parsedResume.experiences.length === 0 ? (
                        <p className="text-sm text-slate-600">
                          No work experience or internships were identified in this resume.
                        </p>
                      ) : (
                        <div className="space-y-3">
                          {parsedResume.experiences.map((experience, index) => (
                            <div
                              key={`${experience.organization}-${index}`}
                              className="rounded border border-slate-300 bg-[#f8fafc] p-4"
                            >
                              <div className="flex flex-wrap items-start justify-between gap-2">
                                <div>
                                  <h5 className="font-bold text-slate-900">
                                    {experience.job_title}
                                  </h5>
                                  <p className="text-sm font-semibold text-[#0f2557]">
                                    {experience.organization}
                                  </p>
                                </div>
                                <span className="rounded border border-slate-300 bg-white px-2.5 py-0.5 text-xs font-semibold text-slate-700">
                                  {experience.experience_type.replace(/_/g, " ")}
                                </span>
                              </div>
                              <p className="mt-2 text-xs font-medium text-slate-500">
                                {experience.start_date} - {experience.end_date}
                              </p>
                              <p className="mt-2 text-sm leading-relaxed text-slate-700">
                                {experience.description}
                              </p>
                              <p className="mt-2 text-xs text-slate-600">
                                <strong>Evidence:</strong> {experience.evidence}
                              </p>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>

                    <details className="rounded border border-slate-300 bg-slate-50 p-4">
                      <summary className="cursor-pointer text-sm font-bold text-[#0f2557] hover:underline">
                        View Extracted Raw Resume Text
                      </summary>
                      <pre className="mt-3 max-h-96 overflow-auto whitespace-pre-wrap break-words rounded border border-slate-200 bg-white p-3 text-xs leading-relaxed text-slate-700">
                        {parsedResume.extracted_text}
                      </pre>
                    </details>
                  </div>
                )}
              </div>
            </section>

            <footer className="border-t-2 border-slate-300 py-4 text-center text-xs font-medium text-slate-600">
              SmartHire AI Candidate Portal · Registered Account: {user?.email}
            </footer>
          </main>
        </div>
      </div>
    </div>
  );
};

export default JobSeekerDashboard;
