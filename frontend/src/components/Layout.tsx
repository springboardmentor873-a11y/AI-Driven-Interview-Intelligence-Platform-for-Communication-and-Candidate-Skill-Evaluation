import React, { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  Award,
  Bell,
  Compass,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  Mic,
  Shield,
  Trash2,
  Users,
  X,
} from "lucide-react";
import { api } from "../lib/api";
import { tourStorageKey, useAuth } from "../lib/auth";
import BrandLogo from "./BrandLogo";
import GuidedTour from "./GuidedTour";
import ReturningWelcome from "./ReturningWelcome";
import { disableBrowserPushNotifications, enableBrowserPushNotifications } from "../lib/fcm";

interface NotificationItem {
  id: number;
  kind: string;
  title: string;
  body: string;
  read: boolean;
  created_at: string;
}

export default function Layout() {
  const { user, authEvent, consumeAuthEvent, logout, deleteAccount } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [notifs, setNotifs] = useState<NotificationItem[]>([]);
  const [showNotifs, setShowNotifs] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [verifyMsg, setVerifyMsg] = useState<string | null>(null);
  const [pushMsg, setPushMsg] = useState<string | null>(null);
  const [pushActive, setPushActive] = useState(() => Boolean(typeof window !== "undefined" && localStorage.getItem("smarthire_fcm_token")));
  const [tourOpen, setTourOpen] = useState(false);
  const [welcomeOpen, setWelcomeOpen] = useState(false);

  const isInterviewRoute = location.pathname.startsWith("/interview");
  const [isInterviewActive, setIsInterviewActive] = useState(false);

  useEffect(() => {
    const onActive = (e: Event) => {
      const active = Boolean((e as CustomEvent<boolean>).detail);
      setIsInterviewActive(active);
      if (active) {
        setTourOpen(false);
        setWelcomeOpen(false);
      }
    };
    window.addEventListener("smarthire:interview-active", onActive);
    const onOpenTour = () => setTourOpen(true);
    window.addEventListener("smarthire:open-tour", onOpenTour);
    return () => {
      window.removeEventListener("smarthire:interview-active", onActive);
      window.removeEventListener("smarthire:open-tour", onOpenTour);
    };
  }, []);

  useEffect(() => {
    if (!isInterviewRoute) setIsInterviewActive(false);
  }, [isInterviewRoute]);

  useEffect(() => {
    if (!user || isInterviewActive) return;
    if (authEvent === "registered") {
      consumeAuthEvent();
      if (!localStorage.getItem(tourStorageKey(user.id))) {
        setTourOpen(true);
      }
    } else if (authEvent === "logged_in") {
      consumeAuthEvent();
      if (!isInterviewRoute) setWelcomeOpen(true);
    }
  }, [user, authEvent, isInterviewRoute, isInterviewActive, consumeAuthEvent]);

  async function resendVerification() {
    try {
      const res = await api<{ message: string }>("/api/auth/resend-verification", { method: "POST" });
      setVerifyMsg(res.message);
    } catch {
      setVerifyMsg("Could not send verification email right now.");
    }
  }

  useEffect(() => {
    if (!user) return;
    api<NotificationItem[]>("/api/notifications").then(setNotifs).catch(() => {});
  }, [user]);

  const unreadCount = notifs.filter((n) => !n.read).length;

  async function markRead(id: number) {
    await api(`/api/notifications/${id}/read`, { method: "POST" });
    setNotifs((prev) => prev.map((n) => (n.id === id ? { ...n, read: true } : n)));
  }

  async function handleLogout() {
    await logout();
    navigate("/login");
  }

  async function handleDeleteAccount() {
    if (!window.confirm("Permanently delete your account and all resumes, interviews, and reports?")) return;
    await deleteAccount();
    navigate("/login");
  }

  const navLinkClass = ({ isActive }: { isActive: boolean }) =>
    `flex items-center gap-2 px-3 py-2 rounded-xl text-sm font-medium transition-colors ${
      isActive
        ? "bg-[#3454D1] text-white shadow-sm"
        : "text-[#172033]/75 hover:text-[#172033] hover:bg-[#FBE477]/35"
    }`;

  return (
    <div className="min-h-screen bg-[#FFFDF5] text-[#172033] flex flex-col">
      <header className="sticky top-0 z-30 border-b border-[#172033]/10 bg-[#FFFDF5]/95 backdrop-blur">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-4 sm:gap-6">
            <button
              type="button"
              onClick={() => setMobileMenuOpen((v) => !v)}
              className="md:hidden p-2 -ml-2 rounded-lg text-[#172033]/75 hover:text-[#172033] hover:bg-[#172033]/5 transition-colors"
              aria-label="Toggle navigation"
            >
              {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
            <Link to="/" className="flex items-center shrink-0">
              <BrandLogo variant="full" theme="light" size="sm" className="hidden sm:inline-flex" />
              <BrandLogo variant="symbol" size="sm" className="sm:hidden" />
            </Link>

            <nav className="hidden md:flex items-center gap-1">
              {user?.role === "candidate" && (
                <>
                  <NavLink to="/" end data-tour="nav-dashboard" className={navLinkClass}>
                    <LayoutDashboard className="w-4 h-4" />
                    Dashboard
                  </NavLink>
                  <NavLink to="/resumes" data-tour="nav-resumes" className={navLinkClass}>
                    <FileText className="w-4 h-4" />
                    Resumes
                  </NavLink>
                  <NavLink to="/interview" data-tour="nav-interview" className={navLinkClass}>
                    <Mic className="w-4 h-4" />
                    Interview Room
                  </NavLink>
                  <NavLink to="/results" data-tour="nav-results" className={navLinkClass}>
                    <Award className="w-4 h-4" />
                    Results
                  </NavLink>
                </>
              )}
              {(user?.role === "recruiter" || user?.role === "admin") && (
                <NavLink to="/recruiter" data-tour="nav-recruiter" className={navLinkClass}>
                  <Users className="w-4 h-4" />
                  Recruiter
                </NavLink>
              )}
              {user?.role === "admin" && (
                <NavLink to="/admin" data-tour="nav-admin" className={navLinkClass}>
                  <Shield className="w-4 h-4" />
                  Admin
                </NavLink>
              )}
            </nav>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            {!isInterviewActive && (
              <button
                type="button"
                onClick={() => setTourOpen(true)}
                className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl border border-[#172033]/15 bg-white hover:bg-[#FBE477]/40 text-xs font-semibold text-[#172033] transition-colors"
                title="Replay Hiro Guided Tour"
              >
                <Compass className="w-3.5 h-3.5 text-[#3454D1]" />
                <span className="hidden sm:inline">Tour</span>
              </button>
            )}

            <div className="relative">
              <button
                data-tour="notifications-btn"
                onClick={() => setShowNotifs((s) => !s)}
                className="relative p-2 rounded-lg text-[#172033]/75 hover:text-[#172033] hover:bg-[#172033]/5 transition-colors"
                title="Notifications"
              >
                <Bell className="w-5 h-5" />
                {unreadCount > 0 && (
                  <span className="absolute -top-0.5 -right-0.5 w-4 h-4 rounded-full bg-[#FF9275] text-[#172033] text-[10px] font-bold flex items-center justify-center">
                    {unreadCount}
                  </span>
                )}
              </button>

              {showNotifs && (
                <div className="absolute right-0 mt-2 w-80 rounded-2xl border border-[#172033]/15 bg-white shadow-2xl p-3 space-y-2 z-50">
                  <div className="flex items-center justify-between px-1">
                    <span className="text-xs font-semibold uppercase tracking-wider text-[#172033]/60">
                      Notifications
                    </span>
                    <button
                      onClick={() => setShowNotifs(false)}
                      className="text-xs text-[#172033]/60 hover:text-[#172033]"
                    >
                      Close
                    </button>
                  </div>
                  <div className="flex items-center justify-between gap-2 px-2 py-1.5 rounded-xl bg-[#FFFDF5] border border-[#172033]/10 text-[11px]">
                    <span className="font-medium text-[#172033]/75">Browser Push Alerts</span>
                    <button
                      type="button"
                      onClick={async () => {
                        if (pushActive) {
                          await disableBrowserPushNotifications();
                          setPushActive(false);
                          setPushMsg("Push notifications disabled for this device.");
                        } else {
                          const res = await enableBrowserPushNotifications();
                          setPushActive(res.ok);
                          setPushMsg(res.message);
                        }
                      }}
                      className={`px-2 py-0.5 rounded-lg font-semibold ${
                        pushActive ? "bg-emerald-50 text-emerald-700" : "bg-[#3454D1] text-white"
                      }`}
                    >
                      {pushActive ? "Enabled (Opt-out)" : "Enable Push"}
                    </button>
                  </div>
                  {pushMsg && <p className="text-[11px] text-[#172033]/65 px-1">{pushMsg}</p>}
                  {notifs.length === 0 ? (
                    <p className="text-sm text-[#172033]/60 py-4 text-center">No notifications yet.</p>
                  ) : (
                    <div className="max-h-72 overflow-y-auto space-y-2">
                      {notifs.map((n) => (
                        <div
                          key={n.id}
                          onClick={() => !n.read && markRead(n.id)}
                          className={`p-2.5 rounded-xl border text-sm cursor-pointer transition-colors ${
                            n.read
                              ? "border-[#172033]/10 bg-[#FFFDF5] text-[#172033]/60"
                              : "border-[#3454D1]/30 bg-[#C4B5FD]/20 text-[#172033]"
                          }`}
                        >
                          <div className="font-semibold text-xs text-[#3454D1]">{n.title}</div>
                          <div className="text-xs mt-0.5">{n.body}</div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>

            <div className="hidden sm:flex flex-col items-end text-right">
              <span className="text-sm font-semibold text-[#172033]">
                {user?.full_name || user?.email}
              </span>
              <span className="text-[11px] uppercase tracking-wider text-[#3454D1] font-bold">
                {user?.role}
              </span>
            </div>

            <button
              onClick={handleLogout}
              className="p-2 rounded-lg text-[#172033]/75 hover:text-[#172033] hover:bg-[#172033]/5 transition-colors"
              title="Sign out"
            >
              <LogOut className="w-4 h-4" />
            </button>
            <button
              onClick={handleDeleteAccount}
              className="p-2 rounded-lg text-[#172033]/50 hover:text-rose-600 hover:bg-rose-50 transition-colors"
              title="Delete account"
            >
              <Trash2 className="w-4 h-4" />
            </button>
          </div>
        </div>
        {mobileMenuOpen && (
          <nav className="md:hidden border-t border-[#172033]/10 bg-[#FFFDF5] px-4 py-3 space-y-1">
            {user?.role === "candidate" && (
              <>
                <NavLink to="/" end onClick={() => setMobileMenuOpen(false)} className={navLinkClass}>
                  <LayoutDashboard className="w-4 h-4" />
                  Dashboard
                </NavLink>
                <NavLink to="/resumes" onClick={() => setMobileMenuOpen(false)} className={navLinkClass}>
                  <FileText className="w-4 h-4" />
                  Resumes
                </NavLink>
                <NavLink to="/interview" onClick={() => setMobileMenuOpen(false)} className={navLinkClass}>
                  <Mic className="w-4 h-4" />
                  Interview Room
                </NavLink>
                <NavLink to="/results" onClick={() => setMobileMenuOpen(false)} className={navLinkClass}>
                  <Award className="w-4 h-4" />
                  Results
                </NavLink>
              </>
            )}
            {(user?.role === "recruiter" || user?.role === "admin") && (
              <NavLink to="/recruiter" onClick={() => setMobileMenuOpen(false)} className={navLinkClass}>
                <Users className="w-4 h-4" />
                Recruiter
              </NavLink>
            )}
            {user?.role === "admin" && (
              <NavLink to="/admin" onClick={() => setMobileMenuOpen(false)} className={navLinkClass}>
                <Shield className="w-4 h-4" />
                Admin
              </NavLink>
            )}
          </nav>
        )}
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6">
        {user && user.email_verified === false && (
          <div className="mb-5 rounded-xl border border-[#FF9275]/60 bg-[#FBE477]/35 px-4 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs text-[#172033]">
            <span>{verifyMsg || "Your email address is not verified yet."}</span>
            <button
              onClick={resendVerification}
              className="px-3 py-1 rounded-lg bg-[#3454D1] hover:bg-[#2742B0] text-white font-semibold"
            >
              Resend verification email
            </button>
          </div>
        )}
        <Outlet />
      </main>

      <footer className="border-t border-[#172033]/10 bg-[#FFFDF5] py-5 px-4 sm:px-6 mt-auto">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-[#172033]/60">
          <div className="flex items-center gap-3">
            <BrandLogo variant="full" theme="light" size="xs" />
            <span className="hidden sm:inline text-[#172033]/30">|</span>
            <span>Career Studio • Interview Intelligence Platform</span>
          </div>
          <span>Practice decision-support only • All rights reserved</span>
        </div>
      </footer>

      <GuidedTour open={tourOpen && !isInterviewActive} user={user} onClose={() => setTourOpen(false)} />
      <ReturningWelcome open={welcomeOpen && !tourOpen && !isInterviewRoute && !isInterviewActive} user={user} onDone={() => setWelcomeOpen(false)} />
    </div>
  );
}
