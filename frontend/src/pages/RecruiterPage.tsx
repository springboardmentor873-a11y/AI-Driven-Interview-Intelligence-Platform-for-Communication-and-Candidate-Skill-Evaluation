import React, { useEffect, useMemo, useState } from "react";
import {
  BarChart3,
  Calendar,
  CheckCircle2,
  ClipboardList,
  Compass,
  Download,
  FileSpreadsheet,
  LayoutDashboard,
  Plus,
  Search,
  Settings,
  Trash2,
  Users,
  X,
} from "lucide-react";
import { api, ApiError, downloadPdf } from "../lib/api";

interface CandidateRow {
  id: number;
  name: string;
  shared_sessions: number;
  average_overall?: number | null;
  latest_session_at?: string | null;
  resume_skills?: string[];
}

interface SessionMonitor {
  id: number;
  candidate_id: number;
  status: string;
  type: string;
  domain: string;
  difficulty: string;
  progress: string;
  overall?: number | null;
}

interface Template {
  id: number;
  name: string;
  type: "technical" | "hr" | "behavioral" | "aptitude";
  domain: string;
  difficulty: "easy" | "medium" | "hard";
  num_questions: number;
  duration_minutes: number;
}

type RecruiterSection =
  | "overview"
  | "candidates"
  | "interviews"
  | "comparison"
  | "templates"
  | "reports"
  | "settings";

const NAV_ITEMS: Array<{ id: RecruiterSection; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "candidates", label: "Candidates", icon: Users },
  { id: "interviews", label: "Interviews", icon: Calendar },
  { id: "comparison", label: "Candidate Comparison", icon: BarChart3 },
  { id: "templates", label: "Interview Templates", icon: ClipboardList },
  { id: "reports", label: "Reports", icon: FileSpreadsheet },
  { id: "settings", label: "Settings", icon: Settings },
];

function statusBadge(status: string) {
  const s = status.toLowerCase();
  if (s === "completed") return "bg-emerald-50 text-emerald-700 border-emerald-200";
  if (s === "in_progress") return "bg-[#FBE477]/45 text-[#172033] border-[#FBE477]";
  return "bg-[#C4B5FD]/25 text-[#3454D1] border-[#C4B5FD]/50";
}

