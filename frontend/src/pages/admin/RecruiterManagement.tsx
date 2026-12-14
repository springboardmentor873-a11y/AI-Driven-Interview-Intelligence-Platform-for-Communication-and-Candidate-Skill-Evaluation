
import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Search,
  Users,
  UserCheck,
  UserX,
  RefreshCw,
  Eye,
  Power,
  X,
  ArrowLeft,
  Loader2,
} from "lucide-react";
import { useNavigate } from "react-router-dom";

import {
  searchUsers,
  updateUserStatus,
  type AdminUser,
} from "../../api/admin";

function RecruiterManagement() {
  const navigate = useNavigate();

  const [recruiters, setRecruiters] = useState<AdminUser[]>([]);
  const [allRecruiters, setAllRecruiters] = useState<AdminUser[]>([]);

  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("all");

  const [loading, setLoading] = useState(true);
  const [updatingId, setUpdatingId] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [selectedRecruiter, setSelectedRecruiter] =
    useState<AdminUser | null>(null);

  const [currentPage, setCurrentPage] = useState(1);
  const recruitersPerPage = 10;

  const totalPages = Math.ceil(recruiters.length / recruitersPerPage);
  const startIndex = (currentPage - 1) * recruitersPerPage;
  const endIndex = startIndex + recruitersPerPage;

  const currentRecruiters = recruiters.slice(startIndex, endIndex);

  const activeRecruiters = allRecruiters.filter(
    (recruiter) => recruiter.is_active
  ).length;

  const inactiveRecruiters = allRecruiters.length - activeRecruiters;

  // Load all recruiters
  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      setError("");

      const data = await searchUsers(undefined, "recruiter");

      setAllRecruiters(data);
      setRecruiters(data);
      setCurrentPage(1);
    } catch (err) {
      console.error("Unable to load recruiters:", err);
      setError(
        err instanceof Error ? err.message : "Unable to load recruiters."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // Search and filter recruiters
  const handleSearch = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    try {
      setLoading(true);
      setError("");

      const activeFilter =
        status === "active"
          ? true
          : status === "inactive"
            ? false
            : undefined;

      const data = await searchUsers(
        search.trim() || undefined,
        "recruiter",
        activeFilter
      );

      setRecruiters(data);
      setCurrentPage(1);
    } catch (err) {
      console.error("Unable to search recruiters:", err);
      setError(
        err instanceof Error ? err.message : "Unable to search recruiters."
      );
    } finally {
      setLoading(false);
    }
  };

  // Activate or deactivate recruiter
  const handleStatusChange = async (recruiter: AdminUser) => {
    const action = recruiter.is_active ? "deactivate" : "activate";

    const confirmed = window.confirm(
      `Are you sure you want to ${action} ${recruiter.full_name}'s account?`
    );

    if (!confirmed) return;

    try {
      setUpdatingId(recruiter.id);
      setError("");

      await updateUserStatus(recruiter.id, !recruiter.is_active);

      const updatedRecruiters = await searchUsers(
        undefined,
        "recruiter"
      );

      setAllRecruiters(updatedRecruiters);

      const activeFilter =
        status === "active"
          ? true
          : status === "inactive"
            ? false
            : undefined;

      const filteredRecruiters = await searchUsers(
        search.trim() || undefined,
        "recruiter",
        activeFilter
      );

      setRecruiters(filteredRecruiters);

      if (
        selectedRecruiter?.id === recruiter.id
      ) {
        setSelectedRecruiter({
          ...recruiter,
          is_active: !recruiter.is_active,
        });
      }
    } catch (err) {
      console.error("Unable to update recruiter status:", err);
      setError(
        err instanceof Error
          ? err.message
          : "Unable to update recruiter status."
      );
    } finally {
      setUpdatingId(null);
    }
  };

  // Reset filters
  const handleReset = async () => {
    setSearch("");
    setStatus("all");
    await loadData();
  };

  const formatDate = (date: string) => {
    return new Date(date).toLocaleDateString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    });
  };

  return (
    <div className="min-h-screen bg-[#F8FAFC] p-4 sm:p-6 md:p-8">

      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-8">
        <div>
          <button
            onClick={() => navigate(-1)}
            className="flex items-center gap-2 text-sm text-gray-500 hover:text-teal-700 mb-3"
          >
            <ArrowLeft size={17} />
            Back
          </button>

          <h1 className="text-2xl sm:text-3xl font-bold text-[#172554]">
            Recruiter Management
          </h1>

          <p className="text-gray-500 mt-2">
            View, search and manage registered recruiters.
          </p>
        </div>

        <button
          onClick={loadData}
          disabled={loading}
          className="flex items-center justify-center gap-2 bg-[#0F766E] text-white px-4 py-2.5 rounded-lg hover:bg-teal-800 transition disabled:opacity-60"
        >
          <RefreshCw size={17} />
          Refresh
        </button>
      </div>

      {/* Statistics */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-5 mb-8">

        <div className="bg-white p-5 rounded-xl border border-gray-100 shadow-sm">
          <div className="flex justify-between items-center">
            <div>
              <p className="text-sm text-gray-500">Total Recruiters</p>
              <h2 className="text-3xl font-bold text-[#172554] mt-2">
                {allRecruiters.length}
              </h2>
            </div>
            <div className="bg-teal-50 text-teal-700 p-3 rounded-xl">
              <Users size={25} />
            </div>
          </div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-gray-100 shadow-sm">
          <div className="flex justify-between items-center">
            <div>
              <p className="text-sm text-gray-500">Active Recruiters</p>
              <h2 className="text-3xl font-bold text-green-700 mt-2">
                {activeRecruiters}
              </h2>
            </div>
            <div className="bg-green-50 text-green-700 p-3 rounded-xl">
              <UserCheck size={25} />
            </div>
          </div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-gray-100 shadow-sm">
          <div className="flex justify-between items-center">
            <div>
              <p className="text-sm text-gray-500">Inactive Recruiters</p>
              <h2 className="text-3xl font-bold text-red-600 mt-2">
                {inactiveRecruiters}
              </h2>
            </div>
            <div className="bg-red-50 text-red-700 p-3 rounded-xl">
              <UserX size={25} />
            </div>
          </div>
        </div>

      </div>

      {/* Error */}
      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 p-4 rounded-lg mb-6">
          {error}
        </div>
      )}

      {/* Search and Filter */}
      <div className="bg-white rounded-xl border border-gray-100 shadow-sm p-5 mb-6">
        <form
          onSubmit={handleSearch}
          className="grid grid-cols-1 md:grid-cols-2 gap-4"
        >
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Search Recruiters
            </label>

            <div className="relative">
              <Search
                size={19}
                className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400"
              />

              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search by name or email..."
                className="w-full border border-gray-200 rounded-lg pl-10 pr-4 py-3 outline-none focus:ring-2 focus:ring-teal-600"
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Account Status
            </label>

            <select
              value={status}
              onChange={(e) => setStatus(e.target.value)}
              className="w-full border border-gray-200 rounded-lg px-3 py-3 outline-none focus:ring-2 focus:ring-teal-600 bg-white"
            >
              <option value="all">All Recruiters</option>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
            </select>
          </div>

          <div className="md:col-span-2 flex flex-wrap gap-3">
            <button
              type="submit"
              disabled={loading}
              className="flex items-center justify-center gap-2 bg-[#0F766E] text-white px-6 py-2.5 rounded-lg hover:bg-teal-800 transition disabled:opacity-60"
            >
              <Search size={17} />
              Apply Filters
            </button>

            <button
              type="button"
              onClick={handleReset}
              className="px-6 py-2.5 rounded-lg border border-gray-200 text-gray-600 hover:bg-gray-50 transition"
            >
              Reset
            </button>
          </div>
        </form>
      </div>

      {/* Recruiters Table */}
      <div className="bg-white rounded-xl border border-gray-100 shadow-sm overflow-hidden">

        <div className="p-5 border-b border-gray-100">
          <h2 className="text-lg font-bold text-[#172554]">
            Registered Recruiters
          </h2>
          <p className="text-sm text-gray-500 mt-1">
            {recruiters.length} recruiter(s) found
          </p>
        </div>

        {loading ? (
          <div className="flex flex-col items-center justify-center py-16 text-gray-500">
            <Loader2 size={32} className="animate-spin text-teal-700 mb-3" />
            Loading recruiters...
          </div>
        ) : recruiters.length === 0 ? (
          <div className="text-center py-16">
            <UserX size={38} className="text-gray-300 mx-auto mb-3" />
            <h3 className="font-semibold text-gray-700">
              No recruiters found
            </h3>
            <p className="text-sm text-gray-500 mt-1">
              Try changing your search or filters.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead className="bg-gray-50 text-gray-500 text-xs uppercase">
                <tr>
                  <th className="px-5 py-4">Recruiter</th>
                  <th className="px-5 py-4">Recruiter ID</th>
                  <th className="px-5 py-4">Joined Date</th>
                  <th className="px-5 py-4">Status</th>
                  <th className="px-5 py-4 text-center">Actions</th>
                </tr>
              </thead>

              <tbody className="divide-y divide-gray-100">
                {currentRecruiters.map((recruiter) => (
                  <tr key={recruiter.id} className="hover:bg-gray-50 transition">

                    <td className="px-5 py-4">
                      <div className="flex items-center gap-3 min-w-[220px]">
                        <div className="w-10 h-10 rounded-full bg-teal-50 text-teal-800 flex items-center justify-center font-bold">
                          {recruiter.full_name.charAt(0).toUpperCase()}
                        </div>

                        <div>
                          <p className="font-semibold text-[#172554]">
                            {recruiter.full_name}
                          </p>
                          <p className="text-xs text-gray-500">
                            {recruiter.email}
                          </p>
                        </div>
                      </div>
                    </td>

                    <td className="px-5 py-4 text-sm text-gray-600">
                      #{recruiter.id}
                    </td>

                    <td className="px-5 py-4 text-sm text-gray-600 whitespace-nowrap">
                      {formatDate(recruiter.created_at)}
                    </td>

                    <td className="px-5 py-4">
                      <span
                        className={`text-xs font-semibold px-3 py-1.5 rounded-full ${
                          recruiter.is_active
                            ? "bg-green-100 text-green-700"
                            : "bg-red-100 text-red-700"
                        }`}
                      >
                        {recruiter.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>

                    <td className="px-5 py-4">
                      <div className="flex items-center justify-center gap-2">
                        <button
                          onClick={() => setSelectedRecruiter(recruiter)}
                          title="View recruiter details"
                          className="p-2 rounded-lg text-blue-600 hover:bg-blue-50 transition"
                        >
                          <Eye size={18} />
                        </button>

                        <button
                          onClick={() => handleStatusChange(recruiter)}
                          disabled={updatingId === recruiter.id}
                          title={
                            recruiter.is_active
                              ? "Deactivate recruiter"
                              : "Activate recruiter"
                          }
                          className={`p-2 rounded-lg transition disabled:opacity-50 ${
                            recruiter.is_active
                              ? "text-red-600 hover:bg-red-50"
                              : "text-green-600 hover:bg-green-50"
                          }`}
                        >
                          {updatingId === recruiter.id ? (
                            <Loader2 size={18} className="animate-spin" />
                          ) : (
                            <Power size={18} />
                          )}
                        </button>
                      </div>
                    </td>

                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination */}
        {!loading && recruiters.length > 0 && (
          <div className="flex flex-col sm:flex-row items-center justify-between gap-4 px-5 py-4 border-t border-gray-100">
            <p className="text-sm text-gray-500">
              Showing{" "}
              <span className="font-semibold text-gray-700">
                {startIndex + 1}
              </span>
              {" "}to{" "}
              <span className="font-semibold text-gray-700">
                {Math.min(endIndex, recruiters.length)}
              </span>
              {" "}of{" "}
              <span className="font-semibold text-gray-700">
                {recruiters.length}
              </span>
              {" "}recruiters
            </p>

            <div className="flex items-center gap-2">
              <button
                onClick={() => setCurrentPage((prev) => Math.max(prev - 1, 1))}
                disabled={currentPage === 1}
                className="px-4 py-2 text-sm rounded-lg border border-gray-200 text-gray-600 hover:bg-gray-50 disabled:opacity-40 disabled:cursor-not-allowed"
              >
                Previous
              </button>

              {Array.from({ length: totalPages }, (_, index) => index + 1).map(
                (page) => (
                  <button
                    key={page}
                    onClick={() => setCurrentPage(page)}
                    className={`w-9 h-9 rounded-lg text-sm font-medium transition ${
                      currentPage === page
                        ? "bg-[#0F766E] text-white"
                        : "border border-gray-200 text-gray-600 hover:bg-gray-50"
                    }`}
                  >
                    {page}
                  </button>
                )
              )}

              <button
                onClick={() =>
                  setCurrentPage((prev) => Math.min(prev + 1, totalPages))
                }
                disabled={currentPage === totalPages}
                className="px-4 py-2 text-sm rounded-lg border border-gray-200 text-gray-600 hover:bg-gray-50 disabled:opacity-40 disabled:cursor-not-allowed"
              >
                Next
              </button>
            </div>
          </div>
        )}

      </div>

      {/* Recruiter Details Modal */}
      {selectedRecruiter && (
        <div
          className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4"
          onClick={() => setSelectedRecruiter(null)}
        >
          <div
            className="bg-white w-full max-w-md rounded-2xl shadow-xl overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="bg-[#172554] text-white p-5 flex justify-between items-center">
              <h2 className="text-lg font-bold">Recruiter Details</h2>

              <button
                onClick={() => setSelectedRecruiter(null)}
                className="text-gray-300 hover:text-white"
                aria-label="Close recruiter details"
              >
                <X size={22} />
              </button>
            </div>

            <div className="p-6">
              <div className="flex flex-col items-center mb-6">
                <div className="w-16 h-16 rounded-full bg-teal-100 text-teal-800 flex items-center justify-center text-2xl font-bold">
                  {selectedRecruiter.full_name.charAt(0).toUpperCase()}
                </div>

                <h3 className="text-xl font-bold text-[#172554] mt-3">
                  {selectedRecruiter.full_name}
                </h3>

                <p className="text-sm text-gray-500">
                  {selectedRecruiter.email}
                </p>
              </div>

              <div className="space-y-4">
                <div className="flex justify-between gap-4 border-b pb-3">
                  <span className="text-sm text-gray-500">Recruiter ID</span>
                  <span className="text-sm font-semibold text-[#172554]">
                    #{selectedRecruiter.id}
                  </span>
                </div>

                <div className="flex justify-between gap-4 border-b pb-3">
                  <span className="text-sm text-gray-500">Role</span>
                  <span className="text-sm font-semibold text-[#172554]">
                    Recruiter
                  </span>
                </div>

                <div className="flex justify-between gap-4 border-b pb-3">
                  <span className="text-sm text-gray-500">Account Status</span>
                  <span
                    className={`text-sm font-semibold ${
                      selectedRecruiter.is_active
                        ? "text-green-600"
                        : "text-red-600"
                    }`}
                  >
                    {selectedRecruiter.is_active ? "Active" : "Inactive"}
                  </span>
                </div>

                <div className="flex justify-between gap-4">
                  <span className="text-sm text-gray-500">Joined Date</span>
                  <span className="text-sm font-semibold text-[#172554]">
                    {formatDate(selectedRecruiter.created_at)}
                  </span>
                </div>
              </div>

              <button
                onClick={() => setSelectedRecruiter(null)}
                className="w-full mt-7 bg-[#0F766E] text-white py-3 rounded-lg hover:bg-teal-800 transition"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

    </div>
  );
}

export default RecruiterManagement;
