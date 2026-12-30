import { useEffect, useState } from "react";
import { NavLink, Link, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  ArrowRightLeft,
  BarChart3,
  CalendarClock,
  ChevronRight,
  FileText,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  Mic,
  Settings,
  Shield,
  UserCog,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import BrandLogo from "./BrandLogo";
import NotificationBell from "./NotificationBell";

const ROUTE_TITLES = [
  { prefix: "/app/resume", title: "Resume & Skills" },
  { prefix: "/app/interview", title: "Mock Interview" },
  { prefix: "/app/report", title: "Assessment Report" },
  { prefix: "/app/history", title: "Interview History" },
  { prefix: "/app/analytics", title: "Analytics" },
  { prefix: "/app/reminders", title: "Reminders" },
  { prefix: "/app", title: "Dashboard" },
  { prefix: "/recruiter/candidates", title: "Candidate Directory" },
  { prefix: "/recruiter", title: "Recruiter Overview" },
  { prefix: "/admin/users", title: "User Management" },
  { prefix: "/admin", title: "Admin Overview" },
  { prefix: "/profile", title: "Profile & Settings" },
];

export default function Layout() {
  const { user, logout, primaryRole, roles, isCandidate, isRecruiter, isAdmin } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const path = location.pathname;
  const isRecruiterRoute = path.startsWith("/recruiter");
  const isAdminRoute = path.startsWith("/admin");
  const isProfileRoute = path.startsWith("/profile");

  const workspaceSection = isAdminRoute
    ? "Administrative Console"
    : isRecruiterRoute
      ? "Recruiter Workspace"
      : isProfileRoute
        ? "Account Settings"
        : "Candidate Workspace";

  const matchedRoute = ROUTE_TITLES.find((r) => path.startsWith(r.prefix));
  const pageTitle = matchedRoute?.title || "Workspace";

  useEffect(() => {
    setSidebarOpen(false);
  }, [path]);

  useEffect(() => {
    if (!sidebarOpen) return undefined;
    const handleKey = (e) => {
      if (e.key === "Escape") setSidebarOpen(false);
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [sidebarOpen]);

  const handleLogout = async () => {
    await logout();
    navigate("/workspace");
  };

  const navItems = isAdminRoute
    ? [
        { to: "/admin", label: "Admin Overview", icon: LayoutDashboard, end: true },
        { to: "/admin/users", label: "User Management", icon: UserCog },
      ]
    : isRecruiterRoute
      ? [
          { to: "/recruiter", label: "Recruiter Overview", icon: LayoutDashboard, end: true },
          { to: "/recruiter/candidates", label: "Candidate Directory", icon: Users },
        ]
      : [
          { to: "/app", label: "Dashboard", icon: LayoutDashboard, end: true },
          { to: "/app/resume", label: "Resume & Skills", icon: FileText },
          { to: "/app/interview", label: "Mock Interview", icon: Mic },
          { to: "/app/history", label: "Interview History", icon: History },
          { to: "/app/analytics", label: "Analytics", icon: BarChart3 },
          { to: "/app/reminders", label: "Reminders", icon: CalendarClock },
        ];

  const userInitial = (user?.full_name || user?.email || "U").trim().charAt(0).toUpperCase();

  return (
    <div className="app-shell">
      {/* Mobile Sidebar Backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-20 bg-ocean-deep/30 backdrop-blur-[2px] lg:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Left Sidebar Navigation */}
      <aside className={`app-sidebar ${sidebarOpen ? "open" : ""}`} aria-label="Workspace sidebar">
        <div className="h-[68px] px-5 border-b border-line flex items-center justify-between flex-shrink-0">
          <Link to="/" className="focus:outline-none">
            <BrandLogo size="sm" />
          </Link>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="lg:hidden icon-btn"
            aria-label="Close sidebar"
          >
            <X size={18} />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-3.5 py-5 space-y-6">
          {/* Current Workspace Navigation */}
          <div>
            <div className="px-3 mb-2 text-[10px] font-bold uppercase tracking-wider text-ink-muted">
              {workspaceSection}
            </div>
            <nav className="space-y-1">
              {navItems.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    className={({ isActive }) =>
                      `nav-item ${isActive ? "nav-item-active" : ""}`
                    }
                  >
                    <Icon size={16} className="flex-shrink-0" />
                    <span className="truncate">{item.label}</span>
                  </NavLink>
                );
              })}
            </nav>
          </div>

          {/* Authorized Cross-Workspace Switchers */}
          {((isAdmin && !isAdminRoute) ||
            ((isRecruiter || isAdmin) && !isRecruiterRoute) ||
            ((isCandidate || isAdmin) && (isRecruiterRoute || isAdminRoute || isProfileRoute))) && (
            <div>
              <div className="px-3 mb-2 text-[10px] font-bold uppercase tracking-wider text-ink-muted">
                Workspaces
              </div>
              <div className="space-y-1">
                {isAdmin && !isAdminRoute && (
                  <Link to="/admin" className="nav-item">
                    <Shield size={16} className="flex-shrink-0 text-ocean-mid" />
                    <span className="truncate">Go to Admin View</span>
                  </Link>
                )}

                {(isRecruiter || isAdmin) && !isRecruiterRoute && (
                  <Link to="/recruiter" className="nav-item">
                    <ArrowRightLeft size={16} className="flex-shrink-0 text-ocean-mid" />
                    <span className="truncate">Go to Recruiter View</span>
                  </Link>
                )}

                {(isCandidate || isAdmin) && (isRecruiterRoute || isAdminRoute || isProfileRoute) && (
                  <Link to="/app" className="nav-item">
                    <Mic size={16} className="flex-shrink-0 text-ocean-mid" />
                    <span className="truncate">Candidate Practice</span>
                  </Link>
                )}
              </div>
            </div>
          )}

          {/* Account Navigation */}
          <div>
            <div className="px-3 mb-2 text-[10px] font-bold uppercase tracking-wider text-ink-muted">
              Account
            </div>
            <div className="space-y-1">
              <NavLink
                to="/profile"
                className={({ isActive }) => `nav-item ${isActive ? "nav-item-active" : ""}`}
              >
                <Settings size={16} className="flex-shrink-0" />
                <span>Profile &amp; Settings</span>
              </NavLink>
            </div>
          </div>
        </div>

        {/* Footer User Card */}
        <div className="p-3.5 border-t border-line bg-ocean-mist/40 flex-shrink-0">
          <div className="flex items-center justify-between gap-2.5 p-2 rounded-2xl bg-white border border-line">
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="h-9 w-9 rounded-full bg-ocean-deep text-white flex items-center justify-center font-bold text-xs flex-shrink-0">
                {userInitial}
              </div>
              <div className="min-w-0">
                <div className="text-xs font-bold text-ink-primary truncate">
                  {user?.full_name || "Workspace User"}
                </div>
                <div className="text-[11px] text-ink-secondary truncate capitalize">
                  {roles?.join(", ") || primaryRole || "member"}
                </div>
              </div>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              title="Sign out"
              aria-label="Sign out"
              className="icon-btn flex-shrink-0 hover:text-red-700"
            >
              <LogOut size={15} />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content Frame */}
      <div className="app-main">
        <header className="app-topbar">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden icon-btn flex-shrink-0"
              aria-label="Open navigation menu"
            >
              <Menu size={19} />
            </button>

            <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-xs min-w-0">
              <span className="hidden sm:inline text-ink-secondary font-medium truncate">
                {workspaceSection}
              </span>
              <ChevronRight size={13} className="hidden sm:inline text-ink-muted flex-shrink-0" />
              <span className="font-bold text-ocean-deep truncate">{pageTitle}</span>
            </nav>
          </div>

          <div className="flex items-center gap-2.5 flex-shrink-0">
            <NotificationBell isCandidate={isCandidate} />
            <Link
              to="/profile"
              className="hidden sm:inline-flex items-center gap-2 pl-1.5 pr-3 py-1 rounded-full bg-white border border-line hover:border-line-strong text-xs font-semibold text-ink-primary transition-colors shadow-subtle"
            >
              <span className="h-6 w-6 rounded-full bg-ocean-ice text-ocean-deep font-bold text-[11px] flex items-center justify-center">
                {userInitial}
              </span>
              <span className="max-w-[140px] truncate">{user?.full_name || "Profile"}</span>
            </Link>
          </div>
        </header>

        <main className="app-content flex-1">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
