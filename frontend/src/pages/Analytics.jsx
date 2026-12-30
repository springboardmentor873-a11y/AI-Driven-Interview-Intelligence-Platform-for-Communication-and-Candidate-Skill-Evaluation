import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  Award,
  BarChart3,
  CheckCircle2,
  ChevronRight,
  Clock,
  Info,
  Mic,
  PlayCircle,
  RefreshCw,
  Target,
  TrendingUp,
} from "lucide-react";
import {
  Badge,
  EmptyState,
  PageHeading,
  SectionTitle,
  StatCard,
} from "../components/UI";
import { HorizontalBarList, TrendLineChart } from "../components/Charts";
import { candidateApi } from "../lib/api";

const DATE_RANGES = [
  { value: "all", label: "All Time" },
  { value: "7", label: "Last 7 Days" },
  { value: "30", label: "Last 30 Days" },
  { value: "90", label: "Last 90 Days" },
];

export default function Analytics() {
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState("");

  // Server-backed filters
  const [dateRange, setDateRange] = useState("all");
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [difficultyFilter, setDifficultyFilter] = useState("all");

  const fetchAnalytics = () => {
    setLoading(true);
    setErrorMsg("");
    const params = {};
    if (dateRange !== "all") params.days = Number(dateRange);
    if (categoryFilter !== "all") params.category = categoryFilter;
    if (difficultyFilter !== "all") params.difficulty = difficultyFilter;

    candidateApi
      .getAnalytics(params)
      .then((res) => {
        setAnalytics(res.data);
      })
      .catch((err) => {
        setErrorMsg(err?.message || "Unable to load your performance analytics.");
      })
      .finally(() => {
        setLoading(false);
      });
  };

  useEffect(() => {
    fetchAnalytics();
  }, [dateRange, categoryFilter, difficultyFilter]);

  const formatDuration = (seconds) => {
    if (!seconds) return "0 min";
    if (seconds < 60) return `${seconds}s`;
    const mins = Math.floor(seconds / 60);
    return mins > 60 ? `${(mins / 60).toFixed(1)} hrs` : `${mins} min`;
  };

  const resetFilters = () => {
    setDateRange("all");
    setCategoryFilter("all");
    setDifficultyFilter("all");
  };

  const hasActiveFilters =
    dateRange !== "all" || categoryFilter !== "all" || difficultyFilter !== "all";

  const summary = analytics?.summary;
  const trends = analytics?.performance_trends || [];
  const competencies = analytics?.competency_breakdown || [];
  const skills = analytics?.skill_performance || [];
  const categoryBreakdown = analytics?.category_breakdown || [];
  const difficultyBreakdown = analytics?.difficulty_breakdown || [];
  const speechTrends = analytics?.speech_trends || {};
  const speechTimeline = speechTrends?.timeline || [];
  const recommendations = analytics?.recommendations || [];

  const totalSessions = summary?.total_interviews ?? 0;
  const evaluatedCount = summary?.evaluated_interviews ?? 0;

  return (
    <div>
      <PageHeading
        eyebrow="CANDIDATE ANALYTICS"
        title="Performance & Readiness Intelligence"
        description="Track score progression, four-pillar competencies, skill depth, and spoken delivery metrics from your completed interviews."
        action={
          <Link to="/app/interview" className="btn-brand text-xs">
            <PlayCircle size={15} />
            <span>New Practice Session</span>
          </Link>
        }
      />

      {/* Filter Bar */}
      <div className="panel mb-6 p-4">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <div>
              <label htmlFor="cand-date-range" className="sr-only">
                Date range filter
              </label>
              <select
                id="cand-date-range"
                value={dateRange}
                onChange={(e) => setDateRange(e.target.value)}
                className="h-9 px-3 border border-line rounded-lg text-xs bg-white text-ink-primary outline-none focus:border-brand-600"
              >
                {DATE_RANGES.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="cand-category-filter" className="sr-only">
                Track filter
              </label>
              <select
                id="cand-category-filter"
                value={categoryFilter}
                onChange={(e) => setCategoryFilter(e.target.value)}
                className="h-9 px-3 border border-line rounded-lg text-xs bg-white text-ink-primary outline-none focus:border-brand-600"
              >
                <option value="all">All Tracks</option>
                <option value="Technical">Technical</option>
                <option value="Behavioral">Behavioral</option>
                <option value="HR">HR</option>
                <option value="Mixed">Mixed</option>
              </select>
            </div>

            <div>
              <label htmlFor="cand-difficulty-filter" className="sr-only">
                Difficulty filter
              </label>
              <select
                id="cand-difficulty-filter"
                value={difficultyFilter}
                onChange={(e) => setDifficultyFilter(e.target.value)}
                className="h-9 px-3 border border-line rounded-lg text-xs bg-white text-ink-primary outline-none focus:border-brand-600"
              >
                <option value="all">All Difficulty Levels</option>
                <option value="Beginner">Beginner</option>
                <option value="Intermediate">Intermediate</option>
                <option value="Advanced">Advanced</option>
              </select>
            </div>

            {hasActiveFilters && (
              <button
                type="button"
                onClick={resetFilters}
                className="btn-secondary h-9 px-3 text-xs"
              >
                Reset Filters
              </button>
            )}
          </div>

          <button
            type="button"
            onClick={fetchAnalytics}
            disabled={loading}
            className="btn-secondary h-9 px-3 text-xs self-start md:self-auto"
          >
            <RefreshCw size={13} className={loading ? "animate-spin" : ""} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {errorMsg && (
        <div className="mb-6 p-3.5 bg-red-50 border border-red-200 text-red-700 text-xs rounded-lg flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertCircle size={15} />
            <span>{errorMsg}</span>
          </div>
          <button
            type="button"
            onClick={fetchAnalytics}
            className="font-semibold underline hover:text-red-900"
          >
            Retry
          </button>
        </div>
      )}

      {loading ? (
        <div className="py-20 text-center text-xs text-ink-secondary">
          Loading your practice and evaluation analytics...
        </div>
      ) : totalSessions > 0 ? (
        <>
          {/* Summary KPI Row */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-7">
            <StatCard
              label="Completed Interviews"
              value={summary?.completed_interviews ?? 0}
              helper={
                summary?.in_progress_interviews > 0
                  ? `${summary.in_progress_interviews} active in progress`
                  : `${evaluatedCount} evaluated (${summary?.unevaluated_completed_interviews ?? 0} unassessed)`
              }
              icon={PlayCircle}
              tone="purple"
            />
            <StatCard
              label="Average Assessment"
              value={
                summary?.average_score !== null && summary?.average_score !== undefined
                  ? `${summary.average_score}%`
                  : "Not assessed"
              }
              helper={
                summary?.best_score !== null && summary?.best_score !== undefined
                  ? `Best: ${summary.best_score}% • Latest: ${summary.latest_score ?? "—"}%`
                  : "Awaiting evaluated session"
              }
              icon={Award}
              tone="green"
            />
            <StatCard
              label="Practice Duration"
              value={formatDuration(summary?.total_practice_time_seconds)}
              helper={`Avg session: ${formatDuration(summary?.average_session_duration_seconds)}`}
              icon={Clock}
              tone="blue"
            />
            <StatCard
              label="Prompts Answered"
              value={`${summary?.total_questions_answered ?? 0} / ${summary?.total_questions_presented ?? 0}`}
              helper={
                summary?.score_delta_from_previous !== null &&
                summary?.score_delta_from_previous !== undefined
                  ? `Latest vs previous: ${summary.score_delta_from_previous >= 0 ? "+" : ""}${summary.score_delta_from_previous} pts`
                  : `${summary?.parsed_resumes ?? 0} parsed resume(s)`
              }
              icon={CheckCircle2}
              tone="slate"
            />
          </div>

          {/* Score Trend + 4-Pillar Competency Breakdown */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 mb-7">
            <div className="panel lg:col-span-7">
              <SectionTitle
                title="Assessment Score Progression"
                subtitle="Chronological weighted scores across evaluated sessions (unassessed sessions excluded)"
                action={
                  evaluatedCount > 0 && (
                    <Badge variant={summary?.partial_assessments_count > 0 ? "amber" : "green"}>
                      {summary?.complete_assessments_count ?? 0} Complete •{" "}
                      {summary?.partial_assessments_count ?? 0} Partial
                    </Badge>
                  )
                }
              />

              {trends.length >= 2 ? (
                <TrendLineChart
                  data={trends}
                  valueKey="overall_score"
                  primaryLabel="Overall Weighted Score (%)"
                  unit="%"
                  ariaLabel="Assessment score progression line chart"
                />
              ) : trends.length === 1 ? (
                <div className="p-4 rounded-xl bg-surface border border-line text-xs text-ink-secondary space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-ink-primary">
                      1 evaluated session recorded ({trends[0].job_role} — {trends[0].overall_score}%)
                    </span>
                    <Badge variant={trends[0].is_complete_assessment ? "green" : "amber"}>
                      {Math.round((trends[0].available_weight_coverage || 0.75) * 100)}% coverage
                    </Badge>
                  </div>
                  <p className="text-ink-secondary">
                    Complete at least one more evaluated interview to plot a multi-session trendline.
                  </p>
                </div>
              ) : (
                <p className="text-xs text-ink-secondary italic py-6">
                  No evaluated sessions match your selected filters yet.
                </p>
              )}
            </div>

            <div className="panel lg:col-span-5">
              <SectionTitle
                title="Four-Pillar Competency Breakdown"
                subtitle="Communication 30% • Confidence 25% • Technical 30% • Professionalism 15%"
              />

              <HorizontalBarList
                items={competencies.map((c) => ({
                  key: c.key,
                  label: `${c.label} (${Math.round((c.nominal_weight || 0) * 100)}%)`,
                  value: c.average_score,
                  valueLabel: c.average_score !== null ? `${c.average_score}% avg` : "Unavailable",
                  meta:
                    c.best_score !== null
                      ? `Best ${c.best_score}% (${c.evaluated_count}x)`
                      : "No observation",
                  tone:
                    c.key === "technical_relevance"
                      ? "emerald"
                      : c.key === "professionalism"
                        ? "slate"
                        : "blue",
                }))}
                emptyText="No competency scores recorded yet."
              />

              {summary?.partial_assessments_count > 0 && (
                <div className="mt-4 p-2.5 rounded-lg bg-amber-50/70 border border-amber-200 text-[11px] text-amber-900 flex items-start gap-2">
                  <Info size={13} className="mt-0.5 flex-shrink-0" />
                  <span>
                    {summary.partial_assessments_count} assessment(s) ran without optional camera/audio
                    monitoring; unavailable Confidence metrics are never treated as zero.
                  </span>
                </div>
              )}
            </div>
          </div>

          {/* Skill Performance + Category & Difficulty Comparisons */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-7">
            <div className="panel">
              <SectionTitle
                title="Skill & Topic Performance"
                subtitle="Derived strictly from answered prompts and evaluated rubric scores"
                action={<Target size={16} className="text-ink-muted" />}
              />

              {skills.length > 0 ? (
                <HorizontalBarList
                  items={skills.slice(0, 8).map((sk) => ({
                    key: sk.topic,
                    label: sk.topic,
                    value: sk.average_score_pct,
                    valueLabel: `${sk.average_score_10}/10`,
                    meta: `${sk.attempts} prompt(s)`,
                    tone: sk.average_score_10 >= 7.5 ? "emerald" : "blue",
                  }))}
                />
              ) : (
                <p className="text-xs text-ink-secondary italic py-4">
                  Answer questions across sessions to see per-skill breakdowns.
                </p>
              )}
            </div>

            <div className="panel space-y-5">
              <div>
                <SectionTitle
                  title="Track & Difficulty Comparison"
                  subtitle="Compare completion volume and average scores across tracks"
                />

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <span className="text-[11px] font-bold uppercase tracking-wider text-ink-secondary block mb-2">
                      By Interview Track
                    </span>
                    <div className="space-y-2">
                      {categoryBreakdown.map((cat) => (
                        <div
                          key={cat.name}
                          className="p-2.5 rounded-lg bg-surface border border-line flex items-center justify-between text-xs"
                        >
                          <div>
                            <strong className="text-ink-primary block">{cat.name}</strong>
                            <span className="text-[11px] text-ink-secondary">
                              {cat.completed_sessions}/{cat.total_sessions} completed
                            </span>
                          </div>
                          <span className="font-bold text-ink-primary">
                            {cat.average_score !== null ? `${cat.average_score}%` : "Not assessed"}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div>
                    <span className="text-[11px] font-bold uppercase tracking-wider text-ink-secondary block mb-2">
                      By Difficulty Tier
                    </span>
                    <div className="space-y-2">
                      {difficultyBreakdown.map((diff) => (
                        <div
                          key={diff.name}
                          className="p-2.5 rounded-lg bg-surface border border-line flex items-center justify-between text-xs"
                        >
                          <div>
                            <strong className="text-ink-primary block">{diff.name}</strong>
                            <span className="text-[11px] text-ink-secondary">
                              {diff.evaluated_sessions} evaluated
                            </span>
                          </div>
                          <span className="font-bold text-ink-primary">
                            {diff.average_score !== null ? `${diff.average_score}%` : "Not assessed"}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Speech Delivery Trends + Recommendations */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-7">
            <div className="panel" data-testid="candidate-speech-analytics">
              <SectionTitle
                title="Communication & Speech Trends"
                subtitle="Speaking pace and hesitation filler metrics from consented spoken sessions"
                action={<Mic size={16} className="text-brand-600" />}
              />

              {speechTimeline.length > 0 ? (
                <div className="space-y-4">
                  <div className="grid grid-cols-3 gap-2.5 text-center">
                    <div className="p-3 rounded-lg bg-surface border border-line">
                      <span className="text-[10px] font-bold uppercase text-ink-secondary block">
                        Avg Pace
                      </span>
                      <span className="text-sm font-bold text-ink-primary">
                        {speechTrends.average_wpm !== null
                          ? `${speechTrends.average_wpm} WPM`
                          : "Unavailable"}
                      </span>
                    </div>
                    <div className="p-3 rounded-lg bg-surface border border-line">
                      <span className="text-[10px] font-bold uppercase text-ink-secondary block">
                        Filler Rate
                      </span>
                      <span className="text-sm font-bold text-ink-primary">
                        {speechTrends.average_filler_rate_percent !== null
                          ? `${speechTrends.average_filler_rate_percent}%`
                          : "Unavailable"}
                      </span>
                    </div>
                    <div className="p-3 rounded-lg bg-surface border border-line">
                      <span className="text-[10px] font-bold uppercase text-ink-secondary block">
                        Pronunciation
                      </span>
                      <span className="text-xs font-medium text-ink-secondary">Unavailable</span>
                    </div>
                  </div>

                  {speechTimeline.length >= 2 && (
                    <TrendLineChart
                      data={speechTimeline}
                      valueKey="average_wpm"
                      primaryLabel="Speaking Pace (WPM)"
                      unit=" WPM"
                      maxVal={null}
                      minVal={0}
                      height={170}
                      ariaLabel="Speaking pace trend chart"
                    />
                  )}

                  <div className="space-y-2">
                    {speechTimeline.slice(-3).map((item, idx) => (
                      <div
                        key={idx}
                        className="p-2.5 rounded-lg bg-surface border border-line flex items-center justify-between text-xs"
                      >
                        <span className="font-medium text-ink-primary">
                          {item.job_role} ({new Date(item.date).toLocaleDateString()})
                        </span>
                        <span className="text-ink-secondary">
                          {item.average_wpm ? `${item.average_wpm} WPM` : "Pace unavailable"} •{" "}
                          {item.total_fillers} filler(s) ({item.filler_rate_percent}%)
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="p-4 rounded-xl bg-surface border border-line text-xs text-ink-secondary space-y-1.5">
                  <strong className="text-ink-primary block">Spoken delivery metrics unavailable</strong>
                  <p>
                    No consented audio recordings were captured in this filter window. Record
                    spoken answers during an interview to measure speaking pace, grammar, clarity,
                    and hesitation filler frequency.
                  </p>
                  <p className="text-[11px] text-ink-secondary">
                    Pronunciation accuracy: Unavailable with current speech service.
                  </p>
                </div>
              )}
            </div>

            <div className="panel" data-testid="candidate-recommendations-panel">
              <SectionTitle
                title="Evidence-Based Recommendations"
                subtitle="Concrete next preparation actions grounded in your actual session data"
                action={<TrendingUp size={16} className="text-ink-muted" />}
              />

              {recommendations.length > 0 ? (
                <div className="space-y-3">
                  {recommendations.map((rec, idx) => (
                    <div
                      key={idx}
                      className="p-3.5 rounded-lg bg-surface border border-line/80 text-xs space-y-1"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <strong className="text-ink-primary">{rec.title}</strong>
                        <Badge variant={rec.priority === "high" ? "amber" : "blue"}>
                          {rec.area}
                        </Badge>
                      </div>
                      <p className="text-ink-secondary leading-relaxed">{rec.detail}</p>
                      <span className="text-[11px] text-ink-secondary block">{rec.evidence}</span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-ink-secondary italic py-4">
                  Your evaluated metrics are strong across all measured pillars. Continue practicing
                  advanced tracks to sustain consistency.
                </p>
              )}
            </div>
          </div>

          {/* Recent Evaluated Sessions */}
          {trends.length > 0 && (
            <div className="panel">
              <SectionTitle
                title="Evaluated Sessions in Selection"
                subtitle="Inspect full question-by-question feedback for any completed assessment"
              />
              <div className="data-table-container">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Role & Track</th>
                      <th>Difficulty</th>
                      <th>Score</th>
                      <th>Coverage</th>
                      <th>Duration</th>
                      <th>Date</th>
                      <th className="text-right">Report</th>
                    </tr>
                  </thead>
                  <tbody>
                    {[...trends].reverse().slice(0, 8).map((row) => (
                      <tr key={row.session_id}>
                        <td>
                          <span className="font-semibold text-ink-primary block">{row.job_role}</span>
                          <span className="text-[11px] text-ink-secondary">{row.category}</span>
                        </td>
                        <td>
                          <Badge variant="slate">{row.difficulty}</Badge>
                        </td>
                        <td className="font-bold text-ink-primary">{row.overall_score}%</td>
                        <td>
                          <Badge variant={row.is_complete_assessment ? "green" : "amber"}>
                            {Math.round((row.available_weight_coverage || 0) * 100)}%
                          </Badge>
                        </td>
                        <td className="text-xs text-ink-secondary">{formatDuration(row.duration_seconds)}</td>
                        <td className="text-xs text-ink-secondary">
                          {new Date(row.date).toLocaleDateString()}
                        </td>
                        <td className="text-right">
                          <Link
                            to={`/app/report?id=${row.session_id}`}
                            className="btn-secondary text-xs py-1 px-2.5"
                          >
                            <span>View Report</span>
                            <ChevronRight size={12} />
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      ) : (
        <EmptyState
          icon={BarChart3}
          title={
            hasActiveFilters
              ? "No sessions match your active filters"
              : "Performance analytics will appear here"
          }
          description={
            hasActiveFilters
              ? "Try broadening your date range, track, or difficulty selection to inspect your practice history."
              : "Complete your first mock interview session to unlock real score trends, competency breakdowns, and personalized recommendations."
          }
          action={
            hasActiveFilters ? (
              <button type="button" onClick={resetFilters} className="btn-secondary text-xs">
                Reset Filters
              </button>
            ) : (
              <Link to="/app/interview" className="btn-primary text-xs">
                <PlayCircle size={14} />
                <span>Start Your First Interview</span>
              </Link>
            )
          }
        />
      )}
    </div>
  );
}