export default function RecruiterPage() {
  const [section, setSection] = useState<RecruiterSection>("overview");
  const [loading, setLoading] = useState(true);
  const [candidates, setCandidates] = useState<CandidateRow[]>([]);
  const [searchQ, setSearchQ] = useState("");
  const [minScoreFilter, setMinScoreFilter] = useState<"all" | "75" | "60">("all");
  const [sessionFilter, setSessionFilter] = useState<"all" | "completed" | "in_progress">("all");
  const [selectedProfile, setSelectedProfile] = useState<any>(null);
  const [selectedCandAnalytics, setSelectedCandAnalytics] = useState<any>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [sessions, setSessions] = useState<SessionMonitor[]>([]);
  const [templates, setTemplates] = useState<Template[]>([]);
  const [compareIds, setCompareIds] = useState("");
  const [ranking, setRanking] = useState<any[]>([]);
  const [compareNote, setCompareNote] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Template form
  const [tName, setTName] = useState("");
  const [tType, setTType] = useState<"technical" | "hr" | "behavioral" | "aptitude">("technical");
  const [tDomain, setTDomain] = useState("backend");
  const [tDiff, setTDiff] = useState<"easy" | "medium" | "hard">("medium");

  // Assign interview form
  const [assignCandId, setAssignCandId] = useState("");
  const [assignTplId, setAssignTplId] = useState("");
  const [assignSched, setAssignSched] = useState("");

  async function loadAll(q = "") {
    setLoading(true);
    const qs = q.trim() ? `?q=${encodeURIComponent(q.trim())}` : "";
    try {
      const [cands, sess, tpls] = await Promise.all([
        api<CandidateRow[]>(`/api/recruiter/candidates${qs}`).catch(() => []),
        api<SessionMonitor[]>("/api/recruiter/sessions").catch(() => []),
        api<Template[]>("/api/templates").catch(() => []),
      ]);
      setCandidates(cands);
      setSessions(sess);
      setTemplates(tpls);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAll();
  }, []);

  async function viewCandidate(c: CandidateRow) {
    setError(null);
    try {
      const [prof, an] = await Promise.all([
        api(`/api/recruiter/candidates/${c.id}`),
        api(`/api/recruiter/candidates/${c.id}/analytics`),
      ]);
      setSelectedProfile(prof);
      setSelectedCandAnalytics(an);
      setAssignCandId(String(c.id));
      setDrawerOpen(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load candidate details");
    }
  }

  async function handleCompare(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    const ids = compareIds.split(",").map((s) => s.trim()).filter(Boolean);
    if (ids.length < 2) {
      setError("Select or enter at least 2 shared interview IDs to compare.");
      return;
    }
    try {
      const qs = ids.map((id) => `interview_ids=${encodeURIComponent(id)}`).join("&");
      const res = await api<{ ranking: any[]; note: string }>(`/api/recruiter/compare?${qs}`);
      setRanking(res.ranking);
      setCompareNote(res.note);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Comparison failed");
    }
  }

  function toggleCompareId(id: number) {
    const cur = compareIds
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    const str = String(id);
    const next = cur.includes(str) ? cur.filter((x) => x !== str) : [...cur, str];
    setCompareIds(next.join(", "));
  }

  async function handleCreateTemplate(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setMsg(null);
    try {
      const created = await api<Template>("/api/templates", {
        method: "POST",
        body: JSON.stringify({ name: tName, type: tType, domain: tDomain, difficulty: tDiff, num_questions: 5, duration_minutes: 20 }),
      });
      setTemplates((prev) => [created, ...prev]);
      setTName("");
      setMsg(`Template "${created.name}" created.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Template creation failed");
    }
  }

  async function handleDeleteTemplate(id: number) {
    await api(`/api/templates/${id}`, { method: "DELETE" }).catch(() => {});
    setTemplates((prev) => prev.filter((t) => t.id !== id));
    setMsg("Template deleted.");
  }

  async function handleAssign(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setMsg(null);
    try {
      const payload: any = { candidate_id: Number(assignCandId) };
      if (assignTplId) payload.template_id = Number(assignTplId);
      if (assignSched) payload.scheduled_at = new Date(assignSched).toISOString();
      const res = await api<{ id: number }>("/api/recruiter/assign", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setMsg(`Assigned interview #${res.id} to candidate #${assignCandId}.`);
      setAssignSched("");
      loadAll(searchQ);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to assign interview");
    }
  }

  const completedSessions = useMemo(
    () => sessions.filter((s) => s.status.toLowerCase() === "completed"),
    [sessions]
  );
  const activeSessions = useMemo(
    () => sessions.filter((s) => s.status.toLowerCase() !== "completed"),
    [sessions]
  );
  const avgSharedScore = useMemo(() => {
    const scored = completedSessions.filter((s) => typeof s.overall === "number");
    if (!scored.length) return null;
    return (scored.reduce((a, b) => a + Number(b.overall || 0), 0) / scored.length).toFixed(1);
  }, [completedSessions]);

  const filteredCandidates = useMemo(() => {
    return candidates.filter((c) => {
      if (minScoreFilter === "75") return (c.average_overall ?? 0) >= 75;
      if (minScoreFilter === "60") return (c.average_overall ?? 0) >= 60;
      return true;
    });
  }, [candidates, minScoreFilter]);

  const filteredSessions = useMemo(() => {
    return sessions.filter((s) => {
      if (sessionFilter === "all") return true;
      return s.status.toLowerCase() === sessionFilter;
    });
  }, [sessions, sessionFilter]);

  const compareQs = compareIds
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean)
    .map((id) => `interview_ids=${encodeURIComponent(id)}`)
    .join("&");

  return (
    <div className="flex flex-col lg:flex-row gap-6 items-start">
      {/* Sidebar Navigation */}
      <aside
        data-tour="recruiter-sidebar"
        className="w-full lg:w-60 shrink-0 rounded-2xl border border-[#172033]/10 bg-white p-3 space-y-1 lg:sticky lg:top-20"
      >
        <div className="px-3 py-2">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-[#172033]/45">
            Recruiter Workspace
          </div>
        </div>
        <nav className="flex lg:flex-col gap-1 overflow-x-auto pb-1 lg:pb-0">
          {NAV_ITEMS.map(({ id, label, icon: Icon }) => {
            const active = section === id;
            return (
              <button
                key={id}
                type="button"
                data-tour={`recruiter-nav-${id}`}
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
              {section === "overview" && "Key recruitment metrics, active sessions, and quick workspace actions."}
              {section === "candidates" && "Browse candidates who consented to share their profiles and completed interviews."}
              {section === "interviews" && "Assign scheduled assessments and monitor live interview progress."}
              {section === "comparison" && "Compare comparable candidate sessions side-by-side using job-related rubric evidence."}
              {section === "templates" && "Create and manage standardized interview templates for your hiring roles."}
              {section === "reports" && "Download structured CSV summaries and PDF candidate assessment reports."}
              {section === "settings" && "Review workspace guidance, ethical evaluation standards, and onboarding tools."}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setSection("interviews")}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#3454D1] hover:bg-[#2742B0] text-white text-xs font-semibold transition-colors"
            >
              <Calendar className="w-3.5 h-3.5" />
              Assign Interview
            </button>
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
            <div data-tour="recruiter-overview-kpis" className="grid sm:grid-cols-2 xl:grid-cols-4 gap-4">
              <div className="rounded-2xl border border-[#172033]/10 bg-white p-5">
                <div className="text-xs font-medium text-[#172033]/60">Consented Candidates</div>
                <div className="text-2xl font-bold text-[#172033] mt-1">{candidates.length}</div>
              </div>
              <div className="rounded-2xl border border-[#172033]/10 bg-white p-5">
                <div className="text-xs font-medium text-[#172033]/60">Completed Shared Sessions</div>
                <div className="text-2xl font-bold text-[#3454D1] mt-1">{completedSessions.length}</div>
              </div>
              <div className="rounded-2xl border border-[#172033]/10 bg-white p-5">
                <div className="text-xs font-medium text-[#172033]/60">Active / Upcoming</div>
                <div className="text-2xl font-bold text-[#172033] mt-1">{activeSessions.length}</div>
              </div>
              <div className="rounded-2xl border border-[#172033]/10 bg-white p-5">
                <div className="text-xs font-medium text-[#172033]/60">Avg Shared Score</div>
                <div className="text-2xl font-bold text-[#3454D1] mt-1">{avgSharedScore ?? "—"}</div>
              </div>
            </div>

            <div className="grid lg:grid-cols-2 gap-6">
              <div className="rounded-2xl border border-[#172033]/10 bg-white p-5 space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-[#172033]">Recent Shared Sessions</h2>
                  <button
                    type="button"
                    onClick={() => setSection("interviews")}
                    className="text-xs font-medium text-[#3454D1] hover:underline"
                  >
                    View all
                  </button>
                </div>
                {sessions.length === 0 ? (
                  <p className="text-sm text-[#172033]/60">No shared sessions recorded yet.</p>
                ) : (
                  <div className="space-y-2">
                    {sessions.slice(0, 5).map((s) => (
                      <div
                        key={s.id}
                        className="flex items-center justify-between gap-3 rounded-xl bg-[#FFFDF5] border border-[#172033]/10 px-3.5 py-2.5 text-xs"
                      >
                        <div>
                          <div className="font-medium text-[#172033] capitalize">
                            Candidate #{s.candidate_id} • {s.type} ({s.domain})
                          </div>
                          <div className="text-[#172033]/55 mt-0.5">
                            Difficulty: {s.difficulty} • Progress: {s.progress}
                          </div>
                        </div>
                        <div className="flex items-center gap-2">
                          {s.overall != null && (
                            <span className="font-semibold text-[#3454D1]">{s.overall}/100</span>
                          )}
                          <span className={`px-2 py-0.5 rounded-full border text-[11px] font-medium capitalize ${statusBadge(s.status)}`}>
                            {s.status.replace("_", " ")}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="rounded-2xl border border-[#172033]/10 bg-white p-5 space-y-4">
                <h2 className="text-sm font-semibold text-[#172033]">Quick Actions</h2>
                <div className="grid sm:grid-cols-2 gap-3">
                  <button
                    type="button"
                    onClick={() => setSection("candidates")}
                    className="p-4 rounded-xl border border-[#172033]/10 bg-[#FFFDF5] hover:border-[#3454D1]/40 text-left space-y-1 transition-colors"
                  >
                    <Users className="w-4 h-4 text-[#3454D1]" />
                    <div className="text-sm font-semibold text-[#172033]">Review Candidates</div>
                    <div className="text-xs text-[#172033]/60">Inspect profiles & resumes</div>
                  </button>
                  <button
                    type="button"
                    onClick={() => setSection("comparison")}
                    className="p-4 rounded-xl border border-[#172033]/10 bg-[#FFFDF5] hover:border-[#3454D1]/40 text-left space-y-1 transition-colors"
                  >
                    <BarChart3 className="w-4 h-4 text-[#3454D1]" />
                    <div className="text-sm font-semibold text-[#172033]">Compare Sessions</div>
                    <div className="text-xs text-[#172033]/60">Side-by-side rubric view</div>
                  </button>
                  <button
                    type="button"
                    onClick={() => setSection("templates")}
                    className="p-4 rounded-xl border border-[#172033]/10 bg-[#FFFDF5] hover:border-[#3454D1]/40 text-left space-y-1 transition-colors"
                  >
                    <ClipboardList className="w-4 h-4 text-[#3454D1]" />
                    <div className="text-sm font-semibold text-[#172033]">Manage Templates</div>
                    <div className="text-xs text-[#172033]/60">{templates.length} active template(s)</div>
                  </button>
                  <button
                    type="button"
                    onClick={() => setSection("reports")}
                    className="p-4 rounded-xl border border-[#172033]/10 bg-[#FFFDF5] hover:border-[#3454D1]/40 text-left space-y-1 transition-colors"
                  >
                    <Download className="w-4 h-4 text-[#3454D1]" />
                    <div className="text-sm font-semibold text-[#172033]">Export Reports</div>
                    <div className="text-xs text-[#172033]/60">Download CSV & PDFs</div>
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* 2. CANDIDATES */}
        {section === "candidates" && (
          <div data-tour="recruiter-candidates" className="rounded-2xl border border-[#172033]/10 bg-white p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="relative flex-1 min-w-[220px] max-w-sm">
                <Search className="w-4 h-4 text-[#172033]/45 absolute left-3 top-2.5" />
                <input
                  value={searchQ}
                  onChange={(e) => {
                    setSearchQ(e.target.value);
                    loadAll(e.target.value);
                  }}
                  placeholder="Search candidates by name..."
                  className="w-full pl-9 pr-3 py-2 rounded-xl bg-[#FFFDF5] border border-[#172033]/12 text-sm text-[#172033]"
                />
              </div>
              <select
                value={minScoreFilter}
                onChange={(e) => setMinScoreFilter(e.target.value as any)}
                className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 px-3 py-2 text-xs font-medium text-[#172033]"
              >
                <option value="all">All Scores</option>
                <option value="75">Avg Score ≥ 75</option>
                <option value="60">Avg Score ≥ 60</option>
              </select>
            </div>

            {loading ? (
              <p className="text-sm text-[#172033]/60 py-6">Loading consented candidates...</p>
            ) : filteredCandidates.length === 0 ? (
              <div className="rounded-xl border border-dashed border-[#172033]/15 bg-[#FFFDF5] p-8 text-center text-sm text-[#172033]/65">
                No candidates match your current filters or have shared completed interviews yet.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="text-xs text-[#172033]/55 border-b border-[#172033]/10">
                    <tr>
                      <th className="py-2.5 pr-4 font-medium">Candidate</th>
                      <th className="py-2.5 pr-4 font-medium">Shared Sessions</th>
                      <th className="py-2.5 pr-4 font-medium">Average Score</th>
                      <th className="py-2.5 text-right font-medium">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#172033]/8">
                    {filteredCandidates.map((c) => (
                      <tr key={c.id} className="hover:bg-[#FFFDF5]">
                        <td className="py-3 pr-4">
                          <div className="font-medium text-[#172033]">{c.name}</div>
                          <div className="text-xs text-[#172033]/55">ID #{c.id}</div>
                        </td>
                        <td className="py-3 pr-4 text-[#172033]/80">{c.shared_sessions}</td>
                        <td className="py-3 pr-4 font-semibold text-[#3454D1]">
                          {c.average_overall != null ? `${c.average_overall}/100` : "—"}
                        </td>
                        <td className="py-3 text-right">
                          <button
                            type="button"
                            onClick={() => viewCandidate(c)}
                            className="px-3 py-1.5 rounded-lg bg-[#FBE477]/55 hover:bg-[#FBE477] text-xs font-semibold text-[#172033]"
                          >
                            View Profile
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}

        {/* 3. INTERVIEWS */}
        {section === "interviews" && (
          <div className="grid lg:grid-cols-3 gap-6 items-start">
            <div className="rounded-2xl border border-[#172033]/10 bg-white p-5 space-y-4">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#172033]">
                <Calendar className="w-4 h-4 text-[#3454D1]" />
                Schedule &amp; Assign Interview
              </div>
              <form onSubmit={handleAssign} className="space-y-3">
                <div>
                  <label className="block text-xs font-medium text-[#172033]/75 mb-1">Candidate ID</label>
                  <input
                    type="number"
                    required
                    value={assignCandId}
                    onChange={(e) => setAssignCandId(e.target.value)}
                    placeholder="e.g. 2"
                    className="w-full rounded-xl bg-[#FFFDF5] border border-[#172033]/12 px-3 py-2 text-sm text-[#172033]"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-[#172033]/75 mb-1">Interview Template</label>
                  <select
                    value={assignTplId}
                    onChange={(e) => setAssignTplId(e.target.value)}
                    className="w-full rounded-xl bg-[#FFFDF5] border border-[#172033]/12 px-3 py-2 text-sm text-[#172033]"
                  >
                    <option value="">Default Technical</option>
                    {templates.map((t) => (
                      <option key={t.id} value={t.id}>{t.name}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-[#172033]/75 mb-1">Scheduled Date &amp; Time</label>
                  <input
                    type="datetime-local"
                    value={assignSched}
                    onChange={(e) => setAssignSched(e.target.value)}
                    className="w-full rounded-xl bg-[#FFFDF5] border border-[#172033]/12 px-3 py-2 text-sm text-[#172033]"
                  />
                </div>
                <button
                  type="submit"
                  className="w-full py-2.5 rounded-xl bg-[#3454D1] hover:bg-[#2742B0] text-white text-sm font-semibold"
                >
                  Assign &amp; Notify Candidate
                </button>
              </form>
            </div>

            <div className="lg:col-span-2 rounded-2xl border border-[#172033]/10 bg-white p-5 space-y-4">
              <div className="flex items-center justify-between gap-3">
                <h2 className="text-sm font-semibold text-[#172033]">Session Monitor</h2>
                <select
                  value={sessionFilter}
                  onChange={(e) => setSessionFilter(e.target.value as any)}
                  className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 px-3 py-1.5 text-xs font-medium text-[#172033]"
                >
                  <option value="all">All Statuses</option>
                  <option value="completed">Completed</option>
                  <option value="in_progress">In Progress</option>
                </select>
              </div>
              {filteredSessions.length === 0 ? (
                <p className="text-sm text-[#172033]/60">No sessions match this filter.</p>
              ) : (
                <div className="space-y-2 max-h-[420px] overflow-y-auto">
                  {filteredSessions.map((s) => (
                    <div
                      key={s.id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-[#FFFDF5] border border-[#172033]/10 px-4 py-3 text-xs"
                    >
                      <div>
                        <div className="font-semibold text-[#172033] capitalize">
                          Session #{s.id} • Candidate #{s.candidate_id} • {s.type} ({s.domain})
                        </div>
                        <div className="text-[#172033]/60 mt-0.5">
                          Difficulty: {s.difficulty} • Progress: {s.progress}
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        {s.overall != null && (
                          <span className="font-semibold text-[#3454D1]">{s.overall}/100</span>
                        )}
                        <span className={`px-2.5 py-0.5 rounded-full border font-medium capitalize ${statusBadge(s.status)}`}>
                          {s.status.replace("_", " ")}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* 4. CANDIDATE COMPARISON */}
        {section === "comparison" && (
          <div data-tour="recruiter-compare" className="rounded-2xl border border-[#172033]/10 bg-white p-5 space-y-5">
            <form onSubmit={handleCompare} className="flex flex-wrap gap-2">
              <input
                value={compareIds}
                onChange={(e) => setCompareIds(e.target.value)}
                placeholder="Shared Interview IDs (e.g. 1, 2)"
                className="flex-1 min-w-[200px] rounded-xl bg-[#FFFDF5] border border-[#172033]/12 px-3 py-2 text-sm text-[#172033]"
              />
              <button
                type="submit"
                className="px-4 py-2 rounded-xl bg-[#3454D1] hover:bg-[#2742B0] text-sm font-semibold text-white"
              >
                Compare Sessions
              </button>
              {ranking.length >= 2 && (
                <button
                  type="button"
                  onClick={() => downloadPdf(`/api/recruiter/compare.pdf?${compareQs}`, "smarthire-recruiter-comparison.pdf").catch(() => {})}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#FBE477] hover:bg-[#F5D954] text-xs font-semibold text-[#172033]"
                >
                  <Download className="w-3.5 h-3.5" />
                  Export Comparison PDF
                </button>
              )}
            </form>

            {completedSessions.length > 0 && (
              <div className="space-y-2">
                <div className="text-xs font-medium text-[#172033]/65">
                  Quick-select completed shared sessions:
                </div>
                <div className="flex flex-wrap gap-2">
                  {completedSessions.slice(0, 8).map((s) => {
                    const selected = compareIds
                      .split(",")
                      .map((x) => x.trim())
                      .includes(String(s.id));
                    return (
                      <button
                        key={s.id}
                        type="button"
                        onClick={() => toggleCompareId(s.id)}
                        className={`px-3 py-1.5 rounded-lg border text-xs font-medium transition-colors ${
                          selected
                            ? "bg-[#3454D1] text-white border-[#3454D1]"
                            : "bg-[#FFFDF5] text-[#172033] border-[#172033]/12 hover:border-[#3454D1]/40"
                        }`}
                      >
                        #{s.id} • Cand #{s.candidate_id} ({s.type}) {s.overall != null ? `• ${s.overall}` : ""}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            {ranking.length > 0 && (
              <div className="space-y-3 pt-2 border-t border-[#172033]/10">
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="text-xs text-[#172033]/55 border-b border-[#172033]/10">
                      <tr>
                        <th className="py-2">Rank</th>
                        <th>Candidate</th>
                        <th>Interview Context</th>
                        <th>Overall Score</th>
                        <th>Coverage</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#172033]/8">
                      {ranking.map((r) => (
                        <tr key={r.interview_id}>
                          <td className="py-2.5 font-bold text-[#3454D1]">#{r.rank}</td>
                          <td className="text-[#172033] font-medium">{r.candidate}</td>
                          <td className="text-[#172033]/75 capitalize">{r.type} / {r.difficulty}</td>
                          <td className="font-semibold text-[#172033]">{r.overall} ({r.rating})</td>
                          <td className="text-[#172033]/65">{r.complete ? "Complete" : "Provisional"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {compareNote && (
                  <p className="text-xs text-[#172033]/65 bg-[#FFFDF5] rounded-xl p-3 border border-[#172033]/10">
                    {compareNote}
                  </p>
                )}
              </div>
            )}
          </div>
        )}

        {/* 5. INTERVIEW TEMPLATES */}
        {section === "templates" && (
          <div data-tour="recruiter-templates" className="grid lg:grid-cols-2 gap-6 items-start">
            <div className="rounded-2xl border border-[#172033]/10 bg-white p-5 space-y-4">
              <h2 className="text-sm font-semibold text-[#172033]">Create Interview Template</h2>
              <form onSubmit={handleCreateTemplate} className="space-y-3">
                <div>
                  <label className="block text-xs font-medium text-[#172033]/75 mb-1">Template Name</label>
                  <input
                    required
                    value={tName}
                    onChange={(e) => setTName(e.target.value)}
                    placeholder="e.g. Backend Python Screen"
                    className="w-full rounded-xl bg-[#FFFDF5] border border-[#172033]/12 px-3 py-2 text-sm text-[#172033]"
                  />
                </div>
                <div className="grid sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-medium text-[#172033]/75 mb-1">Domain</label>
                    <input
                      required
                      value={tDomain}
                      onChange={(e) => setTDomain(e.target.value)}
                      placeholder="backend"
                      className="w-full rounded-xl bg-[#FFFDF5] border border-[#172033]/12 px-3 py-2 text-sm text-[#172033]"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-[#172033]/75 mb-1">Interview Type</label>
                    <select
                      value={tType}
                      onChange={(e) => setTType(e.target.value as any)}
                      className="w-full rounded-xl bg-[#FFFDF5] border border-[#172033]/12 px-3 py-2 text-sm text-[#172033]"
                    >
                      <option value="technical">Technical</option>
                      <option value="hr">HR</option>
                      <option value="behavioral">Behavioral</option>
                      <option value="aptitude">Aptitude</option>
                    </select>
                  </div>
                </div>
                <div>
                  <label className="block text-xs font-medium text-[#172033]/75 mb-1">Difficulty</label>
                  <select
                    value={tDiff}
                    onChange={(e) => setTDiff(e.target.value as any)}
                    className="w-full rounded-xl bg-[#FFFDF5] border border-[#172033]/12 px-3 py-2 text-sm text-[#172033]"
                  >
                    <option value="easy">Easy</option>
                    <option value="medium">Medium</option>
                    <option value="hard">Hard</option>
                  </select>
                </div>
                <button
                  type="submit"
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#3454D1] hover:bg-[#2742B0] text-sm font-semibold text-white"
                >
                  <Plus className="w-4 h-4" />
                  Create Template
                </button>
              </form>
            </div>

            <div className="rounded-2xl border border-[#172033]/10 bg-white p-5 space-y-3">
              <h2 className="text-sm font-semibold text-[#172033]">Saved Templates ({templates.length})</h2>
              {templates.length === 0 ? (
                <p className="text-sm text-[#172033]/60">No custom templates created yet.</p>
              ) : (
                <div className="space-y-2">
                  {templates.map((t) => (
                    <div
                      key={t.id}
                      className="flex items-center justify-between gap-2 rounded-xl bg-[#FFFDF5] border border-[#172033]/10 px-4 py-3 text-sm"
                    >
                      <div>
                        <div className="font-medium text-[#172033]">{t.name}</div>
                        <div className="text-xs text-[#172033]/60 capitalize">
                          {t.type} • {t.domain} • {t.difficulty} • {t.num_questions} Qs ({t.duration_minutes} min)
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => handleDeleteTemplate(t.id)}
                        className="p-1.5 rounded-lg text-[#172033]/45 hover:text-rose-700 hover:bg-rose-50"
                        title="Delete template"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* 6. REPORTS */}
        {section === "reports" && (
          <div className="rounded-2xl border border-[#172033]/10 bg-white p-6 space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <h2 className="text-base font-semibold text-[#172033]">Recruitment Data &amp; Assessment Exports</h2>
                <p className="text-xs text-[#172033]/65 mt-0.5">
                  Export consented session summaries as CSV or download individual candidate PDF reports.
                </p>
              </div>
              <button
                type="button"
                onClick={() => downloadPdf("/api/recruiter/export.csv", "smarthire-shared-sessions.csv").catch(() => {})}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#3454D1] hover:bg-[#2742B0] text-white text-xs font-semibold"
              >
                <Download className="w-4 h-4" />
                Export All Shared Sessions (CSV)
              </button>
            </div>

            {completedSessions.length === 0 ? (
              <p className="text-sm text-[#172033]/60">No completed shared sessions available for PDF export yet.</p>
            ) : (
              <div className="space-y-2">
                {completedSessions.map((s) => (
                  <div
                    key={s.id}
                    className="flex items-center justify-between gap-3 rounded-xl bg-[#FFFDF5] border border-[#172033]/10 px-4 py-2.5 text-xs"
                  >
                    <span className="font-medium text-[#172033] capitalize">
                      Session #{s.id} • Candidate #{s.candidate_id} • {s.type} ({s.domain}) • Score: {s.overall ?? "—"}
                    </span>
                    <button
                      type="button"
                      onClick={() => downloadPdf(`/api/interviews/${s.id}/report.pdf`, `smarthire-report-${s.id}.pdf`).catch(() => {})}
                      className="inline-flex items-center gap-1 px-3 py-1 rounded-lg bg-[#FBE477]/60 hover:bg-[#FBE477] font-semibold text-[#172033]"
                    >
                      <Download className="w-3.5 h-3.5" />
                      PDF Report
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* 7. SETTINGS */}
        {section === "settings" && (
          <div className="rounded-2xl border border-[#172033]/10 bg-white p-6 space-y-4">
            <h2 className="text-base font-semibold text-[#172033]">Workspace Guidelines &amp; Controls</h2>
            <div className="grid sm:grid-cols-2 gap-4 text-xs text-[#172033]/75 leading-relaxed">
              <div className="rounded-xl bg-[#FFFDF5] border border-[#172033]/10 p-4 space-y-1.5">
                <div className="font-semibold text-[#172033]">Consent-First Access</div>
                <p>
                  Recruiters can only inspect candidates and interview sessions that candidates explicitly consented to share.
                </p>
              </div>
              <div className="rounded-xl bg-[#FFFDF5] border border-[#172033]/10 p-4 space-y-1.5">
                <div className="font-semibold text-[#172033]">Human-in-the-Loop Evaluation</div>
                <p>
                  Comparisons use job-related rubric evidence and disclose differences in difficulty or coverage. Facial or gaze signals are never used for hiring decisions.
                </p>
              </div>
            </div>
            <div className="pt-2">
              <button
                type="button"
                onClick={() => window.dispatchEvent(new CustomEvent("smarthire:open-tour"))}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl border border-[#172033]/15 bg-[#FFFDF5] hover:bg-[#FBE477]/40 text-xs font-semibold text-[#172033]"
              >
                <Compass className="w-4 h-4 text-[#3454D1]" />
                Replay Hiro Recruiter Tour
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Candidate Profile Slide-Over Drawer */}
      {drawerOpen && selectedProfile && selectedCandAnalytics && (
        <div className="fixed inset-0 z-40 bg-[#172033]/25 backdrop-blur-xs flex justify-end">
          <div className="w-full max-w-md bg-white h-full shadow-2xl border-l border-[#172033]/12 p-6 overflow-y-auto space-y-5">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 className="text-lg font-bold text-[#172033]">{selectedProfile.name}</h3>
                <p className="text-xs text-[#172033]/60">
                  Shared Avg: <strong>{selectedCandAnalytics.average_overall ?? "—"}</strong> • Sessions: {selectedCandAnalytics.sessions}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setDrawerOpen(false)}
                className="p-1.5 rounded-lg text-[#172033]/55 hover:bg-[#172033]/5"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {selectedProfile.resume?.skills?.length > 0 && (
              <div className="space-y-2">
                <div className="text-xs font-semibold uppercase tracking-wider text-[#172033]/55">
                  Verified Resume Skills
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {selectedProfile.resume.skills.slice(0, 14).map((s: string) => (
                    <span
                      key={s}
                      className="px-2.5 py-1 rounded-lg bg-[#FFFDF5] border border-[#172033]/12 text-xs text-[#172033]"
                    >
                      {s}
                    </span>
                  ))}
                </div>
              </div>
            )}

            <div className="space-y-2">
              <div className="text-xs font-semibold uppercase tracking-wider text-[#172033]/55">
                Shared Interviews
              </div>
              {selectedProfile.shared_interviews?.map((si: any) => (
                <div
                  key={si.id}
                  className="flex items-center justify-between rounded-xl bg-[#FFFDF5] border border-[#172033]/10 px-3 py-2.5 text-xs"
                >
                  <span className="capitalize font-medium text-[#172033]">
                    #{si.id} {si.type} ({si.domain}, {si.difficulty})
                  </span>
                  <div className="flex items-center gap-2">
                    <span className="text-[#3454D1] font-semibold">{si.overall ?? "—"}</span>
                    <button
                      type="button"
                      onClick={() => downloadPdf(`/api/interviews/${si.id}/report.pdf`, `smarthire-report-${si.id}.pdf`).catch(() => {})}
                      className="text-[#3454D1] underline font-medium"
                    >
                      PDF
                    </button>
                  </div>
                </div>
              ))}
            </div>

            <button
              type="button"
              onClick={() => {
                setDrawerOpen(false);
                setSection("interviews");
              }}
              className="w-full py-2.5 rounded-xl bg-[#3454D1] hover:bg-[#2742B0] text-white text-sm font-semibold"
            >
              Assign Interview to {selectedProfile.name}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
