
import { useEffect, useMemo, useState } from "react";
import {
  LogOut,
  ShieldCheck,
  Users,
  UserCheck,
  BriefcaseBusiness,
  RefreshCw,
  Activity,
  FileText,
  ClipboardList,
  CheckCircle2,
  Clock,
  BarChart3,
  Settings,
  Save,
  BrainCircuit,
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
  getRecruiterAssignments,
  createRecruiterAssignment,
  deleteRecruiterAssignment,
  type RecruiterAssignment,
  type RecruiterAssignmentCreate,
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
     const [assignments, setAssignments] = useState<RecruiterAssignment[]>([]);
  const [selectedRecruiter, setSelectedRecruiter] = useState("");
  const [selectedCandidate, setSelectedCandidate] = useState("");
  const [assignmentLoading, setAssignmentLoading] = useState(false);
  const [assignmentSaving, setAssignmentSaving] = useState(false);
  const [assignmentError, setAssignmentError] = useState("");
  const [assignmentMessage, setAssignmentMessage] = useState("");
   const loadAssignments = async () => {
    try {
      setAssignmentLoading(true);
      setAssignmentError("");

      const data = await getRecruiterAssignments();
      setAssignments(data);
    } catch (error) {
      console.error("Failed to load assignments:", error);
      setAssignmentError("Unable to load recruiter assignments.");
    } finally {
      setAssignmentLoading(false);
    }
  };

  const handleCreateAssignment = async () => {
    if (!selectedRecruiter || !selectedCandidate) {
      setAssignmentError("Please select both a recruiter and a candidate.");
      return;
    }

    try {
      setAssignmentSaving(true);
      setAssignmentError("");
      setAssignmentMessage("");

      const payload: RecruiterAssignmentCreate = {
        recruiter_id: Number(selectedRecruiter),
        candidate_id: Number(selectedCandidate),
      };

      await createRecruiterAssignment(payload);

      setAssignmentMessage("Candidate assigned successfully.");
      setSelectedRecruiter("");
      setSelectedCandidate("");

      await loadAssignments();
    } catch (error) {
      console.error("Failed to create assignment:", error);
      setAssignmentError(
        "Unable to create assignment. Check whether it already exists."
      );
    } finally {
      setAssignmentSaving(false);
    }
  };

  const handleDeleteAssignment = async (assignmentId: number) => {
    if (!window.confirm("Are you sure you want to remove this assignment?")) {
      return;
    }

    try {
      setAssignmentError("");
      setAssignmentMessage("");

      await deleteRecruiterAssignment(assignmentId);

      setAssignmentMessage("Assignment removed successfully.");
      await loadAssignments();
    } catch (error) {
      console.error("Failed to delete assignment:", error);
      setAssignmentError("Unable to remove assignment.");
    }
  };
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
      setActivityError(
        "Unable to load system activities. Please try again."
      );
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
      setAnalyticsError(
        "Unable to load platform analytics. Please try again."
      );
    } finally {
      setAnalyticsLoading(false);
    }
  };

  const fetchPlatformSettings = async () => {
    try {
      setSettingsLoading(true);
      setSettingsError("");

      const data = await getAdminPlatformSettings();
      const assignmentData = await getRecruiterAssignments();
setAssignments(assignmentData);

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
      setSettingsError(
        "Select at least one supported resume format."
      );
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

      setSettingsMessage(
        "Platform settings updated successfully."
      );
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
    if (selectedRole === "all") return users;

    return users.filter(
      (item) => item.role === selectedRole
    );
  }, [users, selectedRole]);

  const stats = [
    {
      title: "Total Users",
      value: analytics?.total_users,
      icon: Users,
    },
    {
      title: "Candidates",
      value: analytics?.total_candidates,
      icon: UserCheck,
    },
    {
      title: "Recruiters",
      value: analytics?.total_recruiters,
      icon: BriefcaseBusiness,
    },
    {
      title: "Admins",
      value: analytics?.total_admins,
      icon: ShieldCheck,
    },
    {
      title: "Total Resumes",
      value: analytics?.total_resumes,
      icon: FileText,
    },
    {
      title: "Total Interviews",
      value: analytics?.total_interviews,
      icon: ClipboardList,
    },
    {
      title: "Completed Interviews",
      value: analytics?.completed_interviews,
      icon: CheckCircle2,
    },
    {
      title: "Active Interviews",
      value: analytics?.active_interviews,
      icon: Clock,
    },
    {
      title: "Total Evaluations",
      value: analytics?.total_evaluations,
      icon: BarChart3,
    },
  ];

  const performanceStats = [
    {
      title: "Average Overall Score",
      value: analytics?.average_overall_score,
    },
    {
      title: "Communication Score",
      value: analytics?.average_communication_score,
    },
    {
      title: "Technical Score",
      value: analytics?.average_technical_score,
    },
    {
      title: "Professionalism Score",
      value: analytics?.average_professionalism_score,
    },
  ];

  const getRoleLabel = (role: AdminUserRole) => {
    if (role === "job_seeker") return "Candidate";
    if (role === "recruiter") return "Recruiter";

    return "Admin";
  };

  return (
    <div className="min-h-screen bg-[#080d1a] text-white">
      <header className="flex items-center justify-between border-b border-white/10 px-6 py-5">
        <h1 className="text-2xl font-bold text-cyan-400">
          SmartHire AI
        </h1>

        <button
          onClick={logout}
          className="flex items-center gap-2 rounded-lg bg-red-500/10 px-4 py-2 text-red-400 hover:bg-red-500/20"
        >
          <LogOut size={18} />
          Logout
        </button>
      </header>

      <main className="mx-auto max-w-7xl px-6 py-10">
        <div>
          <div className="flex items-center gap-2 text-cyan-400">
            <ShieldCheck size={22} />
            <p>Admin Dashboard</p>
          </div>

          <h2 className="mt-3 text-3xl font-bold">
            Welcome, {user?.full_name || "Admin"}!
          </h2>

          <p className="mt-2 text-gray-400">
            Manage and monitor the SmartHire AI platform.
          </p>
        </div>

        {/* Platform-wide Analytics */}
        <section className="mt-10">
          <div className="mb-5 flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div>
              <h3 className="text-xl font-semibold">
                Platform-wide Analytics
              </h3>
              <p className="mt-1 text-sm text-gray-400">
                Live statistics from the SmartHire AI database.
              </p>
            </div>

            <button
              onClick={fetchAnalytics}
              disabled={analyticsLoading}
              className="flex items-center justify-center gap-2 rounded-lg bg-cyan-500/10 px-4 py-2 text-cyan-400 hover:bg-cyan-500/20 disabled:opacity-50"
            >
              <RefreshCw size={17} />
              Refresh Analytics
            </button>
          </div>

          {analyticsError && (
            <div className="mb-5 rounded-lg border border-red-500/20 bg-red-500/10 p-4 text-red-400">
              {analyticsError}
            </div>
          )}

          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {stats.map((stat) => {
              const Icon = stat.icon;

              return (
                <div
                  key={stat.title}
                  className="rounded-2xl border border-white/10 bg-white/5 p-6"
                >
                  <div className="flex items-center justify-between">
                    <p className="text-gray-400">
                      {stat.title}
                    </p>

                    <Icon
                      className="text-cyan-400"
                      size={22}
                    />
                  </div>

                  <p className="mt-4 text-3xl font-bold">
                    {analyticsLoading
                      ? "..."
                      : analyticsError
                        ? "N/A"
                        : stat.value ?? "N/A"}
                  </p>
                </div>
              );
            })}
          </div>
        </section>

        {/* Interview Performance Analytics */}
        <section className="mt-10 rounded-2xl border border-white/10 bg-white/5 p-6">
          <div className="flex items-center gap-2">
            <BarChart3 className="text-cyan-400" size={22} />

            <h3 className="text-xl font-semibold">
              Interview Performance Analytics
            </h3>
          </div>

          <p className="mt-1 text-sm text-gray-400">
            Average evaluation scores across recorded interview evaluations.
          </p>

          <div className="mt-6 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {performanceStats.map((stat) => (
              <div
                key={stat.title}
                className="rounded-xl border border-white/10 bg-[#111a2d] p-5"
              >
                <p className="text-sm text-gray-400">
                  {stat.title}
                </p>

                <p className="mt-3 text-2xl font-bold text-cyan-400">
                  {analyticsLoading
                    ? "..."
                    : analyticsError
                      ? "N/A"
                      : stat.value === null ||
                          stat.value === undefined
                        ? "N/A"
                        : stat.value.toFixed(2)}
                </p>
              </div>
            ))}
          </div>

          <p className="mt-4 text-xs text-gray-500">
            Scores are averages of available evaluation records.
            N/A means no score is currently available.
          </p>
        </section>

        {/* Platform Settings */}
        <section className="mt-10 rounded-2xl border border-white/10 bg-white/5 p-6">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div>
              <div className="flex items-center gap-2">
                <Settings className="text-cyan-400" size={22} />

                <h3 className="text-xl font-semibold">
                  Platform Settings
                </h3>
              </div>

              <p className="mt-1 text-sm text-gray-400">
                Configure resume upload limits and supported file formats.
              </p>
            </div>

            <button
              onClick={fetchPlatformSettings}
              disabled={settingsLoading}
              className="flex items-center justify-center gap-2 rounded-lg bg-cyan-500/10 px-4 py-2 text-cyan-400 hover:bg-cyan-500/20 disabled:opacity-50"
            >
              <RefreshCw size={17} />
              Refresh Settings
            </button>
          </div>

          {settingsError && (
            <div className="mt-5 rounded-lg border border-red-500/20 bg-red-500/10 p-4 text-red-400">
              {settingsError}
            </div>
          )}

          {settingsMessage && (
            <div className="mt-5 rounded-lg border border-green-500/20 bg-green-500/10 p-4 text-green-400">
              {settingsMessage}
            </div>
          )}

          {settingsLoading ? (
            <p className="py-10 text-center text-gray-400">
              Loading platform settings...
            </p>
          ) : platformSettings ? (
            <div className="mt-6 grid grid-cols-1 gap-6 md:grid-cols-2">
              <div>
                <label
                  htmlFor="max-resume-size"
                  className="mb-2 block text-sm text-gray-300"
                >
                  Maximum Resume Upload Size (MB)
                </label>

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
                  className="w-full rounded-lg border border-white/10 bg-[#111a2d] px-4 py-3 text-white outline-none focus:border-cyan-400"
                />

                <p className="mt-2 text-xs text-gray-500">
                  Allowed range: 1 MB to 20 MB.
                </p>
              </div>

              <div>
                <p className="mb-3 text-sm text-gray-300">
                  Allowed Resume Formats
                </p>

                <div className="flex flex-wrap gap-5">
                  {["pdf", "docx"].map((format) => (
                    <label
                      key={format}
                      className="flex cursor-pointer items-center gap-2 text-gray-300"
                    >
                      <input
                        type="checkbox"
                        checked={allowedFormats.includes(format)}
                        onChange={() => handleFormatChange(format)}
                        className="h-4 w-4 accent-cyan-400"
                      />

                      <span className="uppercase">
                        {format}
                      </span>
                    </label>
                  ))}
                </div>

                <p className="mt-2 text-xs text-gray-500">
                  Select at least one supported format.
                </p>
              </div>

              <div className="md:col-span-2">
                <button
                  onClick={handleSaveSettings}
                  disabled={settingsSaving}
                  className="flex items-center justify-center gap-2 rounded-lg bg-cyan-500 px-5 py-3 font-medium text-[#080d1a] hover:bg-cyan-400 disabled:opacity-50"
                >
                  <Save size={18} />

                  {settingsSaving
                    ? "Saving..."
                    : "Save Settings"}
                </button>
              </div>

              <div className="border-t border-white/10 pt-4 md:col-span-2">
                <p className="text-sm text-gray-400">
                  Last updated:{" "}
                  {platformSettings.updated_at
                    ? new Date(
                        platformSettings.updated_at
                      ).toLocaleString()
                    : "Not available"}
                </p>
              </div>
            </div>
          ) : (
            <p className="py-8 text-center text-gray-400">
              Platform settings are unavailable.
            </p>
          )}
        </section>

        {/* AI Configuration */}
        <section className="mt-10 rounded-2xl border border-white/10 bg-white/5 p-6">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div>
              <div className="flex items-center gap-2">
                <BrainCircuit className="text-cyan-400" size={22} />

                <h3 className="text-xl font-semibold">
                  AI Configuration
                </h3>
              </div>

              <p className="mt-1 text-sm text-gray-400">
                Manage the AI resume extraction service used by SmartHire AI.
              </p>
            </div>

            <button
              onClick={fetchAIConfiguration}
              disabled={aiLoading}
              className="flex items-center justify-center gap-2 rounded-lg bg-cyan-500/10 px-4 py-2 text-cyan-400 hover:bg-cyan-500/20 disabled:opacity-50"
            >
              <RefreshCw size={17} />
              Refresh AI Settings
            </button>
          </div>

          {aiError && (
            <div className="mt-5 rounded-lg border border-red-500/20 bg-red-500/10 p-4 text-red-400">
              {aiError}
            </div>
          )}

          {aiMessage && (
            <div className="mt-5 rounded-lg border border-green-500/20 bg-green-500/10 p-4 text-green-400">
              {aiMessage}
            </div>
          )}

          {aiLoading ? (
            <p className="py-10 text-center text-gray-400">
              Loading AI configuration...
            </p>
          ) : aiConfiguration ? (
            <div className="mt-6 space-y-6">
              <div className="grid grid-cols-1 gap-5 md:grid-cols-3">
                <div className="rounded-xl border border-white/10 bg-[#111a2d] p-5">
                  <p className="text-sm text-gray-400">
                    AI Provider
                  </p>
                  <p className="mt-2 text-lg font-semibold text-cyan-400">
                    {aiConfiguration.provider}
                  </p>
                </div>

                <div className="rounded-xl border border-white/10 bg-[#111a2d] p-5">
                  <p className="text-sm text-gray-400">
                    AI Model
                  </p>
                  <p className="mt-2 break-all text-lg font-semibold text-white">
                    {aiConfiguration.model}
                  </p>
                </div>

                <div className="rounded-xl border border-white/10 bg-[#111a2d] p-5">
                  <p className="text-sm text-gray-400">
                    API Key Status
                  </p>
                  <p
                    className={`mt-2 text-lg font-semibold ${
                      aiConfiguration.api_key_configured
                        ? "text-green-400"
                        : "text-red-400"
                    }`}
                  >
                    {aiConfiguration.api_key_configured
                      ? "Configured"
                      : "Not Configured"}
                  </p>
                </div>
              </div>

              {!aiConfiguration.api_key_configured && (
                <div className="rounded-lg border border-yellow-500/20 bg-yellow-500/10 p-4 text-sm text-yellow-300">
                  The Groq API key is not configured on the backend.
                  AI resume extraction may not work until the server
                  configuration is corrected.
                </div>
              )}

              <div className="rounded-xl border border-white/10 bg-[#111a2d] p-5">
                <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
                  <div>
                    <h4 className="font-semibold text-white">
                      AI Resume Extraction
                    </h4>

                    <p className="mt-1 text-sm text-gray-400">
                      Control whether uploaded resumes can be processed
                      by the AI extraction service.
                    </p>
                  </div>

                  <label className="flex cursor-pointer items-center gap-3">
                    <input
                      type="checkbox"
                      checked={aiEnabled}
                      onChange={(e) =>
                        setAIEnabled(e.target.checked)
                      }
                      className="h-5 w-5 accent-cyan-400"
                    />

                    <span
                      className={`font-medium ${
                        aiEnabled
                          ? "text-green-400"
                          : "text-red-400"
                      }`}
                    >
                      {aiEnabled ? "Enabled" : "Disabled"}
                    </span>
                  </label>
                </div>
              </div>

              <button
                onClick={handleSaveAIConfiguration}
                disabled={aiSaving}
                className="flex items-center justify-center gap-2 rounded-lg bg-cyan-500 px-5 py-3 font-medium text-[#080d1a] hover:bg-cyan-400 disabled:opacity-50"
              >
                <Save size={18} />

                {aiSaving
                  ? "Saving..."
                  : "Save AI Configuration"}
              </button>
            </div>
          ) : (
            <p className="py-8 text-center text-gray-400">
              AI configuration is unavailable.
            </p>
          )}
        </section>

        {/* User Management */}
        <section className="mt-10 rounded-2xl border border-white/10 bg-white/5 p-6">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div>
              <h3 className="text-xl font-semibold">
                User Management
              </h3>

              <p className="mt-1 text-sm text-gray-400">
                View registered Candidates, Recruiters and Admins.
              </p>
            </div>

            <button
              onClick={fetchUsers}
              disabled={loading}
              className="flex items-center justify-center gap-2 rounded-lg bg-cyan-500/10 px-4 py-2 text-cyan-400 hover:bg-cyan-500/20 disabled:opacity-50"
            >
              <RefreshCw size={17} />
              Refresh
            </button>
          </div>

          <div className="mt-6">
            <label
              htmlFor="role-filter"
              className="mb-2 block text-sm text-gray-400"
            >
              Filter by role
            </label>

            <select
              id="role-filter"
              value={selectedRole}
              onChange={(e) => setSelectedRole(e.target.value)}
              className="w-full rounded-lg border border-white/10 bg-[#111a2d] px-4 py-3 text-white sm:w-64"
            >
              <option value="all">All Users</option>
              <option value="job_seeker">Candidates</option>
              <option value="recruiter">Recruiters</option>
              <option value="admin">Admins</option>
            </select>
          </div>

          {error && (
            <div className="mt-5 rounded-lg border border-red-500/20 bg-red-500/10 p-4 text-red-400">
              {error}
            </div>
          )}

          {message && (
            <div className="mt-5 rounded-lg border border-green-500/20 bg-green-500/10 p-4 text-green-400">
              {message}
            </div>
          )}

          {loading ? (
            <p className="py-10 text-center text-gray-400">
              Loading users...
            </p>
          ) : !error && filteredUsers.length === 0 ? (
            <p className="py-10 text-center text-gray-400">
              No users found.
            </p>
          ) : !error ? (
            <div className="mt-6 overflow-x-auto">
              <table className="w-full min-w-[900px] text-left">
                <thead>
                  <tr className="border-b border-white/10 text-sm text-gray-400">
                    <th className="px-4 py-4">Name</th>
                    <th className="px-4 py-4">Email</th>
                    <th className="px-4 py-4">Role</th>
                    <th className="px-4 py-4">Verified</th>
                    <th className="px-4 py-4">Account Status</th>
                    <th className="px-4 py-4">Joined</th>
                    <th className="px-4 py-4">Action</th>
                  </tr>
                </thead>

                <tbody>
                  {filteredUsers.map((item) => (
                    <tr
                      key={item.id}
                      className="border-b border-white/5 hover:bg-white/5"
                    >
                      <td className="px-4 py-4 font-medium">
                        {item.full_name}
                      </td>

                      <td className="px-4 py-4 text-gray-400">
                        {item.email}
                      </td>

                      <td className="px-4 py-4">
                        {getRoleLabel(item.role)}
                      </td>

                      <td className="px-4 py-4">
                        <span
                          className={
                            item.is_verified
                              ? "text-green-400"
                              : "text-yellow-400"
                          }
                        >
                          {item.is_verified
                            ? "Verified"
                            : "Pending"}
                        </span>
                      </td>

                      <td className="px-4 py-4">
                        <span
                          className={
                            item.is_active
                              ? "text-green-400"
                              : "text-red-400"
                          }
                        >
                          {item.is_active
                            ? "Active"
                            : "Inactive"}
                        </span>
                      </td>

                      <td className="px-4 py-4 text-gray-400">
                        {item.created_at
                          ? new Date(
                              item.created_at
                            ).toLocaleDateString()
                          : "N/A"}
                      </td>

                      <td className="px-4 py-4">
                        {item.id === user?.id ? (
                          <span className="text-xs text-gray-500">
                            Current Admin
                          </span>
                        ) : (
                          <button
                            onClick={() =>
                              handleStatusChange(item)
                            }
                            disabled={
                              updatingUserId === item.id
                            }
                            className={`rounded-lg px-3 py-2 text-sm font-medium disabled:opacity-50 ${
                              item.is_active
                                ? "bg-red-500/10 text-red-400 hover:bg-red-500/20"
                                : "bg-green-500/10 text-green-400 hover:bg-green-500/20"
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
        </section>
                {/* Recruiter-Candidate Assignment Management */}
        <section className="mt-10 rounded-2xl border border-white/10 bg-white/5 p-6">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-xl font-semibold">
                Recruiter-Candidate Assignments
              </h3>
              <p className="mt-1 text-sm text-gray-400">
                Assign candidates to recruiters for interview assessment.
              </p>
            </div>
            <Users className="text-cyan-400" size={24} />
          </div>

          <div className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-2">
            <div>
              <label className="mb-2 block text-sm text-gray-300">
                Select Recruiter
              </label>
              <select
                value={selectedRecruiter}
                onChange={(e) => setSelectedRecruiter(e.target.value)}
                className="w-full rounded-lg border border-white/10 bg-[#111827] p-3 text-white"
              >
                <option value="">Choose recruiter</option>
                {users
                  .filter((user) => user.role === "recruiter" && user.is_active)
                  .map((user) => (
                    <option key={user.id} value={user.id}>
                      {user.full_name} ({user.email})
                    </option>
                  ))}
              </select>
            </div>

            <div>
              <label className="mb-2 block text-sm text-gray-300">
                Select Candidate
              </label>
              <select
                value={selectedCandidate}
                onChange={(e) => setSelectedCandidate(e.target.value)}
                className="w-full rounded-lg border border-white/10 bg-[#111827] p-3 text-white"
              >
                <option value="">Choose candidate</option>
                {users
                  .filter((user) => user.role === "job_seeker" && user.is_active)
                  .map((user) => (
                    <option key={user.id} value={user.id}>
                      {user.full_name} ({user.email})
                    </option>
                  ))}
              </select>
            </div>
          </div>

          {assignmentError && (
            <p className="mt-4 text-sm text-red-400">{assignmentError}</p>
          )}

          {assignmentMessage && (
            <p className="mt-4 text-sm text-green-400">{assignmentMessage}</p>
          )}

          <button
            onClick={handleCreateAssignment}
            disabled={assignmentSaving}
            className="mt-5 rounded-lg bg-cyan-500 px-5 py-3 font-semibold text-black hover:bg-cyan-400 disabled:opacity-50"
          >
            {assignmentSaving ? "Assigning..." : "Assign Candidate"}
          </button>

          <div className="mt-8">
            <h4 className="mb-4 text-lg font-semibold">
              Existing Assignments
            </h4>

            {assignmentLoading ? (
              <p className="text-gray-400">Loading assignments...</p>
            ) : assignments.length === 0 ? (
              <p className="text-gray-400">No assignments found.</p>
            ) : (
              <div className="space-y-3">
                {assignments.map((assignment) => {
                  const recruiter = users.find(
                    (user) => user.id === assignment.recruiter_id
                  );
                  const candidate = users.find(
                    (user) => user.id === assignment.candidate_id
                  );

                  return (
                    <div
                      key={assignment.id}
                      className="flex flex-col justify-between gap-3 rounded-xl border border-white/10 bg-white/5 p-4 sm:flex-row sm:items-center"
                    >
                      <div>
                        <p className="font-medium">
                          {recruiter?.full_name || `Recruiter #${assignment.recruiter_id}`}
                        </p>
                        <p className="text-sm text-gray-400">
                          Candidate: {candidate?.full_name || `Candidate #${assignment.candidate_id}`}
                        </p>
                      </div>

                      <button
                        onClick={() => handleDeleteAssignment(assignment.id)}
                        className="rounded-lg bg-red-500/10 px-4 py-2 text-sm text-red-400 hover:bg-red-500/20"
                      >
                        Remove Assignment
                      </button>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </section>

        {/* System Activity Monitoring */}
        <section className="mt-10 rounded-2xl border border-white/10 bg-white/5 p-6">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div>
              <div className="flex items-center gap-2">
                <Activity
                  className="text-cyan-400"
                  size={22}
                />

                <h3 className="text-xl font-semibold">
                  System Activity Monitoring
                </h3>
              </div>

              <p className="mt-1 text-sm text-gray-400">
                Monitor recent activity across the SmartHire AI platform.
              </p>
            </div>

            <button
              onClick={fetchActivities}
              disabled={activitiesLoading}
              className="flex items-center justify-center gap-2 rounded-lg bg-cyan-500/10 px-4 py-2 text-cyan-400 hover:bg-cyan-500/20 disabled:opacity-50"
            >
              <RefreshCw size={17} />
              Refresh Activities
            </button>
          </div>

          {activityError && (
            <div className="mt-5 rounded-lg border border-red-500/20 bg-red-500/10 p-4 text-red-400">
              {activityError}
            </div>
          )}

          {activitiesLoading ? (
            <p className="py-10 text-center text-gray-400">
              Loading activities...
            </p>
          ) : !activityError && activities.length === 0 ? (
            <p className="py-10 text-center text-gray-400">
              No system activities recorded yet.
            </p>
          ) : !activityError ? (
            <div className="mt-6 overflow-x-auto">
              <table className="w-full min-w-[850px] text-left">
                <thead>
                  <tr className="border-b border-white/10 text-sm text-gray-400">
                    <th className="px-4 py-4">User</th>
                    <th className="px-4 py-4">Email</th>
                    <th className="px-4 py-4">Activity</th>
                    <th className="px-4 py-4">Details</th>
                    <th className="px-4 py-4">Date & Time</th>
                  </tr>
                </thead>

                <tbody>
                  {activities.map((item) => (
                    <tr
                      key={item.id}
                      className="border-b border-white/5 hover:bg-white/5"
                    >
                      <td className="px-4 py-4 font-medium">
                        {item.user_name || "Unknown User"}
                      </td>

                      <td className="px-4 py-4 text-gray-400">
                        {item.user_email || "N/A"}
                      </td>

                      <td className="px-4 py-4">
                        <span className="rounded-lg bg-cyan-500/10 px-3 py-1 text-sm text-cyan-400">
                          {item.action}
                        </span>
                      </td>

                      <td className="px-4 py-4 text-gray-400">
                        {item.details || "N/A"}
                      </td>

                      <td className="whitespace-nowrap px-4 py-4 text-gray-400">
                        {new Date(
                          item.created_at
                        ).toLocaleString()}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
        </section>

        <p className="mt-8 text-sm text-gray-500">
          Account: {user?.email}
        </p>
      </main>
    </div>
  );
};

export default AdminDashboard;
