
import { useCallback, useEffect, useMemo, useState } from "react";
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
  RotateCcw,
} from "lucide-react";
import { useNavigate } from "react-router-dom";

import {
  getAllUsers,
  getUserStats,
  updateUserStatus,
  type AdminUser,
  type UserStats,
} from "../../api/admin";

function UserManagement() {
  const navigate = useNavigate();

  const [users, setUsers] = useState<AdminUser[]>([]);
  const [stats, setStats] = useState<UserStats | null>(null);

  const [search, setSearch] = useState("");
  const [role, setRole] = useState("all");
  const [status, setStatus] = useState("all");

  const [loading, setLoading] = useState(true);
  const [updatingId, setUpdatingId] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [selectedUser, setSelectedUser] = useState<AdminUser | null>(null);

  // Pagination
  const [currentPage, setCurrentPage] = useState(1);
  const usersPerPage = 10;

  // Fetch users and statistics
  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      setError("");

      const [usersData, statsData] = await Promise.all([
        getAllUsers(),
        getUserStats(),
      ]);

      setUsers(usersData);
      setStats(statsData);
    } catch (err) {
      console.error("Unable to load users:", err);
      setError(
        err instanceof Error ? err.message : "Unable to load user data."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // Instant search and filtering
  const filteredUsers = useMemo(() => {
    const keyword = search.trim().toLowerCase();

    return users.filter((user) => {
      const matchesSearch =
        !keyword ||
        user.full_name.toLowerCase().includes(keyword) ||
        user.email.toLowerCase().includes(keyword) ||
        String(user.id).includes(keyword);

      const matchesRole =
        role === "all" || user.role === role;

      const matchesStatus =
        status === "all" ||
        (status === "active" && user.is_active) ||
        (status === "inactive" && !user.is_active);

      return matchesSearch && matchesRole && matchesStatus;
    });
  }, [users, search, role, status]);

  // Pagination based on filtered users
  const totalPages = Math.ceil(filteredUsers.length / usersPerPage);

  const startIndex = (currentPage - 1) * usersPerPage;
  const endIndex = startIndex + usersPerPage;

  const currentUsers = filteredUsers.slice(startIndex, endIndex);

  // Activate or deactivate a user
  const handleStatusChange = async (user: AdminUser) => {
    const action = user.is_active ? "deactivate" : "activate";

    const confirmed = window.confirm(
      `Are you sure you want to ${action} ${user.full_name}'s account?`
    );

    if (!confirmed) return;

    try {
      setUpdatingId(user.id);
      setError("");

      await updateUserStatus(user.id, !user.is_active);

      // Update local user data immediately
      setUsers((prev) =>
        prev.map((item) =>
          item.id === user.id
            ? { ...item, is_active: !user.is_active }
            : item
        )
      );

      // Update statistics from the server
      const statsData = await getUserStats();
      setStats(statsData);

      if (selectedUser?.id === user.id) {
        setSelectedUser({
          ...user,
          is_active: !user.is_active,
        });
      }
    } catch (err) {
      console.error("Unable to update user status:", err);
      setError(
        err instanceof Error ? err.message : "Unable to update user status."
      );
    } finally {
      setUpdatingId(null);
    }
  };

  // Reset search and filters
  const handleReset = () => {
    setSearch("");
    setRole("all");
    setStatus("all");
    setCurrentPage(1);
  };

  // Search and filter changes reset pagination
  const handleSearchChange = (value: string) => {
    setSearch(value);
    setCurrentPage(1);
  };

  const handleRoleChange = (value: string) => {
    setRole(value);
    setCurrentPage(1);
  };

  const handleStatusFilterChange = (value: string) => {
    setStatus(value);
    setCurrentPage(1);
  };

  const formatDate = (date: string) => {
    return new Date(date).toLocaleDateString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    });
  };

  const getRoleStyle = (userRole: string) => {
    switch (userRole) {
      case "admin":
        return "bg-purple-100 text-purple-700";
      case "recruiter":
        return "bg-blue-100 text-blue-700";
      default:
        return "bg-teal-100 text-teal-700";
    }
  };

  return (
    <div className="min-h-screen bg-[#F8FAFC] p-4 sm:p-6 md:p-8">

      {/* Header */}
      <div className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <button
            onClick={() => navigate(-1)}
            className="mb-3 flex items-center gap-2 text-sm text-gray-500 transition hover:text-teal-700"
          >
            <ArrowLeft size={17} />
            Back
          </button>

          <h1 className="text-2xl font-bold text-[#172554] sm:text-3xl">
            User Management
          </h1>

          <p className="mt-2 text-gray-500">
            View, search and manage registered platform users.
          </p>
        </div>

        <button
          onClick={loadData}
          disabled={loading}
          className="flex items-center justify-center gap-2 rounded-lg bg-[#0F766E] px-4 py-2.5 text-white transition hover:bg-teal-800 disabled:opacity-60"
        >
          <RefreshCw size={17} />
          Refresh
        </button>
      </div>

      {/* Statistics Cards */}
      <div className="mb-8 grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-4">

        <div className="rounded-xl border border-gray-100 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm text-gray-500">Total Users</p>
              <h2 className="mt-2 text-3xl font-bold text-[#172554]">
                {stats?.total_users ?? "--"}
              </h2>
            </div>
            <div className="rounded-xl bg-teal-50 p-3 text-teal-700">
              <Users size={25} />
            </div>
          </div>
        </div>

        <div className="rounded-xl border border-gray-100 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm text-gray-500">Candidates</p>
              <h2 className="mt-2 text-3xl font-bold text-[#172554]">
                {stats?.total_candidates ?? "--"}
              </h2>
            </div>
            <div className="rounded-xl bg-blue-50 p-3 text-blue-700">
              <Users size={25} />
            </div>
          </div>
        </div>

        <div className="rounded-xl border border-gray-100 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm text-gray-500">Recruiters</p>
              <h2 className="mt-2 text-3xl font-bold text-[#172554]">
                {stats?.total_recruiters ?? "--"}
              </h2>
            </div>
            <div className="rounded-xl bg-purple-50 p-3 text-purple-700">
              <UserCheck size={25} />
            </div>
          </div>
        </div>

        <div className="rounded-xl border border-gray-100 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm text-gray-500">Active Users</p>
              <h2 className="mt-2 text-3xl font-bold text-[#172554]">
                {stats?.active_users ?? "--"}
              </h2>
              <p className="mt-1 text-xs text-red-500">
                Inactive: {stats?.inactive_users ?? "--"}
              </p>
            </div>
            <div className="rounded-xl bg-green-50 p-3 text-green-700">
              <UserCheck size={25} />
            </div>
          </div>
        </div>

      </div>

      {/* Error Message */}
      {error && (
        <div className="mb-6 rounded-lg border border-red-200 bg-red-50 p-4 text-red-700">
          {error}
        </div>
      )}

      {/* Search and Filters */}
      <div className="mb-6 rounded-xl border border-gray-100 bg-white p-5 shadow-sm">

        <div className="mb-4">
          <h2 className="text-lg font-bold text-[#172554]">
            Search & Filters
          </h2>
          <p className="mt-1 text-sm text-gray-500">
            Search and filter users instantly.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">

          {/* Search */}
          <div className="xl:col-span-2">
            <label className="mb-2 block text-sm font-medium text-gray-700">
              Search Users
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
                placeholder="Search by name, email or user ID..."
                className="w-full rounded-lg border border-gray-200 py-3 pl-10 pr-4 outline-none transition focus:border-teal-600 focus:ring-2 focus:ring-teal-100"
              />
            </div>
          </div>

          {/* Role Filter */}
          <div>
            <label className="mb-2 block text-sm font-medium text-gray-700">
              User Role
            </label>

            <select
              value={role}
              onChange={(e) => handleRoleChange(e.target.value)}
              className="w-full rounded-lg border border-gray-200 bg-white px-3 py-3 outline-none transition focus:border-teal-600 focus:ring-2 focus:ring-teal-100"
            >
              <option value="all">All Roles</option>
              <option value="candidate">Candidate</option>
              <option value="recruiter">Recruiter</option>
              <option value="admin">Admin</option>
            </select>
          </div>

          {/* Status Filter */}
          <div>
            <label className="mb-2 block text-sm font-medium text-gray-700">
              Account Status
            </label>

            <select
              value={status}
              onChange={(e) => handleStatusFilterChange(e.target.value)}
              className="w-full rounded-lg border border-gray-200 bg-white px-3 py-3 outline-none transition focus:border-teal-600 focus:ring-2 focus:ring-teal-100"
            >
              <option value="all">All Status</option>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
            </select>
          </div>

        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-gray-500">
            Results update automatically when you search or change filters.
          </p>

          <button
            type="button"
            onClick={handleReset}
            disabled={!search && role === "all" && status === "all"}
            className="flex items-center gap-2 rounded-lg border border-gray-200 px-4 py-2 text-sm font-medium text-gray-600 transition hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-40"
          >
            <RotateCcw size={15} />
            Reset Filters
          </button>
        </div>
      </div>

      {/* Users Table */}
      <div className="overflow-hidden rounded-xl border border-gray-100 bg-white shadow-sm">

        <div className="flex flex-col justify-between gap-2 border-b border-gray-100 p-5 sm:flex-row sm:items-center">
          <div>
            <h2 className="text-lg font-bold text-[#172554]">
              Registered Users
            </h2>
            <p className="mt-1 text-sm text-gray-500">
              {filteredUsers.length} user(s) found
            </p>
          </div>
        </div>

        {loading ? (
          <div className="flex flex-col items-center justify-center py-16 text-gray-500">
            <Loader2 size={32} className="mb-3 animate-spin text-teal-700" />
            Loading users...
          </div>
        ) : filteredUsers.length === 0 ? (
          <div className="py-16 text-center">
            <UserX size={38} className="mx-auto mb-3 text-gray-300" />
            <h3 className="font-semibold text-gray-700">
              No users found
            </h3>
            <p className="mt-1 text-sm text-gray-500">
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
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead className="bg-gray-50 text-xs uppercase text-gray-500">
                <tr>
                  <th className="px-5 py-4">User</th>
                  <th className="px-5 py-4">Role</th>
                  <th className="px-5 py-4">Joined Date</th>
                  <th className="px-5 py-4">Status</th>
                  <th className="px-5 py-4 text-center">Actions</th>
                </tr>
              </thead>

              <tbody className="divide-y divide-gray-100">
                {currentUsers.map((user) => (
                  <tr key={user.id} className="transition hover:bg-gray-50">

                    <td className="px-5 py-4">
                      <div className="flex min-w-[220px] items-center gap-3">
                        <div className="flex h-10 w-10 items-center justify-center rounded-full bg-teal-50 font-bold text-teal-800">
                          {user.full_name.charAt(0).toUpperCase()}
                        </div>

                        <div>
                          <p className="font-semibold text-[#172554]">
                            {user.full_name}
                          </p>
                          <p className="text-xs text-gray-500">
                            {user.email}
                          </p>
                        </div>
                      </div>
                    </td>

                    <td className="px-5 py-4">
                      <span
                        className={`rounded-full px-3 py-1.5 text-xs font-semibold capitalize ${getRoleStyle(user.role)}`}
                      >
                        {user.role}
                      </span>
                    </td>

                    <td className="whitespace-nowrap px-5 py-4 text-sm text-gray-600">
                      {formatDate(user.created_at)}
                    </td>

                    <td className="px-5 py-4">
                      <span
                        className={`rounded-full px-3 py-1.5 text-xs font-semibold ${
                          user.is_active
                            ? "bg-green-100 text-green-700"
                            : "bg-red-100 text-red-700"
                        }`}
                      >
                        {user.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>

                    <td className="px-5 py-4">
                      <div className="flex items-center justify-center gap-2">

                        <button
                          onClick={() => setSelectedUser(user)}
                          title="View user details"
                          className="rounded-lg p-2 text-blue-600 transition hover:bg-blue-50"
                        >
                          <Eye size={18} />
                        </button>

                        <button
                          onClick={() => handleStatusChange(user)}
                          disabled={updatingId === user.id}
                          title={
                            user.is_active
                              ? "Deactivate user"
                              : "Activate user"
                          }
                          className={`rounded-lg p-2 transition disabled:opacity-50 ${
                            user.is_active
                              ? "text-red-600 hover:bg-red-50"
                              : "text-green-600 hover:bg-green-50"
                          }`}
                        >
                          {updatingId === user.id ? (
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
        {!loading && filteredUsers.length > 0 && (
          <div className="flex flex-col items-center justify-between gap-4 border-t border-gray-100 px-5 py-4 sm:flex-row">

            <p className="text-sm text-gray-500">
              Showing{" "}
              <span className="font-semibold text-gray-700">
                {startIndex + 1}
              </span>
              {" "}to{" "}
              <span className="font-semibold text-gray-700">
                {Math.min(endIndex, filteredUsers.length)}
              </span>
              {" "}of{" "}
              <span className="font-semibold text-gray-700">
                {filteredUsers.length}
              </span>
              {" "}users
            </p>

            <div className="flex flex-wrap items-center justify-center gap-2">

              <button
                onClick={() =>
                  setCurrentPage((prev) => Math.max(prev - 1, 1))
                }
                disabled={currentPage === 1}
                className="rounded-lg border border-gray-200 px-4 py-2 text-sm text-gray-600 transition hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-40"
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
                className="rounded-lg border border-gray-200 px-4 py-2 text-sm text-gray-600 transition hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-40"
              >
                Next
              </button>

            </div>
          </div>
        )}

      </div>

      {/* User Details Modal */}
      {selectedUser && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          onClick={() => setSelectedUser(null)}
        >
          <div
            className="w-full max-w-md overflow-hidden rounded-2xl bg-white shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between bg-[#172554] p-5 text-white">
              <h2 className="text-lg font-bold">User Details</h2>

              <button
                onClick={() => setSelectedUser(null)}
                className="text-gray-300 transition hover:text-white"
                aria-label="Close user details"
              >
                <X size={22} />
              </button>
            </div>

            <div className="p-6">
              <div className="mb-6 flex flex-col items-center">
                <div className="flex h-16 w-16 items-center justify-center rounded-full bg-teal-100 text-2xl font-bold text-teal-800">
                  {selectedUser.full_name.charAt(0).toUpperCase()}
                </div>

                <h3 className="mt-3 text-xl font-bold text-[#172554]">
                  {selectedUser.full_name}
                </h3>

                <p className="text-sm text-gray-500">
                  {selectedUser.email}
                </p>
              </div>

              <div className="space-y-4">

                <div className="flex justify-between gap-4 border-b pb-3">
                  <span className="text-sm text-gray-500">User ID</span>
                  <span className="text-sm font-semibold text-[#172554]">
                    #{selectedUser.id}
                  </span>
                </div>

                <div className="flex justify-between gap-4 border-b pb-3">
                  <span className="text-sm text-gray-500">Role</span>
                  <span className="text-sm font-semibold capitalize text-[#172554]">
                    {selectedUser.role}
                  </span>
                </div>

                <div className="flex justify-between gap-4 border-b pb-3">
                  <span className="text-sm text-gray-500">Account Status</span>
                  <span
                    className={`text-sm font-semibold ${
                      selectedUser.is_active
                        ? "text-green-600"
                        : "text-red-600"
                    }`}
                  >
                    {selectedUser.is_active ? "Active" : "Inactive"}
                  </span>
                </div>

                <div className="flex justify-between gap-4">
                  <span className="text-sm text-gray-500">Joined Date</span>
                  <span className="text-sm font-semibold text-[#172554]">
                    {formatDate(selectedUser.created_at)}
                  </span>
                </div>

              </div>

              <button
                onClick={() => setSelectedUser(null)}
                className="mt-7 w-full rounded-lg bg-[#0F766E] py-3 text-white transition hover:bg-teal-800"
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

export default UserManagement;
