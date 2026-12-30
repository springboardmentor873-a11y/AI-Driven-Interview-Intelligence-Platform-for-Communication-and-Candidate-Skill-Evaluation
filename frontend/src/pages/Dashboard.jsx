import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, BookOpen, CheckCircle2, Clock, Award, FileText, ArrowRight, ChevronRight, Layers, PlayCircle, RefreshCw, ShieldAlert, Sparkles } from "lucide-react";
import { PageHeading, StatCard, SectionTitle, Badge, EmptyState } from "../components/UI";
import { useAuth } from "../context/AuthContext";
import { candidateApi } from "../lib/api";
import { formatStatus } from "../lib/status";

export default function CandidateDashboard() {
  const { user } = useAuth();
  const [stats, setStats] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [recentInterviews, setRecentInterviews] = useState([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState("");

  const fetchDashboardData = () => {
    setLoading(true);
    setErrorMsg("");
    Promise.all([
      candidateApi.getStats(),
      candidateApi.getInterviews(6, 0),
      candidateApi.getAnalytics().catch(() => ({ data: null })),
    ])
      .then(([statsRes, interviewsRes, analyticsRes]) => {
        setStats(statsRes.data);
        setRecentInterviews(interviewsRes.data || []);
        setAnalytics(analyticsRes?.data || null);
      })
      .catch((err) => {
        setErrorMsg(err?.message || "Unable to load your dashboard metrics right now.");
      })
      .finally(() => {
        setLoading(false);
      });
  };

  useEffect(() => {
    fetchDashboardData();
  }, []);

  const interviewsCompleted = stats?.interviews_completed ?? 0;
  const interviewsInProgress = stats?.interviews_in_progress ?? 0;
  const resumesUploaded = stats?.resumes_uploaded ?? 0;
  const totalPracticeTimeSeconds = stats?.total_practice_time_seconds ?? 0;
  const averageScore = stats?.average_score;
  const latestResume = stats?.latest_resume;
  const analyticsSummary = analytics?.summary;
  const bestScore = analyticsSummary?.best_score ?? null;
  const competencies = analytics?.competency_breakdown || [];
  const topRecommendations = analytics?.recommendations || [];

  const inProgressInterview = recentInterviews.find((i) => i.status === "in_progress");

  const formatDuration = (seconds) => {
    if (!seconds) return "0 min";
    const mins = Math.floor(seconds / 60);
    return mins > 60 ? `${(mins / 60).toFixed(1)} hrs` : `${mins} min`;
  };

  const isNewCandidate = interviewsCompleted === 0 && resumesUploaded === 0;

  return (
    <div>
      <PageHeading
        eyebrow="CANDIDATE WORKSPACE"
        title={`Welcome, ${(user?.full_name || "Candidate").split(" ")[0]}`}
        description="Your structured interview preparation environment. Practice questions, track progress, and build interview confidence."
        action={
          <Link to="/app/interview" className="btn-brand text-xs">
            <PlayCircle size={15} />
            <span>Start Practice Session</span>
          </Link>
        }
      />

      {errorMsg && (
        <div className="mb-6 p-3 bg-red-50 border border-red-200 text-red-700 text-xs rounded-lg flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertCircle size={15} />
            <span>{errorMsg}</span>
          </div>
          <button
            type="button"
            onClick={fetchDashboardData}
            className="font-semibold underline hover:text-red-900"
          >
            Retry
          </button>
        </div>
      )}

      {/* Unfinished / In-Progress Interview Resume Banner */}
      {inProgressInterview && (
        <div className="panel mb-6 border-brand-200 bg-brand-50/70 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-brand-600 text-white flex items-center justify-center flex-shrink-0">
              <Clock size={18} />
            </div>
            <div>
              <div className="font-bold text-xs text-brand-900">
                You have an interview in progress: {inProgressInterview.job_role} ({inProgressInterview.category})
              </div>
              <div className="text-[11px] text-brand-700 mt-0.5">
                Started {new Date(inProgressInterview.created_at).toLocaleDateString()} • {inProgressInterview.question_count} questions
              </div>
            </div>
          </div>
          <Link
            to={`/app/interview?session_id=${inProgressInterview.id}`}
            className="btn-brand text-xs whitespace-nowrap self-start sm:self-center"
          >
            <span>Resume Interview</span>
            <ArrowRight size={13} />
          </Link>
        </div>
      )}

      {/* First-Time Onboarding Experience for New Users */}
      {isNewCandidate && !loading && (
        <div className="panel mb-7 border-brand-200 bg-gradient-to-r from-brand-50/50 via-white to-surface p-6">
          <div className="flex items-center gap-2 text-brand-700 text-xs font-bold uppercase tracking-wider mb-2">
            <Sparkles size={14} />
            <span>Getting Started Checklist</span>
          </div>
          <h2 className="text-lg font-bold text-ink-primary tracking-tight mb-1">
            Complete your preparation foundation
          </h2>
          <p className="text-xs text-ink-secondary max-w-xl leading-relaxed mb-6">
            Take these initial steps to set up your profile, submit your resume,
            and begin your first mock interview practice.
          </p>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="p-4 bg-white border border-line rounded-xl">
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-bold text-ink-muted">Step 1</span>
                <Badge variant="green" icon={CheckCircle2}>
                  Active
                </Badge>
              </div>
              <h3 className="font-bold text-sm text-ink-primary mb-1">
                Account Registration
              </h3>
              <p className="text-xs text-ink-secondary leading-relaxed mb-3">
                Your profile is active as {user?.email}.
              </p>
            </div>

            <div className="p-4 bg-white border border-line rounded-xl flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs font-bold text-ink-muted">Step 2</span>
                  <Badge variant="amber">Recommended</Badge>
                </div>
                <h3 className="font-bold text-sm text-ink-primary mb-1">
                  Upload Resume
                </h3>
                <p className="text-xs text-ink-secondary leading-relaxed mb-3">
                  Upload your PDF or DOCX resume to extract technical skills and personalize interview questions.
                </p>
              </div>
              <Link to="/app/resume" className="btn-secondary text-xs w-full justify-between">
                <span>Upload Resume</span>
                <ArrowRight size={13} />
              </Link>
            </div>

            <div className="p-4 bg-white border border-line rounded-xl flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs font-bold text-ink-muted">Step 3</span>
                  <Badge variant="blue">Core</Badge>
                </div>
                <h3 className="font-bold text-sm text-ink-primary mb-1">
                  First Mock Interview
                </h3>
                <p className="text-xs text-ink-secondary leading-relaxed mb-3">
                  Select a category (Technical, Behavioral, HR) and practice AI-generated responses.
                </p>
              </div>
              <Link to="/app/interview" className="btn-primary text-xs w-full justify-between">
                <span>Begin Practice</span>
                <PlayCircle size={14} />
              </Link>
            </div>
          </div>
        </div>
      )}

      {/* Real Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-7">
        <StatCard
          label="Interviews Completed"
          value={loading ? "..." : interviewsCompleted}
          helper={
            interviewsInProgress > 0
              ? `${interviewsInProgress} active in progress`
              : interviewsCompleted > 0
                ? `${analyticsSummary?.evaluated_interviews ?? interviewsCompleted} evaluated`
                : "No sessions completed yet"
          }
          icon={PlayCircle}
          tone="purple"
        />
        <StatCard
          label="Total Practice Time"
          value={loading ? "..." : formatDuration(totalPracticeTimeSeconds)}
          helper="Across completed practice sessions"
          icon={Clock}
          tone="blue"
        />
        <StatCard
          label="Resumes Uploaded"
          value={loading ? "..." : resumesUploaded}
          helper={resumesUploaded > 0 ? "Profile analyzed & ready" : "Upload to personalize questions"}
          icon={FileText}
          tone="slate"
        />
        <StatCard
          label="Average Score"
          value={
            loading
              ? "..."
              : averageScore !== null && averageScore !== undefined
                ? `${averageScore}%`
                : "—"
          }
          helper={
            bestScore !== null
              ? `Best score: ${bestScore}%`
              : "Calculated from evaluated sessions"
          }
          icon={Award}
          tone="green"
        />
      </div>

      {/* Active Resume Status Card (if user has uploaded a resume) */}
      {latestResume && (
        <div className="panel p-5 mb-7 bg-white border border-line">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-ocean-mist text-ink-primary flex items-center justify-center flex-shrink-0">
                <FileText size={20} />
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-bold text-xs text-ink-primary">
                    Active Resume: {latestResume.filename}
                  </span>
                  <Badge variant={latestResume.status === "parsed" ? "green" : "slate"}>
                    {formatStatus(latestResume.status)}
                  </Badge>
                </div>
                <div className="text-[11px] text-ink-secondary mt-0.5">
                  Uploaded {new Date(latestResume.created_at).toLocaleDateString()} • {latestResume.extracted_skills?.length || 0} skills detected
                </div>
              </div>
            </div>
            <Link
              to="/app/resume"
              className="btn-secondary text-xs whitespace-nowrap self-start sm:self-center"
            >
              <Sparkles size={13} className="text-brand-600" />
              <span>View Profile & AI Analysis</span>
            </Link>
          </div>
        </div>
      )}

      {/* Recent Interviews or Empty State */}
      <div className="panel mb-7">
        <SectionTitle
          title="Recent Interview Sessions"
          subtitle={
            recentInterviews.length > 0
              ? "Your latest mock interview recordings and summaries"
              : "Your assessment history will appear here once you complete a practice session"
          }
          action={
            recentInterviews.length > 0 && (
              <Link
                to="/app/history"
                className="text-xs font-semibold text-brand-600 hover:text-brand-800 flex items-center gap-1"
              >
                <span>View all history</span>
                <ChevronRight size={14} />
              </Link>
            )
          }
        />

        {loading ? (
          <div className="py-12 text-center text-xs text-ink-secondary">
            Loading session records...
          </div>
        ) : recentInterviews.length > 0 ? (
          <div className="data-table-container">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Job Role & Track</th>
                  <th>Difficulty</th>
                  <th>Questions</th>
                  <th>Duration</th>
                  <th>Status / Score</th>
                  <th>Date</th>
                  <th className="text-right">Action</th>
                </tr>
              </thead>
              <tbody>
                {recentInterviews.map((iv) => (
                  <tr key={iv.id}>
                    <td>
                      <div className="font-semibold text-ink-primary">
                        {iv.job_role || "Software Engineer"}
                      </div>
                      <div className="text-[11px] text-ink-secondary">
                        {iv.category} Track
                      </div>
                    </td>
                    <td>
                      <Badge variant="slate">{iv.difficulty}</Badge>
                    </td>
                    <td>{iv.question_count} questions</td>
                    <td>{formatDuration(iv.duration_seconds)}</td>
                    <td>
                      {iv.status === "in_progress" ? (
                        <Badge variant="amber">In Progress</Badge>
                      ) : iv.score !== null && iv.score !== undefined ? (
                        <span className="font-bold text-ink-primary">{iv.score}%</span>
                      ) : (
                        <Badge variant="slate">Not assessed</Badge>
                      )}
                    </td>
                    <td className="text-xs text-ink-secondary">
                      {new Date(iv.created_at).toLocaleDateString()}
                    </td>
                    <td className="text-right">
                      {iv.status === "in_progress" ? (
                        <Link
                          to={`/app/interview?session_id=${iv.id}`}
                          className="btn-primary text-xs py-1 px-3"
                        >
                          Resume
                        </Link>
                      ) : (
                        <Link
                          to={`/app/report?id=${iv.id}`}
                          className="btn-secondary text-xs py-1 px-3"
                        >
                          View Report
                        </Link>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            icon={BookOpen}
            title="You haven't completed an interview yet"
            description="Start your first mock interview session to practice role-relevant questions, record structured responses, and view your summary report."
            action={
              <Link to="/app/interview" className="btn-primary text-xs">
                <PlayCircle size={15} />
                <span>Start Your First Interview</span>
              </Link>
            }
          />
        )}
      </div>

      {/* Competency Snapshot & Recommendations (real evaluated sessions only) */}
      {(analyticsSummary?.evaluated_interviews > 0 || topRecommendations.length > 0) && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-7">
          <div className="panel">
            <SectionTitle
              title="Four-Pillar Competency Snapshot"
              subtitle="Nominal weights: Communication 30% • Confidence 25% • Technical 30% • Professionalism 15%"
              action={
                <Link
                  to="/app/analytics"
                  className="text-xs font-semibold text-brand-600 hover:text-brand-800 flex items-center gap-1"
                >
                  <span>Full analytics</span>
                  <ChevronRight size={14} />
                </Link>
              }
            />
            <div className="grid grid-cols-2 gap-3 mt-2">
              {competencies.map((comp) => {
                const avail = comp.average_score !== null && comp.average_score !== undefined;
                return (
                  <div
                    key={comp.key}
                    className="p-3 rounded-lg bg-surface border border-line"
                  >
                    <span className="text-[11px] font-semibold text-ink-secondary block">
                      {comp.label} ({Math.round((comp.nominal_weight || 0) * 100)}%)
                    </span>
                    <span
                      className={`text-base font-bold mt-1 block ${
                        avail ? "text-ink-primary" : "text-ink-muted italic text-xs font-medium"
                      }`}
                    >
                      {avail ? `${comp.average_score}%` : "Unavailable"}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="panel">
            <SectionTitle
              title="Evidence-Based Next Focus"
              subtitle="Generated from your actual completed assessments and delivery metrics"
            />
            {topRecommendations.length > 0 ? (
              <div className="space-y-2.5 mt-2">
                {topRecommendations.slice(0, 2).map((rec, idx) => (
                  <div
                    key={idx}
                    className="p-3 rounded-lg bg-surface border border-line text-xs"
                  >
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <strong className="text-ink-primary">{rec.title}</strong>
                      <Badge variant={rec.priority === "high" ? "amber" : "blue"}>
                        {rec.area}
                      </Badge>
                    </div>
                    <p className="text-ink-secondary leading-relaxed">{rec.detail}</p>
                    <span className="text-[11px] text-ink-secondary block mt-1">{rec.evidence}</span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-ink-secondary italic py-4">
                Complete an assessment to unlock targeted recommendations.
              </p>
            )}
          </div>
        </div>
      )}

      {/* Practice Tracks Overview */}
      <div className="panel">
        <SectionTitle
          title="Available Practice Tracks"
          subtitle="Curated question tracks designed for structured candidate preparation"
        />

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-4">
          <div className="p-4 border border-line rounded-xl bg-surface/50">
            <Badge variant="blue" className="mb-2">
              Engineering
            </Badge>
            <h4 className="font-bold text-sm text-ink-primary mb-1">
              Technical Engineering
            </h4>
            <p className="text-xs text-ink-secondary leading-relaxed mb-3">
              Core software engineering, architecture tradeoffs, query optimization, and resilient API design.
            </p>
            <Link to="/app/interview?track=Technical" className="text-xs font-semibold text-brand-600 hover:underline">
              Practice Technical &rarr;
            </Link>
          </div>

          <div className="p-4 border border-line rounded-xl bg-surface/50">
            <Badge variant="purple" className="mb-2">
              Soft Skills
            </Badge>
            <h4 className="font-bold text-sm text-ink-primary mb-1">
              Behavioral & Leadership
            </h4>
            <p className="text-xs text-ink-secondary leading-relaxed mb-3">
              Team collaboration, conflict resolution, technical ownership, and project deliverables.
            </p>
            <Link to="/app/interview?track=Behavioral" className="text-xs font-semibold text-brand-600 hover:underline">
              Practice Behavioral &rarr;
            </Link>
          </div>

          <div className="p-4 border border-line rounded-xl bg-surface/50">
            <Badge variant="slate" className="mb-2">
              Culture
            </Badge>
            <h4 className="font-bold text-sm text-ink-primary mb-1">
              HR & Culture Alignment
            </h4>
            <p className="text-xs text-ink-secondary leading-relaxed mb-3">
              Professional background, career motivations, strengths, and situational communication.
            </p>
            <Link to="/app/interview?track=HR" className="text-xs font-semibold text-brand-600 hover:underline">
              Practice HR &rarr;
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
