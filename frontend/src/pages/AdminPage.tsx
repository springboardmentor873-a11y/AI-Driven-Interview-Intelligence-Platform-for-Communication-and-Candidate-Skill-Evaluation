import React, { useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  BellRing,
  CheckCircle2,
  Compass,
  Cpu,
  HardDrive,
  HeartPulse,
  LayoutDashboard,
  Search,
  Settings,
  Shield,
  Sliders,
  UserPlus,
  Users,
} from "lucide-react";
import { api, ApiError } from "../lib/api";

interface AdminUser {
  id: number;
  email: string;
  role: "candidate" | "recruiter" | "admin";
  is_active: boolean;
  full_name: string;
  auth_provider?: string;
}

type AdminSection =
  | "overview"
  | "users"
  | "monitoring"
  | "ai"
  | "health"
  | "notifications"
  | "logs"
  | "settings";

const NAV_ITEMS: Array<{ id: AdminSection; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "users", label: "User Management", icon: Users },
  { id: "monitoring", label: "Interview Monitoring", icon: Activity },
  { id: "ai", label: "AI Configuration", icon: Cpu },
  { id: "health", label: "System Health", icon: HeartPulse },
  { id: "notifications", label: "Notifications", icon: BellRing },
  { id: "logs", label: "Audit Logs", icon: Shield },
  { id: "settings", label: "Settings", icon: Settings },
];

