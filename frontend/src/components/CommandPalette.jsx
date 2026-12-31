import { useState, useEffect, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Search,
  LayoutDashboard,
  FileText,
  Mic,
  TrendingUp,
  Layers,
  UserCog,
  Compass,
  LogOut,
  CornerDownLeft,
  X,
} from 'lucide-react';
import { useProductTour } from './ProductTour';
import api from '../api';

export default function CommandPalette({ open, onClose, user, tourKey }) {
  const [query, setQuery] = useState('');
  const [selectedIdx, setSelectedIdx] = useState(0);
  const nav = useNavigate();
  const { startTour } = useProductTour();

  const role = user?.role || 'candidate';

  const actions = useMemo(() => {
    const base = [
      {
        id: 'dashboard',
        label: 'Go to Dashboard Overview',
        group: 'Navigation',
        icon: LayoutDashboard,
        run: () => nav('/dashboard'),
      },
      {
        id: 'tour',
        label: 'Start Guided Product Tour',
        group: 'Help & Onboarding',
        icon: Compass,
        badge: 'Guide',
        run: () => {
          if (tourKey) startTour(tourKey, { force: true });
        },
      },
      {
        id: 'profile',
        label: 'Profile & Password Security',
        group: 'Preferences',
        icon: UserCog,
        run: () => nav('/profile'),
      },
    ];

    if (role === 'candidate') {
      base.splice(
        1,
        0,
        {
          id: 'interview',
          label: 'Launch AI Mock Interview',
          group: 'Quick Actions',
          icon: Mic,
          badge: 'AI',
          run: () => nav('/interview/setup'),
        },
        {
          id: 'resumes',
          label: 'Resume Intelligence & Skill Studio',
          group: 'Navigation',
          icon: FileText,
          run: () => nav('/resumes'),
        },
        {
          id: 'analytics',
          label: 'Skill Analytics & Weak-Area Prediction',
          group: 'Insights',
          icon: TrendingUp,
          run: () => nav('/analytics'),
        }
      );
    } else if (role === 'recruiter') {
      base.splice(1, 0, {
        id: 'templates',
        label: 'Interview Templates & Live Monitor',
        group: 'Enterprise',
        icon: Layers,
        run: () => nav('/recruiter/templates'),
      });
    }

    base.push({
      id: 'logout',
      label: 'Sign Out of InterviewAI',
      group: 'Account',
      icon: LogOut,
      danger: true,
      run: async () => {
        const refresh = localStorage.getItem('refresh');
        if (refresh) {
          try {
            await api.post('/auth/logout/', { refresh });
          } catch {
            // ignore
          }
        }
        localStorage.removeItem('access');
        localStorage.removeItem('refresh');
        nav('/login');
      },
    });

    return base;
  }, [nav, role, startTour, tourKey]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return actions;
    return actions.filter(
      (a) => a.label.toLowerCase().includes(q) || a.group.toLowerCase().includes(q)
    );
  }, [actions, query]);

  const closeAndReset = () => {
    setQuery('');
    setSelectedIdx(0);
    onClose();
  };

  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => {
      if (e.key === 'Escape') {
        setQuery('');
        setSelectedIdx(0);
        onClose();
      } else if (e.key === 'ArrowDown') {
        e.preventDefault();
        setSelectedIdx((i) => Math.min(filtered.length - 1, i + 1));
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        setSelectedIdx((i) => Math.max(0, i - 1));
      } else if (e.key === 'Enter' && filtered[selectedIdx]) {
        e.preventDefault();
        const target = filtered[selectedIdx];
        setQuery('');
        setSelectedIdx(0);
        onClose();
        target.run();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, filtered, selectedIdx, onClose]);

  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-[110] flex items-start justify-center pt-[12vh] px-4 print:hidden">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={closeAndReset}
            className="fixed inset-0 bg-[#15172B]/55 backdrop-blur-[3px]"
          />

          <motion.div
            initial={{ opacity: 0, y: -12, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -8, scale: 0.97 }}
            transition={{ type: 'spring', damping: 26, stiffness: 320 }}
            className="relative w-full max-w-lg luminous-gradient-border bg-white shadow-[0_28px_70px_rgba(21,23,43,0.3)] overflow-hidden"
          >
            <div className="flex items-center gap-3 px-4 py-3.5 border-b border-[#E8EAF2]">
              <Search className="w-4 h-4 text-[#635BEB] shrink-0" />
              <input
                autoFocus
                value={query}
                onChange={(e) => {
                  setQuery(e.target.value);
                  setSelectedIdx(0);
                }}
                placeholder="Jump to a page, start a tour, or run an action..."
                className="flex-1 text-sm text-[#20243A] placeholder-[#9AA2B2] focus:outline-none bg-transparent"
              />
              <button
                type="button"
                onClick={closeAndReset}
                className="p-1 rounded-lg text-[#9AA2B2] hover:bg-[#F7F8FC] hover:text-[#20243A] cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="max-h-80 overflow-y-auto p-2 space-y-1">
              {filtered.length === 0 ? (
                <div className="py-8 text-center text-xs text-[#9AA2B2]">
                  No matching commands found.
                </div>
              ) : (
                filtered.map((item, idx) => {
                  const Icon = item.icon;
                  const active = idx === selectedIdx;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onMouseEnter={() => setSelectedIdx(idx)}
                      onClick={() => {
                        closeAndReset();
                        item.run();
                      }}
                      className={`w-full flex items-center justify-between px-3 py-2.5 rounded-xl text-left text-xs transition cursor-pointer ${
                        active
                          ? item.danger
                            ? 'bg-[#FFF1F3] text-[#C24554]'
                            : 'bg-[#F0EEFF] text-[#635BEB]'
                          : item.danger
                          ? 'text-[#C24554]'
                          : 'text-[#20243A] hover:bg-[#F7F8FC]'
                      }`}
                    >
                      <div className="flex items-center gap-3">
                        <div
                          className={`w-7 h-7 rounded-lg flex items-center justify-center ${
                            active
                              ? item.danger
                                ? 'bg-[#FFE4E8] text-[#C24554]'
                                : 'bg-brand-gradient text-white'
                              : 'bg-[#F7F8FC] text-[#737B91]'
                          }`}
                        >
                          <Icon className="w-3.5 h-3.5" />
                        </div>
                        <div>
                          <div className="font-semibold">{item.label}</div>
                          <div className="text-[10px] text-[#9AA2B2]">{item.group}</div>
                        </div>
                      </div>

                      <div className="flex items-center gap-2">
                        {item.badge && (
                          <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-ai-gradient text-white">
                            {item.badge}
                          </span>
                        )}
                        {active && <CornerDownLeft className="w-3.5 h-3.5 opacity-70" />}
                      </div>
                    </button>
                  );
                })
              )}
            </div>

            <div className="px-4 py-2 bg-[#F7F8FC] border-t border-[#E8EAF2] flex items-center justify-between text-[10px] text-[#9AA2B2]">
              <span>Use ↑ ↓ to navigate • Enter to select</span>
              <span>Esc to close</span>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}
