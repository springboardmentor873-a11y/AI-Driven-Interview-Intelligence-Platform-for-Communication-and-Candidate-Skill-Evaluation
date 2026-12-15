import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  BarChart,
  Bar,
} from "recharts";
import {
  Activity,
  ArrowRight,
  Award,
  Bell,
  Calendar,
  CheckCircle2,
  Download,
  FileText,
  Mic,
  Plus,
  Target,
  Trash2,
  TrendingUp,
} from "lucide-react";
import { api, ApiError, downloadPdf } from "../lib/api";
import HiroMascot from "../components/HiroMascot";

interface GoalItem {
  id: number;
  title: string;
  target_category: string;
  target_score: number;
  completed: boolean;
}

interface NotifPrefs {
  email_reminders: boolean;
  email_reports: boolean;
  email_assignments: boolean;
  practice_reminders: boolean;
  timezone: string;
}

export default function DashboardPage() {
  const [data, setData] = useState<any>(null);
  const [providers, setProviders] = useState<any>(null);
  const [goals, setGoals] = useState<GoalItem[]>([]);
  const [prefs, setPrefs] = useState<NotifPrefs>({
    email_reminders: true,
    email_reports: true,
    email_assignments: true,
    practice_reminders: true,
    timezone: "UTC",
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  // Filters
  const [fType, setFType] = useState("");
  const [fDiff, setFDiff] = useState("");
  const [fDomain, setFDomain] = useState("");
  const [fStart, setFStart] = useState("");

  // Goal form
  const [goalTitle, setGoalTitle] = useState("");
  const [goalCat, setGoalCat] = useState("overall");
  const [goalScore, setGoalScore] = useState(80);

  async function loadAnalytics() {
    const params = new URLSearchParams();
    if (fType) params.set("interview_type", fType);
    if (fDiff) params.set("difficulty", fDiff);
    if (fDomain.trim()) params.set("domain", fDomain.trim());
    if (fStart) params.set("start_date", fStart);
    const qs = params.toString() ? `?${params.toString()}` : "";
    const res = await api(`/api/analytics/me${qs}`);
    setData(res);
  }

  useEffect(() => {
    Promise.all([
      loadAnalytics(),
      api("/api/interviews/health/providers").then(setProviders).catch(() => {}),
      api<GoalItem[]>("/api/goals").then(setGoals).catch(() => {}),
      api<NotifPrefs>("/api/notifications/preferences").then(setPrefs).catch(() => {}),
    ])
      .catch((err) => setError(err?.message || "Failed to load dashboard analytics"))
      .finally(() => setLoading(false));
  }, []);

  async function applyFilters(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await loadAnalytics();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to filter analytics");
    }
  }

  async function handleAddGoal(e: React.FormEvent) {
    e.preventDefault();
    if (!goalTitle.trim()) return;
    setError(null);
    try {
      const created = await api<GoalItem>("/api/goals", {
        method: "POST",
        body: JSON.stringify({ title: goalTitle.trim(), target_category: goalCat, target_score: goalScore }),
      });
      setGoals((prev) => [created, ...prev]);
      setGoalTitle("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create goal");
    }
  }

  async function toggleGoal(g: GoalItem) {
    try {
      const updated = await api<GoalItem>(`/api/goals/${g.id}`, {
        method: "PATCH",
        body: JSON.stringify({ completed: !g.completed }),
      });
      setGoals((prev) => prev.map((x) => (x.id === g.id ? { ...x, completed: updated.completed } : x)));
    } catch {}
  }

  async function deleteGoal(id: number) {
    await api(`/api/goals/${id}`, { method: "DELETE" }).catch(() => {});
    setGoals((prev) => prev.filter((x) => x.id !== id));
  }

  async function savePrefs(next: NotifPrefs) {
    setPrefs(next);
    try {
      await api("/api/notifications/preferences", { method: "PUT", body: JSON.stringify(next) });
      setMsg("Notification preferences saved.");
    } catch {}
  }

  const skillChartData = data
    ? Object.entries(data.skill_averages || {}).map(([name, score]) => ({
        name: name.replace(/_/g, " "),
        score,
      }))
    : [];

  return (
    <div className="space-y-6">
      <div className="rounded-3xl border border-[#172033]/10 bg-[#FBE477]/30 px-5 py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3.5">
          <HiroMascot expression={data?.sessions > 0 ? "happy" : "waving"} size="sm" />
          <div>
            <h1 className="text-2xl font-bold text-[#172033]">Candidate Dashboard</h1>
            <p className="text-sm text-[#172033]/75">
              {data?.sessions > 0
                ? "Great momentum! Review your rubric trends, skill gaps, and next practice target."
                : "Welcome to Career Studio! Upload a resume or start a mock interview with Hiro."}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => downloadPdf("/api/analytics/me/summary.pdf", "smarthire-progress-summary.pdf").catch(() => {})}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-[#172033]/15 bg-white hover:bg-[#FBE477]/25 text-xs text-[#172033]"
          >
            <Download className="w-3.5 h-3.5" />
            Summary PDF
          </button>
          <button
            type="button"
            onClick={() => downloadPdf("/api/analytics/me/export.csv", "smarthire-analytics.csv").catch(() => {})}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-[#172033]/15 bg-white hover:bg-[#FBE477]/25 text-xs text-[#172033]"
          >
            <Download className="w-3.5 h-3.5" />
            Export CSV
          </button>
          <Link
            to="/resumes"
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg border border-[#172033]/15 bg-white hover:bg-[#FBE477]/25 text-sm text-[#172033]"
          >
            <FileText className="w-4 h-4" />
            Resumes
          </Link>
          <Link
            to="/interview"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#3454D1] hover:bg-[#2742B0] text-sm font-medium text-white"
          >
            <Mic className="w-4 h-4" />
            Start Interview
          </Link>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-[#FF9275] bg-[#FF9275]/20 px-4 py-3 text-sm text-rose-700">{error}</div>
      )}
      {msg && (
        <div className="rounded-lg border border-emerald-300 bg-emerald-50 px-4 py-3 text-sm text-[#3454D1]">{msg}</div>
      )}

      {providers && (
        <div className="rounded-xl border border-[#172033]/12 bg-white px-4 py-2.5 flex flex-wrap items-center gap-4 text-xs text-[#172033]/65">
          <span>
            LLM (Ollama):{" "}
            <strong className={providers.llm?.available ? "text-[#3454D1]" : "text-[#B45309]"}>
              {providers.llm?.available ? "Connected" : "Template Fallback"}
            </strong>
          </span>
          <span>
            Speech-to-Text:{" "}
            <strong className={providers.stt?.available ? "text-[#3454D1]" : "text-[#B45309]"}>
              {providers.stt?.available ? "Faster-Whisper Ready" : "Browser Dictation / Text Mode"}
            </strong>
          </span>
          <span>
            Vision:{" "}
            <strong className={providers.vision?.available ? "text-[#3454D1]" : "text-[#172033]/65"}>
              {providers.vision?.available ? "OpenCV/MediaPipe Ready" : "Unavailable"}
            </strong>
          </span>
        </div>
      )}

      {/* Analytics Filter Bar */}
      <form onSubmit={applyFilters} className="rounded-2xl border border-[#172033]/12 bg-white p-3.5 grid sm:grid-cols-5 gap-2.5 items-end">
        <div>
          <label className="block text-[11px] text-[#172033]/65 mb-1">Type</label>
          <select value={fType} onChange={(e) => setFType(e.target.value)} className="w-full rounded-lg bg-[#FFFDF5] border border-[#172033]/12 px-2.5 py-1.5 text-xs text-[#172033]">
            <option value="">All Types</option>
            <option value="technical">Technical</option>
            <option value="hr">HR</option>
            <option value="behavioral">Behavioral</option>
            <option value="aptitude">Aptitude</option>
          </select>
        </div>
        <div>
          <label className="block text-[11px] text-[#172033]/65 mb-1">Difficulty</label>
          <select value={fDiff} onChange={(e) => setFDiff(e.target.value)} className="w-full rounded-lg bg-[#FFFDF5] border border-[#172033]/12 px-2.5 py-1.5 text-xs text-[#172033]">
            <option value="">All Levels</option>
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
          </select>
        </div>
        <div>
          <label className="block text-[11px] text-[#172033]/65 mb-1">Domain</label>
          <input value={fDomain} onChange={(e) => setFDomain(e.target.value)} placeholder="e.g. backend" className="w-full rounded-lg bg-[#FFFDF5] border border-[#172033]/12 px-2.5 py-1.5 text-xs text-[#172033]" />
        </div>
        <div>
          <label className="block text-[11px] text-[#172033]/65 mb-1">From Date</label>
          <input type="date" value={fStart} onChange={(e) => setFStart(e.target.value)} className="w-full rounded-lg bg-[#FFFDF5] border border-[#172033]/12 px-2.5 py-1.5 text-xs text-[#172033]" />
        </div>
        <button type="submit" className="px-4 py-1.5 rounded-lg bg-[#3454D1] hover:bg-[#2742B0] text-xs font-medium text-white h-[30px]">
          Apply Filters
        </button>
      </form>

      {loading ? (
        <div className="text-sm text-[#172033]/65">Loading analytics...</div>
      ) : (
        <>
          <div className="grid sm:grid-cols-4 gap-4">
            <div className="rounded-2xl border border-[#172033]/12 bg-white p-5">
              <div className="text-xs text-[#172033]/65 flex items-center justify-between">
                <span>Completed Sessions</span>
                <Activity className="w-4 h-4 text-[#3454D1]" />
              </div>
              <div className="mt-2 text-3xl font-bold text-[#172033]">{data?.sessions ?? 0}</div>
            </div>

            <div className="rounded-2xl border border-[#172033]/12 bg-white p-5">
              <div className="text-xs text-[#172033]/65 flex items-center justify-between">
                <span>Average Overall</span>
                <TrendingUp className="w-4 h-4 text-[#3454D1]" />
              </div>
              <div className="mt-2 text-3xl font-bold text-[#172033]">
                {data?.average_overall != null ? `${data.average_overall}` : "—"}
              </div>
            </div>

            <div className="rounded-2xl border border-[#172033]/12 bg-white p-5">
              <div className="text-xs text-[#172033]/65 flex items-center justify-between">
                <span>Personal Best</span>
                <Award className="w-4 h-4 text-[#B45309]" />
              </div>
              <div className="mt-2 text-3xl font-bold text-[#172033]">
                {data?.personal_best ? `${data.personal_best.score}` : "—"}
              </div>
              {data?.personal_best && (
                <div className="text-[11px] text-[#172033]/65 mt-0.5 capitalize">
                  {data.personal_best.type} • {data.personal_best.domain}
                </div>
              )}
            </div>

            <div className="rounded-2xl border border-[#172033]/12 bg-white p-5">
              <div className="text-xs text-[#172033]/65 flex items-center justify-between">
                <span>30-Day Consistency</span>
                <Calendar className="w-4 h-4 text-[#3454D1]" />
              </div>
              <div className="mt-2 text-3xl font-bold text-[#172033]">
                {data?.consistency?.sessions_last_30d ?? 0}
                <span className="text-xs font-normal text-[#172033]/65 ml-1.5">
                  ({data?.consistency?.active_days_30d ?? 0} active days)
                </span>
              </div>
            </div>
          </div>

          {data?.readiness_insight && (
            <div className="rounded-xl border border-[#3454D1]/25 bg-[#C4B5FD]/20 px-4 py-3 text-xs text-[#172033]">
              <strong className="text-[#3454D1]">Readiness Insight:</strong> {data.readiness_insight}
            </div>
          )}

          {data && data.sessions > 0 ? (
            <>
              <div className="grid lg:grid-cols-2 gap-6">
                <div className="rounded-2xl border border-[#172033]/12 bg-white p-5 space-y-4">
                  <h2 className="text-sm font-semibold text-[#172033]">Score Trend Over Time</h2>
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={data.trend}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                        <XAxis dataKey="interview_id" stroke="#475569" fontSize={12} />
                        <YAxis domain={[0, 100]} stroke="#475569" fontSize={12} />
                        <Tooltip contentStyle={{ backgroundColor: "#FFFDF5", borderColor: "#CBD5E1", color: "#172033" }} />
                        <Line type="monotone" dataKey="overall" stroke="#3454D1" strokeWidth={2.5} dot={{ r: 4 }} />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="rounded-2xl border border-[#172033]/12 bg-white p-5 space-y-4">
                  <h2 className="text-sm font-semibold text-[#172033]">Skill Averages</h2>
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={skillChartData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                        <XAxis dataKey="name" stroke="#475569" fontSize={10} />
                        <YAxis domain={[0, 100]} stroke="#475569" fontSize={12} />
                        <Tooltip contentStyle={{ backgroundColor: "#FFFDF5", borderColor: "#CBD5E1", color: "#172033" }} />
                        <Bar dataKey="score" fill="#FF9275" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>

              {/* Type / Difficulty Breakdown + Weak-Area Prediction */}
              <div className="grid lg:grid-cols-2 gap-6">
                <div className="rounded-2xl border border-[#172033]/12 bg-white p-5 space-y-3">
                  <h2 className="text-sm font-semibold text-[#172033]">Performance by Type &amp; Difficulty</h2>
                  <div className="grid sm:grid-cols-2 gap-3 text-xs">
                    <div className="space-y-1.5">
                      <div className="text-[#172033]/65 font-medium">By Type</div>
                      {(data.by_type || []).map((b: any) => (
                        <div key={b.label} className="flex justify-between rounded-lg bg-[#FFFDF5] border border-[#172033]/12 px-3 py-1.5">
                          <span className="capitalize text-[#172033]">{b.label} ({b.count})</span>
                          <span className="text-[#3454D1] font-medium">{b.average_overall}</span>
                        </div>
                      ))}
                    </div>
                    <div className="space-y-1.5">
                      <div className="text-[#172033]/65 font-medium">By Difficulty</div>
                      {(data.by_difficulty || []).map((b: any) => (
                        <div key={b.label} className="flex justify-between rounded-lg bg-[#FFFDF5] border border-[#172033]/12 px-3 py-1.5">
                          <span className="capitalize text-[#172033]">{b.label} ({b.count})</span>
                          <span className="text-[#3454D1] font-medium">{b.average_overall}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>

                <div className="rounded-2xl border border-[#172033]/12 bg-white p-5 space-y-3">
                  <h2 className="text-sm font-semibold text-[#172033]">Weak-Area Prediction &amp; Practice</h2>
                  {(data.observed_weaknesses?.length > 0 || data.weak_area_predictions?.length > 0 || data.recommended_practice?.length > 0) ? (
                    <div className="space-y-2 text-xs">
                      {(data.observed_weaknesses || []).slice(0, 3).map((w: any) => (
                        <div key={w.skill} className="rounded-lg border border-[#FBE477] bg-[#FBE477]/25 px-3 py-2 flex justify-between">
                          <span className="capitalize text-[#172033]">Observed: {w.skill.replace(/_/g, " ")}</span>
                          <span className="text-[#92400E] font-semibold">{w.average}/100 ({w.sessions}s)</span>
                        </div>
                      ))}
                      {(data.weak_area_predictions || []).map((p: any) => (
                        <div key={p.category} className="rounded-lg border border-rose-500/30 bg-rose-950/20 px-3 py-2 flex justify-between">
                          <span className="capitalize text-rose-200">Trend Risk: {p.category.replace(/_/g, " ")} ({p.confidence} conf.)</span>
                          <span className="text-rose-700 font-semibold">Pred: {p.predicted_next}/100</span>
                        </div>
                      ))}
                      {(data.recommended_practice || []).map((rp: any, i: number) => (
                        <div key={i} className="rounded-lg border border-[#172033]/12 bg-[#FFFDF5] px-3 py-2 flex items-center justify-between gap-2">
                          <div>
                            <div className="text-[#172033] font-medium">{rp.title}</div>
                            <div className="text-[11px] text-[#172033]/65">{rp.reason}</div>
                          </div>
                          <Link
                            to={`/interview?type=${encodeURIComponent(rp.type)}&domain=${encodeURIComponent(rp.domain)}&difficulty=${encodeURIComponent(rp.difficulty)}`}
                            className="shrink-0 px-2.5 py-1 rounded bg-[#3454D1] hover:bg-[#2742B0] text-white text-[11px] font-medium"
                          >
                            Practice
                          </Link>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-xs text-[#172033]/65">{data.prediction_note}</p>
                  )}
                </div>
              </div>
            </>
          ) : (
            <div className="rounded-2xl border border-[#172033]/12 bg-white p-8 text-center space-y-3">
              <p className="text-[#172033]/80 text-sm">
                No completed interviews match this filter yet. Start a mock interview to unlock analytics.
              </p>
              <Link
                to="/interview"
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#3454D1] hover:bg-[#2742B0] text-sm font-medium text-white"
              >
                Launch First Interview
                <ArrowRight className="w-4 h-4" />
              </Link>
            </div>
          )}

          {/* Goals & Notification Preferences */}
          <div className="grid lg:grid-cols-2 gap-6">
            <div className="rounded-2xl border border-[#172033]/12 bg-white p-5 space-y-3">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#172033]">
                <Target className="w-4 h-4 text-[#3454D1]" />
                Improvement Goals
              </div>
              <form onSubmit={handleAddGoal} className="flex flex-wrap gap-2">
                <input
                  value={goalTitle}
                  onChange={(e) => setGoalTitle(e.target.value)}
                  placeholder="Goal (e.g. Reach 80+ in Technical)"
                  className="flex-1 min-w-[160px] rounded-lg bg-[#FFFDF5] border border-[#172033]/12 px-3 py-1.5 text-xs text-[#172033]"
                />
                <select value={goalCat} onChange={(e) => setGoalCat(e.target.value)} className="rounded-lg bg-[#FFFDF5] border border-[#172033]/12 px-2.5 py-1.5 text-xs text-[#172033]">
                  <option value="overall">Overall</option>
                  <option value="technical_relevance">Technical</option>
                  <option value="communication">Communication</option>
                  <option value="professionalism">Professionalism</option>
                </select>
                <input type="number" min={10} max={100} value={goalScore} onChange={(e) => setGoalScore(Number(e.target.value))} className="w-16 rounded-lg bg-[#FFFDF5] border border-[#172033]/12 px-2 py-1.5 text-xs text-[#172033]" />
                <button type="submit" className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-[#3454D1] hover:bg-[#2742B0] text-xs text-white">
                  <Plus className="w-3.5 h-3.5" /> Add
                </button>
              </form>
              <div className="space-y-1.5 max-h-48 overflow-y-auto">
                {goals.length === 0 ? (
                  <p className="text-xs text-[#172033]/55">No personal goals defined yet.</p>
                ) : (
                  goals.map((g) => (
                    <div key={g.id} className="flex items-center justify-between rounded-lg bg-[#FFFDF5] border border-[#172033]/12 px-3 py-2 text-xs">
                      <button type="button" onClick={() => toggleGoal(g)} className="flex items-center gap-2 text-left">
                        <CheckCircle2 className={`w-4 h-4 ${g.completed ? "text-[#3454D1]" : "text-slate-600"}`} />
                        <span className={g.completed ? "line-through text-[#172033]/55" : "text-[#172033]"}>
                          {g.title} ({g.target_category.replace(/_/g, " ")} ≥ {g.target_score})
                        </span>
                      </button>
                      <button type="button" onClick={() => deleteGoal(g.id)} className="text-[#172033]/55 hover:text-rose-700">
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ))
                )}
              </div>
            </div>

            <div className="rounded-2xl border border-[#172033]/12 bg-white p-5 space-y-3">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#172033]">
                <Bell className="w-4 h-4 text-[#3454D1]" />
                Notification Preferences
              </div>
              <div className="space-y-2 text-xs text-[#172033]/80">
                {[
                  ["email_reminders", "Email reminders 30 min before scheduled interviews"],
                  ["email_reports", "Email when evaluation reports are ready"],
                  ["email_assignments", "Email when a recruiter assigns an interview"],
                  ["practice_reminders", "Personalized practice reminder alerts"],
                ].map(([k, label]) => (
                  <label key={k} className="flex items-center justify-between rounded-lg bg-[#FFFDF5] border border-[#172033]/12 px-3 py-2 cursor-pointer">
                    <span>{label}</span>
                    <input
                      type="checkbox"
                      checked={Boolean((prefs as any)[k])}
                      onChange={(e) => savePrefs({ ...prefs, [k]: e.target.checked })}
                      className="rounded border-[#172033]/15 bg-[#FFFDF5] text-indigo-500"
                    />
                  </label>
                ))}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
