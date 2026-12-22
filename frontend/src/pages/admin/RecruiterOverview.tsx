
import { useEffect, useState } from "react";
import {
  getRecruiterOverview,
  type RecruiterOverview as RecruiterData,
} from "../../api/admin";
import { useNavigate } from "react-router-dom";

const RecruiterOverview = () => {
  const navigate = useNavigate();

  const [recruiters, setRecruiters] = useState<RecruiterData[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const fetchRecruiters = async () => {
      try {
        setLoading(true);
        setError("");

        const data = await getRecruiterOverview();
        setRecruiters(data);
      } catch (err: any) {
        setError(
          err.response?.data?.detail ||
            err.message ||
            "Failed to load recruiter data."
        );
      } finally {
        setLoading(false);
      }
    };

    fetchRecruiters();
  }, []);

  const totalRecruiters = recruiters.length;

  const activeRecruiters = recruiters.filter(
    (recruiter) => recruiter.is_active
  ).length;

  const inactiveRecruiters = totalRecruiters - activeRecruiters;

  const stats = [
    {
      title: "Total Recruiters",
      value: totalRecruiters,
      icon: "👥",
      color: "bg-blue-50 text-blue-700",
    },
    {
      title: "Active Recruiters",
      value: activeRecruiters,
      icon: "✓",
      color: "bg-green-50 text-green-700",
    },
    {
      title: "Inactive Recruiters",
      value: inactiveRecruiters,
      icon: "⏸",
      color: "bg-orange-50 text-orange-700",
    },
  ];

  const formatDate = (date: string | null | undefined) => {
    if (!date) return "Not available";

    const parsedDate = new Date(date);

    if (Number.isNaN(parsedDate.getTime())) {
      return "Not available";
    }

    return parsedDate.toLocaleDateString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    });
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center">
        <div className="text-center">
          <div className="h-10 w-10 animate-spin rounded-full border-4 border-teal-600 border-t-transparent mx-auto" />
          <p className="mt-4 text-slate-600">
            Loading recruiter overview...
          </p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen bg-slate-50 p-6">
        <div className="max-w-5xl mx-auto rounded-xl border border-red-200 bg-red-50 p-5">
          <h2 className="font-semibold text-red-700">
            Unable to load recruiter data
          </h2>

          <p className="mt-2 text-sm text-red-600">{error}</p>

          <button
            onClick={() => window.location.reload()}
            className="mt-4 rounded-lg bg-red-600 px-4 py-2 text-sm text-white hover:bg-red-700"
          >
            Try Again
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 p-4 sm:p-6 lg:p-8">
      <div className="mx-auto max-w-7xl">
        {/* Header */}
        <div className="mb-8">
          <button
            onClick={() => navigate("/admin")}
            className="mb-5 inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 shadow-sm transition hover:bg-slate-100"
          >
            ← Back to Dashboard
          </button>

          <p className="text-sm font-medium text-teal-700">
            ADMIN / RECRUITERS
          </p>

          <h1 className="mt-2 text-2xl font-bold text-slate-800 sm:text-3xl">
            Recruiter Overview
          </h1>

          <p className="mt-2 text-sm text-slate-500">
            Monitor recruiter accounts and their registration details.
          </p>
        </div>

        {/* Statistics */}
        <div className="mb-8 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {stats.map((stat) => (
            <div
              key={stat.title}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
            >
              <div className="flex items-center justify-between">
                <p className="text-sm font-medium text-slate-500">
                  {stat.title}
                </p>

                <span
                  className={`flex h-10 w-10 items-center justify-center rounded-lg text-lg ${stat.color}`}
                >
                  {stat.icon}
                </span>
              </div>

              <p className="mt-4 text-3xl font-bold text-slate-800">
                {stat.value}
              </p>
            </div>
          ))}
        </div>

        {/* Recruiter List */}
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          <div className="border-b border-slate-200 px-5 py-5">
            <h2 className="text-lg font-semibold text-slate-800">
              Registered Recruiters
            </h2>

            <p className="mt-1 text-sm text-slate-500">
              Recruiter account details and current account status.
            </p>
          </div>

          {recruiters.length === 0 ? (
            <div className="p-12 text-center">
              <p className="text-slate-600">
                No recruiters found on the platform.
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[650px] text-left">
                <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-5 py-4">Recruiter</th>
                    <th className="px-5 py-4">Account Status</th>
                    <th className="px-5 py-4">Registration Date</th>
                  </tr>
                </thead>

                <tbody className="divide-y divide-slate-100">
                  {recruiters.map((recruiter) => (
                    <tr
                      key={recruiter.recruiter_id}
                      className="transition hover:bg-slate-50"
                    >
                      <td className="px-5 py-4">
                        <p className="font-semibold text-slate-800">
                          {recruiter.full_name}
                        </p>

                        <p className="mt-1 text-xs text-slate-500">
                          {recruiter.email}
                        </p>
                      </td>

                      <td className="px-5 py-4">
                        <span
                          className={`rounded-full px-3 py-1 text-xs font-medium ${
                            recruiter.is_active
                              ? "bg-green-100 text-green-700"
                              : "bg-red-100 text-red-700"
                          }`}
                        >
                          {recruiter.is_active ? "Active" : "Inactive"}
                        </span>
                      </td>

                      <td className="px-5 py-4 text-sm text-slate-600">
                        {formatDate(recruiter.created_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <p className="mt-4 text-xs text-slate-400">
          Recruiter details are fetched from the platform database.
        </p>
      </div>
    </div>
  );
};

export default RecruiterOverview;
