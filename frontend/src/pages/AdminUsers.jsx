import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  AlertCircle,
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Plus,
  RefreshCw,
  Search,
  Trash2,
  Users,
  X,
} from "lucide-react";
import {
  Badge,
  EmptyState,
  Modal,
  PageHeading,
  SectionTitle,
} from "../components/UI";
import { adminApi } from "../lib/api";
import { useAuth } from "../context/AuthContext";

export default function AdminUsers() {
  const { user: currentAdmin } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();

  const [users, setUsers] = useState([]);
  const [totalUsers, setTotalUsers] = useState(0);
  const [pendingRecruiters, setPendingRecruiters] = useState([]);
  const [loading, setLoading] = useState(true);
  const [pendingLoading, setPendingLoading] = useState(true);
  const [usersError, setUsersError] = useState("");

  // Filters, sorting & pagination
  const [searchQuery, setSearchQuery] = useState(() => searchParams.get("q") || "");
  const [roleFilter, setRoleFilter] = useState(() => searchParams.get("role") || "all");
  const [statusFilter, setStatusFilter] = useState(() => searchParams.get("status") || "all");
  const [pendingFilter, setPendingFilter] = useState(() =>
    searchParams.get("pending") === "pending" ? "pending" : "all"
  );
  const [sortBy, setSortBy] = useState(() => searchParams.get("sort_by") || "recent");
  const [page, setPage] = useState(0);
  const limit = 15;

  // Modals & notifications
  const [selectedUser, setSelectedUser] = useState(null);
  const [roleToGrant, setRoleToGrant] = useState("candidate");
  const [roleModalOpen, setRoleModalOpen] = useState(false);
  const [confirmState, setConfirmState] = useState(null);
  const [actionError, setActionError] = useState("");
  const [actionSuccess, setActionSuccess] = useState("");
  const [actionBusy, setActionBusy] = useState(false);

  const activeAdminCount = users.filter(
    (u) => u.status === "active" && u.roles?.includes("admin")
  ).length;

  const fetchPendingQueue = () => {
    setPendingLoading(true);
    adminApi
      .getAnalytics({ days: 14 })
      .then((res) => {
        setPendingRecruiters(res.data?.pending_recruiters || []);
      })
      .catch(() => {
        // Pending queue relies on main users query fallback or shows unavailable cleanly
        setPendingRecruiters([]);
      })
      .finally(() => {
        setPendingLoading(false);
      });
  };

  const fetchUsers = (queryOverride = null) => {
    setLoading(true);
    setUsersError("");
    const activeQ = queryOverride !== null ? queryOverride : searchQuery;
    const params = {
      limit,
      offset: page * limit,
      sort_by: sortBy,
    };
    if (activeQ.trim()) params.q = activeQ.trim();
    if (roleFilter !== "all") params.role = roleFilter;
    if (statusFilter !== "all") params.status = statusFilter;
    if (pendingFilter === "pending") params.pending_recruiter = true;

    adminApi
      .getUsers(params)
      .then((res) => {
        setUsers(res.data?.items || []);
        setTotalUsers(res.data?.total ?? 0);
      })
      .catch((err) => {
        setUsers([]);
        setTotalUsers(0);
        setUsersError(err?.message || "Failed to load user records.");
      })
      .finally(() => {
        setLoading(false);
      });
  };

  useEffect(() => {
    fetchPendingQueue();
  }, []);

  useEffect(() => {
    fetchUsers();
  }, [page, roleFilter, statusFilter, pendingFilter, sortBy]);

  const refreshAll = () => {
    fetchPendingQueue();
    fetchUsers();
  };

  const handleSearch = (e) => {
    e.preventDefault();
    setPage(0);
    fetchUsers();
  };

  const resetFilters = () => {
    setSearchQuery("");
    setRoleFilter("all");
    setStatusFilter("all");
    setPendingFilter("all");
    setSortBy("recent");
    setPage(0);
    if (searchParams.toString()) {
      setSearchParams({});
    }
    fetchUsers("");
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

  const requestConfirm = (config) => {
    setActionError("");
    setActionSuccess("");
    setConfirmState(config);
  };

  const executeConfirmedAction = async () => {
    if (!confirmState?.run) return;
    setActionBusy(true);
    setActionError("");
    try {
      await confirmState.run();
      setConfirmState(null);
      refreshAll();
    } catch (err) {
      setActionError(err.message || "Action failed.");
      setConfirmState(null);
    } finally {
      setActionBusy(false);
    }
  };

  const handleDismissRecruiterRequest = (targetUser) => {
    requestConfirm({
      title: "Dismiss Recruiter Request",
      description: `Decline recruiter access request from ${targetUser.email}? Their candidate workspace will remain available.`,
      confirmLabel: "Confirm Dismiss",
      tone: "danger",
      run: async () => {
        await adminApi.dismissRecruiterRequest(targetUser.id);
        setActionSuccess(`Recruiter request dismissed for ${targetUser.email}.`);
      },
    });
  };

  const handleRevokeRole = (targetUser, roleName) => {
    requestConfirm({
      title: "Revoke User Role",
      description: `Revoke the '${roleName}' role from ${targetUser.email}? Changes take effect on their next request.`,
      confirmLabel: `Revoke ${roleName}`,
      tone: "danger",
      run: async () => {
        await adminApi.revokeRole(targetUser.id, roleName);
        setActionSuccess(`Role '${roleName}' revoked from ${targetUser.email}.`);
      },
    });
  };

  const handleToggleStatus = (targetUser) => {
    const newStatus = targetUser.status === "active" ? "suspended" : "active";
    requestConfirm({
      title: newStatus === "suspended" ? "Suspend Account" : "Reactivate Account",
      description:
        newStatus === "suspended"
          ? `Suspend ${targetUser.email}? Active sessions will be revoked immediately.`
          : `Reactivate ${targetUser.email} so they can sign in again?`,
      confirmLabel: newStatus === "suspended" ? "Confirm Suspend" : "Confirm Reactivate",
      tone: newStatus === "suspended" ? "danger" : "primary",
      run: async () => {
        await adminApi.updateStatus(targetUser.id, newStatus);
        setActionSuccess(`Account status updated to '${newStatus}' for ${targetUser.email}.`);
      },
    });
  };

  const handleDeleteUser = (targetUser) => {
    requestConfirm({
      title: "Permanently Delete Account",
      description: `Permanently delete ${targetUser.email} (${targetUser.full_name}) along with their resumes and interview records? This action cannot be undone.`,
      confirmLabel: "Delete Account",
      tone: "danger",
      run: async () => {
        await adminApi.deleteUser(targetUser.id);
        setActionSuccess(`User account ${targetUser.email} has been permanently deleted.`);
      },
    });
  };

  const totalPages = Math.ceil(totalUsers / limit);
  const hasActiveFilters =
    Boolean(searchQuery.trim()) ||
    roleFilter !== "all" ||
    statusFilter !== "all" ||
    pendingFilter !== "all" ||
    sortBy !== "recent";

  return (
    <div>
      <PageHeading
        eyebrow="ACCESS GOVERNANCE"
        title="User Management & Role Control"
        description="Search registered users, review recruiter access requests, manage roles, and enforce account security safeguards."
        action={
          <div className="flex items-center gap-2">
            <Link to="/admin" className="btn-secondary text-xs">
              <BarChart3 size={14} />
              <span>Admin Dashboard</span>
            </Link>
            <button
              type="button"
              onClick={refreshAll}
              className="btn-secondary text-xs"
              disabled={loading}
            >
              <RefreshCw size={14} className={loading ? "animate-spin" : ""} />
              <span>Refresh</span>
            </button>
          </div>
        }
      />

      {/* Action Notifications */}
      {actionSuccess && (
        <div className="mb-6 p-3 bg-emerald-50 text-emerald-800 text-xs rounded-lg flex items-center justify-between border border-emerald-200">
          <div className="flex items-center gap-2">
            <CheckCircle2 size={16} />
            <span>{actionSuccess}</span>
          </div>
          <button
            type="button"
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
            type="button"
            onClick={() => setActionError("")}
            className="text-red-700 font-bold hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Pending Recruiter Approval Queue */}
      <div className="panel mb-6" data-testid="pending-recruiters-panel">
        <SectionTitle
          title="Pending Recruiter Approval Requests"
          subtitle="Review and approve or dismiss accounts requesting recruiter workspace privileges"
          action={
            <Badge variant={pendingRecruiters.length > 0 ? "amber" : "green"}>
              {pendingLoading ? "..." : `${pendingRecruiters.length} pending`}
            </Badge>
          }
        />

        {pendingLoading ? (
          <div className="py-6 text-center text-xs text-ink-secondary">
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
                  <div className="font-semibold text-xs text-ink-primary">
                    {req.full_name}{" "}
                    <span className="text-ink-secondary font-normal">({req.email})</span>
                  </div>
                  <div className="text-[11px] text-ink-secondary mt-0.5">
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
          <div className="p-4 rounded-lg bg-surface border border-line text-xs text-ink-secondary">
            No pending recruiter approval requests at this time.
          </div>
        )}
      </div>

      {/* Filter, Search & Sort Toolbar */}
      <div className="panel mb-6 p-4">
        <form
          onSubmit={handleSearch}
          className="flex flex-col lg:flex-row items-stretch lg:items-center gap-3 justify-between"
        >
          <div className="field-wrap flex-1 lg:max-w-md">
            <Search size={16} />
            <input
              type="text"
              aria-label="Search users by name or email"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search user by name or email..."
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Filter by role"
              value={roleFilter}
              onChange={(e) => {
                setRoleFilter(e.target.value);
                setPage(0);
              }}
              className="h-10 px-3 border border-line rounded-lg text-xs bg-white text-ink-primary outline-none focus:border-brand-600"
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
              className="h-10 px-3 border border-line rounded-lg text-xs bg-white text-ink-primary outline-none focus:border-brand-600"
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
              className="h-10 px-3 border border-line rounded-lg text-xs bg-white text-ink-primary outline-none focus:border-brand-600"
            >
              <option value="all">All Requests</option>
              <option value="pending">Pending Recruiter Requests</option>
            </select>

            <select
              aria-label="Sort users"
              value={sortBy}
              onChange={(e) => {
                setSortBy(e.target.value);
                setPage(0);
              }}
              className="h-10 px-3 border border-line rounded-lg text-xs bg-white text-ink-primary outline-none focus:border-brand-600"
            >
              <option value="recent">Newest Registered</option>
              <option value="oldest">Oldest Registered</option>
              <option value="name_asc">Name (A–Z)</option>
              <option value="email_asc">Email (A–Z)</option>
            </select>

            <button type="submit" className="btn-primary text-xs h-10 px-4">
              Search
            </button>

            {hasActiveFilters && (
              <button
                type="button"
                onClick={resetFilters}
                className="btn-secondary text-xs h-10 px-3"
              >
                Reset
              </button>
            )}
          </div>
        </form>
      </div>

      {/* Registered Users Table */}
      <div className="panel mb-6" data-testid="admin-users-table-panel">
        <SectionTitle
          title="Registered Users Directory"
          subtitle={
            usersError
              ? "Unable to retrieve registered user accounts"
              : `Showing ${users.length} of ${totalUsers} user account(s)`
          }
        />

        {loading ? (
          <div className="py-16 text-center text-xs text-ink-secondary">
            Loading registered user accounts...
          </div>
        ) : usersError ? (
          <div
            className="p-6 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-3"
            data-testid="admin-users-error"
          >
            <div className="flex items-center gap-2">
              <AlertCircle size={16} className="flex-shrink-0" />
              <span>{usersError}</span>
            </div>
            <button
              type="button"
              onClick={() => fetchUsers()}
              className="btn-secondary text-xs self-start sm:self-auto"
            >
              Retry
            </button>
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
                  const isTargetActiveAdmin =
                    u.status === "active" && u.roles?.includes("admin");
                  const isLikelyLastAdminOnPage =
                    isTargetActiveAdmin && activeAdminCount <= 1 && totalUsers <= limit;

                  return (
                    <tr key={u.id}>
                      <td>
                        <div className="font-semibold text-ink-primary flex items-center gap-1.5 flex-wrap">
                          <span>{u.full_name}</span>
                          {isCurrent && (
                            <span className="text-[10px] text-brand-700 font-bold bg-brand-50 px-1.5 py-0.5 rounded">
                              You
                            </span>
                          )}
                          {u.recruiter_approval_requested && !isRecruiter && (
                            <Badge variant="amber">Recruiter Request</Badge>
                          )}
                        </div>
                        <div className="text-xs text-ink-secondary">{u.email}</div>
                      </td>
                      <td>
                        <div className="flex flex-wrap items-center gap-1">
                          {u.roles && u.roles.length > 0 ? (
                            u.roles.map((r) => {
                              const preventRevoke =
                                (isCurrent && r === "admin") ||
                                (r === "admin" && isLikelyLastAdminOnPage);
                              return (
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
                                  {!preventRevoke && (
                                    <button
                                      type="button"
                                      title={`Revoke ${r} role`}
                                      onClick={() => handleRevokeRole(u, r)}
                                      className="text-ink-muted hover:text-red-600 transition-colors p-0.5"
                                    >
                                      <X size={11} />
                                    </button>
                                  )}
                                </span>
                              );
                            })
                          ) : (
                            <span className="text-[11px] text-ink-muted italic">No roles</span>
                          )}
                          <button
                            type="button"
                            onClick={() => openGrantRoleModal(u)}
                            className="inline-flex items-center gap-0.5 text-[10px] text-ink-secondary hover:text-ink-primary bg-ocean-mist hover:bg-line-subtle px-1.5 py-0.5 rounded"
                            title="Assign role"
                          >
                            <Plus size={10} />
                            <span>Role</span>
                          </button>
                        </div>
                      </td>
                      <td>
                        <span className="text-xs text-ink-secondary capitalize">
                          {u.auth_provider || "Local"}
                        </span>
                      </td>
                      <td>
                        <Badge variant={u.status === "active" ? "green" : "amber"}>
                          {u.status}
                        </Badge>
                      </td>
                      <td>
                        <span className="text-xs text-ink-secondary">
                          {new Date(u.created_at).toLocaleDateString()}
                        </span>
                      </td>
                      <td className="text-right">
                        <div className="flex items-center justify-end gap-1.5 flex-wrap">
                          {isCurrent ? (
                            <span className="text-[11px] text-ink-muted italic">
                              Protected active session
                            </span>
                          ) : (
                            <>
                              {!isRecruiter ? (
                                <button
                                  type="button"
                                  onClick={() => handleQuickApproveRecruiter(u)}
                                  disabled={actionBusy}
                                  title="Approve recruiter privileges"
                                  className="btn-secondary text-[11px] py-1 px-2 text-brand-700 hover:text-brand-900 hover:bg-brand-50 border-brand-200"
                                >
                                  Approve Recruiter
                                </button>
                              ) : (
                                <button
                                  type="button"
                                  onClick={() => handleRevokeRole(u, "recruiter")}
                                  disabled={actionBusy}
                                  title="Revoke recruiter privileges"
                                  className="btn-secondary text-[11px] py-1 px-2 text-brand-700 hover:text-brand-900 hover:bg-brand-50 border-brand-200"
                                >
                                  Revoke Recruiter
                                </button>
                              )}

                              {u.recruiter_approval_requested && !isRecruiter && (
                                <button
                                  type="button"
                                  onClick={() => handleDismissRecruiterRequest(u)}
                                  disabled={actionBusy}
                                  className="btn-secondary text-[11px] py-1 px-2 text-ink-primary"
                                >
                                  Dismiss Request
                                </button>
                              )}

                              <button
                                type="button"
                                onClick={() => handleToggleStatus(u)}
                                disabled={actionBusy || isLikelyLastAdminOnPage}
                                title={
                                  isLikelyLastAdminOnPage
                                    ? "Cannot suspend the last active administrator"
                                    : u.status === "active"
                                      ? "Suspend account"
                                      : "Activate account"
                                }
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
                                disabled={actionBusy || isLikelyLastAdminOnPage}
                                title={
                                  isLikelyLastAdminOnPage
                                    ? "Cannot delete the last active administrator"
                                    : "Permanently delete user account"
                                }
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
              <button type="button" onClick={resetFilters} className="btn-secondary text-xs">
                Reset Filters
              </button>
            }
          />
        )}

        {/* Pagination */}
        {totalPages > 1 && (
          <div className="flex items-center justify-between mt-4 pt-4 border-t border-line text-xs text-ink-secondary">
            <span>
              Page {page + 1} of {totalPages}
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page === 0}
                onClick={() => setPage((p) => p - 1)}
                className="btn-secondary py-1 px-2.5 text-xs"
              >
                <ChevronLeft size={14} />
                <span>Previous</span>
              </button>
              <button
                type="button"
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
                className="w-full h-10 px-3 border border-line rounded-lg text-xs bg-white text-ink-primary outline-none focus:border-brand-600"
              >
                <option value="candidate">Candidate (Practice &amp; Assessments)</option>
                <option value="recruiter">Recruiter (Candidate Review &amp; Talent Pool)</option>
                <option value="admin">Administrator (Platform &amp; Role Governance)</option>
              </select>
            </div>

            <div className="p-3 bg-surface rounded-lg border border-line text-ink-secondary leading-relaxed">
              Users can hold multiple roles simultaneously. Administrative privileges are
              verified on every request.
            </div>

            <div className="flex items-center justify-end gap-2 pt-3 border-t border-line">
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

      {/* Confirmation Dialog for Sensitive User Actions */}
      {confirmState && (
        <Modal
          isOpen={true}
          onClose={() => !actionBusy && setConfirmState(null)}
          title={confirmState.title}
          description={confirmState.description}
        >
          <div className="flex items-center justify-end gap-2 pt-2">
            <button
              type="button"
              disabled={actionBusy}
              onClick={() => setConfirmState(null)}
              className="btn-secondary text-xs"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={actionBusy}
              onClick={executeConfirmedAction}
              className={
                confirmState.tone === "danger"
                  ? "btn-danger text-xs"
                  : "btn-primary text-xs"
              }
            >
              {actionBusy ? "Applying..." : confirmState.confirmLabel}
            </button>
          </div>
        </Modal>
      )}
    </div>
  );
}
