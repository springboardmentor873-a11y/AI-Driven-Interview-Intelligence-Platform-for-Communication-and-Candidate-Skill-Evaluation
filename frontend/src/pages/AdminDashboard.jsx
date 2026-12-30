import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  Award,
  Briefcase,
  Clock,
  FileText,
  RefreshCw,
  Shield,
  UserCheck,
  Users,
} from "lucide-react";
import {
  Badge,
  PageHeading,
  SectionTitle,
  StatCard,
} from "../components/UI";
import { ActivityColumnChart, HorizontalBarList } from "../components/Charts";
import { adminApi } from "../lib/api";

export default function AdminDashboard() {
  const [stats, setStats] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [activityDays, setActivityDays] = useState(14);
  const [statsLoading, setStatsLoading] = useState(true);
  const [loadError, setLoadError] = useState("");

  const fetchStatsAndAnalytics = (daysVal = activityDays) => {
    setStatsLoading(true);
    setLoadError("");
    Promise.all([adminApi.getStats(), adminApi.getAnalytics({ days: daysVal })])
      .then(([statsRes, analyticsRes]) => {
        setStats(statsRes.data);
        setAnalytics(analyticsRes.data);
      })
      .catch((err) => {
        setStats(null);
        setAnalytics(null);
        setLoadError(err?.message || "Failed to load platform analytics.");
      })
      .finally(() => {
        setStatsLoading(false);
      });
  };

  useEffect(() => {
    fetchStatsAndAnalytics(activityDays);
  }, [activityDays]);

  const hasAnalyticsData = Boolean(analytics || stats);
  const userMetrics = analytics?.user_metrics || stats || {};
  const interviewMetrics = analytics?.interview_metrics || {};
  const resumeMetrics = analytics?.resume_metrics || {};
  const pendingRecruiters = analytics?.pending_recruiters || [];
  const activityTrends = analytics?.activity_trends || [];
  const categoryDist = analytics?.category_distribution || [];
  const difficultyDist = analytics?.difficulty_distribution || [];

  const metricDisplay = (val, suffix = "") => {
    if (statsLoading) return "...";
    if (loadError && !hasAnalyticsData) return "—";
    if (val === null || val === undefined) return "—";
    return `${val}${suffix}`;
  };

  return (
    <div>
      <PageHeading
        eyebrow="SYSTEM GOVERNANCE"
        title="Platform Administration & Analytics"
        description="Monitor platform growth, role distribution, interview evaluation trends, and recruiter approval requests."
        action={
          <div className="flex items-center gap-2">
            <Link to="/admin/users" className="btn-primary text-xs">
              <Users size={14} />
              <span>User Management</span>
            </Link>
            <button
              type="button"
              onClick={() => fetchStatsAndAnalytics(activityDays)}
              className="btn-secondary text-xs"
              disabled={statsLoading}
            >
              <RefreshCw
                size={14}
                className={statsLoading ? "animate-spin" : ""}
              />
              <span>Refresh</span>
            </button>
          </div>
        }
      />

      {loadError && (
        <div
          className="mb-6 p-3.5 bg-red-50 border border-red-200 text-red-700 text-xs rounded-lg flex items-center justify-between"
          data-testid="admin-dashboard-error"
        >
          <div className="flex items-center gap-2">
            <AlertCircle size={15} />
            <span>{loadError}</span>
          </div>
          <button
            type="button"
            onClick={() => fetchStatsAndAnalytics(activityDays)}
            className="font-semibold underline"
          >
            Retry
          </button>
        </div>
      )}

      {/* User & Role KPI Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5 mb-4">
        <StatCard
          label="Total Users"
          value={metricDisplay(userMetrics?.total_users)}
          helper={
            hasAnalyticsData
              ? `${userMetrics?.active_users ?? 0} active • ${userMetrics?.suspended_users ?? 0} suspended`
              : "Account breakdown unavailable"
          }
          icon={Users}
          tone="slate"
        />
        <StatCard
          label="Candidates"
          value={metricDisplay(userMetrics?.candidates_count)}
          helper={
            hasAnalyticsData
              ? `${userMetrics?.recent_signups_7d ?? stats?.recent_signups_count ?? 0} signups (7d)`
              : "Recent signup count unavailable"
          }
          icon={UserCheck}
          tone="blue"
        />
        <StatCard
          label="Recruiters"
          value={metricDisplay(userMetrics?.recruiters_count)}
          helper={
            hasAnalyticsData
              ? `${userMetrics?.pending_recruiter_requests ?? 0} pending request(s)`
              : "Request summary unavailable"
          }
          icon={Briefcase}
          tone="purple"
        />
        <StatCard
          label="Administrators"
          value={metricDisplay(userMetrics?.admins_count ?? stats?.admins_count)}
          helper="Governance role accounts"
          icon={Shield}
          tone="slate"
        />
      </div>

      {/* Assessment & Resume KPI Row */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5 mb-7">
        <StatCard
          label="Interviews"
          value={metricDisplay(
            interviewMetrics?.total_interviews ?? stats?.total_interviews
          )}
          helper={
            hasAnalyticsData
              ? `${interviewMetrics?.completed_interviews ?? 0} completed • ${interviewMetrics?.in_progress_interviews ?? 0} active`
              : "Session metrics unavailable"
          }
          icon={Clock}
          tone="green"
        />
        <StatCard
          label="Platform Avg Score"
          value={
            statsLoading
              ? "..."
              : loadError && !hasAnalyticsData
                ? "—"
                : interviewMetrics?.average_platform_score !== null &&
                    interviewMetrics?.average_platform_score !== undefined
                  ? `${interviewMetrics.average_platform_score}%`
                  : "Not assessed"
          }
          helper={
            hasAnalyticsData
              ? `${interviewMetrics?.evaluated_interviews ?? 0} evaluated assessments`
              : "Evaluation metrics unavailable"
          }
          icon={Award}
          tone="green"
        />
        <StatCard
          label="Resumes"
          value={metricDisplay(resumeMetrics?.total_resumes ?? stats?.total_resumes)}
          helper={
            hasAnalyticsData
              ? `${resumeMetrics?.parsed_resumes ?? 0} parsed ready`
              : "Resume counts unavailable"
          }
          icon={FileText}
          tone="amber"
        />
      </div>

      {/* Pending Recruiter Requests Summary (links to dedicated User Management) */}
      <div className="panel mb-7" data-testid="pending-recruiters-summary-panel">
        <SectionTitle
          title="Pending Recruiter Requests Summary"
          subtitle="Accounts awaiting administrator review and workspace role approval"
          action={
            <div className="flex items-center gap-2">
              <Badge variant={pendingRecruiters.length > 0 ? "amber" : "green"}>
                {statsLoading ? "..." : `${pendingRecruiters.length} pending`}
              </Badge>
              <Link
                to={
                  pendingRecruiters.length > 0
                    ? "/admin/users?pending=pending"
                    : "/admin/users"
                }
                className="btn-secondary text-xs py-1.5 px-3"
              >
                <span>Open Approval Controls</span>
                <ArrowRight size={13} />
              </Link>
            </div>
          }
        />

        {statsLoading ? (
          <div className="py-6 text-center text-xs text-ink-secondary">
            Checking pending recruiter requests...
          </div>
        ) : loadError && !hasAnalyticsData ? (
          <div className="p-4 rounded-lg bg-red-50/60 border border-red-200 text-xs text-red-700">
            Unable to load pending recruiter requests right now.
          </div>
        ) : pendingRecruiters.length > 0 ? (
          <div className="space-y-2">
            {pendingRecruiters.slice(0, 5).map((req) => (
              <div
                key={req.id}
                className="p-3 rounded-lg border border-amber-200 bg-amber-50/40 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs"
              >
                <div>
                  <span className="font-semibold text-ink-primary">{req.full_name}</span>{" "}
                  <span className="text-ink-secondary">({req.email})</span>
                </div>
                <span className="text-[11px] text-ink-secondary">
                  Requested{" "}
                  {req.recruiter_requested_at
                    ? new Date(req.recruiter_requested_at).toLocaleDateString()
                    : new Date(req.created_at).toLocaleDateString()}
                </span>
              </div>
            ))}
            {pendingRecruiters.length > 5 && (
              <p className="text-[11px] text-ink-secondary pt-1">
                +{pendingRecruiters.length - 5} more awaiting review in User Management.
              </p>
            )}
          </div>
        ) : (
          <div className="p-4 rounded-lg bg-surface border border-line text-xs text-ink-secondary">
            No pending recruiter approval requests at this time.
          </div>
        )}
      </div>

      {/* Platform Activity Visualization & Track/Evaluation Breakdown */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="panel lg:col-span-7" data-testid="admin-activity-chart">
          <SectionTitle
            title="Platform Activity Trends"
            subtitle="Daily signups, interviews started, and completed sessions"
            action={
              <select
                aria-label="Activity window days"
                value={activityDays}
                onChange={(e) => setActivityDays(Number(e.target.value))}
                className="h-8 px-2.5 border border-line rounded-lg text-xs bg-white text-ink-primary outline-none focus:border-brand-600"
              >
                <option value={7}>Last 7 Days</option>
                <option value={14}>Last 14 Days</option>
                <option value={30}>Last 30 Days</option>
              </select>
            }
          />

          {statsLoading ? (
            <div className="py-12 text-center text-xs text-ink-secondary">
              Loading activity trends...
            </div>
          ) : loadError && !hasAnalyticsData ? (
            <p className="text-xs text-red-600 py-8 text-center">
              Activity trend data could not be retrieved.
            </p>
          ) : activityTrends.length > 0 ? (
            <ActivityColumnChart
              data={activityTrends}
              ariaLabel="Daily platform signups and interview activity chart"
            />
          ) : (
            <p className="text-xs text-ink-muted italic py-8 text-center">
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
              <div className="p-3 rounded-lg bg-surface border border-line">
                <span className="text-ink-secondary block">Complete (4 Pillars)</span>
                <strong className="text-base text-ink-primary">
                  {metricDisplay(interviewMetrics?.complete_assessments_count)}
                </strong>
              </div>
              <div className="p-3 rounded-lg bg-surface border border-line">
                <span className="text-ink-secondary block">Partial (Written-Only)</span>
                <strong className="text-base text-ink-primary">
                  {metricDisplay(interviewMetrics?.partial_assessments_count)}
                </strong>
              </div>
              <div className="p-3 rounded-lg bg-surface border border-line">
                <span className="text-ink-secondary block">Failed Evaluations</span>
                <strong className="text-base text-ink-primary">
                  {metricDisplay(interviewMetrics?.failed_evaluations)}
                </strong>
              </div>
              <div className="p-3 rounded-lg bg-surface border border-line">
                <span className="text-ink-secondary block">Parsed / Failed Resumes</span>
                <strong className="text-base text-ink-primary">
                  {hasAnalyticsData
                    ? `${resumeMetrics?.parsed_resumes ?? 0} / ${resumeMetrics?.failed_or_ocr_resumes ?? 0}`
                    : "—"}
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
                tone: "ocean",
              }))}
              emptyText="No interview sessions recorded yet."
            />

            {difficultyDist.length > 0 && (
              <div className="mt-4 pt-3 border-t border-line flex flex-wrap gap-2">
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
    </div>
  );
}
