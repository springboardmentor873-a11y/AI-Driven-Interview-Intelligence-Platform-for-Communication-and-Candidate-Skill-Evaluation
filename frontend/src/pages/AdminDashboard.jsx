import { useEffect, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  Award,
  Briefcase,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  FileText,
  Plus,
  RefreshCw,
  Search,
  Shield,
  ShieldCheck,
  Trash2,
  UserCheck,
  Users,
  X,
} from "lucide-react";
import {
  Badge,
  EmptyState,
  Modal,
  PageHeading,
  SectionTitle,
  StatCard,
} from "../components/UI";
import { ActivityColumnChart, HorizontalBarList } from "../components/Charts";
import { adminApi } from "../lib/api";
import { useAuth } from "../context/AuthContext";

export default function AdminDashboard() {
  const { user: currentAdmin } = useAuth();
  const [stats, setStats] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [activityDays, setActivityDays] = useState(14);
  const [users, setUsers] = useState([]);
  const [totalUsers, setTotalUsers] = useState(0);
  const [loading, setLoading] = useState(true);
  const [statsLoading, setStatsLoading] = useState(true);
  const [loadError, setLoadError] = useState("");

  // Filters & pagination
  const [searchQuery, setSearchQuery] = useState("");
  const [roleFilter, setRoleFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [pendingFilter, setPendingFilter] = useState("all");
  const [page, setPage] = useState(0);
  const limit = 15;

  // Modals & action notifications
  const [selectedUser, setSelectedUser] = useState(null);
  const [roleToGrant, setRoleToGrant] = useState("candidate");
  const [roleModalOpen, setRoleModalOpen] = useState(false);
  const [actionError, setActionError] = useState("");
  const [actionSuccess, setActionSuccess] = useState("");
  const [actionBusy, setActionBusy] = useState(false);

  const fetchStatsAndAnalytics = (daysVal = activityDays) => {
    setStatsLoading(true);
    setLoadError("");
    Promise.all([adminApi.getStats(), adminApi.getAnalytics({ days: daysVal })])
      .then(([statsRes, analyticsRes]) => {
        setStats(statsRes.data);
        setAnalytics(analyticsRes.data);
      })
      .catch((err) => {
        setLoadError(err?.message || "Failed to load platform analytics.");
      })
      .finally(() => {
        setStatsLoading(false);
      });
  };

  const fetchUsers = () => {
    setLoading(true);
    const params = {
      limit,
      offset: page * limit,
    };
    if (searchQuery.trim()) params.q = searchQuery.trim();
    if (roleFilter !== "all") params.role = roleFilter;
    if (statusFilter !== "all") params.status = statusFilter;
    if (pendingFilter === "pending") params.pending_recruiter = true;

    adminApi
      .getUsers(params)
      .then((res) => {
        setUsers(res.data?.items || []);
        setTotalUsers(res.data?.total || 0);
      })
      .catch((err) => {
        setUsers([]);
        setTotalUsers(0);
        setActionError(err?.message || "Failed to load user records.");
      })
      .finally(() => {
        setLoading(false);
      });
  };

  useEffect(() => {
    fetchStatsAndAnalytics(activityDays);
  }, [activityDays]);

  useEffect(() => {
    fetchUsers();
  }, [page, roleFilter, statusFilter, pendingFilter]);

  const refreshAll = () => {
    fetchStatsAndAnalytics(activityDays);
    fetchUsers();
  };

  const handleSearch = (e) => {
    e.preventDefault();
    setPage(0);
    fetchUsers();
  };

  const openGrantRoleModal = (u) => {
    setSelectedUser(u);
    setRoleToGrant("candidate");
    setActionError("");
    setActionSuccess("");
    setRoleModalOpen(true);
  };

  const handleGrantRole = async () => {
    if (!selectedUser) return;
    setActionBusy(true);
    setActionError("");
    try {
      await adminApi.grantRole(selectedUser.id, roleToGrant);
      setActionSuccess(`Role '${roleToGrant}' granted to ${selectedUser.email}.`);
      setRoleModalOpen(false);
      refreshAll();
    } catch (err) {
      setActionError(err.message || "Failed to grant role.");
    } finally {
      setActionBusy(false);
    }
  };

  const handleQuickApproveRecruiter = async (targetUser) => {
    setActionBusy(true);
    setActionError("");
    setActionSuccess("");
    try {
      await adminApi.grantRole(targetUser.id, "recruiter");
      setActionSuccess(`Recruiter access approved for ${targetUser.email}.`);
      refreshAll();
    } catch (err) {
      setActionError(err.message || "Failed to approve recruiter role.");
    } finally {
      setActionBusy(false);
    }
  };

  const handleDismissRecruiterRequest = async (targetUser) => {
    if (!confirm(`Reject/dismiss recruiter request from ${targetUser.email}?`)) return;
    setActionBusy(true);
    setActionError("");
    setActionSuccess("");
    try {
      await adminApi.dismissRecruiterRequest(targetUser.id);
      setActionSuccess(`Recruiter request dismissed for ${targetUser.email}.`);
      refreshAll();
    } catch (err) {
      setActionError(err.message || "Failed to dismiss recruiter request.");
    } finally {
      setActionBusy(false);
    }
  };

  const handleQuickRevokeRecruiter = async (targetUser) => {
    if (!confirm(`Revoke recruiter privileges from ${targetUser.email}?`)) return;
    setActionBusy(true);
    setActionError("");
    setActionSuccess("");
    try {
      await adminApi.revokeRole(targetUser.id, "recruiter");
      setActionSuccess(`Recruiter privileges revoked from ${targetUser.email}.`);
      refreshAll();
    } catch (err) {
      setActionError(err.message || "Failed to revoke recruiter role.");
    } finally {
      setActionBusy(false);
    }
  };

  const handleRevokeRole = async (targetUser, roleName) => {
    if (
      !confirm(
        `Are you sure you want to revoke the role '${roleName}' from ${targetUser.email}?`
      )
    ) {
      return;
    }
    setActionBusy(true);
    setActionError("");
    setActionSuccess("");
    try {
      await adminApi.revokeRole(targetUser.id, roleName);
      setActionSuccess(`Role '${roleName}' revoked from ${targetUser.email}.`);
      refreshAll();
    } catch (err) {
      setActionError(err.message || "Failed to revoke role.");
    } finally {
      setActionBusy(false);
    }
  };

  const handleToggleStatus = async (targetUser) => {
    const newStatus = targetUser.status === "active" ? "suspended" : "active";
    if (
      !confirm(
        `Are you sure you want to change ${targetUser.email}'s status to '${newStatus}'?`
      )
    ) {
      return;
    }
    setActionBusy(true);
    setActionError("");
    setActionSuccess("");
    try {
      await adminApi.updateStatus(targetUser.id, newStatus);
      setActionSuccess(`Account status updated to '${newStatus}'.`);
      refreshAll();
    } catch (err) {
      setActionError(err.message || "Failed to update account status.");
    } finally {
      setActionBusy(false);
    }
  };

  const handleDeleteUser = async (targetUser) => {
    if (
      !confirm(
        `Are you sure you want to permanently delete user account ${targetUser.email} (${targetUser.full_name})?\n\nThis will permanently delete their account, resumes, and interview records. This action cannot be undone.`
      )
    ) {
      return;
    }
    setActionBusy(true);
    setActionError("");
    setActionSuccess("");
    try {
      await adminApi.deleteUser(targetUser.id);
      setActionSuccess(`User account ${targetUser.email} has been permanently deleted.`);
      refreshAll();
    } catch (err) {
      setActionError(err.message || "Failed to delete user account.");
    } finally {
      setActionBusy(false);
    }
  };

  const userMetrics = analytics?.user_metrics || stats || {};
  const interviewMetrics = analytics?.interview_metrics || {};
  const resumeMetrics = analytics?.resume_metrics || {};
  const pendingRecruiters = analytics?.pending_recruiters || [];
  const activityTrends = analytics?.activity_trends || [];
  const categoryDist = analytics?.category_distribution || [];
  const difficultyDist = analytics?.difficulty_distribution || [];
  const totalPages = Math.ceil(totalUsers / limit);

  return (
    <div>
      <PageHeading
        eyebrow="SYSTEM GOVERNANCE"
        title="Platform Administration & Analytics"
        description="Monitor registered users, review genuine recruiter approval requests, oversee interviews and resumes, and manage role access."
        action={
          <button
            onClick={refreshAll}
            className="btn-secondary text-xs"
            disabled={loading || statsLoading}
          >
            <RefreshCw
              size={14}
              className={loading || statsLoading ? "animate-spin" : ""}
            />
            <span>Refresh</span>
          </button>
        }
      />

      {loadError && (
        <div className="mb-6 p-3.5 bg-red-50 border border-red-200 text-red-700 text-xs rounded-lg flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertCircle size={15} />
            <span>{loadError}</span>
          </div>
          <button type="button" onClick={refreshAll} className="font-semibold underline">
            Retry
          </button>
        </div>
      )}

      {/* Action Notifications */}
      {actionSuccess && (
        <div className="mb-6 p-3 bg-emerald-50 text-emerald-800 text-xs rounded-lg flex items-center justify-between border border-emerald-200">
          <div className="flex items-center gap-2">
            <CheckCircle2 size={16} />
            <span>{actionSuccess}</span>
          </div>
          <button
            onClick={() => setActionSuccess("")}
            className="text-emerald-700 font-bold hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}
      {actionError && (
        <div className="mb-6 p-3 bg-red-50 text-red-700 text-xs rounded-lg flex items-center justify-between border border-red-200">
          <div className="flex items-center gap-2">
            <AlertTriangle size={16} />
            <span>{actionError}</span>
          </div>
          <button
            onClick={() => setActionError("")}
            className="text-red-700 font-bold hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Platform KPI Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-3.5 mb-7">
        <StatCard
          label="Total Users"
          value={statsLoading ? "..." : userMetrics?.total_users ?? 0}
          helper={`${userMetrics?.active_users ?? 0} active • ${userMetrics?.suspended_users ?? 0} suspended`}
          icon={Users}
          tone="slate"
        />
        <StatCard
          label="Candidates"
          value={statsLoading ? "..." : userMetrics?.candidates_count ?? 0}
          helper={`${userMetrics?.recent_signups_7d ?? stats?.recent_signups_count ?? 0} signups (7d)`}
          icon={UserCheck}
          tone="blue"
        />
        <StatCard
          label="Recruiters"
          value={statsLoading ? "..." : userMetrics?.recruiters_count ?? 0}
          helper={`${userMetrics?.pending_recruiter_requests ?? 0} pending request(s)`}
          icon={Briefcase}
          tone="purple"
        />
        <StatCard
          label="Interviews"
          value={statsLoading ? "..." : interviewMetrics?.total_interviews ?? stats?.total_interviews ?? 0}
          helper={`${interviewMetrics?.completed_interviews ?? 0} completed • ${interviewMetrics?.in_progress_interviews ?? 0} active`}
          icon={Clock}
          tone="green"
        />
        <StatCard
          label="Platform Avg Score"
          value={
            statsLoading
              ? "..."
              : interviewMetrics?.average_platform_score !== null &&
                interviewMetrics?.average_platform_score !== undefined
                ? `${interviewMetrics.average_platform_score}%`
                : "—"
          }
          helper={`${interviewMetrics?.evaluated_interviews ?? 0} evaluated assessments`}
          icon={Award}
          tone="green"
        />
        <StatCard
          label="Resumes"
          value={statsLoading ? "..." : resumeMetrics?.total_resumes ?? stats?.total_resumes ?? 0}
          helper={`${resumeMetrics?.parsed_resumes ?? 0} parsed ready`}
          icon={FileText}
          tone="amber"
        />
      </div>

      {/* Genuine Pending Recruiter Requests Queue */}
      <div className="panel mb-7" data-testid="pending-recruiters-panel">
        <SectionTitle
          title="Pending Recruiter Approval Requests"
          subtitle="Only accounts that explicitly requested recruiter workspace access appear here"
          action={
            <Badge variant={pendingRecruiters.length > 0 ? "amber" : "green"}>
              {pendingRecruiters.length} pending
            </Badge>
          }
        />

        {statsLoading ? (
          <div className="py-6 text-center text-xs text-slate-500">
            Checking pending recruiter requests...
          </div>
        ) : pendingRecruiters.length > 0 ? (
          <div className="space-y-2.5">
            {pendingRecruiters.map((req) => (
              <div
                key={req.id}
                className="p-3.5 rounded-lg border border-amber-200 bg-amber-50/40 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
              >
                <div>
                  <div className="font-semibold text-xs text-slate-900">
                    {req.full_name}{" "}
                    <span className="text-slate-500 font-normal">({req.email})</span>
                  </div>
                  <div className="text-[11px] text-slate-500 mt-0.5">
                    Requested:{" "}
                    {req.recruiter_requested_at
                      ? new Date(req.recruiter_requested_at).toLocaleString()
                      : new Date(req.created_at).toLocaleDateString()}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={actionBusy}
                    onClick={() => handleQuickApproveRecruiter(req)}
                    className="btn-brand text-xs py-1.5 px-3"
                  >
                    Approve Recruiter
                  </button>
                  <button
                    type="button"
                    disabled={actionBusy}
                    onClick={() => handleDismissRecruiterRequest(req)}
                    className="btn-secondary text-xs py-1.5 px-3 text-red-700 hover:bg-red-50 border-red-200"
                  >
                    Reject Request
                  </button>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="p-4 rounded-lg bg-slate-50 border border-slate-100 text-xs text-slate-500">
            No pending recruiter approval requests at this time.
          </div>
        )}
      </div>

      {/* Platform Activity Visualization & Track/Evaluation Breakdown */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 mb-7">
        <div className="panel lg:col-span-7" data-testid="admin-activity-chart">
          <SectionTitle
            title="Platform Activity Trends"
            subtitle="Daily signups, interviews started, and completed sessions"
            action={
              <select
                aria-label="Activity window days"
                value={activityDays}
                onChange={(e) => setActivityDays(Number(e.target.value))}
                className="h-8 px-2.5 border border-slate-300 rounded-lg text-xs bg-white text-slate-700 outline-none focus:border-indigo-600"
              >
                <option value={7}>Last 7 Days</option>
                <option value={14}>Last 14 Days</option>
                <option value={30}>Last 30 Days</option>
              </select>
            }
          />

          {activityTrends.length > 0 ? (
            <ActivityColumnChart
              data={activityTrends}
              ariaLabel="Daily platform signups and interview activity chart"
            />
          ) : (
            <p className="text-xs text-slate-400 italic py-8 text-center">
              No recent activity recorded in this window.
            </p>
          )}
        </div>

        <div className="panel lg:col-span-5 space-y-5">
          <div>
            <SectionTitle
              title="Interview & Evaluation Breakdown"
              subtitle="Assessment pipeline completeness and category volume"
            />
            <div className="grid grid-cols-2 gap-2.5 text-xs mb-4">
              <div className="p-3 rounded-lg bg-slate-50 border border-slate-100">
                <span className="text-slate-500 block">Complete (4 Pillars)</span>
                <strong className="text-base text-slate-900">
                  {interviewMetrics?.complete_assessments_count ?? 0}
                </strong>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 border border-slate-100">
                <span className="text-slate-500 block">Partial (Written-Only)</span>
                <strong className="text-base text-slate-900">
                  {interviewMetrics?.partial_assessments_count ?? 0}
                </strong>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 border border-slate-100">
                <span className="text-slate-500 block">Failed Evaluations</span>
                <strong className="text-base text-slate-900">
                  {interviewMetrics?.failed_evaluations ?? 0}
                </strong>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 border border-slate-100">
                <span className="text-slate-500 block">Parsed / Failed Resumes</span>
                <strong className="text-base text-slate-900">
                  {resumeMetrics?.parsed_resumes ?? 0} / {resumeMetrics?.failed_or_ocr_resumes ?? 0}
                </strong>
              </div>
            </div>

            <HorizontalBarList
              items={categoryDist.map((c) => ({
                key: c.name,
                label: `${c.name} Track`,
                value: c.average_score,
                valueLabel: c.average_score !== null ? `${c.average_score}% avg` : "Not assessed",
                meta: `${c.completed_sessions}/${c.total_sessions} completed`,
                tone: "indigo",
              }))}
              emptyText="No interview sessions recorded yet."
            />

            {difficultyDist.length > 0 && (
              <div className="mt-4 pt-3 border-t border-slate-100 flex flex-wrap gap-2">
                {difficultyDist.map((d) => (
                  <Badge key={d.name} variant="slate">
                    {d.name}: {d.total_sessions} session(s)
                  </Badge>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Filter and User Search Toolbar */}
      <div className="panel mb-6 p-4">
        <form
          onSubmit={handleSearch}
          className="flex flex-col sm:flex-row items-center gap-3 justify-between"
        >
          <div className="field-wrap flex-1 w-full sm:max-w-md">
            <Search size={16} />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search user by email..."
            />
          </div>

          <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
            <select
              aria-label="Filter by role"
              value={roleFilter}
              onChange={(e) => {
                setRoleFilter(e.target.value);
                setPage(0);
              }}
              className="h-10 px-3 border border-slate-300 rounded-lg text-xs bg-white text-slate-700 outline-none focus:border-indigo-600"
            >
              <option value="all">All Roles</option>
              <option value="candidate">Candidate Only</option>
              <option value="recruiter">Recruiter Only</option>
              <option value="admin">Admin Only</option>
            </select>

            <select
              aria-label="Filter by account status"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setPage(0);
              }}
              className="h-10 px-3 border border-slate-300 rounded-lg text-xs bg-white text-slate-700 outline-none focus:border-indigo-600"
            >
              <option value="all">All Statuses</option>
              <option value="active">Active Only</option>
              <option value="suspended">Suspended Only</option>
            </select>

            <select
              aria-label="Filter by recruiter request status"
              value={pendingFilter}
              onChange={(e) => {
                setPendingFilter(e.target.value);
                setPage(0);
              }}
              className="h-10 px-3 border border-slate-300 rounded-lg text-xs bg-white text-slate-700 outline-none focus:border-indigo-600"
            >
              <option value="all">All Requests</option>
              <option value="pending">Pending Recruiter Requests</option>
            </select>

            <button type="submit" className="btn-primary text-xs h-10 px-4">
              Filter
            </button>
          </div>
        </form>
      </div>

      {/* Users Table */}
      <div className="panel mb-6">
        <SectionTitle
          title="User Accounts & Access Control"
          subtitle={`Showing ${users.length} of ${totalUsers} user account(s)`}
        />

        {loading ? (
          <div className="py-16 text-center text-xs text-slate-500">
            Querying user accounts...
          </div>
        ) : users.length > 0 ? (
          <div className="data-table-container">
            <table className="data-table">
              <thead>
                <tr>
                  <th>User Details</th>
                  <th>Roles</th>
                  <th>Provider</th>
                  <th>Status</th>
                  <th>Registered</th>
                  <th className="text-right">Actions &amp; Permissions</th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => {
                  const isCurrent = u.id === currentAdmin?.id;
                  const isRecruiter = u.roles?.includes("recruiter");

                  return (
                    <tr key={u.id}>
                      <td>
                        <div className="font-semibold text-slate-900 flex items-center gap-1.5 flex-wrap">
                          <span>{u.full_name}</span>
                          {isCurrent && (
                            <span className="text-[10px] text-indigo-700 font-bold bg-indigo-50 px-1.5 py-0.5 rounded">
                              You
                            </span>
                          )}
                          {u.recruiter_approval_requested && !isRecruiter && (
                            <Badge variant="amber">Recruiter Request</Badge>
                          )}
                        </div>
                        <div className="text-xs text-slate-500">{u.email}</div>
                      </td>
                      <td>
                        <div className="flex flex-wrap items-center gap-1">
                          {u.roles && u.roles.length > 0 ? (
                            u.roles.map((r) => (
                              <span
                                key={r}
                                className="inline-flex items-center gap-1 group"
                              >
                                <Badge
                                  variant={
                                    r === "admin"
                                      ? "slate"
                                      : r === "recruiter"
                                        ? "purple"
                                        : "blue"
                                  }
                                >
                                  {r}
                                </Badge>
                                {!(isCurrent && r === "admin") && (
                                  <button
                                    type="button"
                                    title={`Revoke ${r} role`}
                                    onClick={() => handleRevokeRole(u, r)}
                                    className="text-slate-400 hover:text-red-600 transition-colors p-0.5"
                                  >
                                    <X size={11} />
                                  </button>
                                )}
                              </span>
                            ))
                          ) : (
                            <span className="text-[11px] text-slate-400 italic">No roles</span>
                          )}
                          <button
                            type="button"
                            onClick={() => openGrantRoleModal(u)}
                            className="inline-flex items-center gap-0.5 text-[10px] text-slate-600 hover:text-slate-900 bg-slate-100 hover:bg-slate-200 px-1.5 py-0.5 rounded"
                            title="Assign role"
                          >
                            <Plus size={10} />
                            <span>Role</span>
                          </button>
                        </div>
                      </td>
                      <td>
                        <span className="text-xs text-slate-600 capitalize">
                          {u.auth_provider || "Local"}
                        </span>
                      </td>
                      <td>
                        <Badge variant={u.status === "active" ? "green" : "amber"}>
                          {u.status}
                        </Badge>
                      </td>
                      <td>
                        <span className="text-xs text-slate-500">
                          {new Date(u.created_at).toLocaleDateString()}
                        </span>
                      </td>
                      <td className="text-right">
                        <div className="flex items-center justify-end gap-1.5 flex-wrap">
                          {!isCurrent && (
                            <>
                              {!isRecruiter ? (
                                <button
                                  type="button"
                                  onClick={() => handleQuickApproveRecruiter(u)}
                                  disabled={actionBusy}
                                  title="Approve recruiter privileges"
                                  className="btn-secondary text-[11px] py-1 px-2 text-indigo-700 hover:text-indigo-900 hover:bg-indigo-50 border-indigo-200"
                                >
                                  Approve Recruiter
                                </button>
                              ) : (
                                <button
                                  type="button"
                                  onClick={() => handleQuickRevokeRecruiter(u)}
                                  disabled={actionBusy}
                                  title="Revoke recruiter privileges"
                                  className="btn-secondary text-[11px] py-1 px-2 text-purple-700 hover:text-purple-900 hover:bg-purple-50 border-purple-200"
                                >
                                  Revoke Recruiter
                                </button>
                              )}

                              {u.recruiter_approval_requested && !isRecruiter && (
                                <button
                                  type="button"
                                  onClick={() => handleDismissRecruiterRequest(u)}
                                  disabled={actionBusy}
                                  className="btn-secondary text-[11px] py-1 px-2 text-slate-700"
                                >
                                  Dismiss Request
                                </button>
                              )}

                              <button
                                onClick={() => handleToggleStatus(u)}
                                disabled={actionBusy}
                                className={`btn-secondary text-[11px] py-1 px-2 ${
                                  u.status === "active"
                                    ? "text-amber-700 hover:text-amber-900 hover:bg-amber-50"
                                    : "text-emerald-700 hover:text-emerald-900 hover:bg-emerald-50"
                                }`}
                              >
                                {u.status === "active" ? "Suspend" : "Activate"}
                              </button>

                              <button
                                type="button"
                                onClick={() => handleDeleteUser(u)}
                                disabled={actionBusy}
                                title="Permanently delete user account"
                                className="btn-secondary text-[11px] py-1 px-2 text-red-600 hover:text-red-800 hover:bg-red-50 border-red-200 flex items-center gap-1"
                              >
                                <Trash2 size={11} />
                                <span>Delete</span>
                              </button>
                            </>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            icon={Users}
            title="No users found"
            description="No user accounts match your active search or filters."
            action={
              <button
                onClick={() => {
                  setSearchQuery("");
                  setRoleFilter("all");
                  setStatusFilter("all");
                  setPendingFilter("all");
                  setPage(0);
                  fetchUsers();
                }}
                className="btn-secondary text-xs"
              >
                Reset Filters
              </button>
            }
          />
        )}

        {/* Pagination */}
        {totalPages > 1 && (
          <div className="flex items-center justify-between mt-4 pt-4 border-t border-slate-100 text-xs text-slate-600">
            <span>
              Page {page + 1} of {totalPages}
            </span>
            <div className="flex items-center gap-2">
              <button
                disabled={page === 0}
                onClick={() => setPage((p) => p - 1)}
                className="btn-secondary py-1 px-2.5 text-xs"
              >
                <ChevronLeft size={14} />
                <span>Previous</span>
              </button>
              <button
                disabled={page + 1 >= totalPages}
                onClick={() => setPage((p) => p + 1)}
                className="btn-secondary py-1 px-2.5 text-xs"
              >
                <span>Next</span>
                <ChevronRight size={14} />
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Grant Role Modal */}
      {roleModalOpen && selectedUser && (
        <Modal
          isOpen={true}
          onClose={() => setRoleModalOpen(false)}
          title="Grant Role"
          description={`Assign a platform role to ${selectedUser.email}`}
        >
          <div className="space-y-4 text-xs">
            <div>
              <label className="field-label">Select Role to Grant</label>
              <select
                value={roleToGrant}
                onChange={(e) => setRoleToGrant(e.target.value)}
                className="w-full h-10 px-3 border border-slate-300 rounded-lg text-xs bg-white text-slate-700 outline-none focus:border-indigo-600"
              >
                <option value="candidate">Candidate (Practice &amp; Assessments)</option>
                <option value="recruiter">Recruiter (Candidate Review &amp; Talent Pool)</option>
                <option value="admin">Administrator (Platform &amp; Role Governance)</option>
              </select>
            </div>

            <div className="p-3 bg-slate-50 rounded-lg border border-slate-200 text-slate-600 leading-relaxed">
              Users can hold multiple roles simultaneously. Administrative privileges are
              strictly verified and logged for security.
            </div>

            <div className="flex items-center justify-end gap-2 pt-3 border-t border-slate-200">
              <button
                type="button"
                onClick={() => setRoleModalOpen(false)}
                className="btn-secondary text-xs"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleGrantRole}
                disabled={actionBusy}
                className="btn-primary text-xs"
              >
                {actionBusy ? "Granting..." : "Confirm Grant"}
              </button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
}
