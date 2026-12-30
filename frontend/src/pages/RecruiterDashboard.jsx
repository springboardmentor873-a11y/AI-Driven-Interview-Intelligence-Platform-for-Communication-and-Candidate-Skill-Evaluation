import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  Award,
  Briefcase,
  CheckCircle2,
  Clock,
  ExternalLink,
  RefreshCw,
  Search,
  ShieldCheck,
  Target,
  UserCheck,
  Users,
} from "lucide-react";
import { Badge, EmptyState, PageHeading, SectionTitle, StatCard } from "../components/UI";
import { HorizontalBarList } from "../components/Charts";
import { recruiterApi } from "../lib/api";

export default function RecruiterDashboard() {
  const [stats, setStats] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [recentCandidates, setRecentCandidates] = useState([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState("");

  // Analytics filter controls
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [difficultyFilter, setDifficultyFilter] = useState("all");
  const [minScoreFilter, setMinScoreFilter] = useState("");

  const fetchRecruiterData = () => {
    setLoading(true);
    setErrorMsg("");

    const anaParams = {};
    if (categoryFilter !== "all") anaParams.category = categoryFilter;
    if (difficultyFilter !== "all") anaParams.difficulty = difficultyFilter;
    if (minScoreFilter !== "" && !Number.isNaN(Number(minScoreFilter))) {
      anaParams.min_score = Number(minScoreFilter);
    }

    Promise.all([
      recruiterApi.getStats(),
      recruiterApi.getAnalytics(anaParams),
      recruiterApi.getCandidates({ limit: 5, sort_by: "recent" }),
    ])
      .then(([statsRes, analyticsRes, candidatesRes]) => {
        setStats(statsRes.data);
        setAnalytics(analyticsRes.data);
        setRecentCandidates(candidatesRes.data?.items || []);
      })
      .catch((err) => {
        setErrorMsg(err?.message || "Unable to load recruiter pipeline data.");
      })
      .finally(() => {
        setLoading(false);
      });
  };

  useEffect(() => {
    fetchRecruiterData();
  }, [categoryFilter, difficultyFilter, minScoreFilter]);

  const resetFilters = () => {
    setCategoryFilter("all");
    setDifficultyFilter("all");
    setMinScoreFilter("");
  };

  const hasFilters =
    categoryFilter !== "all" || difficultyFilter !== "all" || minScoreFilter !== "";

  const benchmarks = analytics?.competency_benchmarks || [];
  const categoryBreakdown = analytics?.category_breakdown || [];
  const difficultyBreakdown = analytics?.difficulty_breakdown || [];
  const candidateComparisons = analytics?.candidate_comparisons || [];
  const poolSummary = analytics?.summary || stats || {};
  const hasPoolData = Boolean(analytics || stats);

  const statDisplay = (val, suffix = "") => {
    if (loading) return "...";
    if (errorMsg && !hasPoolData) return "—";
    if (val === null || val === undefined) return "—";
    return `${val}${suffix}`;
  };

  return (
    <div>
      <PageHeading
        eyebrow="RECRUITMENT CONSOLE"
        title="Candidate Pipeline & Talent Intelligence"
        description="Review comparable technical competency benchmarks, candidate assessment statistics, and verified candidate profiles."
        action={
          <Link to="/recruiter/candidates" className="btn-primary text-xs">
            <Search size={14} />
            <span>Open Candidate Directory</span>
          </Link>
        }
      />

      {errorMsg && (
        <div className="mb-6 p-3.5 bg-red-50 border border-red-200 text-red-700 text-xs rounded-lg flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertCircle size={15} />
            <span>{errorMsg}</span>
          </div>
          <button
            type="button"
            onClick={fetchRecruiterData}
            className="font-semibold underline hover:text-red-900"
          >
            Retry
          </button>
        </div>
      )}

      {/* Filter Toolbar */}
      <div className="panel mb-6 p-4">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <select
              aria-label="Filter analytics by track"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="h-9 px-3 border border-line rounded-lg text-xs bg-white text-ink-primary outline-none focus:border-brand-600"
            >
              <option value="all">All Interview Tracks</option>
              <option value="Technical">Technical</option>
              <option value="Behavioral">Behavioral</option>
              <option value="HR">HR</option>
              <option value="Mixed">Mixed</option>
            </select>

            <select
              aria-label="Filter analytics by difficulty"
              value={difficultyFilter}
              onChange={(e) => setDifficultyFilter(e.target.value)}
              className="h-9 px-3 border border-line rounded-lg text-xs bg-white text-ink-primary outline-none focus:border-brand-600"
            >
              <option value="all">All Difficulty Levels</option>
              <option value="Beginner">Beginner</option>
              <option value="Intermediate">Intermediate</option>
              <option value="Advanced">Advanced</option>
            </select>

            <select
              aria-label="Minimum score threshold"
              value={minScoreFilter}
              onChange={(e) => setMinScoreFilter(e.target.value)}
              className="h-9 px-3 border border-line rounded-lg text-xs bg-white text-ink-primary outline-none focus:border-brand-600"
            >
              <option value="">Any Score</option>
              <option value="60">60%+ Average</option>
              <option value="75">75%+ Average</option>
              <option value="85">85%+ Average</option>
            </select>

            {hasFilters && (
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
            onClick={fetchRecruiterData}
            disabled={loading}
            className="btn-secondary h-9 px-3 text-xs self-start md:self-auto"
          >
            <RefreshCw size={13} className={loading ? "animate-spin" : ""} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-7">
        <StatCard
          label="Total Candidate Pool"
          value={statDisplay(poolSummary?.total_candidates)}
          helper={
            hasPoolData
              ? `${poolSummary?.candidates_with_resumes ?? 0} with uploaded resumes`
              : "Pool metrics unavailable"
          }
          icon={Users}
          tone="blue"
        />
        <StatCard
          label="Active Candidates"
          value={statDisplay(poolSummary?.active_candidates)}
          helper={
            hasPoolData
              ? `${poolSummary?.candidates_with_completed_interviews ?? 0} with completed sessions`
              : "Active metrics unavailable"
          }
          icon={UserCheck}
          tone="green"
        />
        <StatCard
          label="Evaluated Assessments"
          value={statDisplay(poolSummary?.evaluated_interviews)}
          helper={
            hasPoolData
              ? `${poolSummary?.completed_interviews ?? 0} completed of ${poolSummary?.total_interviews ?? 0} total`
              : "Evaluation count unavailable"
          }
          icon={Clock}
          tone="purple"
        />
        <StatCard
          label="Pool Average Score"
          value={
            loading
              ? "..."
              : errorMsg && !hasPoolData
                ? "—"
                : poolSummary?.average_candidate_score !== null &&
                    poolSummary?.average_candidate_score !== undefined
                  ? `${poolSummary.average_candidate_score}%`
                  : "Not assessed"
          }
          helper={
            hasPoolData &&
            poolSummary?.highest_candidate_score !== null &&
            poolSummary?.highest_candidate_score !== undefined
              ? `Highest evaluated score: ${poolSummary.highest_candidate_score}%`
              : hasPoolData
                ? "Across evaluated sessions"
                : "Score summary unavailable"
          }
          icon={Award}
          tone="slate"
        />
      </div>

      {/* Competency Benchmarks & Category Distributions */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 mb-7">
        <div className="panel lg:col-span-6" data-testid="recruiter-competency-benchmarks">
          <SectionTitle
            title="Pool Competency Benchmarks"
            subtitle="Nominal weights: Communication 30% • Technical 30% • Confidence 25% • Professionalism 15%"
            action={<Target size={16} className="text-ink-muted" />}
          />

          <HorizontalBarList
            items={benchmarks.map((b) => ({
              key: b.key,
              label: `${b.label} (${Math.round((b.nominal_weight || 0) * 100)}%)`,
              value: b.average_score,
              valueLabel: b.average_score !== null ? `${b.average_score}%` : "Unavailable",
              meta: `${b.evaluated_sessions} session(s)`,
              tone:
                b.key === "technical_relevance"
                  ? "emerald"
                  : b.key === "professionalism"
                    ? "slate"
                    : "blue",
            }))}
            emptyText="No evaluated candidate competency benchmarks available for the selected filters."
          />
        </div>

        <div className="panel lg:col-span-6 space-y-4">
          <SectionTitle
            title="Track & Difficulty Coverage"
            subtitle="Assessment volume and mean scores across evaluated sessions"
          />

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <span className="text-[11px] font-bold uppercase tracking-wider text-ink-secondary block mb-2">
                Interview Tracks
              </span>
              {categoryBreakdown.length > 0 ? (
                <div className="space-y-2">
                  {categoryBreakdown.map((cat) => (
                    <div
                      key={cat.name}
                      className="p-2.5 rounded-lg bg-surface border border-line flex items-center justify-between text-xs"
                    >
                      <div>
                        <strong className="text-ink-primary block">{cat.name}</strong>
                        <span className="text-[11px] text-ink-secondary">
                          {cat.evaluated_sessions} evaluated
                        </span>
                      </div>
                      <span className="font-bold text-ink-primary">
                        {cat.average_score !== null ? `${cat.average_score}%` : "Not assessed"}
                      </span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-ink-muted italic">No track data in range.</p>
              )}
            </div>

            <div>
              <span className="text-[11px] font-bold uppercase tracking-wider text-ink-secondary block mb-2">
                Difficulty Levels
              </span>
              {difficultyBreakdown.length > 0 ? (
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
              ) : (
                <p className="text-xs text-ink-muted italic">No difficulty data in range.</p>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Comparable Technical Candidate Assessment Matrix */}
      <div className="panel mb-7" data-testid="recruiter-comparison-table">
        <SectionTitle
          title="Comparable Candidate Assessment Results"
          subtitle="Candidates ranked strictly by evaluated assessment scores, technical relevance, and communication — never by gaze or facial signals"
          action={
            <Link
              to="/recruiter/candidates"
              className="text-xs font-semibold text-brand-600 hover:text-brand-800 flex items-center gap-1"
            >
              <span>Filter & inspect all candidates</span>
              <ArrowRight size={13} />
            </Link>
          }
        />

        {loading ? (
          <div className="py-12 text-center text-xs text-ink-secondary">
            Loading candidate comparisons...
          </div>
        ) : candidateComparisons.length > 0 ? (
          <div className="data-table-container">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Candidate</th>
                  <th>Evaluated</th>
                  <th>Avg Score</th>
                  <th>Technical Relevance</th>
                  <th>Communication</th>
                  <th>Professionalism</th>
                  <th>Assessments</th>
                  <th className="text-right">Action</th>
                </tr>
              </thead>
              <tbody>
                {candidateComparisons.map((c) => (
                  <tr key={c.candidate_id}>
                    <td>
                      <div className="font-semibold text-ink-primary">{c.full_name}</div>
                      <div className="text-xs text-ink-secondary">{c.email}</div>
                    </td>
                    <td className="text-xs font-medium text-ink-primary">
                      {c.evaluated_interviews} session(s)
                    </td>
                    <td>
                      <Badge variant={c.average_score >= 75 ? "green" : c.average_score >= 60 ? "blue" : "amber"}>
                        {c.average_score !== null ? `${c.average_score}%` : "Not assessed"}
                      </Badge>
                    </td>
                    <td className="text-xs font-semibold text-ink-primary">
                      {c.technical_relevance_avg !== null ? `${c.technical_relevance_avg}%` : "Unavailable"}
                    </td>
                    <td className="text-xs text-ink-primary">
                      {c.communication_avg !== null ? `${c.communication_avg}%` : "Unavailable"}
                    </td>
                    <td className="text-xs text-ink-primary">
                      {c.professionalism_avg !== null ? `${c.professionalism_avg}%` : "Unavailable"}
                    </td>
                    <td className="text-xs">
                      <span className="text-ink-secondary">
                        {c.complete_assessments} complete • {c.partial_assessments} partial
                      </span>
                    </td>
                    <td className="text-right">
                      <Link
                        to={`/recruiter/candidates?id=${c.candidate_id}`}
                        className="btn-secondary text-xs py-1 px-2.5"
                      >
                        <span>Inspect</span>
                        <ExternalLink size={12} />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : errorMsg && !hasPoolData ? (
          <div className="p-6 text-center text-xs text-red-700 bg-red-50/70 rounded-xl border border-red-200">
            Unable to load candidate comparisons. Use Retry above once connected.
          </div>
        ) : (
          <EmptyState
            icon={Users}
            title="No evaluated candidate comparisons match these filters"
            description="Adjust track, difficulty, or minimum score filters, or view registered candidates in the directory."
          />
        )}
      </div>

      {/* Recent Candidate Activity */}
      <div className="panel mb-7">
        <SectionTitle
          title="Recent Candidate Registrations"
          subtitle="Authorized view of registered candidates in the talent pool"
        />

        {loading ? (
          <div className="py-10 text-center text-xs text-ink-secondary">
            Loading candidate records...
          </div>
        ) : recentCandidates.length > 0 ? (
          <div className="data-table-container">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Candidate</th>
                  <th>Status</th>
                  <th>Resume</th>
                  <th>Interviews</th>
                  <th>Avg. Score</th>
                  <th>Registered</th>
                  <th className="text-right">Action</th>
                </tr>
              </thead>
              <tbody>
                {recentCandidates.map((c) => (
                  <tr key={c.id}>
                    <td>
                      <div className="font-semibold text-ink-primary">{c.full_name}</div>
                      <div className="text-xs text-ink-secondary">{c.email}</div>
                    </td>
                    <td>
                      <Badge variant={c.status === "active" ? "green" : "amber"}>
                        {c.status}
                      </Badge>
                    </td>
                    <td>
                      <span className="text-xs text-ink-primary">
                        {c.resume_count > 0 ? (
                          <span className="text-emerald-700 font-medium flex items-center gap-1">
                            <CheckCircle2 size={13} />
                            <span>{c.resume_count} uploaded</span>
                          </span>
                        ) : (
                          <span className="text-ink-muted">None</span>
                        )}
                      </span>
                    </td>
                    <td>
                      <span className="font-semibold text-ink-primary">{c.interview_count}</span>
                    </td>
                    <td>
                      <span className="font-medium text-ink-primary">
                        {c.average_score !== null && c.average_score !== undefined
                          ? `${c.average_score}%`
                          : "—"}
                      </span>
                    </td>
                    <td>
                      <span className="text-xs text-ink-secondary">
                        {new Date(c.created_at).toLocaleDateString()}
                      </span>
                    </td>
                    <td className="text-right">
                      <Link
                        to={`/recruiter/candidates?id=${c.id}`}
                        className="btn-secondary text-xs py-1 px-2.5"
                      >
                        <span>Inspect</span>
                        <ExternalLink size={12} />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : errorMsg && !hasPoolData ? (
          <div className="p-6 text-center text-xs text-red-700 bg-red-50/70 rounded-xl border border-red-200">
            Unable to load registered candidates. Use Retry above once connected.
          </div>
        ) : (
          <EmptyState
            icon={Users}
            title="No candidates registered yet"
            description="Registered candidates and their completed assessments will appear here."
          />
        )}
      </div>

      {/* Privacy & Responsible Evaluation Notice */}
      <div className="p-4 bg-ocean-mist/70 border border-line rounded-xl flex items-start gap-3 text-xs text-ink-secondary">
        <ShieldCheck className="text-brand-600 flex-shrink-0 mt-0.5" size={16} />
        <div>
          <strong className="text-ink-primary block mb-0.5">Responsible Assessment Governance</strong>
          {analytics?.privacy_notice ||
            "Candidate comparison scores evaluate technical relevance, structured communication, and response professionalism. Raw audio/video recordings are never stored, and optional camera presentation metrics never generate hiring or rejection decisions."}
        </div>
      </div>
    </div>
  );
}