export default function AdminPage() {
  const [section, setSection] = useState<AdminSection>("overview");
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [userSearch, setUserSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState<"all" | "candidate" | "recruiter" | "admin">("all");
  const [analytics, setAnalytics] = useState<any>(null);
  const [interviews, setInterviews] = useState<any[]>([]);
  const [audit, setAudit] = useState<any[]>([]);
  const [errors, setErrors] = useState<any[]>([]);
  const [aiSettings, setAiSettings] = useState<string>("{}");
  const [showAdvancedAiJson, setShowAdvancedAiJson] = useState(false);

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [role, setRole] = useState<"candidate" | "recruiter" | "admin">("recruiter");
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    api<AdminUser[]>("/api/admin/users").then(setUsers).catch(() => {});
    api("/api/admin/analytics").then(setAnalytics).catch(() => {});
    api<any[]>("/api/admin/interviews").then(setInterviews).catch(() => {});
    api<any[]>("/api/admin/audit").then(setAudit).catch(() => {});
    api<any[]>("/api/admin/errors").then(setErrors).catch(() => {});
    api<{ value: Record<string, unknown> }>("/api/admin/settings/ai")
      .then((r: any) => setAiSettings(JSON.stringify(r.value || {}, null, 2)))
      .catch(() => {});
  }

  useEffect(() => {
    load();
  }, []);

  async function handleCreateUser(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setMsg(null);
    try {
      await api("/api/admin/users", {
        method: "POST",
        body: JSON.stringify({ email, password, full_name: fullName, role }),
      });
      setEmail("");
      setPassword("");
      setFullName("");
      setMsg("Account created successfully.");
      load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create user");
    }
  }

  async function patchUser(u: AdminUser, patch: { role?: string; is_active?: boolean }) {
    if (patch.is_active === false && !window.confirm(`Deactivate user ${u.email}?`)) return;
    setError(null);
    setMsg(null);
    try {
      await api(`/api/admin/users/${u.id}`, {
        method: "PATCH",
        body: JSON.stringify(patch),
      });
      setMsg(`Updated ${u.email}.`);
      load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update user");
    }
  }

  async function saveAiSettings(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setMsg(null);
    try {
      const parsed = JSON.parse(aiSettings || "{}");
      await api("/api/admin/settings/ai", { method: "PUT", body: JSON.stringify({ value: parsed }) });
      setMsg("AI & platform settings saved.");
    } catch (err: any) {
      setError(err?.message || "Invalid JSON settings");
    }
  }

  async function runReminders() {
    setError(null);
    setMsg(null);
    try {
      const res = await api<{ sent: number }>("/api/admin/reminders/run", { method: "POST" });
      setMsg(`Processed scheduled reminders: ${res.sent} sent.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to run reminders");
    }
  }

  async function cleanupTokens() {
    setError(null);
    setMsg(null);
    try {
      const res = await api<{ revoked_tokens: number; refresh_tokens: number; password_reset_tokens: number }>(
        "/api/admin/tokens/cleanup",
        { method: "POST" }
      );
      setMsg(`Cleaned expired tokens — revoked: ${res.revoked_tokens}, refresh: ${res.refresh_tokens}, reset: ${res.password_reset_tokens}.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to clean up tokens");
    }
  }

  const filteredUsers = useMemo(() => {
    const q = userSearch.trim().toLowerCase();
    return users.filter((u) => {
      if (roleFilter !== "all" && u.role !== roleFilter) return false;
      if (!q) return true;
      return u.email.toLowerCase().includes(q) || (u.full_name || "").toLowerCase().includes(q);
    });
  }, [users, userSearch, roleFilter]);

  const recruiterRequests = useMemo(() => {
    return audit
      .filter((a) => a.action === "recruiter_access_request")
      .map((a) => {
        const parts = String(a.detail || "").split("|").map((s) => s.trim());
        return { id: a.id, email: parts[0] || "", name: parts[1] || "", org: parts[2] || "", note: parts[3] || "" };
      })
      .filter((r) => r.email && !users.some((u) => u.email.toLowerCase() === r.email.toLowerCase()));
  }, [audit, users]);

  const parsedAiObj = useMemo(() => {
    try {
      return JSON.parse(aiSettings || "{}");
    } catch {
      return {};
    }
  }, [aiSettings]);

  return (
    <div className="flex flex-col lg:flex-row gap-6 items-start">
      {/* Sidebar Navigation */}
      <aside
        data-tour="admin-sidebar"
        className="w-full lg:w-60 shrink-0 rounded-2xl border border-[#172033]/10 bg-white p-3 space-y-1 lg:sticky lg:top-20"
      >
        <div className="px-3 py-2">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-[#172033]/45">
            Admin Console
          </div>
        </div>
        <nav className="flex lg:flex-col gap-1 overflow-x-auto pb-1 lg:pb-0">
          {NAV_ITEMS.map(({ id, label, icon: Icon }) => {
            const active = section === id;
            return (
              <button
                key={id}
                type="button"
                data-tour={`admin-nav-${id}`}
                onClick={() => setSection(id)}
                className={`flex items-center gap-2.5 px-3 py-2 rounded-xl text-sm font-medium whitespace-nowrap transition-colors ${
                  active
                    ? "bg-[#3454D1] text-white shadow-sm"
                    : "text-[#172033]/75 hover:text-[#172033] hover:bg-[#FBE477]/30"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{label}</span>
              </button>
            );
          })}
        </nav>
      </aside>

      {/* Main Content */}
      <div className="flex-1 min-w-0 w-full space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-[#172033]">
              {NAV_ITEMS.find((n) => n.id === section)?.label}
            </h1>
            <p className="text-sm text-[#172033]/65">
              {section === "overview" && "Essential platform metrics, infrastructure status, and recent activity."}
              {section === "users" && "Manage accounts, approve recruiter access requests, and control user permissions."}
              {section === "monitoring" && "Track active and completed interview sessions across the platform."}
              {section === "ai" && "Review and configure local AI inference preferences."}
              {section === "health" && "Inspect PostgreSQL, Redis, storage capacity, and token hygiene."}
              {section === "notifications" && "Trigger scheduled interview reminders and review delivery status."}
              {section === "logs" && "Review administrative audit trails and security or error events."}
              {section === "settings" && "Platform governance controls and guided tour replay."}
            </p>
          </div>
        </div>

        {error && (
          <div className="rounded-xl border border-[#FF9275] bg-[#FF9275]/15 px-4 py-3 text-sm text-rose-800">
            {error}
          </div>
        )}
        {msg && (
          <div className="rounded-xl border border-emerald-300 bg-emerald-50 px-4 py-3 text-sm text-emerald-800 flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{msg}</span>
          </div>
        )}

        {/* 1. OVERVIEW */}
        {section === "overview" && (
          <div className="space-y-6">
            {analytics && (
              <div data-tour="admin-overview" className="grid sm:grid-cols-2 xl:grid-cols-4 gap-4">
                <div className="rounded-2xl border border-[#172033]/10 bg-white p-5">
                  <div className="text-xs font-medium text-[#172033]/60">Active Users</div>
                  <div className="text-2xl font-bold text-[#172033] mt-1">{analytics.active_users}</div>
                  <div className="text-xs text-[#172033]/55 mt-1">
                    {analytics.users_by_role?.candidate || 0} Candidates • {analytics.users_by_role?.recruiter || 0} Recruiters • {analytics.users_by_role?.admin || 0} Admins
                  </div>
                </div>
                <div className="rounded-2xl border border-[#172033]/10 bg-white p-5">
                  <div className="text-xs font-medium text-[#172033]/60">Evaluations &amp; Average</div>
                  <div className="text-2xl font-bold text-[#3454D1] mt-1">{analytics.average_overall ?? "—"}</div>
                  <div className="text-xs text-[#172033]/55 mt-1">
                    {analytics.total_evaluations || 0} completed • Fallback: {analytics.llm_fallback_rate_pct ?? 0}%
                  </div>
                </div>
                <div className="rounded-2xl border border-[#172033]/10 bg-white p-5">
                  <div className="text-xs font-medium text-[#172033]/60">Resumes &amp; Media</div>
                  <div className="text-2xl font-bold text-[#172033] mt-1">{analytics.total_resumes ?? 0}</div>
                  <div className="text-xs text-[#172033]/55 mt-1">
                    {analytics.media_storage_mb ?? 0} MB across {analytics.media_file_count ?? 0} files
                  </div>
                </div>
                <div className="rounded-2xl border border-[#172033]/10 bg-white p-5">
                  <div className="text-xs font-medium text-[#172033]/60">System Health</div>
                  <div className="text-sm font-semibold mt-2 flex flex-wrap gap-2">
                    <span className={`px-2.5 py-0.5 rounded-full text-xs ${analytics.db_ok ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"}`}>
                      PostgreSQL {analytics.db_ok ? "OK" : "Error"}
                    </span>
                    <span className={`px-2.5 py-0.5 rounded-full text-xs ${analytics.redis_ok ? "bg-emerald-50 text-emerald-700" : "bg-[#FBE477]/50 text-[#172033]"}`}>
                      Redis {analytics.redis_ok ? "OK" : "Fallback"}
                    </span>
                  </div>
                </div>
              </div>
            )}

            {recruiterRequests.length > 0 && (
              <div className="rounded-2xl border border-[#FBE477] bg-[#FBE477]/25 p-4 flex flex-wrap items-center justify-between gap-3">
                <div className="text-sm text-[#172033]">
                  <strong>{recruiterRequests.length} pending recruiter access request(s)</strong> awaiting administrator review.
                </div>
                <button
                  type="button"
                  onClick={() => setSection("users")}
                  className="px-3.5 py-1.5 rounded-xl bg-[#3454D1] text-white text-xs font-semibold"
                >
                  Review Requests
                </button>
              </div>
            )}

            <div className="grid lg:grid-cols-2 gap-6">
              <div className="rounded-2xl border border-[#172033]/10 bg-white p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-[#172033]">Recent Platform Activity</h2>
                  <button type="button" onClick={() => setSection("logs")} className="text-xs font-medium text-[#3454D1] hover:underline">
                    View logs
                  </button>
                </div>
                <div className="space-y-2">
                  {audit.slice(0, 5).map((a) => (
                    <div key={a.id} className="text-xs p-3 rounded-xl bg-[#FFFDF5] border border-[#172033]/10 flex justify-between gap-2">
                      <span className="text-[#172033]">
                        <strong className="text-[#3454D1]">{a.action.replace(/_/g, " ")}</strong>
                        {a.detail ? ` — ${a.detail}` : ""}
                      </span>
                      <span className="text-[#172033]/50 shrink-0">User #{a.user_id ?? "sys"}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="rounded-2xl border border-[#172033]/10 bg-white p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-[#172033]">Alerts &amp; Security Events</h2>
                  <button type="button" onClick={() => setSection("monitoring")} className="text-xs font-medium text-[#3454D1] hover:underline">
                    Monitor sessions
                  </button>
                </div>
                {errors.length === 0 ? (
                  <div className="rounded-xl bg-emerald-50/70 border border-emerald-200 p-4 text-xs text-emerald-800">
                    All clear — no security failures or error events logged.
                  </div>
                ) : (
                  <div className="space-y-2">
                    {errors.slice(0, 5).map((er) => (
                      <div key={er.id} className="text-xs p-3 rounded-xl bg-[#FF9275]/15 border border-[#FF9275]/40 flex justify-between">
                        <span className="text-rose-900">{er.action}: {er.detail}</span>
                        <span className="text-[#172033]/55">#{er.user_id ?? "anon"}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* 2. USER MANAGEMENT */}
        {section === "users" && (
          <div data-tour="admin-users" className="space-y-6">
            {recruiterRequests.length > 0 && (
              <div className="rounded-2xl border border-[#FBE477] bg-[#FFF8D6] p-5 space-y-3">
                <h2 className="text-sm font-semibold text-[#172033]">Pending Recruiter Access Requests</h2>
                <div className="space-y-2">
                  {recruiterRequests.map((req) => (
                    <div key={req.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-white border border-[#172033]/10 px-4 py-3 text-xs">
                      <div>
                        <div className="font-semibold text-[#172033]">{req.name} ({req.email})</div>
                        <div className="text-[#172033]/65">Organization: {req.org} {req.note ? `• "${req.note}"` : ""}</div>
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          setEmail(req.email);
                          setFullName(req.name);
                          setRole("recruiter");
                          setMsg(`Pre-filled recruiter provisioning form for ${req.email}. Set an initial password to create the account.`);
                        }}
                        className="px-3 py-1.5 rounded-lg bg-[#3454D1] text-white font-semibold"
                      >
                        Prepare Account
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="grid lg:grid-cols-3 gap-6 items-start">
              <div className="rounded-2xl border border-[#172033]/10 bg-white p-5 space-y-4">
                <div className="flex items-center gap-2 text-sm font-semibold text-[#172033]">
                  <UserPlus className="w-4 h-4 text-[#3454D1]" />
                  Provision / Invite User
                </div>
                <form onSubmit={handleCreateUser} className="space-y-3">
                  <input required type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="Email address" className="w-full rounded-xl bg-[#FFFDF5] border border-[#172033]/12 px-3 py-2 text-sm text-[#172033]" />
                  <input required type="password" minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Temporary password (min 8)" className="w-full rounded-xl bg-[#FFFDF5] border border-[#172033]/12 px-3 py-2 text-sm text-[#172033]" />
                  <input value={fullName} onChange={(e) => setFullName(e.target.value)} placeholder="Full name" className="w-full rounded-xl bg-[#FFFDF5] border border-[#172033]/12 px-3 py-2 text-sm text-[#172033]" />
                  <select value={role} onChange={(e) => setRole(e.target.value as any)} className="w-full rounded-xl bg-[#FFFDF5] border border-[#172033]/12 px-3 py-2 text-sm text-[#172033]">
                    <option value="candidate">Candidate</option>
                    <option value="recruiter">Recruiter</option>
                    <option value="admin">Administrator</option>
                  </select>
                  <button type="submit" className="w-full py-2.5 rounded-xl bg-[#3454D1] hover:bg-[#2742B0] text-sm font-semibold text-white">
                    Create Account
                  </button>
                </form>
              </div>

              <div className="lg:col-span-2 rounded-2xl border border-[#172033]/10 bg-white p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="relative flex-1 min-w-[200px]">
                    <Search className="w-4 h-4 text-[#172033]/45 absolute left-3 top-2.5" />
                    <input
                      value={userSearch}
                      onChange={(e) => setUserSearch(e.target.value)}
                      placeholder="Filter users by name or email..."
                      className="w-full pl-9 pr-3 py-2 rounded-xl bg-[#FFFDF5] border border-[#172033]/12 text-sm text-[#172033]"
                    />
                  </div>
                  <select
                    value={roleFilter}
                    onChange={(e) => setRoleFilter(e.target.value as any)}
                    className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 px-3 py-2 text-xs font-medium text-[#172033]"
                  >
                    <option value="all">All Roles ({users.length})</option>
                    <option value="candidate">Candidates</option>
                    <option value="recruiter">Recruiters</option>
                    <option value="admin">Admins</option>
                  </select>
                </div>

                <div className="space-y-2 max-h-[420px] overflow-y-auto">
                  {filteredUsers.map((u) => (
                    <div key={u.id} className="flex flex-wrap items-center justify-between gap-2 text-xs p-3 rounded-xl bg-[#FFFDF5] border border-[#172033]/10">
                      <div>
                        <div className="text-[#172033] font-semibold">{u.full_name || u.email}</div>
                        <div className="text-[#172033]/60">{u.email} • {u.auth_provider || "local"}</div>
                      </div>
                      <div className="flex items-center gap-2">
                        <select
                          value={u.role}
                          onChange={(e) => patchUser(u, { role: e.target.value })}
                          className="rounded-lg bg-white border border-[#172033]/15 px-2 py-1 text-xs text-[#172033]"
                        >
                          <option value="candidate">Candidate</option>
                          <option value="recruiter">Recruiter</option>
                          <option value="admin">Admin</option>
                        </select>
                        <button
                          type="button"
                          onClick={() => patchUser(u, { is_active: !u.is_active })}
                          className={`px-2.5 py-1 rounded-lg text-xs font-semibold ${
                            u.is_active ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"
                          }`}
                        >
                          {u.is_active ? "Active" : "Disabled"}
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* 3. INTERVIEW MONITORING */}
        {section === "monitoring" && (
          <div className="rounded-2xl border border-[#172033]/10 bg-white p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-[#172033]">Platform Interview Activity ({interviews.length})</h2>
            </div>
            <div className="space-y-2 max-h-[500px] overflow-y-auto text-xs">
              {interviews.map((iv) => (
                <div key={iv.id} className="p-3 rounded-xl bg-[#FFFDF5] border border-[#172033]/10 flex flex-wrap justify-between gap-2">
                  <span className="text-[#172033] font-medium capitalize">
                    Session #{iv.id} • User #{iv.user_id} • {iv.type} ({iv.domain})
                  </span>
                  <span className="text-[#3454D1] font-semibold">
                    {iv.status.replace("_", " ")} ({iv.progress}) {iv.overall != null ? `• ${iv.overall}/100` : ""}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* 4. AI CONFIGURATION */}
        {section === "ai" && (
          <div data-tour="admin-ai" className="rounded-2xl border border-[#172033]/10 bg-white p-6 space-y-5">
            <div className="grid sm:grid-cols-3 gap-4">
              <div className="rounded-xl bg-[#FFFDF5] border border-[#172033]/10 p-4">
                <div className="text-xs text-[#172033]/60">Active AI Provider</div>
                <div className="text-sm font-semibold text-[#172033] mt-1">{parsedAiObj.provider || "Local Ollama (Qwen 2.5)"}</div>
              </div>
              <div className="rounded-xl bg-[#FFFDF5] border border-[#172033]/10 p-4">
                <div className="text-xs text-[#172033]/60">Evaluation Fallback Rate</div>
                <div className="text-sm font-semibold text-[#3454D1] mt-1">{analytics?.llm_fallback_rate_pct ?? 0}%</div>
              </div>
              <div className="rounded-xl bg-[#FFFDF5] border border-[#172033]/10 p-4">
                <div className="text-xs text-[#172033]/60">Mode</div>
                <div className="text-sm font-semibold text-[#172033] mt-1">Free &amp; Local Inference</div>
              </div>
            </div>

            <div className="border-t border-[#172033]/10 pt-4">
              <button
                type="button"
                onClick={() => setShowAdvancedAiJson((v) => !v)}
                className="inline-flex items-center gap-2 text-xs font-semibold text-[#3454D1] hover:underline"
              >
                <Sliders className="w-3.5 h-3.5" />
                {showAdvancedAiJson ? "Hide Advanced Configuration (JSON)" : "Show Advanced Configuration (JSON)"}
              </button>

              {showAdvancedAiJson && (
                <form onSubmit={saveAiSettings} className="mt-4 space-y-3">
                  <textarea
                    rows={6}
                    value={aiSettings}
                    onChange={(e) => setAiSettings(e.target.value)}
                    className="w-full rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-3 text-xs font-mono text-[#172033]"
                  />
                  <button type="submit" className="px-4 py-2 rounded-xl bg-[#3454D1] hover:bg-[#2742B0] text-xs font-semibold text-white">
                    Save AI Settings
                  </button>
                </form>
              )}
            </div>
          </div>
        )}

        {/* 5. SYSTEM HEALTH */}
        {section === "health" && (
          <div className="rounded-2xl border border-[#172033]/10 bg-white p-6 space-y-5">
            <div className="grid sm:grid-cols-3 gap-4">
              <div className="rounded-xl bg-[#FFFDF5] border border-[#172033]/10 p-4 space-y-1">
                <div className="text-xs text-[#172033]/60">Database</div>
                <div className="text-base font-bold text-[#172033]">
                  PostgreSQL {analytics?.db_ok ? "Connected" : "Check Required"}
                </div>
              </div>
              <div className="rounded-xl bg-[#FFFDF5] border border-[#172033]/10 p-4 space-y-1">
                <div className="text-xs text-[#172033]/60">Cache &amp; Rate Limiter</div>
                <div className="text-base font-bold text-[#172033]">
                  Redis {analytics?.redis_ok ? "Connected" : "In-Memory Fallback"}
                </div>
              </div>
              <div className="rounded-xl bg-[#FFFDF5] border border-[#172033]/10 p-4 space-y-1">
                <div className="text-xs text-[#172033]/60 flex items-center gap-1">
                  <HardDrive className="w-3.5 h-3.5" /> Storage Usage
                </div>
                <div className="text-base font-bold text-[#172033]">
                  {analytics?.media_storage_mb ?? 0} MB ({analytics?.media_file_count ?? 0} files)
                </div>
              </div>
            </div>

            <div className="pt-2 border-t border-[#172033]/10 flex flex-wrap items-center justify-between gap-3">
              <div className="text-xs text-[#172033]/65">
                Purge expired JWT revocations, refresh tokens, and password reset tokens from PostgreSQL.
              </div>
              <button
                type="button"
                onClick={cleanupTokens}
                className="px-4 py-2 rounded-xl bg-[#FBE477] hover:bg-[#F5D954] text-xs font-semibold text-[#172033]"
              >
                Clean Expired Tokens
              </button>
            </div>
          </div>
        )}

        {/* 6. NOTIFICATIONS */}
        {section === "notifications" && (
          <div className="rounded-2xl border border-[#172033]/10 bg-white p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <h2 className="text-base font-semibold text-[#172033]">Scheduled Interview Reminders</h2>
                <p className="text-xs text-[#172033]/65 mt-0.5">
                  Trigger due upcoming interview email and in-app reminders immediately.
                </p>
              </div>
              <button
                type="button"
                onClick={runReminders}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#3454D1] hover:bg-[#2742B0] text-white text-xs font-semibold"
              >
                <BellRing className="w-4 h-4" />
                Run Scheduled Reminders
              </button>
            </div>
          </div>
        )}

        {/* 7. AUDIT LOGS */}
        {section === "logs" && (
          <div data-tour="admin-logs" className="grid lg:grid-cols-2 gap-6">
            <div className="rounded-2xl border border-[#172033]/10 bg-white p-5 space-y-3">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#172033]">
                <Shield className="w-4 h-4 text-[#3454D1]" />
                Administrative Audit Trail
              </div>
              <div className="space-y-1.5 max-h-[420px] overflow-y-auto">
                {audit.map((a) => (
                  <div key={a.id} className="text-xs p-2.5 rounded-xl bg-[#FFFDF5] border border-[#172033]/10 flex justify-between gap-2">
                    <span className="text-[#172033]">
                      <strong className="text-[#3454D1]">{a.action}</strong> — {a.detail}
                    </span>
                    <span className="text-[#172033]/55 shrink-0">#{a.user_id ?? "sys"}</span>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-2xl border border-[#172033]/10 bg-white p-5 space-y-3">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#172033]">
                <AlertTriangle className="w-4 h-4 text-[#B45309]" />
                Security &amp; Error Events
              </div>
              <div className="space-y-1.5 max-h-[420px] overflow-y-auto text-xs">
                {errors.length === 0 ? (
                  <p className="text-[#172033]/55">No security failures or error events logged.</p>
                ) : (
                  errors.map((er) => (
                    <div key={er.id} className="p-2.5 rounded-xl bg-[#FFFDF5] border border-[#172033]/10 flex justify-between">
                      <span className="text-[#92400E]">{er.action}: {er.detail}</span>
                      <span className="text-[#172033]/55">#{er.user_id ?? "anon"}</span>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        )}

        {/* 8. SETTINGS */}
        {section === "settings" && (
          <div className="rounded-2xl border border-[#172033]/10 bg-white p-6 space-y-4">
            <h2 className="text-base font-semibold text-[#172033]">Platform Governance &amp; Onboarding</h2>
            <p className="text-xs text-[#172033]/70 leading-relaxed max-w-2xl">
              Administrator and Recruiter accounts are provisioned strictly by authorized administrators. Public self-registration creates Candidate accounts only.
            </p>
            <button
              type="button"
              onClick={() => window.dispatchEvent(new CustomEvent("smarthire:open-tour"))}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl border border-[#172033]/15 bg-[#FFFDF5] hover:bg-[#FBE477]/40 text-xs font-semibold text-[#172033]"
            >
              <Compass className="w-4 h-4 text-[#3454D1]" />
              Replay Hiro Admin Tour
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
