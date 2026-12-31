import React, { useEffect, useState } from "react";
import { useSearchParams, Link } from "react-router-dom";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import {
  Award,
  Download,
  Trash2,
  CheckCircle2,
  AlertCircle,
  Loader2,
  BookOpen,
  Lightbulb,
  Target,
  MessageSquare,
  ChevronDown,
  ChevronUp,
  Mic,
  Eye,
  ListChecks,
} from "lucide-react";
import { api, ApiError, apiUrl, downloadPdf, getToken, Interview } from "../lib/api";

const BEHAVIORAL_KEYS = [
  "eye_contact_consistency",
  "facial_engagement",
  "response_hesitation",
  "speaking_confidence",
  "attention_level",
];

const SPEECH_KEYS = [
  "speech_clarity",
  "grammar_quality",
  "filler_word_frequency",
  "speaking_pace",
  "response_completeness",
];

export default function ResultsPage() {
  const [searchParams] = useSearchParams();
  const initialId = Number(searchParams.get("id")) || null;
  const [interviews, setInterviews] = useState<Interview[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(initialId);
  const [expandedQ, setExpandedQ] = useState<number | null>(0);
  const [loading, setLoading] = useState(true);
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [searchQ, setSearchQ] = useState("");
  const [sortBy, setSortBy] = useState<"newest" | "oldest" | "highest_score">("newest");
  const [compareIds, setCompareIds] = useState<number[]>([]);
  const [compareData, setCompareData] = useState<any[] | null>(null);
  const [mediaUrl, setMediaUrl] = useState<string | null>(null);

  async function loadInterviews(q = searchQ, sort = sortBy) {
    const params = new URLSearchParams({ sort });
    if (q.trim()) params.set("q", q.trim());
    const list = await api<Interview[]>(`/api/interviews?${params.toString()}`);
    setInterviews(list);
    if (!selectedId && list.length > 0) {
      setSelectedId(list[0].id);
    }
  }

  useEffect(() => {
    loadInterviews()
      .catch((err) => setError(err instanceof ApiError ? err.message : "Failed to load interviews"))
      .finally(() => setLoading(false));
  }, []);

  async function loadMedia(id: number) {
    if (mediaUrl) URL.revokeObjectURL(mediaUrl);
    setMediaUrl(null);
    const tok = getToken();
    const res = await fetch(apiUrl(`/api/interviews/${id}/media?kind=video`), {
      headers: tok ? { Authorization: `Bearer ${tok}` } : {},
    });
    if (!res.ok) {
      setError("No saved video recording found for this session.");
      return;
    }
    const blob = await res.blob();
    setMediaUrl(URL.createObjectURL(blob));
  }

  async function runCompare() {
    if (compareIds.length < 2) return;
    setError(null);
    try {
      const qs = compareIds.map((id) => `interview_ids=${id}`).join("&");
      const res = await api<{ sessions: any[] }>(`/api/interviews/compare?${qs}`);
      setCompareData(res.sessions);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Comparison failed");
    }
  }

  const selected = interviews.find((i) => i.id === selectedId) || null;

  async function handleDelete(id: number) {
    if (!window.confirm("Delete this interview session?")) return;
    setError(null);
    try {
      await api(`/api/interviews/${id}`, { method: "DELETE" });
      const next = interviews.filter((i) => i.id !== id);
      setInterviews(next);
      setSelectedId(next[0]?.id ?? null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete interview");
    }
  }

  async function handleDownloadPdf(id: number) {
    setError(null);
    setDownloading(true);
    try {
      await downloadPdf(`/api/interviews/${id}/report.pdf`, `smarthire-report-${id}.pdf`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to download PDF report");
    } finally {
      setDownloading(false);
    }
  }

  const chartData = selected?.evaluation
    ? Object.entries(selected.evaluation.categories).map(([name, cat]) => ({
        name: name.replace(/_/g, " "),
        score: cat.score ?? 0,
      }))
    : [];

  const allParams: Record<string, number | null> = {};
  if (selected?.evaluation) {
    Object.values(selected.evaluation.categories).forEach((cat) => {
      Object.entries(cat.params).forEach(([k, v]) => {
        allParams[k] = v;
      });
    });
  }

  return (
    <div className="space-y-6">
      <div data-tour="results-overview" className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-[#172033]">Evaluation Dashboard</h1>
          <p className="text-sm text-[#172033]/65">
            Rubric scores, question-wise AI evidence, speech & observable metrics, and improvement roadmap.
          </p>
        </div>
        <Link
          to="/interview"
          className="px-4 py-2 rounded-lg bg-[#3454D1] hover:bg-[#2742B0] text-white text-sm font-medium"
        >
          New Interview
        </Link>
      </div>

      {error && (
        <div className="rounded-lg border border-[#FF9275] bg-[#FF9275]/20 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex items-center gap-2 text-sm text-[#172033]/65 py-8">
          <Loader2 className="w-4 h-4 animate-spin" />
          Loading sessions...
        </div>
      ) : interviews.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-[#172033]/12 bg-white p-12 text-center space-y-2">
          <Award className="w-10 h-10 text-[#172033]/55 mx-auto" />
          <div className="text-sm font-medium text-[#172033]/80">No interview sessions yet</div>
          <p className="text-xs text-[#172033]/55">Start a mock interview to see your evaluation here.</p>
        </div>
      ) : (
        <div className="grid lg:grid-cols-4 gap-6 items-start">
          {/* Session list + Search/Sort + Compare */}
          <div className="space-y-2.5">
            <div className="flex gap-1.5">
              <input
                value={searchQ}
                onChange={(e) => {
                  setSearchQ(e.target.value);
                  loadInterviews(e.target.value, sortBy).catch(() => {});
                }}
                placeholder="Search domain/type..."
                className="flex-1 min-w-0 rounded-lg bg-white border border-[#172033]/12 px-2.5 py-1.5 text-xs text-[#172033]"
              />
              <select
                value={sortBy}
                onChange={(e) => {
                  const next = e.target.value as any;
                  setSortBy(next);
                  loadInterviews(searchQ, next).catch(() => {});
                }}
                className="rounded-lg bg-white border border-[#172033]/12 px-2 py-1.5 text-xs text-[#172033]"
              >
                <option value="newest">Newest</option>
                <option value="oldest">Oldest</option>
                <option value="highest_score">Top Score</option>
              </select>
            </div>
            {compareIds.length >= 2 && (
              <button
                type="button"
                onClick={runCompare}
                className="w-full py-1.5 rounded-lg bg-[#3454D1] hover:bg-[#2742B0] text-xs font-medium text-white"
              >
                Compare {compareIds.length} Selected Sessions
              </button>
            )}
            {interviews.map((iv) => (
              <div
                key={iv.id}
                onClick={() => {
                  setSelectedId(iv.id);
                  setExpandedQ(0);
                  setMediaUrl(null);
                }}
                className={`p-4 rounded-xl border cursor-pointer transition-colors ${
                  iv.id === selectedId
                    ? "border-[#3454D1]/50 bg-[#C4B5FD]/25"
                    : "border-[#172033]/12 bg-white hover:border-[#172033]/15"
                }`}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    {iv.evaluation && (
                      <input
                        type="checkbox"
                        checked={compareIds.includes(iv.id)}
                        onClick={(e) => e.stopPropagation()}
                        onChange={(e) => {
                          setCompareIds((prev) =>
                            e.target.checked ? [...prev, iv.id].slice(-5) : prev.filter((x) => x !== iv.id)
                          );
                        }}
                        title="Select to compare"
                      />
                    )}
                    <span className="text-sm font-semibold text-[#172033] capitalize">
                      #{iv.id} • {iv.type}
                    </span>
                  </div>
                  <span className="text-xs font-medium text-[#3454D1]">
                    {iv.evaluation?.overall != null ? `${iv.evaluation.overall}/100` : iv.status}
                  </span>
                </div>
                <div className="text-xs text-[#172033]/65 mt-1">
                  {iv.domain} • {iv.difficulty}
                </div>
              </div>
            ))}
          </div>

          {/* Detailed Evaluation */}
          <div className="lg:col-span-3">
            {selected && (
              <div className="rounded-2xl border border-[#172033]/12 bg-white p-6 space-y-6">
                <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#172033]/12 pb-4">
                  <div>
                    <h2 className="text-xl font-bold text-[#172033] capitalize">
                      {selected.type} Interview — {selected.domain}
                    </h2>
                    <p className="text-xs text-[#172033]/65 mt-1">
                      Status: {selected.status} • Rubric v1.0 • Question Sources: {selected.question_sources.join(", ")}
                    </p>
                    {selected.consent?.recording && (
                      <div className="mt-2">
                        <button
                          type="button"
                          onClick={() => loadMedia(selected.id)}
                          className="text-xs text-[#3454D1] hover:text-[#3454D1] underline"
                        >
                          Load Authorized Recording Playback
                        </button>
                        {mediaUrl && (
                          <video src={mediaUrl} controls className="mt-2 w-full max-w-md rounded-lg border border-[#172033]/12" />
                        )}
                      </div>
                    )}
                    {compareData && (
                      <div className="mt-3 rounded-xl border border-[#3454D1]/25 bg-[#C4B5FD]/20 p-3 text-xs space-y-1.5">
                        <div className="font-semibold text-[#3454D1]">Session Comparison</div>
                        {compareData.map((c) => (
                          <div key={c.interview_id} className="flex justify-between">
                            <span className="capitalize">#{c.interview_id} {c.type} ({c.domain}, {c.difficulty})</span>
                            <span className="text-[#3454D1] font-medium">{c.overall}/100 ({c.rating})</span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                  <div className="flex items-center gap-2">
                    {selected.evaluation && (
                      <button
                        data-tour="results-report-btn"
                        onClick={() => handleDownloadPdf(selected.id)}
                        disabled={downloading}
                        className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#FBE477] hover:bg-[#F5D954] disabled:opacity-50 text-slate-950 text-xs font-semibold"
                      >
                        {downloading ? (
                          <Loader2 className="w-4 h-4 animate-spin" />
                        ) : (
                          <Download className="w-4 h-4" />
                        )}
                        {downloading ? "Downloading..." : "PDF Report"}
                      </button>
                    )}
                    <button
                      onClick={() => handleDelete(selected.id)}
                      className="p-2 rounded-lg text-[#172033]/65 hover:text-rose-700 hover:bg-[#FBE477]/25"
                      title="Delete session"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>

                {!selected.evaluation ? (
                  <p className="text-sm text-[#172033]/65">
                    This session has not been completed yet.
                  </p>
                ) : (
                  <>
                    {/* Top KPIs */}
                    <div data-tour="results-breakdown" className="grid sm:grid-cols-3 gap-4">
                      <div className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-4">
                        <div className="text-xs text-[#172033]/65">Overall Score</div>
                        <div className="text-3xl font-bold text-[#172033] mt-1">
                          {selected.evaluation.overall ?? "—"}
                        </div>
                      </div>
                      <div className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-4">
                        <div className="text-xs text-[#172033]/65">Rating Band</div>
                        <div className="text-lg font-semibold text-[#3454D1] mt-2">
                          {selected.evaluation.rating}
                        </div>
                      </div>
                      <div className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-4">
                        <div className="text-xs text-[#172033]/65">Rubric Coverage</div>
                        <div className="flex items-center gap-1.5 text-sm font-medium text-[#172033] mt-2">
                          {selected.evaluation.complete ? (
                            <CheckCircle2 className="w-4 h-4 text-[#3454D1]" />
                          ) : (
                            <AlertCircle className="w-4 h-4 text-[#B45309]" />
                          )}
                          {selected.evaluation.feedback.measured_count != null
                            ? `${selected.evaluation.feedback.measured_count}/${selected.evaluation.feedback.total_count} criteria`
                            : `${Math.round(selected.evaluation.coverage * 100)}%`}
                          {!selected.evaluation.complete && " (Provisional)"}
                        </div>
                      </div>
                    </div>

                    {selected.evaluation.feedback.provisional_note && (
                      <div className="rounded-lg border border-[#FBE477] bg-[#FBE477]/25 px-4 py-2.5 text-xs text-[#172033]">
                        {selected.evaluation.feedback.provisional_note}
                      </div>
                    )}

                    {/* Overall AI Summary */}
                    {(selected.evaluation.feedback.overall_summary || selected.evaluation.feedback.narrative) && (
                      <div className="rounded-xl bg-[#C4B5FD]/20 border border-[#3454D1]/25 p-4 space-y-1.5">
                        <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#3454D1]">
                          <MessageSquare className="w-3.5 h-3.5" />
                          Overall Interview Summary
                        </div>
                        <p className="text-sm text-[#172033] leading-relaxed">
                          {selected.evaluation.feedback.overall_summary || selected.evaluation.feedback.narrative}
                        </p>
                      </div>
                    )}

                    {/* Category Chart + Breakdown */}
                    <div className="grid lg:grid-cols-2 gap-5 items-start">
                      <div className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-4 space-y-3">
                        <h3 className="text-xs font-semibold uppercase tracking-wider text-[#172033]/65">
                          Category Scores
                        </h3>
                        <div className="h-56">
                          <ResponsiveContainer width="100%" height="100%">
                            <BarChart data={chartData}>
                              <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                              <XAxis dataKey="name" stroke="#475569" fontSize={10} />
                              <YAxis domain={[0, 100]} stroke="#475569" fontSize={11} />
                              <Tooltip
                                contentStyle={{ backgroundColor: "#FFFDF5", borderColor: "#CBD5E1", color: "#172033" }}
                              />
                              <Bar dataKey="score" fill="#3454D1" radius={[6, 6, 0, 0]} />
                            </BarChart>
                          </ResponsiveContainer>
                        </div>
                      </div>

                      <div className="space-y-3">
                        <div className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-4 space-y-2">
                          <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#3454D1]">
                            <Mic className="w-3.5 h-3.5" />
                            Speech & Communication Metrics
                          </div>
                          {SPEECH_KEYS.map((k) => {
                            const st = selected.evaluation?.feedback.criterion_status?.[k];
                            const missingLabel = st ? st.replace(/_/g, " ") : "Unmeasured";
                            return (
                              <div key={k} className="flex justify-between text-xs gap-2">
                                <span className="text-[#172033]/65 capitalize">{k.replace(/_/g, " ")}</span>
                                <span className={allParams[k] != null ? "text-[#172033] font-medium" : "text-[#172033]/55 italic capitalize"}>
                                  {allParams[k] != null ? `${allParams[k]}/100` : missingLabel}
                                </span>
                              </div>
                            );
                          })}
                        </div>

                        <div className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-4 space-y-2">
                          <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#3454D1]">
                            <Eye className="w-3.5 h-3.5" />
                            Observable Behavioral Indicators
                          </div>
                          {BEHAVIORAL_KEYS.map((k) => {
                            const st = selected.evaluation?.feedback.criterion_status?.[k];
                            const missingLabel = st ? st.replace(/_/g, " ") : "Unmeasured";
                            return (
                              <div key={k} className="flex justify-between text-xs gap-2">
                                <span className="text-[#172033]/65 capitalize">{k.replace(/_/g, " ")}</span>
                                <span className={allParams[k] != null ? "text-[#172033] font-medium" : "text-[#172033]/55 italic capitalize"}>
                                  {allParams[k] != null ? `${allParams[k]}/100` : missingLabel}
                                </span>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    </div>

                    {/* Question-wise Expandable Evaluations */}
                    {selected.evaluation.feedback.question_evaluations &&
                      selected.evaluation.feedback.question_evaluations.length > 0 && (
                        <div className="space-y-2.5">
                          <h3 className="text-sm font-semibold text-[#172033]">Question-wise Evaluation</h3>
                          {selected.evaluation.feedback.question_evaluations.map((qe, idx) => {
                            const open = expandedQ === idx;
                            return (
                              <div
                                key={idx}
                                className="rounded-xl border border-[#172033]/12 bg-[#FFFDF5] overflow-hidden"
                              >
                                <button
                                  type="button"
                                  onClick={() => setExpandedQ(open ? null : idx)}
                                  className="w-full px-4 py-3 flex items-center justify-between gap-3 text-left hover:bg-white"
                                >
                                  <div className="space-y-0.5">
                                    <div className="text-xs font-semibold text-[#172033]">
                                      Q{qe.idx + 1}: {qe.question}
                                    </div>
                                    <div className="text-[11px] text-[#172033]/65 flex flex-wrap gap-2">
                                      <span className="capitalize">Mode: {qe.input_mode}</span>
                                      <span>• Words: {qe.words}</span>
                                      {qe.technical_accuracy != null && (
                                        <span className="text-[#3454D1]">• Tech Accuracy: {qe.technical_accuracy}/100</span>
                                      )}
                                      {qe.keyword_relevance != null && (
                                        <span>• Relevance: {qe.keyword_relevance}%</span>
                                      )}
                                    </div>
                                  </div>
                                  {open ? (
                                    <ChevronUp className="w-4 h-4 text-[#172033]/65 shrink-0" />
                                  ) : (
                                    <ChevronDown className="w-4 h-4 text-[#172033]/65 shrink-0" />
                                  )}
                                </button>
                                {open && (
                                  <div className="px-4 pb-4 pt-2 border-t border-[#172033]/12 space-y-2 text-xs">
                                    <div className="text-[#172033]/80">
                                      <strong className="text-[#172033]">Your Answer:</strong> {qe.answer_preview}
                                    </div>
                                    <div className="text-[#172033]">
                                      <strong>Evidence ({qe.evaluation_source}):</strong> {qe.evidence}
                                    </div>
                                    {qe.improved_answer_example && (
                                      <div className="rounded-lg bg-white border border-[#172033]/12 p-2.5 text-[#172033]">
                                        <strong>Improved Example:</strong> {qe.improved_answer_example}
                                      </div>
                                    )}
                                  </div>
                                )}
                              </div>
                            );
                          })}
                        </div>
                      )}

                    {/* Strengths & Weaknesses */}
                    <div className="grid sm:grid-cols-2 gap-4 text-sm">
                      <div className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-4 space-y-2">
                        <h4 className="text-xs font-semibold uppercase tracking-wider text-[#3454D1]">
                          Strengths
                        </h4>
                        {selected.evaluation.feedback.strengths?.length ? (
                          <ul className="list-disc list-inside space-y-1 text-[#172033]/80 text-xs">
                            {selected.evaluation.feedback.strengths.map((s, idx) => (
                              <li key={idx}>{s}</li>
                            ))}
                          </ul>
                        ) : (
                          <p className="text-xs text-[#172033]/55">No strengths recorded above threshold.</p>
                        )}
                      </div>

                      <div className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-4 space-y-2">
                        <h4 className="text-xs font-semibold uppercase tracking-wider text-[#B45309]">
                          Areas to Improve
                        </h4>
                        {selected.evaluation.feedback.weaknesses?.length ? (
                          <ul className="list-disc list-inside space-y-1 text-[#172033]/80 text-xs">
                            {selected.evaluation.feedback.weaknesses.map((w, idx) => (
                              <li key={idx}>{w}</li>
                            ))}
                          </ul>
                        ) : (
                          <p className="text-xs text-[#172033]/55">No weak areas flagged below threshold.</p>
                        )}
                      </div>
                    </div>

                    {/* Pronunciation & Grammar Insights */}
                    <div className="grid lg:grid-cols-2 gap-4">
                      {selected.evaluation.feedback.pronunciation_summary && (
                        <div className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-4 space-y-2.5 text-xs">
                          <div className="flex items-center justify-between gap-2">
                            <h4 className="font-semibold uppercase tracking-wider text-[#3454D1]">
                              Pronunciation &amp; Fluency
                            </h4>
                            <span className="px-2 py-0.5 rounded-full bg-white border border-[#172033]/12 text-[10px] text-[#172033]/70">
                              {selected.evaluation.feedback.pronunciation_summary.status === "measured"
                                ? selected.evaluation.feedback.pronunciation_summary.method
                                : "Unmeasured"}
                            </span>
                          </div>
                          {selected.evaluation.feedback.pronunciation_summary.status === "measured" ? (
                            <>
                              <div className="grid grid-cols-3 gap-2">
                                <div className="rounded-lg bg-white border border-[#172033]/10 p-2">
                                  <div className="text-[10px] text-[#172033]/55">Pronunciation</div>
                                  <div className="font-bold text-[#172033] text-sm">
                                    {selected.evaluation.feedback.pronunciation_summary.pronunciation_score}/100
                                  </div>
                                </div>
                                <div className="rounded-lg bg-white border border-[#172033]/10 p-2">
                                  <div className="text-[10px] text-[#172033]/55">Articulation</div>
                                  <div className="font-bold text-[#172033] text-sm">
                                    {selected.evaluation.feedback.pronunciation_summary.articulation_score}/100
                                  </div>
                                </div>
                                <div className="rounded-lg bg-white border border-[#172033]/10 p-2">
                                  <div className="text-[10px] text-[#172033]/55">ASR Conf (Proxy)</div>
                                  <div className="font-bold text-[#3454D1] text-sm">
                                    {selected.evaluation.feedback.pronunciation_summary.asr_confidence != null
                                      ? `${Math.round(selected.evaluation.feedback.pronunciation_summary.asr_confidence * 100)}%`
                                      : "n/a"}
                                  </div>
                                </div>
                              </div>
                              {(selected.evaluation.feedback.pronunciation_summary.problematic_words?.length ?? 0) > 0 && (
                                <div className="space-y-1.5">
                                  <div className="font-medium text-[#172033]/75">Flagged Words &amp; Practice</div>
                                  {(selected.evaluation.feedback.pronunciation_summary.problematic_words || []).map((pw: any, i: number) => (
                                    <div key={i} className="rounded-lg bg-white border border-[#172033]/10 p-2">
                                      <span className="font-semibold text-[#3454D1]">{pw.word}</span>: {pw.explanation}{" "}
                                      <span className="text-[#172033]/65 italic">{pw.practice_tip}</span>
                                    </div>
                                  ))}
                                </div>
                              )}
                              {selected.evaluation.feedback.pronunciation_summary.accent_fairness_note && (
                                <p className="text-[11px] text-[#172033]/60">
                                  {selected.evaluation.feedback.pronunciation_summary.accent_fairness_note}
                                </p>
                              )}
                            </>
                          ) : (
                            <p className="text-[#172033]/65">
                              {selected.evaluation.feedback.pronunciation_summary.uncertainty_note ||
                                "Unmeasured — spoken audio evidence required."}
                            </p>
                          )}
                        </div>
                      )}

                      <div className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-4 space-y-2.5 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <h4 className="font-semibold uppercase tracking-wider text-[#3454D1]">
                            Grammar &amp; Expression
                          </h4>
                          <span className="px-2 py-0.5 rounded-full bg-white border border-[#172033]/12 text-[10px] text-[#172033]/70">
                            {selected.evaluation.feedback.grammar_method || "structural_nlp_fallback"}
                          </span>
                        </div>
                        {selected.evaluation.feedback.grammar_details?.length ? (
                          <div className="space-y-2 max-h-56 overflow-y-auto">
                            {selected.evaluation.feedback.grammar_details.map((gd: any, i: number) => (
                              <div key={i} className="rounded-lg bg-white border border-[#172033]/10 p-2.5 space-y-1">
                                <div className="font-semibold text-[#B45309]">{gd.label}</div>
                                <div className="text-[#172033]/75">
                                  Original: <span className="line-through decoration-rose-400">{gd.original_sentence}</span>
                                </div>
                                <div className="text-emerald-800">Suggested: {gd.corrected_sentence}</div>
                                <div className="text-[11px] text-[#172033]/60">{gd.explanation}</div>
                              </div>
                            ))}
                          </div>
                        ) : (
                          <p className="text-[#172033]/65">No grammar or structural issues flagged in this session.</p>
                        )}
                      </div>
                    </div>

                    {/* Improvement Roadmap */}
                    <div className="grid sm:grid-cols-2 gap-4">
                      {selected.evaluation.feedback.improvement_suggestions &&
                        selected.evaluation.feedback.improvement_suggestions.length > 0 && (
                          <div className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-4 space-y-2">
                            <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#3454D1]">
                              <Lightbulb className="w-3.5 h-3.5" />
                              Improvement Suggestions
                            </h4>
                            <ul className="list-disc list-inside space-y-1 text-[#172033]/80 text-xs">
                              {selected.evaluation.feedback.improvement_suggestions.map((s, idx) => (
                                <li key={idx}>{s}</li>
                              ))}
                            </ul>
                          </div>
                        )}

                      {selected.evaluation.feedback.action_plan &&
                        selected.evaluation.feedback.action_plan.length > 0 && (
                          <div className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-4 space-y-2">
                            <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#3454D1]">
                              <ListChecks className="w-3.5 h-3.5" />
                              Action Plan
                            </h4>
                            <ol className="list-decimal list-inside space-y-1 text-[#172033]/80 text-xs">
                              {selected.evaluation.feedback.action_plan.map((a, idx) => (
                                <li key={idx}>{a}</li>
                              ))}
                            </ol>
                          </div>
                        )}
                    </div>

                    {selected.evaluation.feedback.practice_recommendations &&
                      selected.evaluation.feedback.practice_recommendations.length > 0 && (
                        <div className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-4 space-y-2">
                          <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#3454D1]">
                            <Target className="w-3.5 h-3.5" />
                            Practice Recommendations
                          </h4>
                          <ul className="list-disc list-inside space-y-1 text-[#172033]/80 text-xs">
                            {selected.evaluation.feedback.practice_recommendations.map((p, idx) => (
                              <li key={idx}>{p}</li>
                            ))}
                          </ul>
                        </div>
                      )}

                    {selected.evaluation.feedback.learning_resources &&
                      selected.evaluation.feedback.learning_resources.length > 0 && (
                        <div className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-4 space-y-2">
                          <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[#3454D1]">
                            <BookOpen className="w-3.5 h-3.5" />
                            Learning Resources
                          </h4>
                          <div className="space-y-1.5">
                            {selected.evaluation.feedback.learning_resources.map((lr, idx) => (
                              <div key={idx} className="text-xs text-[#172033]/80 flex flex-wrap items-center gap-1.5">
                                <strong className="text-[#172033]">{lr.topic}:</strong>
                                <span>{lr.suggestion}</span>
                                {lr.url && (
                                  <a
                                    href={lr.url}
                                    target="_blank"
                                    rel="noreferrer"
                                    className="text-[#3454D1] hover:text-[#3454D1] underline"
                                  >
                                    Open resource
                                  </a>
                                )}
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                    {selected.evaluation.feedback.limitations && (
                      <p className="text-[11px] text-[#172033]/55 border-t border-[#172033]/12 pt-3">
                        {selected.evaluation.feedback.limitations}
                      </p>
                    )}
                  </>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
