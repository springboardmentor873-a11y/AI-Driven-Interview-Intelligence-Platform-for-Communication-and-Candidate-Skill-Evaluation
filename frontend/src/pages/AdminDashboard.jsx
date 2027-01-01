import { useEffect, useState } from "react";
import {
  NotificationBell,
  NotificationHistoryView,
  useNotifications,
} from "../components/NotificationCentre";
import { Badge, ConfirmModal } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { requestJson } from "../services/api";

const ACTIVITY_LABELS = {
  admin_user_updated: ["User Account Updated", "info"],
  admin_recruiter_created: ["Recruiter Created", "success"],
  platform_settings_updated: ["Platform Settings Updated", "warning"],
  template_created: ["Template Created", "primary"],
  template_updated: ["Template Updated", "info"],
  template_deleted: ["Template Deleted", "danger"],
};

const ADMIN_NAV_ITEMS = [
  ["admin-overview", "Platform Overview", "M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6"],
  ["admin-users", "Users & Recruiters", "M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0z"],
  ["admin-config", "AI & System Config", "M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z"],
  ["notifications", "Notifications", "M15 17h5l-1.4-1.4A2 2 0 0118 14.2V11a6 6 0 10-12 0v3.2c0 .5-.2 1-.6 1.4L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9"],
];

