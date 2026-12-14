
import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Search,
  RefreshCw,
  ArrowLeft,
  Loader2,
  Activity,
  LogIn,
  BriefcaseBusiness,
  FileText,
  Users,
  RotateCcw,
} from "lucide-react";

import {
  getActivityOverview,
  getRecentActivities,
  type ActivityOverview,
  type RecentActivity,
  type ActivityType,
} from "../../api/admin";

type ActivityFilter = "all" | ActivityType;
type RoleFilter = "all" | "candidate" | "recruiter" | "admin";

const ITEMS_PER_PAGE = 10;

const PlatformActivity = () => {
  const navigate = useNavigate();

  const [overview, setOverview] = useState<ActivityOverview | null>(null);
  const [activities, setActivities] = useState<RecentActivity[]>([]);

  const [search, setSearch] = useState("");
  const [activityFilter, setActivityFilter] =
    useState<ActivityFilter>("all");
  const [roleFilter, setRoleFilter] = useState<RoleFilter>("all");

  const [currentPage, setCurrentPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Fetch overview and activity records
  const fetchActivity = useCallback(async () => {
    try {
      setLoading(true);
      setError("");

      const [overviewData, activityData] = await Promise.all([
        getActivityOverview(),
        getRecentActivities(200, 0),
      ]);

      setOverview(overviewData);
      setActivities(activityData.activities);
      setCurrentPage(1);
    } catch (err: unknown) {
      console.error("Unable to load platform activity:", err);

      setError(
        err instanceof Error
          ? err.message
          : "Failed to load platform activity."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchActivity();
  }, [fetchActivity]);

  // Search and filter activities instantly
  const filteredActivities = useMemo(() => {
    const keyword = search.trim().toLowerCase();

    return activities.filter((activity) => {
      const matchesSearch =
        !keyword ||
        activity.full_name.toLowerCase().includes(keyword) ||
        activity.email.toLowerCase().includes(keyword) ||
        activity.details.toLowerCase().includes(keyword) ||
        activity.activity_type.toLowerCase().includes(keyword) ||
        activity.role.toLowerCase().includes(keyword) ||
        activity.status.toLowerCase().includes(keyword);

      const matchesActivity =
        activityFilter === "all" ||
        activity.activity_type === activityFilter;

      const matchesRole =
        roleFilter === "all" ||
        activity.role === roleFilter;

      return matchesSearch && matchesActivity && matchesRole;
    });
  }, [activities, search, activityFilter, roleFilter]);

  // Pagination
  const totalPages = Math.ceil(
    filteredActivities.length / ITEMS_PER_PAGE
  );

  const startIndex = (currentPage - 1) * ITEMS_PER_PAGE;
  const endIndex = startIndex + ITEMS_PER_PAGE;

  const currentActivities = filteredActivities.slice(
    startIndex,
    endIndex
  );

  // Reset pagination when search or filters change
  const handleSearchChange = (value: string) => {
    setSearch(value);
    setCurrentPage(1);
  };

  const handleActivityChange = (value: ActivityFilter) => {
    setActivityFilter(value);
    setCurrentPage(1);
  };

  const handleRoleChange = (value: RoleFilter) => {
    setRoleFilter(value);
    setCurrentPage(1);
  };

  const handleReset = () => {
    setSearch("");
    setActivityFilter("all");
    setRoleFilter("all");
    setCurrentPage(1);
  };

  const formatDateTime = (date: string | null) => {
    if (!date) return "Not available";

    const parsedDate = new Date(date);

    if (Number.isNaN(parsedDate.getTime())) {
      return "Not available";
    }

    return parsedDate.toLocaleString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      hour12: true,
    });
  };

  const getActivityStyle = (type: ActivityType) => {
    switch (type) {
      case "Login":
        return "bg-blue-50 text-blue-700";
      case "Interview":
        return "bg-purple-50 text-purple-700";
      case "Job Posted":
        return "bg-teal-50 text-teal-700";
      case "Application":
        return "bg-orange-50 text-orange-700";
      default:
        return "bg-slate-100 text-slate-700";
    }
  };

  const getStatusStyle = (status: string) => {
    const normalizedStatus = status.toLowerCase();

    if (
      ["successful", "completed", "active", "accepted", "shortlisted"].includes(
        normalizedStatus
      )
    ) {
      return "bg-green-50 text-green-700";
    }

    if (["in_progress", "pending"].includes(normalizedStatus)) {
      return "bg-yellow-50 text-yellow-700";
    }

    if (
      ["closed", "rejected", "expired", "cancelled"].includes(
        normalizedStatus
      )
    ) {
      return "bg-red-50 text-red-700";
    }

    return "bg-slate-100 text-slate-700";
  };

  const stats = [
    {
      title: "Login Sessions",
      value: overview?.total_login_sessions ?? "--",
      icon: <LogIn size={23} />,
      color: "bg-blue-50 text-blue-700",
    },
    {
      title: "Total Interviews",
      value: overview?.total_interviews ?? "--",
      icon: <Activity size={23} />,
      color: "bg-purple-50 text-purple-700",
    },
    {
      title: "Jobs Posted",
      value: overview?.total_jobs ?? "--",
      icon: <BriefcaseBusiness size={23} />,
      color: "bg-teal-50 text-teal-700",
    },
    {
      title: "Applications",
      value: overview?.total_applications ?? "--",
      icon: <FileText size={23} />,
      color: "bg-orange-50 text-orange-700",
    },
  ];

  if (loading) {
    return (
      <div className="min-h-screen bg-[#F8FAFC] flex items-center justify-center">
        <div className="text-center">
          <Loader2
            size={36}
            className="mx-auto animate-spin text-teal-700"
          />
          <p className="mt-4 text-gray-500">
            Loading platform activity...
          </p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen bg-[#F8FAFC] p-4 sm:p-8">
        <div className="mx-auto max-w-5xl rounded-xl border border-red-200 bg-white p-6 shadow-sm">
          <h2 className="font-semibold text-red-700">
            Unable to load platform activity
          </h2>

          <p className="mt-2 text-sm text-gray-600">{error}</p>

          <button
            onClick={fetchActivity}
            className="mt-5 flex items-center gap-2 rounded-lg bg-[#0F766E] px-5 py-2.5 text-sm font-medium text-white hover:bg-teal-800"
          >
            <RefreshCw size={16} />
            Try Again
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#F8FAFC] p-4 sm:p-6 md:p-8">
      <div className="mx-auto max-w-7xl">

        {/* Header */}
        <div className="mb-8">
          <button
            onClick={() => navigate("/admin")}
            className="mb-4 flex items-center gap-2 text-sm text-gray-500 transition hover:text-teal-700"
          >
            <ArrowLeft size={17} />
            Back to Dashboard
          </button>

          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="text-sm font-medium text-teal-700">
                ADMIN / PLATFORM ACTIVITY
              </p>

              <h1 className="mt-2 text-2xl font-bold text-[#172554] sm:text-3xl">
                Platform Activity
              </h1>

              <p className="mt-2 text-sm text-gray-500">
                Monitor login sessions, interviews, jobs and applications.
              </p>
            </div>

            <button
              onClick={fetchActivity}
              disabled={loading}
              className="flex items-center justify-center gap-2 rounded-lg bg-[#0F766E] px-4 py-2.5 text-sm font-medium text-white transition hover:bg-teal-800 disabled:opacity-60"
            >
              <RefreshCw size={17} />
              Refresh Activity
            </button>
          </div>
        </div>

        {/* Statistics Cards */}
        <div className="mb-8 grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-4">
          {stats.map((stat) => (
            <div
              key={stat.title}
              className="rounded-xl border border-gray-100 bg-white p-5 shadow-sm"
            >
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm text-gray-500">{stat.title}</p>
                  <h2 className="mt-2 text-3xl font-bold text-[#172554]">
                    {stat.value}
                  </h2>
                </div>

                <div className={`rounded-xl p-3 ${stat.color}`}>
                  {stat.icon}
                </div>
              </div>
            </div>
          ))}
        </div>

        {/* Search and Filters */}
        <div className="mb-6 rounded-xl border border-gray-100 bg-white p-5 shadow-sm">
          <div className="mb-4">
            <h2 className="text-lg font-bold text-[#172554]">
              Search & Filters
            </h2>
            <p className="mt-1 text-sm text-gray-500">
              Search and filter platform activities instantly.
            </p>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">

            {/* Search */}
            <div className="xl:col-span-2">
              <label className="mb-2 block text-sm font-medium text-gray-700">
                Search Activities
              </label>

              <div className="relative">
                <Search
                  size={19}
                  className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400"
                />

                <input
                  type="text"
                  value={search}
                  onChange={(e) => handleSearchChange(e.target.value)}
                  placeholder="Search by name, email or activity..."
                  className="w-full rounded-lg border border-gray-200 py-3 pl-10 pr-4 text-sm outline-none transition focus:border-teal-600 focus:ring-2 focus:ring-teal-100"
                />
              </div>
            </div>

            {/* Activity Type */}
            <div>
              <label className="mb-2 block text-sm font-medium text-gray-700">
                Activity Type
              </label>

              <select
                value={activityFilter}
                onChange={(e) =>
                  handleActivityChange(e.target.value as ActivityFilter)
                }
                className="w-full rounded-lg border border-gray-200 bg-white px-3 py-3 text-sm outline-none transition focus:border-teal-600 focus:ring-2 focus:ring-teal-100"
              >
                <option value="all">All Activities</option>
                <option value="Login">Login</option>
                <option value="Interview">Interview</option>
                <option value="Job Posted">Job Posted</option>
                <option value="Application">Application</option>
              </select>
            </div>

            {/* User Role */}
            <div>
              <label className="mb-2 block text-sm font-medium text-gray-700">
                User Role
              </label>

              <select
                value={roleFilter}
                onChange={(e) =>
                  handleRoleChange(e.target.value as RoleFilter)
                }
                className="w-full rounded-lg border border-gray-200 bg-white px-3 py-3 text-sm outline-none transition focus:border-teal-600 focus:ring-2 focus:ring-teal-100"
              >
                <option value="all">All Roles</option>
                <option value="candidate">Candidate</option>
                <option value="recruiter">Recruiter</option>
                <option value="admin">Admin</option>
              </select>
            </div>
          </div>

          <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-gray-500">
              Showing results based on your selected search and filters.
            </p>

            <button
              onClick={handleReset}
              disabled={
                !search && activityFilter === "all" && roleFilter === "all"
              }
              className="flex items-center gap-2 rounded-lg border border-gray-200 px-4 py-2 text-sm font-medium text-gray-600 transition hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <RotateCcw size={15} />
              Reset Filters
            </button>
          </div>
        </div>

        {/* Activity Table */}
        <div className="overflow-hidden rounded-xl border border-gray-100 bg-white shadow-sm">

          <div className="flex flex-col justify-between gap-2 border-b border-gray-100 p-5 sm:flex-row sm:items-center">
            <div>
              <h2 className="text-lg font-bold text-[#172554]">
                Recent Platform Activities
              </h2>

              <p className="mt-1 text-sm text-gray-500">
                All recorded activities across the platform.
              </p>
            </div>

            <span className="text-sm font-medium text-gray-500">
              {filteredActivities.length} records found
            </span>
          </div>

          {filteredActivities.length === 0 ? (
            <div className="py-16 text-center">
              <Users size={38} className="mx-auto mb-3 text-gray-300" />

              <h3 className="font-semibold text-gray-700">
                No activities found
              </h3>

              <p className="mt-2 text-sm text-gray-500">
                Try changing your search or filters.
              </p>

              <button
                onClick={handleReset}
                className="mt-4 text-sm font-medium text-teal-700 hover:text-teal-800"
              >
                Reset Search & Filters
              </button>
            </div>
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[1050px] text-left">
                  <thead className="bg-gray-50 text-xs uppercase tracking-wide text-gray-500">
                    <tr>
                      <th className="px-5 py-4">User</th>
                      <th className="px-5 py-4">Role</th>
                      <th className="px-5 py-4">Activity Type</th>
                      <th className="px-5 py-4">Details</th>
                      <th className="px-5 py-4">Status</th>
                      <th className="px-5 py-4">Date & Time</th>
                    </tr>
                  </thead>

                  <tbody className="divide-y divide-gray-100">
                    {currentActivities.map((activity) => (
                      <tr
                        key={activity.activity_id}
                        className="transition hover:bg-gray-50"
                      >
                        <td className="px-5 py-4">
                          <div className="min-w-[200px]">
                            <p className="font-semibold text-[#172554]">
                              {activity.full_name}
                            </p>
                            <p className="mt-1 text-xs text-gray-500">
                              {activity.email}
                            </p>
                          </div>
                        </td>

                        <td className="px-5 py-4">
                          <span className="rounded-full bg-blue-50 px-3 py-1.5 text-xs font-semibold capitalize text-blue-700">
                            {activity.role}
                          </span>
                        </td>

                        <td className="px-5 py-4">
                          <span
                            className={`whitespace-nowrap rounded-full px-3 py-1.5 text-xs font-semibold ${getActivityStyle(activity.activity_type)}`}
                          >
                            {activity.activity_type}
                          </span>
                        </td>

                        <td className="max-w-xs px-5 py-4 text-sm text-gray-600">
                          {activity.details}
                        </td>

                        <td className="px-5 py-4">
                          <span
                            className={`whitespace-nowrap rounded-full px-3 py-1.5 text-xs font-semibold capitalize ${getStatusStyle(activity.status)}`}
                          >
                            {activity.status.replace(/_/g, " ")}
                          </span>
                        </td>

                        <td className="whitespace-nowrap px-5 py-4 text-sm text-gray-600">
                          {formatDateTime(activity.activity_time)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Pagination */}
              <div className="flex flex-col items-center justify-between gap-4 border-t border-gray-100 px-5 py-4 sm:flex-row">
                <p className="text-sm text-gray-500">
                  Showing{" "}
                  <span className="font-semibold text-gray-700">
                    {startIndex + 1}
                  </span>
                  {" "}to{" "}
                  <span className="font-semibold text-gray-700">
                    {Math.min(endIndex, filteredActivities.length)}
                  </span>
                  {" "}of{" "}
                  <span className="font-semibold text-gray-700">
                    {filteredActivities.length}
                  </span>
                  {" "}activities
                </p>

                <div className="flex flex-wrap items-center justify-center gap-2">
                  <button
                    onClick={() =>
                      setCurrentPage((prev) => Math.max(prev - 1, 1))
                    }
                    disabled={currentPage === 1}
                    className="rounded-lg border border-gray-200 px-3 py-2 text-sm text-gray-600 transition hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    Previous
                  </button>

                  {Array.from(
                    { length: totalPages },
                    (_, index) => index + 1
                  ).map((page) => (
                    <button
                      key={page}
                      onClick={() => setCurrentPage(page)}
                      className={`h-9 w-9 rounded-lg text-sm font-medium transition ${
                        currentPage === page
                          ? "bg-[#0F766E] text-white"
                          : "border border-gray-200 text-gray-600 hover:bg-gray-50"
                      }`}
                    >
                      {page}
                    </button>
                  ))}

                  <button
                    onClick={() =>
                      setCurrentPage((prev) =>
                        Math.min(prev + 1, totalPages)
                      )
                    }
                    disabled={currentPage === totalPages}
                    className="rounded-lg border border-gray-200 px-3 py-2 text-sm text-gray-600 transition hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    Next
                  </button>
                </div>
              </div>
            </>
          )}
        </div>

        <p className="mt-4 text-xs text-gray-400">
          Activity records are retrieved from the platform database.
          Only recorded events are displayed.
        </p>
      </div>
    </div>
  );
};

export default PlatformActivity;
