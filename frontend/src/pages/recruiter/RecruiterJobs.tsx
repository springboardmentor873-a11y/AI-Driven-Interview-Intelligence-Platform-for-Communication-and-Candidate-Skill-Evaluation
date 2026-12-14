
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowLeft,
  BriefcaseBusiness,
  Plus,
  MapPin,
  Calendar,
  Search,
  Loader2,
  AlertCircle,
  RefreshCw,
  XCircle,
  Trash2,
  BrainCircuit,
} from "lucide-react";

import {
  getMyJobs,
  updateJob,
  deleteJob,
  type Job,
} from "../../api/jobs";

function RecruiterJobs() {
  const navigate = useNavigate();

  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [updatingId, setUpdatingId] = useState<number | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  const fetchJobs = async () => {
    try {
      setLoading(true);
      setError("");

      const data = await getMyJobs();
      setJobs(data);
    } catch (err) {
      console.error("Unable to fetch jobs:", err);
      setError("Unable to load your job postings. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchJobs();
  }, []);

  const activeJobs = jobs.filter(
    (job) => job.status === "active"
  ).length;

  const closedJobs = jobs.filter(
    (job) => job.status === "closed"
  ).length;

  const filteredJobs = jobs.filter((job) => {
    const query = search.trim().toLowerCase();

    const matchesSearch =
      job.title.toLowerCase().includes(query) ||
      job.location.toLowerCase().includes(query) ||
      job.employment_type.toLowerCase().includes(query);

    const matchesStatus =
      statusFilter === "all" || job.status === statusFilter;

    return matchesSearch && matchesStatus;
  });

  const handleStatusChange = async (job: Job) => {
    const newStatus = job.status === "active" ? "closed" : "active";

    try {
      setUpdatingId(job.id);

      const updatedJob = await updateJob(job.id, {
        status: newStatus,
      });

      setJobs((previousJobs) =>
        previousJobs.map((item) =>
          item.id === job.id ? updatedJob : item
        )
      );
    } catch (err) {
      console.error("Unable to update job status:", err);
      alert("Unable to update job status. Please try again.");
    } finally {
      setUpdatingId(null);
    }
  };

  const handleDeleteJob = async (job: Job) => {
    const confirmed = window.confirm(
      `Are you sure you want to delete "${job.title}"? This action cannot be undone.`
    );

    if (!confirmed) return;

    try {
      setDeletingId(job.id);

      await deleteJob(job.id);

      setJobs((previousJobs) =>
        previousJobs.filter((item) => item.id !== job.id)
      );
    } catch (err) {
      console.error("Unable to delete job:", err);
      alert("Unable to delete this job. Please try again.");
    } finally {
      setDeletingId(null);
    }
  };

  const formatSalary = (job: Job) => {
    if (job.salary_min == null && job.salary_max == null) {
      return "Not specified";
    }

    const formatAmount = (amount: number) =>
      `₹${amount.toLocaleString("en-IN")}`;

    if (job.salary_min != null && job.salary_max != null) {
      return `${formatAmount(job.salary_min)} - ${formatAmount(job.salary_max)}`;
    }

    if (job.salary_min != null) {
      return `From ${formatAmount(job.salary_min)}`;
    }

    return `Up to ${formatAmount(job.salary_max!)}`;
  };

  const handleLogout = () => {
    localStorage.removeItem("access_token");
    navigate("/login", { replace: true });
  };

  return (
    <div className="min-h-screen bg-[#F8FAFC]">
      {/* Header */}
      <header className="bg-[#172554] text-white px-5 sm:px-8 py-5">
        <div className="max-w-7xl mx-auto flex justify-between items-center gap-4">
          <div className="flex items-center gap-3">
            <BrainCircuit size={30} className="text-teal-400" />
            <h1 className="text-xl font-bold">
              SmartHire <span className="text-teal-400">AI</span>
            </h1>
          </div>

          <button
            onClick={handleLogout}
            className="text-sm text-gray-200 hover:text-white"
          >
            Logout
          </button>
        </div>
      </header>

      <main className="max-w-7xl mx-auto p-4 sm:p-8">
        <Link
          to="/recruiter/dashboard"
          className="inline-flex items-center gap-2 text-sm text-teal-700 hover:text-teal-900 font-medium mb-6"
        >
          <ArrowLeft size={17} />
          Back to Dashboard
        </Link>

        {/* Page Heading */}
        <div className="flex flex-col sm:flex-row sm:justify-between sm:items-center gap-4 mb-8">
          <div>
            <h2 className="text-2xl font-bold text-[#172554]">
              My Jobs
            </h2>
            <p className="text-gray-500 mt-2">
              Manage and monitor your job postings.
            </p>
          </div>

          <button
            onClick={() => navigate("/recruiter/jobs/post")}
            className="bg-[#0F766E] hover:bg-[#115E59] text-white px-5 py-3 rounded-lg flex items-center justify-center gap-2 font-semibold transition"
          >
            <Plus size={19} />
            Post a Job
          </button>
        </div>

        {/* Statistics */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-5 mb-8">
          <div className="bg-white rounded-xl border border-gray-100 shadow-sm p-5">
            <p className="text-sm text-gray-500">Total Jobs</p>
            <h3 className="text-3xl font-bold text-[#172554] mt-2">
              {loading ? "..." : jobs.length}
            </h3>
          </div>

          <div className="bg-white rounded-xl border border-gray-100 shadow-sm p-5">
            <p className="text-sm text-gray-500">Active Jobs</p>
            <h3 className="text-3xl font-bold text-green-600 mt-2">
              {loading ? "..." : activeJobs}
            </h3>
          </div>

          <div className="bg-white rounded-xl border border-gray-100 shadow-sm p-5">
            <p className="text-sm text-gray-500">Closed Jobs</p>
            <h3 className="text-3xl font-bold text-gray-600 mt-2">
              {loading ? "..." : closedJobs}
            </h3>
          </div>
        </div>

        {/* Job List */}
        <section className="bg-white rounded-xl border border-gray-100 shadow-sm p-5 sm:p-6">
          <div className="flex flex-col lg:flex-row lg:justify-between lg:items-center gap-4 mb-6">
            <div>
              <h3 className="text-lg font-bold text-[#172554]">
                Your Job Postings
              </h3>
              <p className="text-sm text-gray-500 mt-1">
                View and manage all your posted jobs.
              </p>
            </div>

            <div className="flex flex-col sm:flex-row gap-3">
              <div className="relative">
                <Search
                  size={18}
                  className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400"
                />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search jobs..."
                  className="w-full sm:w-64 border border-gray-200 rounded-lg pl-10 pr-4 py-2.5 text-sm outline-none focus:ring-2 focus:ring-teal-500"
                />
              </div>

              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="border border-gray-200 rounded-lg px-4 py-2.5 text-sm outline-none focus:ring-2 focus:ring-teal-500"
              >
                <option value="all">All Jobs</option>
                <option value="active">Active Jobs</option>
                <option value="closed">Closed Jobs</option>
              </select>
            </div>
          </div>

          {loading ? (
            <div className="py-16 flex justify-center items-center gap-3 text-gray-500">
              <Loader2 className="animate-spin" size={22} />
              Loading your job postings...
            </div>
          ) : error ? (
            <div className="bg-red-50 text-red-600 rounded-lg p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <AlertCircle size={20} />
                {error}
              </div>

              <button
                onClick={fetchJobs}
                className="font-semibold flex items-center gap-2"
              >
                <RefreshCw size={16} />
                Retry
              </button>
            </div>
          ) : filteredJobs.length === 0 ? (
            <div className="bg-[#F0FDFA] rounded-lg p-10 text-center">
              <BriefcaseBusiness
                size={40}
                className="text-teal-700 mx-auto"
              />

              <h3 className="font-semibold text-[#172554] mt-3">
                {jobs.length === 0
                  ? "No Job Postings Yet"
                  : "No Matching Jobs"}
              </h3>

              <p className="text-sm text-gray-500 mt-2">
                {jobs.length === 0
                  ? "Create your first job posting to get started."
                  : "Try changing your search or status filter."}
              </p>

              {jobs.length === 0 && (
                <button
                  onClick={() => navigate("/recruiter/jobs/post")}
                  className="mt-5 bg-[#0F766E] hover:bg-[#115E59] text-white px-5 py-2.5 rounded-lg text-sm font-semibold"
                >
                  Post a Job
                </button>
              )}
            </div>
          ) : (
            <div className="space-y-4">
              <p className="text-sm text-gray-500">
                Showing {filteredJobs.length} of {jobs.length} job(s)
              </p>

              {filteredJobs.map((job) => (
                <div
                  key={job.id}
                  className="border border-gray-100 rounded-xl p-5 hover:border-teal-200 transition"
                >
                  <div className="flex flex-col lg:flex-row lg:justify-between gap-5">
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-3">
                        <h4 className="text-lg font-semibold text-[#172554]">
                          {job.title}
                        </h4>

                        <span
                          className={`px-3 py-1 rounded-full text-xs font-semibold ${
                            job.status === "active"
                              ? "bg-green-100 text-green-700"
                              : "bg-gray-100 text-gray-600"
                          }`}
                        >
                          {job.status === "active" ? "Active" : "Closed"}
                        </span>
                      </div>

                      <div className="flex flex-wrap gap-x-5 gap-y-2 text-sm text-gray-500 mt-3">
                        <span className="flex items-center gap-1.5">
                          <MapPin size={15} />
                          {job.location}
                        </span>

                        <span className="flex items-center gap-1.5">
                          <BriefcaseBusiness size={15} />
                          {job.employment_type}
                        </span>

                        <span className="flex items-center gap-1.5">
                          <Calendar size={15} />
                          {new Date(job.posted_at).toLocaleDateString()}
                        </span>
                      </div>

                      <p className="text-sm text-gray-600 mt-4 line-clamp-3">
                        {job.description}
                      </p>

                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mt-4 text-sm">
                        <p className="text-gray-600">
                          <span className="font-semibold text-gray-700">
                            Experience:
                          </span>{" "}
                          {job.experience_required || "Not specified"}
                        </p>

                        <p className="text-gray-600">
                          <span className="font-semibold text-gray-700">
                            Salary:
                          </span>{" "}
                          {formatSalary(job)}
                        </p>
                      </div>

                      {job.skills_required && (
                        <p className="text-sm text-gray-600 mt-3">
                          <span className="font-semibold text-gray-700">
                            Required Skills:
                          </span>{" "}
                          {job.skills_required}
                        </p>
                      )}
                    </div>

                    <div className="flex flex-row lg:flex-col gap-2 lg:w-40 shrink-0">
                      <button
                        onClick={() => handleStatusChange(job)}
                        disabled={updatingId === job.id || deletingId === job.id}
                        className="flex-1 lg:w-full flex justify-center items-center gap-2 px-3 py-2.5 rounded-lg border border-teal-200 text-teal-700 hover:bg-teal-50 text-sm font-medium disabled:opacity-50"
                      >
                        {updatingId === job.id ? (
                          <Loader2 size={16} className="animate-spin" />
                        ) : (
                          <XCircle size={16} />
                        )}
                        {job.status === "active" ? "Close Job" : "Reopen Job"}
                      </button>

                      <button
                        onClick={() => handleDeleteJob(job)}
                        disabled={deletingId === job.id || updatingId === job.id}
                        className="flex-1 lg:w-full flex justify-center items-center gap-2 px-3 py-2.5 rounded-lg border border-red-200 text-red-600 hover:bg-red-50 text-sm font-medium disabled:opacity-50"
                      >
                        {deletingId === job.id ? (
                          <Loader2 size={16} className="animate-spin" />
                        ) : (
                          <Trash2 size={16} />
                        )}
                        Delete
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </main>
    </div>
  );
}

export default RecruiterJobs;