export default function AdminDashboard() {
  const { accessToken, profile, logout } = useAuth();
  const notificationState = useNotifications(accessToken);
  const [activeNav, setActiveNav] = useState("admin-overview");
  const [adminUsers, setAdminUsers] = useState([]);
  const [adminOverview, setAdminOverview] = useState(null);
  const [adminSettings, setAdminSettings] = useState(null);
  const [adminSettingsMsg, setAdminSettingsMsg] = useState("");
  const [adminActivity, setAdminActivity] = useState([]);
  const [adminUserSearch, setAdminUserSearch] = useState("");
  const [adminUserRoleFilter, setAdminUserRoleFilter] = useState("ALL");
  const [recruiterCreateMsg, setRecruiterCreateMsg] = useState("");
  const [recruiterCreateError, setRecruiterCreateError] = useState("");
  const [confirmDisableUser, setConfirmDisableUser] = useState(null);
  const [dashboardError, setDashboardError] = useState("");

  useEffect(() => {
    if (!accessToken) return;
    requestJson("/auth/admin/users/", { token: accessToken })
      .then((data) => Array.isArray(data) && setAdminUsers(data))
      .catch(() => {});
    requestJson("/interviews/admin/overview/", { token: accessToken })
      .then((data) => data && typeof data === "object" && setAdminOverview(data))
      .catch(() => {});
    requestJson("/interviews/admin/settings/", { token: accessToken })
      .then((data) => data && typeof data === "object" && setAdminSettings(data))
      .catch(() => {});
    requestJson("/interviews/admin/activity/", { token: accessToken })
      .then((data) => Array.isArray(data) && setAdminActivity(data))
      .catch(() => {});
  }, [accessToken]);

  async function handleAdminCreateRecruiter(event) {
    event.preventDefault();
    setRecruiterCreateMsg("");
    setRecruiterCreateError("");
    const formEl = event.currentTarget;
    const form = new FormData(formEl);
    const payload = {
      username: String(form.get("username") || "").trim(),
      email: String(form.get("email") || "").trim(),
      first_name: String(form.get("first_name") || "").trim(),
      last_name: String(form.get("last_name") || "").trim(),
      password: String(form.get("password") || ""),
    };
    try {
      const created = await requestJson("/auth/admin/users/", {
        method: "POST",
        token: accessToken,
        body: JSON.stringify(payload),
      });
      setAdminUsers((prev) => [created, ...prev]);
      setRecruiterCreateMsg(`Recruiter account "${created.username}" created.`);
      formEl.reset();
      requestJson("/interviews/admin/activity/", { token: accessToken })
        .then((data) => Array.isArray(data) && setAdminActivity(data))
        .catch(() => {});
    } catch (error) {
      setRecruiterCreateError(error.message);
    }
  }

  async function handleAdminUpdateUser(userId, patch) {
    try {
      const updated = await requestJson(`/auth/admin/users/${userId}/`, {
        method: "PATCH",
        token: accessToken,
        body: JSON.stringify(patch),
      });
      setAdminUsers((prev) => prev.map((u) => (u.id === userId ? { ...u, ...updated } : u)));
      requestJson("/interviews/admin/activity/", { token: accessToken })
        .then((data) => Array.isArray(data) && setAdminActivity(data))
        .catch(() => {});
    } catch (error) {
      setDashboardError(error.message);
    }
  }

  async function handleAdminUpdateSettings(event) {
    event.preventDefault();
    setAdminSettingsMsg("");
    const form = new FormData(event.currentTarget);
    const payload = {
      ai_provider: String(form.get("ai_provider") || "gemini"),
      gemini_model: String(form.get("gemini_model") || "gemini-2.5-flash").trim(),
      allow_ai_fallback: form.get("allow_ai_fallback") === "on",
      default_question_count: Number(form.get("default_question_count") || 5),
      default_time_limit_seconds: Number(form.get("default_time_limit_seconds") || 900),
      max_recording_mb: Number(form.get("max_recording_mb") || 100),
    };
    try {
      const updated = await requestJson("/interviews/admin/settings/", {
        method: "PATCH",
        token: accessToken,
        body: JSON.stringify(payload),
      });
      setAdminSettings(updated);
      setAdminSettingsMsg("Platform settings saved.");
      requestJson("/interviews/admin/activity/", { token: accessToken })
        .then((data) => Array.isArray(data) && setAdminActivity(data))
        .catch(() => {});
    } catch (error) {
      setAdminSettingsMsg(error.message);
    }
  }

  const displayName =
    [profile?.first_name, profile?.last_name].filter(Boolean).join(" ") ||
    profile?.username ||
    "Admin";
  const initials = displayName
    .split(/\s+/)
    .map((p) => p[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#overview" aria-label="SmartHire AI home">
          <span className="brand-mark">S</span>
          <span>
            SmartHire<span className="brand-light"> AI</span>
          </span>
        </a>
        <p className="nav-label">ADMINISTRATION</p>
        <nav aria-label="Admin workspace">
          {ADMIN_NAV_ITEMS.map(([id, label, iconPath]) => (
            <a
              key={id}
              className={`nav-link${activeNav === id ? " active" : ""}`}
              href={`#${id}`}
              onClick={(e) => {
                e.preventDefault();
                setActiveNav(id);
              }}
            >
              <svg className="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" aria-hidden="true">
                <path d={iconPath} strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              <span>{label}</span>
            </a>
          ))}
        </nav>
        <div className="sidebar-note">
          <span className="status-dot" />
          <span>Platform administration</span>
        </div>
      </aside>

      <main className="main-content" id="overview">
        <header className="topbar">
          <span className="breadcrumb">Admin portal / {activeNav.replace("admin-", "")}</span>
          <div className="topbar-actions">
            <NotificationBell
              notifications={notificationState.notifications}
              unreadCount={notificationState.unreadCount}
              loading={notificationState.loading}
              error={notificationState.error}
              markingAll={notificationState.markingAll}
              busyIds={notificationState.busyIds}
              onOpenRefresh={notificationState.refreshNotifications}
              onMarkRead={notificationState.handleMarkRead}
              onMarkAllRead={notificationState.handleMarkAllRead}
              onDismiss={notificationState.handleDismiss}
              onViewAll={() => setActiveNav("notifications")}
              activeNav={activeNav}
            />
            <div className="user-chip">
              <span className="avatar">{initials}</span>
              <span>{displayName}</span>
            </div>
            <button className="text-button" onClick={logout}>
              Sign out
            </button>
          </div>
        </header>

        {dashboardError && (
          <p className="form-message error" role="alert">
            {dashboardError}
          </p>
        )}

        {activeNav === "admin-overview" && (
          <section className="panel recruiter-panel" id="admin-overview">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">PLATFORM ADMINISTRATION</p>
                <h2>Platform Overview &amp; Activity</h2>
              </div>
            </div>
            {adminOverview ? (
              <>
                <div className="metric-grid">
                  <article className="metric-card">
                    <span>Total Users</span>
                    <strong>{adminOverview.users?.total ?? 0}</strong>
                  </article>
                  <article className="metric-card">
                    <span>Candidates</span>
                    <strong>{adminOverview.users?.candidates ?? 0}</strong>
                  </article>
                  <article className="metric-card">
                    <span>Recruiters</span>
                    <strong>{adminOverview.users?.recruiters ?? 0}</strong>
                  </article>
                  <article className="metric-card">
                    <span>Completed Interviews</span>
                    <strong>{adminOverview.interviews?.completed ?? 0}</strong>
                  </article>
                  <article className="metric-card">
                    <span>Platform Avg Score</span>
                    <strong>{adminOverview.interviews?.average_score ?? "Unavailable"}</strong>
                  </article>
                </div>
                <div className="resume-detail-grid" style={{ marginTop: 16 }}>
                  <div className="resume-subcard">
                    <h4>Recent System Activity</h4>
                    {adminActivity.length > 0 ? (
                      <ul className="interview-list">
                        {adminActivity.slice(0, 10).map((log) => {
                          const [label, variant] = ACTIVITY_LABELS[log.action] || [
                            log.action.replaceAll("_", " "),
                            "neutral",
                          ];
                          return (
                            <li className="interview-item" key={`act-${log.id}`}>
                              <div style={{ display: "grid", gap: 4 }}>
                                <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                                  <Badge variant={variant}>{label}</Badge>
                                  <strong style={{ fontSize: 13 }}>{log.actor || log.actor_username || "system"}</strong>
                                </div>
                                <span className="muted" style={{ fontSize: 12 }}>
                                  {log.target || "platform"} {log.details ? `· ${log.details}` : ""}
                                </span>
                              </div>
                              <span className="source-badge tabular-nums">
                                {new Date(log.created_at).toLocaleString()}
                              </span>
                            </li>
                          );
                        })}
                      </ul>
                    ) : (
                      <p className="muted">No system activity recorded yet.</p>
                    )}
                  </div>
                </div>
              </>
            ) : (
              <p className="muted">Loading platform overview...</p>
            )}
          </section>
        )}

        {activeNav === "admin-users" && (
          <section className="panel recruiter-panel" id="admin-users">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">USER &amp; RECRUITER MANAGEMENT</p>
                <h2>Accounts &amp; Role Assignments</h2>
              </div>
              <span className="step-count">{adminUsers.length} user(s)</span>
            </div>
            <form className="configurator-card" onSubmit={handleAdminCreateRecruiter} autoComplete="off" style={{ marginBottom: 16 }}>
              <h3>Create Recruiter Account</h3>
              <div className="interview-form-row">
                <label>
                  Recruiter username
                  <input name="username" autoComplete="off" required placeholder="e.g. recruiter_jane" />
                </label>
                <label>
                  Recruiter email
                  <input name="email" type="email" autoComplete="off" required placeholder="jane@company.com" />
                </label>
                <label>
                  Temporary password
                  <input name="password" type="password" autoComplete="new-password" minLength={8} required placeholder="Min 8 chars" />
                </label>
              </div>
              <div className="interview-form-row">
                <label>
                  First name
                  <input name="first_name" placeholder="Jane" />
                </label>
                <label>
                  Last name
                  <input name="last_name" placeholder="Doe" />
                </label>
              </div>
              {recruiterCreateError && (
                <p className="form-message error" role="alert">
                  {recruiterCreateError}
                </p>
              )}
              {recruiterCreateMsg && (
                <p className="muted" role="status">
                  {recruiterCreateMsg}
                </p>
              )}
              <button className="primary-button" type="submit">
                Create recruiter account
              </button>
            </form>
            <div className="interview-form-row" style={{ marginBottom: 12 }}>
              <label>
                Search users
                <input
                  type="search"
                  placeholder="Filter by username or email"
                  value={adminUserSearch}
                  onChange={(e) => setAdminUserSearch(e.target.value)}
                />
              </label>
              <label>
                Role filter
                <select
                  aria-label="Filter users by role"
                  value={adminUserRoleFilter}
                  onChange={(e) => setAdminUserRoleFilter(e.target.value)}
                >
                  <option value="ALL">All roles</option>
                  <option value="CANDIDATE">CANDIDATE</option>
                  <option value="RECRUITER">RECRUITER</option>
                  <option value="ADMIN">ADMIN</option>
                </select>
              </label>
            </div>
            {adminUsers.length > 0 ? (
              <table className="recruiter-candidates-table">
                <thead>
                  <tr>
                    <th>Username</th>
                    <th>Email</th>
                    <th>Role</th>
                    <th>Status</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {adminUsers
                    .filter((u) => {
                      const q = adminUserSearch.trim().toLowerCase();
                      const matchesSearch =
                        !q ||
                        String(u.username || "").toLowerCase().includes(q) ||
                        String(u.email || "").toLowerCase().includes(q);
                      const matchesRole =
                        adminUserRoleFilter === "ALL" || u.role === adminUserRoleFilter;
                      return matchesSearch && matchesRole;
                    })
                    .map((u) => (
                      <tr key={u.id}>
                        <td>{u.username}</td>
                        <td>{u.email}</td>
                        <td>
                          {u.id !== profile?.id ? (
                            <select
                              aria-label={`Role for ${u.username}`}
                              value={u.role}
                              onChange={(e) => handleAdminUpdateUser(u.id, { role: e.target.value })}
                            >
                              <option value="CANDIDATE">CANDIDATE</option>
                              <option value="RECRUITER">RECRUITER</option>
                              <option value="ADMIN">ADMIN</option>
                            </select>
                          ) : (
                            u.role
                          )}
                        </td>
                        <td>{u.is_active ? "Active" : "Disabled"}</td>
                        <td>
                          {u.id !== profile?.id && (
                            <button
                              type="button"
                              className="text-button"
                              onClick={() =>
                                u.is_active
                                  ? setConfirmDisableUser(u)
                                  : handleAdminUpdateUser(u.id, { is_active: true })
                              }
                            >
                              {u.is_active ? "Disable" : "Enable"}
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                </tbody>
              </table>
            ) : (
              <p className="muted">No user accounts found.</p>
            )}
          </section>
        )}

        {activeNav === "admin-config" && (
          <section className="panel recruiter-panel" id="admin-config">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">SYSTEM SETTINGS</p>
                <h2>AI &amp; Service Configuration</h2>
              </div>
            </div>
            {adminOverview?.configuration ? (
              <div className="metric-grid" style={{ marginBottom: 16 }}>
                <article className="metric-card">
                  <span>Gemini AI</span>
                  <Badge variant={adminOverview.configuration.gemini_configured ? "success" : "warning"} dot>
                    {adminOverview.configuration.gemini_configured ? "Configured" : "Fallback Only"}
                  </Badge>
                </article>
                <article className="metric-card">
                  <span>Speech Provider</span>
                  <Badge variant="info" dot>
                    {adminOverview.configuration.speech_provider}
                  </Badge>
                </article>
                <article className="metric-card">
                  <span>SMTP Email</span>
                  <Badge variant={adminOverview.configuration.smtp_configured ? "success" : "neutral"} dot>
                    {adminOverview.configuration.smtp_configured ? "Configured" : "Not Configured"}
                  </Badge>
                </article>
                <article className="metric-card">
                  <span>Google OAuth2</span>
                  <Badge variant={adminOverview.configuration.google_oauth_configured ? "success" : "neutral"} dot>
                    {adminOverview.configuration.google_oauth_configured ? "Configured" : "Not Configured"}
                  </Badge>
                </article>
              </div>
            ) : (
              <p className="muted">Configuration summary unavailable.</p>
            )}
            {adminSettings && (
              <form className="configurator-card" onSubmit={handleAdminUpdateSettings}>
                <h3>Platform &amp; AI Defaults</h3>
                <div className="interview-form-row">
                  <label>
                    AI provider
                    <select name="ai_provider" defaultValue={adminSettings.ai_provider || "gemini"}>
                      <option value="gemini">Gemini (with fallback if enabled)</option>
                      <option value="local">Local Deterministic Fallback</option>
                    </select>
                  </label>
                  <label>
                    Gemini model
                    <input name="gemini_model" defaultValue={adminSettings.gemini_model || "gemini-2.5-flash"} />
                  </label>
                  <label>
                    Default questions
                    <input
                      name="default_question_count"
                      type="number"
                      min="1"
                      max="15"
                      defaultValue={adminSettings.default_question_count ?? 5}
                    />
                  </label>
                </div>
                <div className="interview-form-row">
                  <label>
                    Default time limit (seconds)
                    <input
                      name="default_time_limit_seconds"
                      type="number"
                      min="60"
                      max="7200"
                      defaultValue={adminSettings.default_time_limit_seconds ?? 900}
                    />
                  </label>
                  <label>
                    Max recording size (MB)
                    <input
                      name="max_recording_mb"
                      type="number"
                      min="10"
                      max="500"
                      defaultValue={adminSettings.max_recording_mb ?? 100}
                    />
                  </label>
                  <label style={{ display: "flex", alignItems: "center", gap: 8, marginTop: 22 }}>
                    <input
                      name="allow_ai_fallback"
                      type="checkbox"
                      defaultChecked={Boolean(adminSettings.allow_ai_fallback)}
                    />
                    Allow deterministic fallback
                  </label>
                </div>
                {adminSettingsMsg && (
                  <p className="muted" role="status">
                    {adminSettingsMsg}
                  </p>
                )}
                <button className="primary-button" type="submit">
                  Save platform settings
                </button>
              </form>
            )}
          </section>
        )}

        <ConfirmModal
          open={Boolean(confirmDisableUser)}
          title="Disable user account?"
          message={`Are you sure you want to disable "${confirmDisableUser?.username}"? They will not be able to sign in until re-enabled.`}
          confirmLabel="Disable account"
          onCancel={() => setConfirmDisableUser(null)}
          onConfirm={() => {
            const target = confirmDisableUser;
            setConfirmDisableUser(null);
            if (target) {
              handleAdminUpdateUser(target.id, { is_active: false });
            }
          }}
        />

        {activeNav === "notifications" && (
          <NotificationHistoryView
            notifications={notificationState.notifications}
            unreadCount={notificationState.unreadCount}
            loading={notificationState.loading}
            error={notificationState.error}
            feedback={notificationState.feedback}
            markingAll={notificationState.markingAll}
            busyIds={notificationState.busyIds}
            emailRemindersEnabled={notificationState.emailRemindersEnabled}
            savingPreferences={notificationState.savingPreferences}
            onToggleEmailReminders={notificationState.handleToggleEmailReminders}
            onRefresh={notificationState.refreshNotifications}
            onMarkRead={notificationState.handleMarkRead}
            onMarkAllRead={notificationState.handleMarkAllRead}
            onDismiss={notificationState.handleDismiss}
            onBack={() => setActiveNav("admin-overview")}
          />
        )}

        <footer className="page-footer">
          <span>SmartHire AI</span>
          <span>Administration workspace</span>
        </footer>
      </main>
    </div>
  );
}
