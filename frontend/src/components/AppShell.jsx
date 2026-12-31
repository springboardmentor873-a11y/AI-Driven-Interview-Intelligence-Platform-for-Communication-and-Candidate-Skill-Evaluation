import { useState, useEffect } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  LayoutDashboard,
  FileText,
  Mic,
  UserCog,
  Users,
  Cpu,
  BarChart3,
  TrendingUp,
  Layers,
  Search,
  Bell,
  LogOut,
  Menu,
  X,
  ChevronDown,
  Sparkles,
  CheckCircle2,
  Compass,
  Command,
} from 'lucide-react';
import api from '../api';
import { BrandMark } from './LuminousUI';
import { useProductTour } from './ProductTour';
import CommandPalette from './CommandPalette';

export default function AppShell({
  user,
  pageTitle,
  searchValue = '',
  onSearchChange = null,
  searchPlaceholder = 'Search...',
  notifications = [],
  tourKey = null,
  autoStartTour = false,
  children,
}) {
  const location = useLocation();
  const nav = useNavigate();
  const { startTour } = useProductTour();

  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [liveNotifs, setLiveNotifs] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);

  // Auto-launch onboarding tour on first visit for this page/role
  useEffect(() => {
    if (!user || !tourKey || !autoStartTour) return undefined;
    const t = setTimeout(() => {
      startTour(tourKey, { force: false });
    }, 650);
    return () => clearTimeout(t);
  }, [user, tourKey, autoStartTour, startTour]);

  // Global Ctrl+K / Cmd+K shortcut for Command Palette
  useEffect(() => {
    const onKeyDown = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setPaletteOpen((v) => !v);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  useEffect(() => {
    let active = true;
    if (!user) return undefined;
    const fetchNotifs = async () => {
      try {
        const { data } = await api.get('/notifications/');
        if (active) {
          setLiveNotifs(data.notifications || []);
          setUnreadCount(data.unread_count || 0);
        }
      } catch {
        // Optional notification polling
      }
    };
    fetchNotifs();
    return () => {
      active = false;
    };
  }, [user, location.pathname]);

  const handleMarkAllRead = async () => {
    try {
      await api.post('/notifications/read-all/');
      setLiveNotifs((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnreadCount(0);
    } catch {
      // Ignore transient error
    }
  };

  const handleClickNotification = async (notif) => {
    if (notif.id && !notif.is_read) {
      try {
        await api.post(`/notifications/${notif.id}/read/`);
        setLiveNotifs((prev) => prev.map((n) => (n.id === notif.id ? { ...n, is_read: true } : n)));
        setUnreadCount((c) => Math.max(0, c - 1));
      } catch {
        // Ignore transient error
      }
    }
    setNotifOpen(false);
    if (notif.link) {
      nav(notif.link);
    }
  };

  const handleLogout = async () => {
    const refresh = localStorage.getItem('refresh');
    if (refresh) {
      try {
        await api.post('/auth/logout/', { refresh });
      } catch {
        // Ignore expired/blacklisted token during client logout
      }
    }
    localStorage.removeItem('access');
    localStorage.removeItem('refresh');
    nav('/login');
  };

  const role = user?.role || 'candidate';

  const navGroups =
    role === 'candidate'
      ? [
          {
            label: 'Workspace',
            items: [
              { to: '/dashboard', label: 'Overview', icon: LayoutDashboard },
              { to: '/resumes', label: 'Resumes & Skills', icon: FileText },
              { to: '/interview/setup', label: 'Mock Interview', icon: Mic, badge: 'AI' },
              { to: '/analytics', label: 'Analytics & Reminders', icon: TrendingUp },
            ],
          },
          {
            label: 'Preferences',
            items: [{ to: '/profile', label: 'Profile & Security', icon: UserCog }],
          },
        ]
      : role === 'recruiter'
      ? [
          {
            label: 'Enterprise Talent',
            items: [
              { to: '/dashboard', label: 'Analytics Overview', icon: BarChart3 },
              { to: '/dashboard#pipeline', label: 'Candidate Pipeline', icon: Users },
              { to: '/recruiter/templates', label: 'Templates & Monitor', icon: Layers },
            ],
          },
          {
            label: 'Account',
            items: [{ to: '/profile', label: 'Recruiter Profile', icon: UserCog }],
          },
        ]
      : [
          {
            label: 'Administration',
            items: [
              { to: '/dashboard', label: 'System Overview', icon: LayoutDashboard },
              { to: '/dashboard#users', label: 'User Management', icon: Users },
              { to: '/dashboard#ai-config', label: 'AI Engine Config', icon: Cpu },
            ],
          },
          {
            label: 'Preferences',
            items: [{ to: '/profile', label: 'Admin Account', icon: UserCog }],
          },
        ];

  const isActive = (to) => {
    const [basePath, hash] = to.split('#');
    if (hash) {
      return location.pathname === basePath && location.hash === `#${hash}`;
    }
    if (to === '/dashboard') {
      return location.pathname === '/dashboard' && !location.hash;
    }
    return location.pathname.startsWith(basePath);
  };

  const initials = (user?.username || 'U').slice(0, 2).toUpperCase();

  const defaultNotifs =
    liveNotifs.length > 0
      ? liveNotifs
      : notifications.length > 0
      ? notifications
      : [
          { title: 'Luminous AI Ready', message: 'Groq LLM + Whisper + MediaPipe active', is_read: true },
          { title: 'Role Workspace', message: `Signed in with ${role} access controls`, is_read: true },
        ];

  const SidebarContent = (
    <div className="flex flex-col h-full bg-white border-r border-[#E8EAF2]">
      <div className="h-16 px-5 flex items-center justify-between border-b border-[#E8EAF2]">
        <Link to="/dashboard" onClick={() => setMobileOpen(false)}>
          <BrandMark />
        </Link>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          className="lg:hidden p-1.5 rounded-lg text-[#737B91] hover:bg-[#F7F8FC] cursor-pointer"
          aria-label="Close sidebar"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <nav data-tour="sidebar-nav" className="flex-1 overflow-y-auto px-3 py-5 space-y-6">
        {navGroups.map((group) => (
          <div key={group.label} className="space-y-1.5">
            <div className="px-3 text-[11px] font-semibold uppercase tracking-wider text-[#9AA2B2]">
              {group.label}
            </div>
            <div className="space-y-1">
              {group.items.map((item) => {
                const Icon = item.icon;
                const active = isActive(item.to);
                return (
                  <Link
                    key={item.to}
                    to={item.to}
                    onClick={() => setMobileOpen(false)}
                    className={`group relative flex items-center justify-between px-3 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 ${
                      active
                        ? 'bg-[#F0EEFF] text-[#635BEB] font-semibold'
                        : 'text-[#737B91] hover:text-[#20243A] hover:bg-[#F7F8FC]'
                    }`}
                  >
                    <div className="flex items-center gap-3">
                      {active && (
                        <motion.span
                          layoutId="sidebarActiveBar"
                          className="absolute left-0 top-2 bottom-2 w-1 rounded-r-full bg-brand-gradient"
                        />
                      )}
                      <Icon
                        className={`w-4 h-4 transition-colors ${
                          active ? 'text-[#635BEB]' : 'text-[#9AA2B2] group-hover:text-[#635BEB]'
                        }`}
                      />
                      <span>{item.label}</span>
                    </div>
                    {item.badge && (
                      <span className="px-2 py-0.5 text-[10px] font-bold rounded-full bg-ai-gradient text-white">
                        {item.badge}
                      </span>
                    )}
                  </Link>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      {/* AI Engine Status Tile + Replay Tour Button */}
      <div className="p-4 border-t border-[#E8EAF2] space-y-2.5">
        {tourKey && (
          <button
            type="button"
            onClick={() => {
              setMobileOpen(false);
              startTour(tourKey, { force: true });
            }}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-xl bg-[#F0EEFF] text-[#635BEB] border border-[#DCD7FE] hover:bg-[#E5E1FF] text-xs font-bold transition cursor-pointer"
          >
            <Compass className="w-3.5 h-3.5" />
            <span>Guided Tour</span>
          </button>
        )}

        <div className="rounded-2xl p-3.5 bg-soft-gradient border border-[#E2DEFF] space-y-1.5">
          <div className="flex items-center justify-between">
            <span className="inline-flex items-center gap-1.5 text-xs font-bold text-[#635BEB]">
              <Sparkles className="w-3.5 h-3.5" />
              Luminous AI Engine
            </span>
            <span className="w-2 h-2 rounded-full bg-[#20BFA5]" title="Operational" />
          </div>
          <p className="text-[11px] text-[#737B91] leading-relaxed">
            Groq LPU inference, Whisper STT &amp; MediaPipe gaze tracking active.
          </p>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-[#F7F8FC] text-[#20243A] flex">
      {/* Desktop Fixed Sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 sticky top-0 h-screen z-30">
        {SidebarContent}
      </aside>

      {/* Mobile Drawer Sidebar */}
      <AnimatePresence>
        {mobileOpen && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setMobileOpen(false)}
              className="fixed inset-0 bg-[#15172B]/40 backdrop-blur-xs z-40 lg:hidden"
            />
            <motion.aside
              initial={{ x: -270 }}
              animate={{ x: 0 }}
              exit={{ x: -270 }}
              transition={{ type: 'spring', damping: 28, stiffness: 280 }}
              className="fixed inset-y-0 left-0 w-64 z-50 lg:hidden"
            >
              {SidebarContent}
            </motion.aside>
          </>
        )}
      </AnimatePresence>

      {/* Main Content Shell */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Minimal Header */}
        <header className="sticky top-0 z-20 h-16 bg-white/85 backdrop-blur-md border-b border-[#E8EAF2] px-4 sm:px-6 lg:px-8 flex items-center justify-between gap-4 print:hidden">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-xl border border-[#E8EAF2] text-[#20243A] hover:bg-[#F7F8FC] cursor-pointer"
              aria-label="Open navigation"
            >
              <Menu className="w-5 h-5" />
            </button>

            {pageTitle && (
              <h2 className="hidden sm:block font-display text-sm font-semibold text-[#20243A] truncate">
                {pageTitle}
              </h2>
            )}
          </div>

          <div className="flex items-center gap-2.5 ml-auto">
            {/* Search Area (when page provides search handler) */}
            {onSearchChange && (
              <div className="relative hidden md:block w-56 lg:w-64">
                <Search className="w-4 h-4 text-[#9AA2B2] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type="text"
                  value={searchValue}
                  onChange={(e) => onSearchChange(e.target.value)}
                  placeholder={searchPlaceholder}
                  className="w-full pl-9 pr-3 py-1.5 text-xs bg-[#F7F8FC] border border-[#E8EAF2] rounded-xl text-[#20243A] placeholder-[#9AA2B2] focus:outline-none focus:ring-2 focus:ring-[#635BEB]/25 focus:border-[#635BEB] transition"
                />
              </div>
            )}

            {/* Command Palette Quick Jump Button */}
            <button
              type="button"
              data-tour="command-trigger"
              onClick={() => setPaletteOpen(true)}
              className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl border border-[#E8EAF2] bg-[#F7F8FC] hover:bg-[#F0EEFF] hover:border-[#DCD7FE] text-[11px] font-semibold text-[#737B91] hover:text-[#635BEB] transition cursor-pointer"
              title="Open Command Palette (Ctrl+K)"
            >
              <Command className="w-3.5 h-3.5" />
              <span>Quick Jump</span>
              <kbd className="px-1.5 py-0.5 rounded bg-white border border-[#E8EAF2] text-[10px] font-mono text-[#9AA2B2]">
                Ctrl K
              </kbd>
            </button>

            {/* Replay Tour Pill */}
            {tourKey && (
              <button
                type="button"
                onClick={() => startTour(tourKey, { force: true })}
                className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl border border-[#DCD7FE] bg-[#F0EEFF] hover:bg-[#E5E1FF] text-[11px] font-bold text-[#635BEB] transition cursor-pointer"
                title="Start Guided Feature Tour"
              >
                <Compass className="w-3.5 h-3.5" />
                <span className="hidden sm:inline">Tour</span>
              </button>
            )}

            {/* Notifications Popover */}
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  setNotifOpen((v) => !v);
                  setProfileOpen(false);
                }}
                className="relative p-2 rounded-xl border border-[#E8EAF2] bg-white text-[#737B91] hover:text-[#20243A] hover:bg-[#F7F8FC] transition cursor-pointer"
                aria-label="Notifications"
              >
                <Bell className="w-4 h-4" />
                {unreadCount > 0 ? (
                  <span className="absolute -top-1 -right-1 min-w-[16px] h-4 px-1 rounded-full bg-[#635BEB] text-white text-[10px] font-bold flex items-center justify-center tabular-nums">
                    {unreadCount}
                  </span>
                ) : (
                  <span className="absolute top-1.5 right-1.5 w-1.5 h-1.5 rounded-full bg-[#20BFA5]" />
                )}
              </button>

              <AnimatePresence>
                {notifOpen && (
                  <motion.div
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: 6 }}
                    className="absolute right-0 mt-2 w-80 bg-white rounded-2xl border border-[#E8EAF2] shadow-[0_12px_32px_rgba(21,23,43,0.1)] p-3 space-y-2 z-50"
                  >
                    <div className="flex items-center justify-between px-1">
                      <span className="text-xs font-bold text-[#20243A]">Notifications &amp; Alerts</span>
                      {unreadCount > 0 && (
                        <button
                          type="button"
                          onClick={handleMarkAllRead}
                          className="text-[11px] font-semibold text-[#635BEB] hover:underline cursor-pointer"
                        >
                          Mark all read
                        </button>
                      )}
                    </div>
                    <div className="max-h-72 overflow-y-auto space-y-1.5">
                      {defaultNotifs.map((n, idx) => (
                        <button
                          key={n.id || idx}
                          type="button"
                          onClick={() => handleClickNotification(n)}
                          className={`w-full text-left flex items-start gap-2.5 p-2.5 rounded-xl text-xs transition cursor-pointer ${
                            n.is_read === false
                              ? 'bg-[#F0EEFF]/80 border border-[#DCD7FE]'
                              : 'bg-[#F7F8FC] hover:bg-[#F0EEFF]/40'
                          }`}
                        >
                          <CheckCircle2
                            className={`w-4 h-4 shrink-0 mt-0.5 ${
                              n.is_read === false ? 'text-[#635BEB]' : 'text-[#20BFA5]'
                            }`}
                          />
                          <div>
                            <div className="font-semibold text-[#20243A]">{n.title}</div>
                            <div className="text-[#737B91] leading-snug">{n.message || n.desc}</div>
                          </div>
                        </button>
                      ))}
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>

            {/* User Profile Menu */}
            {user && (
              <div className="relative">
                <button
                  type="button"
                  onClick={() => {
                    setProfileOpen((v) => !v);
                    setNotifOpen(false);
                  }}
                  className="flex items-center gap-2.5 pl-2 pr-3 py-1.5 rounded-xl border border-[#E8EAF2] bg-white hover:bg-[#F7F8FC] transition cursor-pointer"
                >
                  <div className="w-7 h-7 rounded-lg bg-brand-gradient text-white text-xs font-bold flex items-center justify-center">
                    {initials}
                  </div>
                  <div className="hidden sm:block text-left leading-tight">
                    <div className="text-xs font-semibold text-[#20243A]">{user.username}</div>
                    <div className="text-[10px] font-medium text-[#635BEB] capitalize">{user.role}</div>
                  </div>
                  <ChevronDown className="w-3.5 h-3.5 text-[#9AA2B2]" />
                </button>

                <AnimatePresence>
                  {profileOpen && (
                    <motion.div
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: 6 }}
                      className="absolute right-0 mt-2 w-48 bg-white rounded-2xl border border-[#E8EAF2] shadow-[0_12px_32px_rgba(21,23,43,0.1)] p-1.5 z-50"
                    >
                      <Link
                        to="/profile"
                        onClick={() => setProfileOpen(false)}
                        className="flex items-center gap-2 px-3 py-2 rounded-xl text-xs font-medium text-[#20243A] hover:bg-[#F0EEFF] hover:text-[#635BEB] transition"
                      >
                        <UserCog className="w-3.5 h-3.5" />
                        Profile &amp; Settings
                      </Link>
                      <button
                        type="button"
                        onClick={handleLogout}
                        className="w-full flex items-center gap-2 px-3 py-2 rounded-xl text-xs font-medium text-[#C24554] hover:bg-[#FFF1F3] transition cursor-pointer"
                      >
                        <LogOut className="w-3.5 h-3.5" />
                        Sign Out
                      </button>
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
            )}
          </div>
        </header>

        <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-7">
          {children}
        </main>
      </div>

      <CommandPalette
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
        user={user}
        tourKey={tourKey}
      />
    </div>
  );
}
