import { useEffect, useMemo, useState } from "react";
import {
  Activity,
  BarChart3,
  Bell,
  BriefcaseBusiness,
  CheckCircle2,
  ChevronDown,
  Clock,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  RefreshCw,
  Save,
  Search,
  Settings,
  ShieldCheck,
  Users,
  UserCheck,
  X,
  BrainCircuit,
  ClipboardList,
} from "lucide-react";

import { useAuth } from "../context/AuthContext";
import {
  getAdminUsers,
  updateAdminUserStatus,
  getAdminActivities,
  getAdminAnalytics,
  getAdminPlatformSettings,
  updateAdminPlatformSettings,
  getAdminAIConfiguration,
  updateAdminAIConfiguration,
  type AdminUser,
  type AdminUserRole,
  type AdminActivity,
  type AdminPlatformAnalytics,
  type AdminPlatformSettings,
  type AdminAIConfiguration,
} from "../services/adminService";

const AdminDashboard = () => {
  const { user, logout } = useAuth();

  const [users, setUsers] = useState<AdminUser[]>([]);
  const [activities, setActivities] = useState<AdminActivity[]>([]);
  const [analytics, setAnalytics] =
    useState<AdminPlatformAnalytics | null>(null);

  const [platformSettings, setPlatformSettings] =
    useState<AdminPlatformSettings | null>(null);

  const [maxResumeSize, setMaxResumeSize] = useState(5);
  const [allowedFormats, setAllowedFormats] = useState<string[]>([
    "pdf",
    "docx",
  ]);

  const [aiConfiguration, setAIConfiguration] =
    useState<AdminAIConfiguration | null>(null);
  const [aiEnabled, setAIEnabled] = useState(true);

  const [selectedRole, setSelectedRole] = useState("all");
  const [userSearch, setUserSearch] = useState("");

  const [loading, setLoading] = useState(true);
  const [activitiesLoading, setActivitiesLoading] = useState(true);
  const [analyticsLoading, setAnalyticsLoading] = useState(true);
  const [settingsLoading, setSettingsLoading] = useState(true);
  const [settingsSaving, setSettingsSaving] = useState(false);
  const [aiLoading, setAILoading] = useState(true);
  const [aiSaving, setAISaving] = useState(false);

  const [updatingUserId, setUpdatingUserId] =
    useState<number | null>(null);

  const [error, setError] = useState("");
  const [activityError, setActivityError] = useState("");
  const [analyticsError, setAnalyticsError] = useState("");
  const [settingsError, setSettingsError] = useState("");
  const [aiError, setAIError] = useState("");

  const [message, setMessage] = useState("");
  const [settingsMessage, setSettingsMessage] = useState("");
  const [aiMessage, setAIMessage] = useState("");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [activeNav, setActiveNav] = useState("overview");

  const fetchUsers = async () => {
    try {
      setLoading(true);
      setError("");

      const data = await getAdminUsers();
      setUsers(data);
    } catch (err) {
      console.error("Failed to fetch users:", err);
      setError("Unable to load users. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  const fetchActivities = async () => {
    try {
      setActivitiesLoading(true);
      setActivityError("");

      const data = await getAdminActivities(100);
      setActivities(data);
    } catch (err) {
      console.error("Failed to fetch activities:", err);
      setActivityError("Unable to load system activities.");
    } finally {
      setActivitiesLoading(false);
    }
  };

  const fetchAnalytics = async () => {
    try {
      setAnalyticsLoading(true);
      setAnalyticsError("");

      const data = await getAdminAnalytics();
      setAnalytics(data);
    } catch (err) {
      console.error("Failed to fetch analytics:", err);
      setAnalyticsError("Unable to load platform analytics.");
    } finally {
      setAnalyticsLoading(false);
    }
  };

  const fetchPlatformSettings = async () => {
    try {
      setSettingsLoading(true);
      setSettingsError("");

      const data = await getAdminPlatformSettings();

      setPlatformSettings(data);
      setMaxResumeSize(data.max_resume_size_mb);
      setAllowedFormats(data.allowed_resume_extensions);
    } catch (err: any) {
      console.error("Failed to fetch platform settings:", err);

      setSettingsError(
        err.response?.data?.detail ||
          err.message ||
          "Unable to load platform settings."
      );
    } finally {
      setSettingsLoading(false);
    }
  };

  const fetchAIConfiguration = async () => {
    try {
      setAILoading(true);
      setAIError("");

      const data = await getAdminAIConfiguration();

      setAIConfiguration(data);
      setAIEnabled(data.ai_resume_extraction_enabled);
    } catch (err: any) {
      console.error("Failed to fetch AI configuration:", err);

      setAIError(
        err.response?.data?.detail ||
          err.message ||
          "Unable to load AI configuration."
      );
    } finally {
      setAILoading(false);
    }
  };

  const handleFormatChange = (format: string) => {
    setAllowedFormats((previous) =>
      previous.includes(format)
        ? previous.filter((item) => item !== format)
        : [...previous, format]
    );
  };

  const handleSaveSettings = async () => {
    if (
      !Number.isInteger(maxResumeSize) ||
      maxResumeSize < 1 ||
      maxResumeSize > 20
    ) {
      setSettingsError(
        "Resume size must be a whole number between 1 MB and 20 MB."
      );
      return;
    }

    if (allowedFormats.length === 0) {
      setSettingsError("Select at least one supported resume format.");
      return;
    }

    try {
      setSettingsSaving(true);
      setSettingsError("");
      setSettingsMessage("");

      const updated = await updateAdminPlatformSettings({
        max_resume_size_mb: maxResumeSize,
        allowed_resume_extensions: allowedFormats,
      });

      setPlatformSettings(updated);
      setMaxResumeSize(updated.max_resume_size_mb);
      setAllowedFormats(updated.allowed_resume_extensions);

      setSettingsMessage("Platform settings updated successfully.");
    } catch (err: any) {
      console.error("Failed to update platform settings:", err);

      setSettingsError(
        err.response?.data?.detail ||
          err.message ||
          "Unable to save platform settings."
      );
    } finally {
      setSettingsSaving(false);
    }
  };

  const handleSaveAIConfiguration = async () => {
    try {
      setAISaving(true);
      setAIError("");
      setAIMessage("");

      const updated = await updateAdminAIConfiguration({
        ai_resume_extraction_enabled: aiEnabled,
      });

      setAIConfiguration(updated);
      setAIEnabled(updated.ai_resume_extraction_enabled);

      setAIMessage(
        updated.ai_resume_extraction_enabled
          ? "AI resume extraction has been enabled successfully."
          : "AI resume extraction has been disabled successfully."
      );

      fetchActivities();
    } catch (err: any) {
      console.error("Failed to update AI configuration:", err);

      setAIError(
        err.response?.data?.detail ||
          err.message ||
          "Unable to update AI configuration."
      );
    } finally {
      setAISaving(false);
    }
  };

  useEffect(() => {
    fetchUsers();
    fetchActivities();
    fetchAnalytics();
    fetchPlatformSettings();
    fetchAIConfiguration();
  }, []);

  const handleStatusChange = async (item: AdminUser) => {
    const nextStatus = !item.is_active;
    const action = nextStatus ? "activate" : "deactivate";

    const confirmed = window.confirm(
      `Are you sure you want to ${action} ${item.full_name}'s account?`
    );

    if (!confirmed) return;

    try {
      setUpdatingUserId(item.id);
      setError("");
      setMessage("");

      const updatedUser = await updateAdminUserStatus(
        item.id,
        nextStatus
      );

      setUsers((previousUsers) =>
        previousUsers.map((existingUser) =>
          existingUser.id === updatedUser.id
            ? updatedUser
            : existingUser
        )
      );

      setMessage(
        `${updatedUser.full_name}'s account has been ${
          nextStatus ? "activated" : "deactivated"
        } successfully.`
      );

      fetchActivities();
      fetchAnalytics();
    } catch (err: any) {
      console.error("Failed to update account status:", err);

      setError(
        err.response?.data?.detail ||
          "Unable to update account status. Please try again."
      );
    } finally {
      setUpdatingUserId(null);
    }
  };

  const filteredUsers = useMemo(() => {
    return users.filter((item) => {
      const matchesRole =
        selectedRole === "all" || item.role === selectedRole;

      const search = userSearch.toLowerCase().trim();
      const matchesSearch =
        !search ||
        item.full_name.toLowerCase().includes(search) ||
        item.email.toLowerCase().includes(search);

      return matchesRole && matchesSearch;
    });
  }, [users, selectedRole, userSearch]);

  const stats = [
    {
      title: "Total Users",
      value: analytics?.total_users,
      icon: Users,
      accent: "border-l-[#0b4f8a]",
      iconBg: "bg-blue-50 text-[#0b4f8a]",
    },
    {
      title: "Candidates",
      value: analytics?.total_candidates,
      icon: UserCheck,
      accent: "border-l-[#f4b400]",
      iconBg: "bg-amber-50 text-amber-600",
    },
    {
      title: "Recruiters",
      value: analytics?.total_recruiters,
      icon: BriefcaseBusiness,
      accent: "border-l-emerald-600",
      iconBg: "bg-emerald-50 text-emerald-700",
    },
    {
      title: "Admins",
      value: analytics?.total_admins,
      icon: ShieldCheck,
      accent: "border-l-[#0b4f8a]",
      iconBg: "bg-blue-50 text-[#0b4f8a]",
    },
    {
      title: "Total Resumes",
      value: analytics?.total_resumes,
      icon: FileText,
      accent: "border-l-[#f4b400]",
      iconBg: "bg-amber-50 text-amber-600",
    },
    {
      title: "Total Interviews",
      value: analytics?.total_interviews,
      icon: ClipboardList,
      accent: "border-l-emerald-600",
      iconBg: "bg-emerald-50 text-emerald-700",
    },
    {
      title: "Completed Interviews",
      value: analytics?.completed_interviews,
      icon: CheckCircle2,
      accent: "border-l-emerald-600",
      iconBg: "bg-emerald-50 text-emerald-700",
    },
    {
      title: "Active Interviews",
      value: analytics?.active_interviews,
      icon: Clock,
      accent: "border-l-[#f4b400]",
      iconBg: "bg-amber-50 text-amber-600",
    },
    {
      title: "Total Evaluations",
      value: analytics?.total_evaluations,
      icon: BarChart3,
      accent: "border-l-[#0b4f8a]",
      iconBg: "bg-blue-50 text-[#0b4f8a]",
    },
  ];

  const performanceStats = [
    {
      title: "Overall Score",
      value: analytics?.average_overall_score,
      barColor: "bg-[#0b4f8a]",
    },
    {
      title: "Communication",
      value: analytics?.average_communication_score,
      barColor: "bg-[#f4b400]",
    },
    {
      title: "Technical",
      value: analytics?.average_technical_score,
      barColor: "bg-emerald-600",
    },
    {
      title: "Professionalism",
      value: analytics?.average_professionalism_score,
      barColor: "bg-[#0b4f8a]",
    },
  ];

  const getRoleLabel = (role: AdminUserRole) => {
    if (role === "job_seeker") return "Candidate";
    if (role === "recruiter") return "Recruiter";
    return "Admin";
  };

  const navItems = [
    { label: "Overview", icon: LayoutDashboard, target: "overview" },
    { label: "User Management", icon: Users, target: "users" },
    { label: "Analytics", icon: BarChart3, target: "analytics" },
    { label: "Platform Settings", icon: Settings, target: "settings" },
    { label: "AI Configuration", icon: BrainCircuit, target: "ai-settings" },
    { label: "Activity Logs", icon: Activity, target: "activities" },
  ];

  const closeSidebar = () => setSidebarOpen(false);

  return (
    <div className="min-h-screen bg-[#eef2f6] text-slate-800">
      {/* Mobile sidebar backdrop */}
      {sidebarOpen && (
        <button
          aria-label="Close sidebar"
          onClick={closeSidebar}
          className="fixed inset-0 z-40 bg-slate-950/45 lg:hidden"
        />
      )}

      {/* JKBOSE-themed Navy Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-[260px] flex-col bg-[#0b4f8a] text-white shadow-md transition-transform duration-300 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        } lg:translate-x-0`}
      >
        <div className="flex h-[74px] items-center justify-between border-b border-white/15 bg-[#083b68] px-5">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded bg-[#f4b400] text-slate-950 shadow-sm">
              <BrainCircuit size={22} />
            </div>
            <div>
              <p className="text-base font-bold tracking-tight">SmartHire AI</p>
              <p className="text-[10px] font-semibold tracking-[0.16em] text-amber-300">
                ADMIN PORTAL
              </p>
            </div>
          </div>

          <button
            onClick={closeSidebar}
            className="rounded p-1.5 text-blue-100 hover:bg-white/10 lg:hidden"
            aria-label="Close menu"
          >
            <X size={20} />
          </button>
        </div>

        <div className="px-4 pb-2 pt-5">
          <p className="px-3 text-[10px] font-bold uppercase tracking-[0.16em] text-amber-300">
            Admin Workspace
          </p>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = activeNav === item.target;

            return (
              <a
                key={item.target}
                href={`#${item.target}`}
                onClick={() => {
                  setActiveNav(item.target);
                  closeSidebar();
                }}
                className={`flex items-center gap-3 rounded px-3.5 py-2.5 text-sm transition ${
                  isActive
                    ? "border-l-4 border-[#f4b400] bg-white/15 font-semibold text-white"
                    : "text-blue-100 hover:bg-white/10 hover:text-white"
                }`}
              >
                <Icon size={17} />
                {item.label}
              </a>
            );
          })}
        </nav>

        <div className="border-t border-white/15 bg-[#083b68] p-4">
          <div className="mb-3 flex items-center gap-3 rounded bg-white/10 p-2.5">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#f4b400] text-sm font-bold text-slate-950">
              {user?.full_name?.charAt(0)?.toUpperCase() || "A"}
            </div>
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold">
                {user?.full_name || "Administrator"}
              </p>
              <p className="text-[11px] text-blue-200">System Admin</p>
            </div>
          </div>

          <button
            onClick={logout}
            className="flex w-full items-center justify-center gap-2 rounded bg-white/10 px-3 py-2 text-xs font-semibold text-amber-200 transition hover:bg-red-600 hover:text-white"
          >
            <LogOut size={15} />
            Sign Out
          </button>
        </div>
      </aside>

      {/* Main area */}
      <div className="min-h-screen lg:pl-[260px]">
        {/* Top JKBOSE-style Latest Update Ticker */}
        <div className="flex items-center border-b border-amber-500 bg-[#f4b400] text-slate-900">
          <div className="shrink-0 bg-[#083b68] px-4 py-2 text-[11px] font-bold uppercase tracking-wider text-white">
            Latest Update
          </div>
          <div className="flex items-center gap-2 overflow-x-auto whitespace-nowrap px-4 py-1.5 text-xs font-semibold">
            <span className="rounded-full bg-red-600 px-2 py-0.5 text-[10px] font-bold uppercase text-white">
              Live
            </span>
            <span>
              SmartHire AI Administration Console — Real-time user controls,
              platform analytics, and AI extraction status.
            </span>
          </div>
        </div>

        {/* Top navigation */}
        <header className="sticky top-0 z-30 flex h-[68px] items-center justify-between border-b border-slate-200 bg-white px-4 shadow-sm sm:px-7">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setSidebarOpen(true)}
              className="rounded border border-slate-300 p-2 text-slate-700 hover:bg-slate-50 lg:hidden"
              aria-label="Open menu"
            >
              <Menu size={19} />
            </button>

            <div>
              <p className="text-sm font-bold text-[#0b4f8a]">
                Admin Dashboard
              </p>
              <p className="hidden text-xs text-slate-500 sm:block">
                Manage SmartHire AI platform operations &amp; configurations
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            <div className="hidden items-center gap-2 rounded border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs text-slate-600 md:flex">
              <Search size={14} className="text-[#0b4f8a]" />
              <span>Admin Control Desk</span>
            </div>

            <button
              onClick={fetchActivities}
              title="Refresh notifications and activities"
              className="relative rounded border border-slate-300 bg-white p-2 text-[#0b4f8a] transition hover:bg-blue-50"
            >
              <Bell size={17} />
              {activities.length > 0 && (
                <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-red-600" />
              )}
            </button>

            <div className="hidden items-center gap-2 border-l border-slate-200 pl-3 sm:flex">
              <div className="flex h-8 w-8 items-center justify-center rounded-full bg-[#0b4f8a] text-xs font-bold text-white">
                {user?.full_name?.charAt(0)?.toUpperCase() || "A"}
              </div>
              <div className="hidden xl:block">
                <p className="max-w-[140px] truncate text-xs font-bold text-slate-800">
                  {user?.full_name || "Administrator"}
                </p>
                <p className="text-[11px] text-slate-500">Administrator</p>
              </div>
              <ChevronDown size={14} className="text-slate-400" />
            </div>
          </div>
        </header>

        <main className="mx-auto max-w-[1520px] space-y-6 px-4 py-6 sm:px-7">
          {/* Welcome banner */}
          <section id="overview" className="scroll-mt-24">
            <div className="overflow-hidden rounded border border-slate-200 bg-white shadow-sm">
              <div className="flex items-center justify-between bg-[#0b4f8a] px-5 py-2.5 text-white">
                <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider">
                  <ShieldCheck size={15} className="text-[#f4b400]" />
                  <span>Administrator Workspace Notice</span>
                </div>
                <span className="rounded bg-[#f4b400] px-2.5 py-0.5 text-[11px] font-bold text-slate-950">
                  ACTIVE
                </span>
              </div>

              <div className="border-l-4 border-l-[#f4b400] p-5 sm:p-6">
                <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
                  <div>
                    <h1 className="text-xl font-bold text-[#0b4f8a] sm:text-2xl">
                      Welcome back, {user?.full_name || "Admin"}!
                    </h1>
                    <p className="mt-1 max-w-2xl text-sm text-slate-600">
                      Monitor platform statistics, manage registered accounts,
                      configure resume &amp; AI settings, and inspect system
                      activity logs.
                    </p>
                  </div>

                  <div className="flex flex-wrap gap-2.5">
                    <a
                      href="#users"
                      className="rounded bg-[#0b4f8a] px-4 py-2 text-xs font-bold uppercase tracking-wide text-white shadow-sm transition hover:bg-[#083b68]"
                    >
                      Manage Users
                    </a>
                    <a
                      href="#analytics"
                      className="rounded border border-[#0b4f8a] bg-blue-50 px-4 py-2 text-xs font-bold uppercase tracking-wide text-[#0b4f8a] transition hover:bg-blue-100"
                    >
                      View Analytics
                    </a>
                  </div>
                </div>
              </div>
            </div>
          </section>

          {/* Platform metrics */}
          <section className="overflow-hidden rounded border border-slate-200 bg-white shadow-sm">
            <div className="flex flex-col justify-between gap-2 bg-[#0b4f8a] px-5 py-3 text-white sm:flex-row sm:items-center">
              <div>
                <h2 className="text-sm font-bold uppercase tracking-wider">
                  Key Platform Statistics
                </h2>
                <p className="text-xs text-blue-100">
                  Live database metrics across SmartHire AI
                </p>
              </div>

              <button
                onClick={fetchAnalytics}
                disabled={analyticsLoading}
                className="inline-flex items-center gap-1.5 rounded bg-white px-3 py-1.5 text-xs font-bold text-[#0b4f8a] transition hover:bg-amber-50 disabled:opacity-50"
              >
                <RefreshCw
                  size={13}
                  className={analyticsLoading ? "animate-spin" : ""}
                />
                Refresh Analytics
              </button>
            </div>

            <div className="p-5">
              {analyticsError && (
                <div className="mb-4 rounded border-l-4 border-red-600 bg-red-50 p-3 text-xs font-medium text-red-800">
                  {analyticsError}
                </div>
              )}

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
                {stats.map((stat) => {
                  const Icon = stat.icon;

                  return (
                    <div
                      key={stat.title}
                      className={`flex items-center justify-between rounded border border-slate-200 border-l-4 ${stat.accent} bg-slate-50/60 p-4 transition hover:bg-white`}
                    >
                      <div>
                        <p className="text-xs font-bold uppercase tracking-wide text-slate-500">
                          {stat.title}
                        </p>
                        <p className="mt-1 text-2xl font-bold text-[#0b4f8a]">
                          {analyticsLoading
                            ? "..."
                            : analyticsError
                              ? "N/A"
                              : stat.value ?? "N/A"}
                        </p>
                        <p className="mt-0.5 text-[11px] text-slate-400">
                          Platform total
                        </p>
                      </div>

                      <div
                        className={`flex h-10 w-10 shrink-0 items-center justify-center rounded ${stat.iconBg}`}
                      >
                        <Icon size={20} />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </section>

          {/* Interview performance */}
          <section
            id="analytics"
            className="scroll-mt-24 overflow-hidden rounded border border-slate-200 bg-white shadow-sm"
          >
            <div className="flex flex-col justify-between gap-2 bg-[#0b4f8a] px-5 py-3 text-white sm:flex-row sm:items-center">
              <div className="flex items-center gap-2">
                <BarChart3 size={16} className="text-[#f4b400]" />
                <h2 className="text-sm font-bold uppercase tracking-wider">
                  Interview Performance Averages
                </h2>
              </div>

              <span className="w-fit rounded bg-[#f4b400] px-2.5 py-0.5 text-[11px] font-bold text-slate-950">
                EVALUATION METRICS
              </span>
            </div>

            <div className="p-5">
              <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-4">
                {performanceStats.map((stat) => {
                  const value =
                    stat.value === null || stat.value === undefined
                      ? null
                      : Number(stat.value);

                  const progress =
                    value === null
                      ? 0
                      : Math.max(0, Math.min(100, value));

                  return (
                    <div
                      key={stat.title}
                      className="rounded border border-slate-200 bg-slate-50 p-4"
                    >
                      <div className="mb-2 flex items-baseline justify-between gap-2">
                        <p className="text-xs font-bold uppercase text-slate-600">
                          {stat.title}
                        </p>
                        <p className="text-lg font-bold text-[#0b4f8a]">
                          {analyticsLoading
                            ? "..."
                            : analyticsError || value === null
                              ? "N/A"
                              : value.toFixed(2)}
                        </p>
                      </div>

                      <div className="h-2.5 overflow-hidden rounded-full bg-slate-200">
                        <div
                          className={`h-full rounded-full transition-all duration-500 ${stat.barColor}`}
                          style={{ width: `${progress}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>

              <p className="mt-4 border-t border-slate-100 pt-3 text-xs text-slate-500">
                Scores are averages of available evaluation records. N/A means
                no score is currently available.
              </p>
            </div>
          </section>

          {/* User management */}
          <section
            id="users"
            className="scroll-mt-24 overflow-hidden rounded border border-slate-200 bg-white shadow-sm"
          >
            <div className="flex flex-col justify-between gap-2 bg-[#0b4f8a] px-5 py-3 text-white sm:flex-row sm:items-center">
              <div>
                <h2 className="text-sm font-bold uppercase tracking-wider">
                  User Management Directory
                </h2>
                <p className="text-xs text-blue-100">
                  Search, filter, and toggle account status for platform users
                </p>
              </div>

              <button
                onClick={fetchUsers}
                disabled={loading}
                className="inline-flex items-center gap-1.5 rounded bg-white px-3 py-1.5 text-xs font-bold text-[#0b4f8a] transition hover:bg-amber-50 disabled:opacity-50"
              >
                <RefreshCw
                  size={13}
                  className={loading ? "animate-spin" : ""}
                />
                Refresh Users
              </button>
            </div>

            <div className="p-5">
              <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
                <div className="relative w-full md:max-w-md">
                  <Search
                    size={15}
                    className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
                  />
                  <input
                    type="text"
                    value={userSearch}
                    onChange={(e) => setUserSearch(e.target.value)}
                    placeholder="Search user by name or email..."
                    className="w-full rounded border border-slate-300 bg-white py-2 pl-9 pr-4 text-sm text-slate-800 outline-none focus:border-[#0b4f8a]"
                  />
                </div>

                <select
                  value={selectedRole}
                  onChange={(e) => setSelectedRole(e.target.value)}
                  className="w-full rounded border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 outline-none focus:border-[#0b4f8a] md:w-52"
                >
                  <option value="all">All Users</option>
                  <option value="job_seeker">Candidates</option>
                  <option value="recruiter">Recruiters</option>
                  <option value="admin">Admins</option>
                </select>
              </div>

              {error && (
                <div className="mt-4 rounded border-l-4 border-red-600 bg-red-50 p-3 text-xs font-medium text-red-800">
                  {error}
                </div>
              )}

              {message && (
                <div className="mt-4 flex items-center gap-2 rounded border-l-4 border-emerald-600 bg-emerald-50 p-3 text-xs font-medium text-emerald-800">
                  <CheckCircle2 size={15} />
                  <span>{message}</span>
                </div>
              )}

              {loading ? (
                <div className="py-12 text-center text-sm text-slate-500">
                  Loading users...
                </div>
              ) : !error && filteredUsers.length === 0 ? (
                <div className="py-12 text-center text-sm text-slate-500">
                  No users found.
                </div>
              ) : !error ? (
                <div className="mt-4 max-h-[380px] overflow-auto rounded border border-slate-200">
                  <table className="w-full min-w-[820px] border-collapse text-left text-sm">
                    <thead>
                      <tr className="border-b border-slate-200 bg-slate-100 text-xs font-bold uppercase text-slate-700">
                        <th className="px-4 py-3">User</th>
                        <th className="px-4 py-3">Role</th>
                        <th className="px-4 py-3">Verification</th>
                        <th className="px-4 py-3">Status</th>
                        <th className="px-4 py-3">Joined</th>
                        <th className="px-4 py-3">Action</th>
                      </tr>
                    </thead>

                    <tbody className="divide-y divide-slate-200">
                      {filteredUsers.map((item) => (
                        <tr
                          key={item.id}
                          className="transition hover:bg-blue-50/40"
                        >
                          <td className="px-4 py-3">
                            <div className="flex items-center gap-2.5">
                              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-blue-100 text-xs font-bold text-[#0b4f8a]">
                                {item.full_name.charAt(0).toUpperCase()}
                              </div>
                              <div>
                                <p className="font-semibold text-slate-800">
                                  {item.full_name}
                                </p>
                                <p className="text-xs text-slate-500">
                                  {item.email}
                                </p>
                              </div>
                            </div>
                          </td>

                          <td className="px-4 py-3">
                            <span className="rounded bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700">
                              {getRoleLabel(item.role)}
                            </span>
                          </td>

                          <td className="px-4 py-3">
                            <span
                              className={`inline-flex items-center gap-1.5 text-xs font-semibold ${
                                item.is_verified
                                  ? "text-emerald-700"
                                  : "text-amber-700"
                              }`}
                            >
                              <span
                                className={`h-2 w-2 rounded-full ${
                                  item.is_verified
                                    ? "bg-emerald-600"
                                    : "bg-amber-500"
                                }`}
                              />
                              {item.is_verified ? "Verified" : "Pending"}
                            </span>
                          </td>

                          <td className="px-4 py-3">
                            <span
                              className={`rounded px-2.5 py-0.5 text-xs font-bold ${
                                item.is_active
                                  ? "bg-emerald-100 text-emerald-800"
                                  : "bg-red-100 text-red-700"
                              }`}
                            >
                              {item.is_active ? "Active" : "Inactive"}
                            </span>
                          </td>

                          <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-600">
                            {item.created_at
                              ? new Date(item.created_at).toLocaleDateString()
                              : "N/A"}
                          </td>

                          <td className="px-4 py-3">
                            {item.id === user?.id ? (
                              <span className="text-xs font-semibold text-slate-400">
                                Current Admin
                              </span>
                            ) : (
                              <button
                                onClick={() => handleStatusChange(item)}
                                disabled={updatingUserId === item.id}
                                className={`rounded px-3 py-1.5 text-xs font-bold transition disabled:opacity-50 ${
                                  item.is_active
                                    ? "bg-red-600 text-white hover:bg-red-700"
                                    : "bg-emerald-600 text-white hover:bg-emerald-700"
                                }`}
                              >
                                {updatingUserId === item.id
                                  ? "Updating..."
                                  : item.is_active
                                    ? "Deactivate"
                                    : "Activate"}
                              </button>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : null}

              <div className="mt-3 flex flex-col justify-between gap-1 text-xs text-slate-500 sm:flex-row">
                <p>
                  Showing {filteredUsers.length} of {users.length} users
                </p>
                <p>Account status changes take effect immediately.</p>
              </div>
            </div>
          </section>

          {/* 2-Column Split: Platform Settings & AI Configuration */}
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
            {/* Platform settings */}
            <section
              id="settings"
              className="scroll-mt-24 overflow-hidden rounded border border-slate-200 bg-white shadow-sm"
            >
              <div className="flex items-center justify-between bg-[#0b4f8a] px-5 py-3 text-white">
                <div className="flex items-center gap-2">
                  <Settings size={16} className="text-[#f4b400]" />
                  <h2 className="text-sm font-bold uppercase tracking-wider">
                    Platform Settings
                  </h2>
                </div>

                <button
                  onClick={fetchPlatformSettings}
                  disabled={settingsLoading}
                  className="inline-flex items-center gap-1 rounded bg-white px-2.5 py-1 text-xs font-bold text-[#0b4f8a] transition hover:bg-amber-50 disabled:opacity-50"
                >
                  <RefreshCw
                    size={12}
                    className={settingsLoading ? "animate-spin" : ""}
                  />
                  Refresh
                </button>
              </div>

              <div className="p-5">
                {settingsError && (
                  <div className="mb-4 rounded border-l-4 border-red-600 bg-red-50 p-3 text-xs font-medium text-red-800">
                    {settingsError}
                  </div>
                )}

                {settingsMessage && (
                  <div className="mb-4 rounded border-l-4 border-emerald-600 bg-emerald-50 p-3 text-xs font-medium text-emerald-800">
                    {settingsMessage}
                  </div>
                )}

                {settingsLoading ? (
                  <p className="py-10 text-center text-sm text-slate-500">
                    Loading platform settings...
                  </p>
                ) : platformSettings ? (
                  <div className="space-y-5">
                    <div>
                      <label
                        htmlFor="max-resume-size"
                        className="mb-1.5 block text-xs font-bold uppercase text-slate-700"
                      >
                        Maximum Resume Upload Size
                      </label>
                      <div className="relative">
                        <input
                          id="max-resume-size"
                          type="number"
                          min="1"
                          max="20"
                          step="1"
                          value={maxResumeSize}
                          onChange={(e) =>
                            setMaxResumeSize(Number(e.target.value))
                          }
                          className="w-full rounded border border-slate-300 bg-white px-3.5 py-2 pr-14 text-sm text-slate-800 outline-none focus:border-[#0b4f8a]"
                        />
                        <span className="absolute right-3.5 top-1/2 -translate-y-1/2 text-xs font-bold text-slate-500">
                          MB
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-slate-500">
                        Allowed range: 1 MB to 20 MB.
                      </p>
                    </div>

                    <div>
                      <p className="mb-2 text-xs font-bold uppercase text-slate-700">
                        Allowed Resume Formats
                      </p>
                      <div className="flex flex-wrap gap-3">
                        {["pdf", "docx"].map((format) => (
                          <label
                            key={format}
                            className={`flex cursor-pointer items-center gap-2 rounded border px-4 py-2 text-xs font-bold uppercase transition ${
                              allowedFormats.includes(format)
                                ? "border-[#0b4f8a] bg-blue-50 text-[#0b4f8a]"
                                : "border-slate-300 bg-slate-50 text-slate-500"
                            }`}
                          >
                            <input
                              type="checkbox"
                              checked={allowedFormats.includes(format)}
                              onChange={() => handleFormatChange(format)}
                              className="h-4 w-4 accent-[#0b4f8a]"
                            />
                            <span>{format}</span>
                          </label>
                        ))}
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
                      <button
                        onClick={handleSaveSettings}
                        disabled={settingsSaving}
                        className="inline-flex items-center gap-2 rounded bg-[#0b4f8a] px-4 py-2 text-xs font-bold uppercase tracking-wide text-white transition hover:bg-[#083b68] disabled:opacity-50"
                      >
                        <Save size={14} />
                        {settingsSaving ? "Saving..." : "Save Settings"}
                      </button>

                      <p className="text-[11px] text-slate-400">
                        Updated:{" "}
                        {platformSettings.updated_at
                          ? new Date(
                              platformSettings.updated_at
                            ).toLocaleString()
                          : "N/A"}
                      </p>
                    </div>
                  </div>
                ) : (
                  <p className="py-10 text-center text-sm text-slate-500">
                    Platform settings are unavailable.
                  </p>
                )}
              </div>
            </section>

            {/* AI configuration */}
            <section
              id="ai-settings"
              className="scroll-mt-24 overflow-hidden rounded border border-slate-200 bg-white shadow-sm"
            >
              <div className="flex items-center justify-between bg-[#0b4f8a] px-5 py-3 text-white">
                <div className="flex items-center gap-2">
                  <BrainCircuit size={16} className="text-[#f4b400]" />
                  <h2 className="text-sm font-bold uppercase tracking-wider">
                    AI Configuration
                  </h2>
                </div>

                <button
                  onClick={fetchAIConfiguration}
                  disabled={aiLoading}
                  className="inline-flex items-center gap-1 rounded bg-white px-2.5 py-1 text-xs font-bold text-[#0b4f8a] transition hover:bg-amber-50 disabled:opacity-50"
                >
                  <RefreshCw
                    size={12}
                    className={aiLoading ? "animate-spin" : ""}
                  />
                  Refresh
                </button>
              </div>

              <div className="p-5">
                {aiError && (
                  <div className="mb-4 rounded border-l-4 border-red-600 bg-red-50 p-3 text-xs font-medium text-red-800">
                    {aiError}
                  </div>
                )}

                {aiMessage && (
                  <div className="mb-4 rounded border-l-4 border-emerald-600 bg-emerald-50 p-3 text-xs font-medium text-emerald-800">
                    {aiMessage}
                  </div>
                )}

                {aiLoading ? (
                  <p className="py-10 text-center text-sm text-slate-500">
                    Loading AI configuration...
                  </p>
                ) : aiConfiguration ? (
                  <div className="space-y-4">
                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                      <div className="rounded border border-slate-200 bg-slate-50 p-3">
                        <p className="text-[11px] font-bold uppercase text-slate-500">
                          Provider
                        </p>
                        <p className="mt-1 break-words text-sm font-bold text-[#0b4f8a]">
                          {aiConfiguration.provider}
                        </p>
                      </div>

                      <div className="rounded border border-slate-200 bg-slate-50 p-3">
                        <p className="text-[11px] font-bold uppercase text-slate-500">
                          Model
                        </p>
                        <p className="mt-1 break-all text-sm font-bold text-slate-800">
                          {aiConfiguration.model}
                        </p>
                      </div>

                      <div className="rounded border border-slate-200 bg-slate-50 p-3">
                        <p className="text-[11px] font-bold uppercase text-slate-500">
                          API Key
                        </p>
                        <p
                          className={`mt-1 text-sm font-bold ${
                            aiConfiguration.api_key_configured
                              ? "text-emerald-700"
                              : "text-red-600"
                          }`}
                        >
                          {aiConfiguration.api_key_configured
                            ? "Configured"
                            : "Missing"}
                        </p>
                      </div>
                    </div>

                    {!aiConfiguration.api_key_configured && (
                      <div className="rounded border-l-4 border-[#f4b400] bg-amber-50 p-3 text-xs text-amber-900">
                        The Groq API key is not configured on the backend. AI
                        resume extraction may fail until configured.
                      </div>
                    )}

                    <div className="flex items-center justify-between gap-4 rounded border border-slate-200 bg-slate-50/70 p-3.5">
                      <div>
                        <h3 className="text-sm font-bold text-slate-800">
                          AI Resume Extraction
                        </h3>
                        <p className="text-xs text-slate-500">
                          Process uploaded resumes with AI extraction
                        </p>
                      </div>

                      <label className="flex cursor-pointer items-center gap-2">
                        <input
                          type="checkbox"
                          checked={aiEnabled}
                          onChange={(e) => setAIEnabled(e.target.checked)}
                          className="h-4 w-4 accent-[#0b4f8a]"
                        />
                        <span
                          className={`text-xs font-bold ${
                            aiEnabled ? "text-emerald-700" : "text-red-600"
                          }`}
                        >
                          {aiEnabled ? "Enabled" : "Disabled"}
                        </span>
                      </label>
                    </div>

                    <div className="border-t border-slate-100 pt-3">
                      <button
                        onClick={handleSaveAIConfiguration}
                        disabled={aiSaving}
                        className="inline-flex items-center gap-2 rounded bg-[#0b4f8a] px-4 py-2 text-xs font-bold uppercase tracking-wide text-white transition hover:bg-[#083b68] disabled:opacity-50"
                      >
                        <Save size={14} />
                        {aiSaving ? "Saving..." : "Save AI Configuration"}
                      </button>
                    </div>
                  </div>
                ) : (
                  <p className="py-10 text-center text-sm text-slate-500">
                    AI configuration is unavailable.
                  </p>
                )}
              </div>
            </section>
          </div>

          {/* System activity */}
          <section
            id="activities"
            className="scroll-mt-24 overflow-hidden rounded border border-slate-200 bg-white shadow-sm"
          >
            <div className="flex flex-col justify-between gap-2 bg-[#0b4f8a] px-5 py-3 text-white sm:flex-row sm:items-center">
              <div className="flex items-center gap-2">
                <Activity size={16} className="text-[#f4b400]" />
                <h2 className="text-sm font-bold uppercase tracking-wider">
                  System Activity Logs
                </h2>
              </div>

              <button
                onClick={fetchActivities}
                disabled={activitiesLoading}
                className="inline-flex items-center gap-1.5 rounded bg-white px-3 py-1.5 text-xs font-bold text-[#0b4f8a] transition hover:bg-amber-50 disabled:opacity-50"
              >
                <RefreshCw
                  size={13}
                  className={activitiesLoading ? "animate-spin" : ""}
                />
                Refresh Logs
              </button>
            </div>

            <div className="p-5">
              {activityError && (
                <div className="mb-4 rounded border-l-4 border-red-600 bg-red-50 p-3 text-xs font-medium text-red-800">
                  {activityError}
                </div>
              )}

              {activitiesLoading ? (
                <p className="py-10 text-center text-sm text-slate-500">
                  Loading activities...
                </p>
              ) : !activityError && activities.length === 0 ? (
                <p className="py-10 text-center text-sm text-slate-500">
                  No system activities recorded yet.
                </p>
              ) : !activityError ? (
                <div className="max-h-[380px] overflow-auto rounded border border-slate-200">
                  <table className="w-full min-w-[780px] border-collapse text-left text-sm">
                    <thead>
                      <tr className="border-b border-slate-200 bg-slate-100 text-xs font-bold uppercase text-slate-700">
                        <th className="px-4 py-3">User</th>
                        <th className="px-4 py-3">Activity</th>
                        <th className="px-4 py-3">Details</th>
                        <th className="px-4 py-3">Date &amp; Time</th>
                      </tr>
                    </thead>

                    <tbody className="divide-y divide-slate-200">
                      {activities.map((item) => (
                        <tr
                          key={item.id}
                          className="transition hover:bg-blue-50/40"
                        >
                          <td className="px-4 py-3">
                            <p className="font-semibold text-slate-800">
                              {item.user_name || "Unknown User"}
                            </p>
                            <p className="text-xs text-slate-500">
                              {item.user_email || "N/A"}
                            </p>
                          </td>

                          <td className="px-4 py-3">
                            <span className="inline-flex rounded bg-blue-100 px-2.5 py-1 text-xs font-bold text-[#0b4f8a]">
                              {item.action}
                            </span>
                          </td>

                          <td className="max-w-sm px-4 py-3 text-xs text-slate-600">
                            {item.details || "N/A"}
                          </td>

                          <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-500">
                            {new Date(item.created_at).toLocaleString()}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : null}
            </div>
          </section>

          {/* Footer */}
          <footer className="flex flex-col justify-between gap-2 border-t border-slate-300 py-4 text-xs text-slate-500 sm:flex-row sm:items-center">
            <p>© {new Date().getFullYear()} SmartHire AI. Admin Portal.</p>
            <p className="truncate">Signed in as: {user?.email || "Admin"}</p>
          </footer>
        </main>
      </div>
    </div>
  );
};

export default AdminDashboard;
