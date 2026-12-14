
import { useEffect, useState, useRef, useCallback } from "react";

import {
  LayoutDashboard,
  Users,
  BriefcaseBusiness,
  UserCheck,
  Settings,
  LogOut,
  Bell,
  BrainCircuit,
  Activity,
  User,
  Menu,
  X,
  ChevronDown,
  ChartNoAxesCombined,
  RefreshCw,
} from "lucide-react";

import { Link, useNavigate } from "react-router-dom";
import { getCurrentUser, type User as UserType } from "../../api/auth";

import {
  getPlatformAnalytics,
  type PlatformAnalyticsOverview,
} from "../../api/admin";

function AdminDashboard() {
  const navigate = useNavigate();

  const [isSidebarOpen, setIsSidebarOpen] = useState(false);
  const [isProfileOpen, setIsProfileOpen] = useState(false);

  const profileRef = useRef<HTMLDivElement>(null);

  const [user, setUser] = useState<UserType | null>(null);
  const [loadingUser, setLoadingUser] = useState(true);

  // Dashboard analytics states
  const [analytics, setAnalytics] =
    useState<PlatformAnalyticsOverview | null>(null);

  const [loadingAnalytics, setLoadingAnalytics] = useState(true);
  const [analyticsError, setAnalyticsError] = useState("");

  // Fetch logged-in admin details
  useEffect(() => {
    let isMounted = true;

    const fetchUser = async () => {
      const token = localStorage.getItem("access_token");

      if (!token) {
        if (isMounted) setLoadingUser(false);
        return;
      }

      try {
        const currentUser = await getCurrentUser(token);

        if (isMounted) {
          setUser(currentUser);
        }
      } catch (error) {
        console.error("Unable to fetch admin details:", error);
      } finally {
        if (isMounted) {
          setLoadingUser(false);
        }
      }
    };

    fetchUser();

    return () => {
      isMounted = false;
    };
  }, []);

  // Fetch dashboard analytics
  const fetchDashboardAnalytics = useCallback(async () => {
    setLoadingAnalytics(true);
    setAnalyticsError("");

    try {
      const response = await getPlatformAnalytics();

      setAnalytics(response.overview);
    } catch (error) {
      console.error("Unable to fetch dashboard analytics:", error);

      setAnalyticsError(
        error instanceof Error
          ? error.message
          : "Unable to load dashboard statistics."
      );
    } finally {
      setLoadingAnalytics(false);
    }
  }, []);

  useEffect(() => {
    fetchDashboardAnalytics();
  }, [fetchDashboardAnalytics]);

  // Close profile dropdown when clicking outside
  useEffect(() => {
    const handleOutsideClick = (event: MouseEvent) => {
      if (
        profileRef.current &&
        event.target instanceof Node &&
        !profileRef.current.contains(event.target)
      ) {
        setIsProfileOpen(false);
      }
    };

    document.addEventListener("mousedown", handleOutsideClick);

    return () => {
      document.removeEventListener("mousedown", handleOutsideClick);
    };
  }, []);

  const handleLogout = () => {
    localStorage.removeItem("access_token");
    navigate("/login", { replace: true });
  };

  const closeSidebar = () => {
    setIsSidebarOpen(false);
  };

  const firstLetter =
    user?.full_name?.trim().charAt(0).toUpperCase() || "A";

  const displayRole = user?.role
    ? user.role.charAt(0).toUpperCase() + user.role.slice(1)
    : "Admin";

  const formatCount = (value: number | undefined) => {
    return value === undefined ? "--" : value.toLocaleString("en-IN");
  };

  return (
    <div className="min-h-screen bg-[#F8FAFC] flex">

      {/* Mobile Sidebar Overlay */}
      {isSidebarOpen && (
        <div
          className="fixed inset-0 bg-black/50 z-40 md:hidden"
          onClick={closeSidebar}
        />
      )}

      {/* Desktop Sidebar */}
      <aside className="w-64 bg-[#172554] text-white hidden md:flex flex-col shrink-0">

        <div className="p-6 flex items-center gap-3 border-b border-white/10">
          <BrainCircuit size={30} className="text-teal-400" />
          <h1 className="text-xl font-bold">
            SmartHire <span className="text-teal-400">AI</span>
          </h1>
        </div>

        <nav className="flex-1 p-4 space-y-2">

          <Link
            to="/admin/dashboard"
            className="flex items-center gap-3 p-3 rounded-lg bg-teal-700 text-white"
          >
            <LayoutDashboard size={20} />
            Dashboard
          </Link>

          <Link
            to="/admin/users"
            className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10 hover:text-white transition"
          >
            <Users size={20} />
            Manage Users
          </Link>

          <a
            href="#"
            onClick={(e) => e.preventDefault()}
            className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10"
          >
            <BriefcaseBusiness size={20} />
            Manage Jobs
          </a>

          <Link
            to="/admin/recruiters"
            className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10 hover:text-white transition"
          >
            <UserCheck size={20} />
            Recruiters
          </Link>

          <Link
            to="/admin/activity"
            className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10 hover:text-white transition"
          >
            <Activity size={20} />
            Platform Activity
          </Link>

          <Link
            to="/admin/analytics"
            className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10 hover:text-white transition"
          >
            <ChartNoAxesCombined size={20} />
            Platform Analytics
          </Link>

          <Link
            to="/profile"
            className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10 hover:text-white transition"
          >
            <User size={20} />
            My Profile
          </Link>

          <Link
            to="/settings"
            className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10 hover:text-white transition"
          >
            <Settings size={20} />
            Settings
          </Link>

        </nav>

        {/* Desktop Logout */}
        <div className="p-4 border-t border-white/10">
          <button
            onClick={handleLogout}
            className="flex items-center gap-3 p-3 text-gray-300 hover:text-white hover:bg-white/10 rounded-lg w-full transition"
          >
            <LogOut size={20} />
            Logout
          </button>
        </div>

      </aside>

      {/* Mobile Sidebar */}
      {isSidebarOpen && (
        <aside className="fixed inset-y-0 left-0 z-50 w-64 bg-[#172554] text-white flex flex-col shadow-xl md:hidden">

          <div className="p-6 flex items-center justify-between border-b border-white/10">

            <div className="flex items-center gap-3">
              <BrainCircuit size={30} className="text-teal-400" />

              <h1 className="text-xl font-bold">
                SmartHire <span className="text-teal-400">AI</span>
              </h1>
            </div>

            <button
              onClick={closeSidebar}
              aria-label="Close sidebar"
              className="text-gray-300 hover:text-white"
            >
              <X size={24} />
            </button>

          </div>

          <nav className="flex-1 p-4 space-y-2">

            <Link
              to="/admin/dashboard"
              onClick={closeSidebar}
              className="flex items-center gap-3 p-3 rounded-lg bg-teal-700 text-white"
            >
              <LayoutDashboard size={20} />
              Dashboard
            </Link>

            <Link
              to="/admin/users"
              onClick={closeSidebar}
              className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10 hover:text-white transition"
            >
              <Users size={20} />
              Manage Users
            </Link>

            <a
              href="#"
              onClick={(e) => {
                e.preventDefault();
                closeSidebar();
              }}
              className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10"
            >
              <BriefcaseBusiness size={20} />
              Manage Jobs
            </a>

            <Link
              to="/admin/recruiters"
              onClick={closeSidebar}
              className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10 hover:text-white transition"
            >
              <UserCheck size={20} />
              Recruiters
            </Link>

            <Link
              to="/admin/activity"
              onClick={closeSidebar}
              className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10 hover:text-white transition"
            >
              <Activity size={20} />
              Platform Activity
            </Link>

            <Link
              to="/admin/analytics"
              onClick={closeSidebar}
              className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10 hover:text-white transition"
            >
              <ChartNoAxesCombined size={20} />
              Platform Analytics
            </Link>

            <Link
              to="/profile"
              onClick={closeSidebar}
              className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10 hover:text-white transition"
            >
              <User size={20} />
              My Profile
            </Link>

            <Link
              to="/settings"
              onClick={closeSidebar}
              className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10 hover:text-white transition"
            >
              <Settings size={20} />
              Settings
            </Link>

          </nav>

          {/* Mobile Logout */}
          <div className="p-4 border-t border-white/10">
            <button
              onClick={handleLogout}
              className="flex items-center gap-3 p-3 text-gray-300 hover:text-white hover:bg-white/10 rounded-lg w-full transition"
            >
              <LogOut size={20} />
              Logout
            </button>
          </div>

        </aside>
      )}

      {/* Main Content */}
      <main className="flex-1 min-w-0">

        {/* Navbar */}
        <header className="bg-white border-b border-gray-200 px-4 sm:px-6 py-4 flex justify-between items-center">

          <div className="flex items-center gap-3">

            <button
              onClick={() => setIsSidebarOpen(true)}
              aria-label="Open sidebar"
              className="md:hidden text-[#172554] hover:bg-gray-100 p-2 rounded-lg transition"
            >
              <Menu size={24} />
            </button>

            <div>
              <h2 className="text-lg sm:text-xl font-bold text-[#172554]">
                Admin Dashboard
              </h2>

              <p className="text-xs sm:text-sm text-gray-500">
                Platform management and overview
              </p>
            </div>

          </div>

          {/* Navbar Right Section */}
          <div className="flex items-center gap-3 sm:gap-5">

            <button
              aria-label="Notifications"
              className="text-gray-500 hover:text-[#172554]"
            >
              <Bell size={21} />
            </button>

            {/* Admin Account */}
            <div className="relative" ref={profileRef}>

              <button
                type="button"
                onClick={() => setIsProfileOpen(!isProfileOpen)}
                aria-expanded={isProfileOpen}
                className="flex items-center gap-2 sm:gap-3 hover:bg-gray-50 p-2 rounded-xl transition"
              >

                <div className="w-10 h-10 rounded-full bg-teal-100 text-teal-800 flex items-center justify-center font-bold text-lg shrink-0">
                  {loadingUser ? "..." : firstLetter}
                </div>

                <div className="hidden sm:block text-left">
                  <p className="text-sm font-semibold text-[#172554]">
                    {user?.full_name || "Administrator"}
                  </p>

                  <p className="text-xs text-gray-500">
                    Admin Account
                  </p>
                </div>

                <ChevronDown
                  size={16}
                  className={`text-gray-500 transition-transform ${
                    isProfileOpen ? "rotate-180" : ""
                  }`}
                />

              </button>

              {/* Profile Dropdown */}
              {isProfileOpen && (
                <div className="absolute right-0 top-full mt-3 w-72 bg-white rounded-xl shadow-xl border border-gray-100 z-50 overflow-hidden">

                  <div className="bg-[#172554] p-5 text-white">

                    <div className="flex items-center gap-3">

                      <div className="w-12 h-12 rounded-full bg-teal-400 text-[#172554] flex items-center justify-center text-xl font-bold">
                        {firstLetter}
                      </div>

                      <div className="min-w-0">
                        <p className="font-semibold truncate">
                          {loadingUser
                            ? "Loading..."
                            : user?.full_name || "Administrator"}
                        </p>

                        <p className="text-xs text-gray-300">
                          {displayRole}
                        </p>
                      </div>

                    </div>

                  </div>

                  <div className="p-4 space-y-4">

                    <div>
                      <p className="text-xs text-gray-500 mb-1">
                        Full Name
                      </p>
                      <p className="text-sm font-medium text-[#172554] break-words">
                        {user?.full_name || "Not available"}
                      </p>
                    </div>

                    <div>
                      <p className="text-xs text-gray-500 mb-1">
                        Email Address
                      </p>
                      <p className="text-sm font-medium text-[#172554] break-all">
                        {user?.email || "Not available"}
                      </p>
                    </div>

                    <div>
                      <p className="text-xs text-gray-500 mb-1">
                        Role
                      </p>
                      <span className="inline-block bg-teal-50 text-teal-800 text-xs font-semibold px-3 py-1 rounded-full">
                        {displayRole}
                      </span>
                    </div>

                    <div className="border-t border-gray-100 pt-3 flex flex-col gap-2">

                      <Link
                        to="/profile"
                        onClick={() => setIsProfileOpen(false)}
                        className="text-sm text-[#172554] hover:text-teal-700 font-medium"
                      >
                        View My Profile
                      </Link>

                      <button
                        onClick={handleLogout}
                        className="text-left text-sm text-red-600 hover:text-red-700 font-medium"
                      >
                        Logout
                      </button>

                    </div>

                  </div>

                </div>
              )}

            </div>

          </div>

        </header>

        {/* Dashboard Body */}
        <div className="p-4 sm:p-6 md:p-8">

          <div className="mb-8">
            <h1 className="text-2xl font-bold text-[#172554]">
              Welcome, {user?.full_name || "Admin"}! 👋
            </h1>

            <p className="text-gray-500 mt-2">
              Monitor and manage the SmartHire AI platform.
            </p>
          </div>

          {/* Statistics Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-6">

            {/* Total Users */}
            <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
              <div className="w-12 h-12 bg-teal-50 rounded-lg flex items-center justify-center">
                <Users className="text-teal-700" size={24} />
              </div>

              <p className="text-gray-500 mt-4 text-sm">
                Total Users
              </p>

              <h3 className="text-3xl font-bold text-[#172554] mt-1">
                {loadingAnalytics
                  ? "..."
                  : formatCount(analytics?.total_users)}
              </h3>
            </div>

            {/* Total Jobs */}
            <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
              <div className="w-12 h-12 bg-blue-50 rounded-lg flex items-center justify-center">
                <BriefcaseBusiness className="text-blue-700" size={24} />
              </div>

              <p className="text-gray-500 mt-4 text-sm">
                Total Jobs
              </p>

              <h3 className="text-3xl font-bold text-[#172554] mt-1">
                {loadingAnalytics
                  ? "..."
                  : formatCount(analytics?.total_jobs)}
              </h3>
            </div>

            {/* Total Recruiters */}
            <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
              <div className="w-12 h-12 bg-purple-50 rounded-lg flex items-center justify-center">
                <UserCheck className="text-purple-700" size={24} />
              </div>

              <p className="text-gray-500 mt-4 text-sm">
                Recruiters
              </p>

              <h3 className="text-3xl font-bold text-[#172554] mt-1">
                {loadingAnalytics
                  ? "..."
                  : formatCount(analytics?.total_recruiters)}
              </h3>
            </div>

          </div>

          {/* Platform Overview */}
          <div className="mt-8 bg-white rounded-xl border border-gray-100 shadow-sm p-6">

            <div className="flex flex-wrap items-center justify-between gap-4">

              <div>
                <h2 className="text-xl font-bold text-[#172554]">
                  Platform Overview
                </h2>

                <p className="text-gray-500 mt-2">
                  Monitor registered users and platform activities.
                </p>
              </div>

              <button
                onClick={fetchDashboardAnalytics}
                disabled={loadingAnalytics}
                className="flex items-center justify-center gap-2 px-4 py-2 rounded-lg border border-gray-200 text-[#172554] text-sm font-medium hover:bg-gray-50 disabled:opacity-50 disabled:cursor-not-allowed transition"
              >
                <RefreshCw
                  size={16}
                  className={loadingAnalytics ? "animate-spin" : ""}
                />
                {loadingAnalytics ? "Refreshing..." : "Refresh Stats"}
              </button>

            </div>

            {/* Analytics Error */}
            {analyticsError && (
              <div className="mt-5 p-4 rounded-lg bg-red-50 border border-red-100">

                <p className="text-sm text-red-700">
                  {analyticsError}
                </p>

                <button
                  onClick={fetchDashboardAnalytics}
                  className="mt-2 text-sm font-semibold text-red-700 hover:text-red-900 underline"
                >
                  Try Again
                </button>

              </div>
            )}

            <div className="mt-6 bg-[#F0FDFA] rounded-lg p-8 text-center">

              <BrainCircuit size={36} className="text-teal-700 mx-auto" />

              <h3 className="font-semibold text-[#172554] mt-3">
                Platform Management
              </h3>

              <p className="text-sm text-gray-500 mt-2">
                View detailed platform statistics and analytics.
              </p>

              <Link
                to="/admin/analytics"
                className="inline-flex items-center gap-2 mt-5 bg-teal-700 hover:bg-teal-800 text-white text-sm font-medium px-5 py-2.5 rounded-lg transition"
              >
                <ChartNoAxesCombined size={17} />
                View Platform Analytics
              </Link>

            </div>

          </div>

        </div>
      </main>

    </div>
  );
}

export default AdminDashboard;
