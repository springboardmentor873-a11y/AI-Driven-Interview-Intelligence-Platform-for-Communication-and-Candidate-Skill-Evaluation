
import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowLeft,
  RefreshCw,
  Loader2,
  Users,
  BriefcaseBusiness,
  FileText,
  Video,
  UserCheck,
  UserX,
  CalendarDays,
  BarChart3,
  PieChart as PieChartIcon,
  TrendingUp,
  RotateCcw,
} from "lucide-react";

import {
  getPlatformAnalytics,
  type PlatformAnalyticsResponse,
  type AnalyticsDistribution,
} from "../../api/admin";

import {
  ResponsiveContainer,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  LineChart,
  Line,
  PieChart,
  Pie,
  Cell,
  BarChart,
  Bar,
} from "recharts";

const COLORS = [
  "#0F766E",
  "#3B82F6",
  "#8B5CF6",
  "#F59E0B",
  "#EC4899",
  "#64748B",
];

const PlatformAnalytics = () => {
  const navigate = useNavigate();

  const [analytics, setAnalytics] =
    useState<PlatformAnalyticsResponse | null>(null);

  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [dateError, setDateError] = useState("");

  // --------------------------------------------------
  // FETCH ANALYTICS
  // --------------------------------------------------

  const fetchAnalytics = useCallback(
    async (start?: string, end?: string) => {
      try {
        setLoading(true);
        setError("");

        const response = await getPlatformAnalytics(start, end);

        setAnalytics(response);
      } catch (err: unknown) {
        console.error("Unable to load platform analytics:", err);

        setError(
          err instanceof Error
            ? err.message
            : "Failed to load platform analytics."
        );
      } finally {
        setLoading(false);
      }
    },
    []
  );

  useEffect(() => {
    fetchAnalytics();
  }, [fetchAnalytics]);

  // --------------------------------------------------
  // DATE FILTERS
  // --------------------------------------------------

  const handleApplyFilters = () => {
    setDateError("");

    if (startDate && endDate && startDate > endDate) {
      setDateError("Start date cannot be after end date.");
      return;
    }

    fetchAnalytics(startDate || undefined, endDate || undefined);
  };

  const handleResetFilters = () => {
    setStartDate("");
    setEndDate("");
    setDateError("");
    fetchAnalytics();
  };

  // --------------------------------------------------
  // NORMALIZE CHART CATEGORIES
  // --------------------------------------------------

  const normalizeDistribution = (
    data: AnalyticsDistribution[]
  ): AnalyticsDistribution[] => {
    const grouped = new Map<string, number>();

    data.forEach((item) => {
      const normalizedName = item.name.trim().toLowerCase();

      grouped.set(
        normalizedName,
        (grouped.get(normalizedName) || 0) + item.value
      );
    });

    return Array.from(grouped.entries()).map(([name, value]) => ({
      name: name.replace(/_/g, " ").replace(/\b\w/g, (char) =>
        char.toUpperCase()
      ),
      value,
    }));
  };

  // --------------------------------------------------
  // PREPARE CHART DATA
  // --------------------------------------------------

  const userDistribution = useMemo(
    () => normalizeDistribution(analytics?.user_distribution || []),
    [analytics]
  );

  const jobStatusData = useMemo(
    () =>
      normalizeDistribution(
        analytics?.job_analytics.status_distribution || []
      ),
    [analytics]
  );

  const employmentData = useMemo(
    () =>
      normalizeDistribution(
        analytics?.job_analytics.employment_type_distribution || []
      ),
    [analytics]
  );

  const applicationStatusData = useMemo(
    () =>
      normalizeDistribution(
        analytics?.application_analytics.status_distribution || []
      ),
    [analytics]
  );

  const interviewStatusData = useMemo(
    () =>
      normalizeDistribution(
        analytics?.interview_analytics.status_distribution || []
      ),
    [analytics]
  );

  const interviewTypeData = useMemo(
    () =>
      normalizeDistribution(
        analytics?.interview_analytics.type_distribution || []
      ),
    [analytics]
  );

  const interviewDifficultyData = useMemo(
    () =>
      normalizeDistribution(
        analytics?.interview_analytics.difficulty_distribution || []
      ),
    [analytics]
  );

  const trendData = useMemo(
    () =>
      (analytics?.platform_trends || []).map((item) => ({
        ...item,
        date: new Date(`${item.date}T00:00:00`).toLocaleDateString(
          "en-IN",
          { day: "2-digit", month: "short" }
        ),
      })),
    [analytics]
  );

  // --------------------------------------------------
  // FORMATTERS
  // --------------------------------------------------

  const formatNumber = (value: number) =>
    new Intl.NumberFormat("en-IN").format(value);

  const hasChartData = (data: AnalyticsDistribution[]) =>
    data.some((item) => item.value > 0);

  const formatDateRange = () => {
    if (!analytics?.date_range.start_date && !analytics?.date_range.end_date) {
      return "All time";
    }

    const start = analytics.date_range.start_date || "Beginning";
    const end = analytics.date_range.end_date || "Present";

    return `${start} to ${end}`;
  };

  // --------------------------------------------------
  // OVERVIEW CARDS
  // --------------------------------------------------

  const overview = analytics?.overview;

  const stats = [
    {
      title: "Total Users",
      value: overview?.total_users,
      subtitle: "All registered users",
      icon: <Users size={23} />,
      color: "bg-blue-50 text-blue-700",
    },
    {
      title: "Candidates",
      value: overview?.total_candidates,
      subtitle: "Registered candidates",
      icon: <UserCheck size={23} />,
      color: "bg-teal-50 text-teal-700",
    },
    {
      title: "Recruiters",
      value: overview?.total_recruiters,
      subtitle: "Registered recruiters",
      icon: <BriefcaseBusiness size={23} />,
      color: "bg-purple-50 text-purple-700",
    },
    {
      title: "Total Jobs",
      value: overview?.total_jobs,
      subtitle: "Jobs posted",
      icon: <BriefcaseBusiness size={23} />,
      color: "bg-orange-50 text-orange-700",
    },
    {
      title: "Applications",
      value: overview?.total_applications,
      subtitle: "Applications received",
      icon: <FileText size={23} />,
      color: "bg-pink-50 text-pink-700",
    },
    {
      title: "Interviews",
      value: overview?.total_interviews,
      subtitle: "Interview sessions created",
      icon: <Video size={23} />,
      color: "bg-indigo-50 text-indigo-700",
    },
  ];

  // --------------------------------------------------
  // REUSABLE PIE CHART
  // --------------------------------------------------

  const renderPieChart = (data: AnalyticsDistribution[]) => {
    if (!hasChartData(data)) {
      return (
        <div className="flex h-[250px] items-center justify-center text-sm text-gray-400">
          No data available
        </div>
      );
    }

    return (
      <ResponsiveContainer width="100%" height={250}>
        <PieChart>
          <Pie
            data={data}
            dataKey="value"
            nameKey="name"
            cx="50%"
            cy="45%"
            innerRadius={48}
            outerRadius={85}
            paddingAngle={3}
          >
            {data.map((entry, index) => (
              <Cell
                key={`${entry.name}-${index}`}
                fill={COLORS[index % COLORS.length]}
              />
            ))}
          </Pie>
          <Tooltip />
          <Legend
            verticalAlign="bottom"
            height={38}
            iconType="circle"
          />
        </PieChart>
      </ResponsiveContainer>
    );
  };

  // --------------------------------------------------
  // REUSABLE BAR CHART
  // --------------------------------------------------

  const renderBarChart = (data: AnalyticsDistribution[]) => {
    if (!hasChartData(data)) {
      return (
        <div className="flex h-[250px] items-center justify-center text-sm text-gray-400">
          No data available
        </div>
      );
    }

    return (
      <ResponsiveContainer width="100%" height={250}>
        <BarChart
          data={data}
          margin={{ top: 10, right: 10, left: -20, bottom: 5 }}
        >
          <CartesianGrid strokeDasharray="3 3" vertical={false} />
          <XAxis
            dataKey="name"
            tick={{ fontSize: 11 }}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            allowDecimals={false}
            tick={{ fontSize: 11 }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip />
          <Bar
            dataKey="value"
            name="Total"
            fill="#0F766E"
            radius={[6, 6, 0, 0]}
            maxBarSize={55}
          />
        </BarChart>
      </ResponsiveContainer>
    );
  };

  // --------------------------------------------------
  // LOADING STATE
  // --------------------------------------------------

  if (loading && !analytics) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F8FAFC]">
        <div className="text-center">
          <Loader2
            size={38}
            className="mx-auto animate-spin text-teal-700"
          />
          <p className="mt-4 text-sm text-gray-500">
            Loading platform analytics...
          </p>
        </div>
      </div>
    );
  }

  // --------------------------------------------------
  // ERROR STATE
  // --------------------------------------------------

  if (error && !analytics) {
    return (
      <div className="min-h-screen bg-[#F8FAFC] p-5 sm:p-8">
        <div className="mx-auto max-w-5xl rounded-xl border border-red-200 bg-white p-6 shadow-sm">
          <h2 className="font-semibold text-red-700">
            Unable to load platform analytics
          </h2>

          <p className="mt-2 text-sm text-gray-600">{error}</p>

          <button
            onClick={() => fetchAnalytics()}
            className="mt-5 flex items-center gap-2 rounded-lg bg-[#0F766E] px-5 py-2.5 text-sm font-medium text-white hover:bg-teal-800"
          >
            <RefreshCw size={16} />
            Try Again
          </button>
        </div>
      </div>
    );
  }

  // --------------------------------------------------
  // MAIN DASHBOARD
  // --------------------------------------------------

  return (
    <div className="min-h-screen bg-[#F8FAFC] p-4 sm:p-6 md:p-8">
      <div className="mx-auto max-w-7xl">

        {/* HEADER */}
        <div className="mb-8">
          <button
            onClick={() => navigate("/admin/dashboard")}
            className="mb-4 flex items-center gap-2 text-sm text-gray-500 transition hover:text-teal-700"
          >
            <ArrowLeft size={17} />
            Back to Dashboard
          </button>

          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="text-sm font-medium text-teal-700">
                ADMIN / PLATFORM ANALYTICS
              </p>

              <h1 className="mt-2 text-2xl font-bold text-[#172554] sm:text-3xl">
                Platform Analytics
              </h1>

              <p className="mt-2 text-sm text-gray-500">
                Track platform growth, users, jobs, applications and interviews.
              </p>
            </div>

            <button
              onClick={() =>
                fetchAnalytics(startDate || undefined, endDate || undefined)
              }
              disabled={loading}
              className="flex items-center justify-center gap-2 rounded-lg bg-[#0F766E] px-4 py-2.5 text-sm font-medium text-white transition hover:bg-teal-800 disabled:opacity-60"
            >
              <RefreshCw
                size={17}
                className={loading ? "animate-spin" : ""}
              />
              Refresh Analytics
            </button>
          </div>
        </div>

        {/* ERROR BANNER */}
        {error && (
          <div className="mb-5 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
            {error}
          </div>
        )}

        {/* DATE FILTER */}
        <div className="mb-7 rounded-xl border border-gray-100 bg-white p-5 shadow-sm">
          <div className="mb-4 flex items-center gap-2">
            <CalendarDays size={20} className="text-teal-700" />
            <div>
              <h2 className="font-bold text-[#172554]">
                Analytics Date Range
              </h2>
              <p className="mt-1 text-xs text-gray-500">
                Filter records by their creation, posting or application date.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="mb-2 block text-sm font-medium text-gray-700">
                Start Date
              </label>
              <input
                type="date"
                value={startDate}
                max={endDate || undefined}
                onChange={(e) => setStartDate(e.target.value)}
                className="w-full rounded-lg border border-gray-200 px-3 py-3 text-sm outline-none focus:border-teal-600 focus:ring-2 focus:ring-teal-100"
              />
            </div>

            <div>
              <label className="mb-2 block text-sm font-medium text-gray-700">
                End Date
              </label>
              <input
                type="date"
                value={endDate}
                min={startDate || undefined}
                onChange={(e) => setEndDate(e.target.value)}
                className="w-full rounded-lg border border-gray-200 px-3 py-3 text-sm outline-none focus:border-teal-600 focus:ring-2 focus:ring-teal-100"
              />
            </div>

            <div className="flex items-end">
              <button
                onClick={handleApplyFilters}
                disabled={loading}
                className="w-full rounded-lg bg-[#0F766E] px-4 py-3 text-sm font-semibold text-white transition hover:bg-teal-800 disabled:opacity-60"
              >
                Apply Filters
              </button>
            </div>

            <div className="flex items-end">
              <button
                onClick={handleResetFilters}
                disabled={loading && !analytics}
                className="flex w-full items-center justify-center gap-2 rounded-lg border border-gray-200 px-4 py-3 text-sm font-medium text-gray-600 transition hover:bg-gray-50"
              >
                <RotateCcw size={16} />
                Reset Filters
              </button>
            </div>
          </div>

          {dateError && (
            <p className="mt-3 text-sm text-red-600">{dateError}</p>
          )}

          <p className="mt-4 text-xs text-gray-500">
            Current range: <span className="font-semibold text-teal-700">{formatDateRange()}</span>
          </p>
        </div>

        {/* OVERVIEW CARDS */}
        <div className="mb-8 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {stats.map((stat) => (
            <div
              key={stat.title}
              className="rounded-xl border border-gray-100 bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md"
            >
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm text-gray-500">{stat.title}</p>
                  <h2 className="mt-2 text-3xl font-bold text-[#172554]">
                    {stat.value === undefined
                      ? "--"
                      : formatNumber(stat.value)}
                  </h2>
                  <p className="mt-1 text-xs text-gray-400">
                    {stat.subtitle}
                  </p>
                </div>

                <div className={`rounded-xl p-3 ${stat.color}`}>
                  {stat.icon}
                </div>
              </div>
            </div>
          ))}
        </div>

        {/* USER ANALYTICS */}
        <div className="mb-8 grid grid-cols-1 gap-6 lg:grid-cols-2">

          {/* USER DISTRIBUTION */}
          <div className="rounded-xl border border-gray-100 bg-white p-5 shadow-sm">
            <div className="mb-3 flex items-center gap-2">
              <PieChartIcon size={20} className="text-teal-700" />
              <div>
                <h2 className="font-bold text-[#172554]">
                  User Distribution
                </h2>
                <p className="text-xs text-gray-500">
                  Breakdown of registered platform users
                </p>
              </div>
            </div>

            {renderPieChart(userDistribution)}
          </div>

          {/* USER STATUS */}
          <div className="rounded-xl border border-gray-100 bg-white p-5 shadow-sm">
            <div className="mb-3 flex items-center gap-2">
              <Users size={20} className="text-teal-700" />
              <div>
                <h2 className="font-bold text-[#172554]">
                  User Account Status
                </h2>
                <p className="text-xs text-gray-500">
                  Active and inactive registered accounts
                </p>
              </div>
            </div>

            {renderPieChart([
              { name: "Active", value: overview?.active_users || 0 },
              { name: "Inactive", value: overview?.inactive_users || 0 },
            ])}
          </div>
        </div>

        {/* PLATFORM GROWTH */}
        <div className="mb-8 rounded-xl border border-gray-100 bg-white p-5 shadow-sm">
          <div className="mb-5 flex items-center gap-2">
            <TrendingUp size={21} className="text-teal-700" />
            <div>
              <h2 className="font-bold text-[#172554]">
                Platform Growth Trends
              </h2>
              <p className="text-xs text-gray-500">
                Daily registrations, jobs, applications and interviews
              </p>
            </div>
          </div>

          {trendData.length === 0 ? (
            <div className="flex h-[300px] items-center justify-center text-sm text-gray-400">
              No trend data available for this date range.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height={320}>
              <LineChart
                data={trendData}
                margin={{ top: 10, right: 15, left: -15, bottom: 5 }}
              >
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis
                  dataKey="date"
                  tick={{ fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  allowDecimals={false}
                  tick={{ fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip />
                <Legend />
                <Line
                  type="monotone"
                  dataKey="users"
                  name="Users"
                  stroke="#0F766E"
                  strokeWidth={3}
                  dot={{ r: 3 }}
                  activeDot={{ r: 6 }}
                />
                <Line
                  type="monotone"
                  dataKey="jobs"
                  name="Jobs"
                  stroke="#3B82F6"
                  strokeWidth={2}
                  dot={{ r: 3 }}
                />
                <Line
                  type="monotone"
                  dataKey="applications"
                  name="Applications"
                  stroke="#F59E0B"
                  strokeWidth={2}
                  dot={{ r: 3 }}
                />
                <Line
                  type="monotone"
                  dataKey="interviews"
                  name="Interviews"
                  stroke="#8B5CF6"
                  strokeWidth={2}
                  dot={{ r: 3 }}
                />
              </LineChart>
            </ResponsiveContainer>
          )}
        </div>

        {/* JOB ANALYTICS */}
        <div className="mb-8">
          <div className="mb-4 flex items-center gap-2">
            <BriefcaseBusiness size={21} className="text-teal-700" />
            <div>
              <h2 className="text-xl font-bold text-[#172554]">
                Job Analytics
              </h2>
              <p className="text-sm text-gray-500">
                Job status and employment type distribution
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-gray-100 bg-white p-5 shadow-sm">
              <h3 className="font-bold text-[#172554]">
                Job Status Distribution
              </h3>
              <p className="mt-1 text-xs text-gray-500">
                Active, closed and other job statuses
              </p>
              {renderBarChart(jobStatusData)}
            </div>

            <div className="rounded-xl border border-gray-100 bg-white p-5 shadow-sm">
              <h3 className="font-bold text-[#172554]">
                Employment Type
              </h3>
              <p className="mt-1 text-xs text-gray-500">
                Distribution by employment category
              </p>
              {renderPieChart(employmentData)}
            </div>
          </div>
        </div>

        {/* APPLICATION ANALYTICS */}
        <div className="mb-8">
          <div className="mb-4 flex items-center gap-2">
            <FileText size={21} className="text-teal-700" />
            <div>
              <h2 className="text-xl font-bold text-[#172554]">
                Application Analytics
              </h2>
              <p className="text-sm text-gray-500">
                Understand the distribution of candidate applications
              </p>
            </div>
          </div>

          <div className="rounded-xl border border-gray-100 bg-white p-5 shadow-sm">
            <h3 className="font-bold text-[#172554]">
              Application Status Distribution
            </h3>
            <p className="mt-1 text-xs text-gray-500">
              Pending, shortlisted, accepted, rejected and other statuses
            </p>
            {renderPieChart(applicationStatusData)}
          </div>
        </div>

        {/* INTERVIEW ANALYTICS */}
        <div className="mb-8">
          <div className="mb-4 flex items-center gap-2">
            <Video size={21} className="text-teal-700" />
            <div>
              <h2 className="text-xl font-bold text-[#172554]">
                Interview Analytics
              </h2>
              <p className="text-sm text-gray-500">
                Interview status, type and difficulty insights
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-gray-100 bg-white p-5 shadow-sm">
              <h3 className="font-bold text-[#172554]">
                Interview Status
              </h3>
              <p className="mt-1 text-xs text-gray-500">
                Completed and ongoing interview sessions
              </p>
              {renderPieChart(interviewStatusData)}
            </div>

            <div className="rounded-xl border border-gray-100 bg-white p-5 shadow-sm">
              <h3 className="font-bold text-[#172554]">
                Interview Type
              </h3>
              <p className="mt-1 text-xs text-gray-500">
                Technical, behavioral and mixed interviews
              </p>
              {renderBarChart(interviewTypeData)}
            </div>

            <div className="rounded-xl border border-gray-100 bg-white p-5 shadow-sm lg:col-span-2">
              <h3 className="font-bold text-[#172554]">
                Interview Difficulty
              </h3>
              <p className="mt-1 text-xs text-gray-500">
                Easy, medium and hard interview sessions
              </p>
              {renderBarChart(interviewDifficultyData)}
            </div>
          </div>
        </div>

        {/* ACCOUNT INSIGHTS */}
        <div className="mb-6 rounded-xl border border-gray-100 bg-white p-5 shadow-sm">
          <div className="mb-4 flex items-center gap-2">
            <BarChart3 size={21} className="text-teal-700" />
            <div>
              <h2 className="font-bold text-[#172554]">
                Platform Activity Insights
              </h2>
              <p className="text-xs text-gray-500">
                Additional account and session statistics
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <div className="rounded-lg bg-blue-50 p-4">
              <p className="text-sm text-blue-700">
                Total Login Sessions
              </p>
              <h3 className="mt-2 text-2xl font-bold text-[#172554]">
                {formatNumber(overview?.total_login_sessions || 0)}
              </h3>
            </div>

            <div className="rounded-lg bg-teal-50 p-4">
              <p className="text-sm text-teal-700">
                Unexpired Sessions
              </p>
              <h3 className="mt-2 text-2xl font-bold text-[#172554]">
                {formatNumber(overview?.unexpired_sessions || 0)}
              </h3>
              <p className="mt-1 text-xs text-teal-700">
                Sessions whose expiry time has not passed
              </p>
            </div>

            <div className="rounded-lg bg-orange-50 p-4">
              <p className="text-sm text-orange-700">
                Inactive Accounts
              </p>
              <h3 className="mt-2 text-2xl font-bold text-[#172554]">
                {formatNumber(overview?.inactive_users || 0)}
              </h3>
            </div>
          </div>
        </div>

        {/* FOOTER */}
        <p className="mt-5 text-xs text-gray-400">
          Analytics are calculated from platform database records.
          Date filters apply to the creation or activity date of each record.
        </p>
      </div>
    </div>
  );
};

export default PlatformAnalytics;
