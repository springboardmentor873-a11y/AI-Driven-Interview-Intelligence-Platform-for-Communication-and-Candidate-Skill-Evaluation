import { useEffect, useState, useMemo } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Sparkles,
  FileText,
  Mic,
  Award,
  Trash2,
  ArrowRight,
  Users,
  Activity,
  Cpu,
  CheckCircle2,
  TrendingUp,
  Layers,
  Shield,
  Download,
  X,
  Check,
} from 'lucide-react';
import api from '../api';
import AppShell from '../components/AppShell';
import {
  AIBadge,
  LuminousButton,
  PageMotion,
  TrendLineChart,
  ComparisonBarChart,
  DistributionDonutChart,
  RadarComparisonChart,
  AnimatedNumber,
  WorkspaceSkeleton,
} from '../components/LuminousUI';
import { useToast } from '../components/ToastProvider';
import { useConfirm } from '../components/ConfirmProvider';
import { RATING_STYLES } from '../theme/tokens';

export default function Dashboard() {
  const [user, setUser] = useState(null);
  const [sessions, setSessions] = useState([]);
  const [resumeCount, setResumeCount] = useState(0);
  const [recruiterData, setRecruiterData] = useState(null);
  const [adminData, setAdminData] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [recruiterFilter, setRecruiterFilter] = useState('all');
  const [compareIds, setCompareIds] = useState([]);
  const [selectedCandidate, setSelectedCandidate] = useState(null);
  const [loading, setLoading] = useState(true);
  const nav = useNavigate();
  const toast = useToast();
  const confirm = useConfirm();

  const toggleCompareCandidate = (candId) => {
    setCompareIds((prev) => {
      if (prev.includes(candId)) return prev.filter((id) => id !== candId);
      if (prev.length >= 3) {
        toast.info('Comparison limit reached', 'Showing the 3 most recently selected candidates.');
        return [...prev.slice(1), candId];
      }
      return [...prev, candId];
    });
  };

  const handleDeleteSession = async (sessionId) => {
    const ok = await confirm({
      title: 'Delete Interview Session?',
      message: 'This will permanently delete the mock interview session, transcript, and evaluation report.',
      confirmLabel: 'Delete Session',
      variant: 'danger',
    });
    if (!ok) return;
    try {
      await api.delete(`/interviews/sessions/${sessionId}/`);
      setSessions((prev) => prev.filter((item) => item.id !== sessionId));
      toast.success('Session Deleted', 'Interview session and evaluation report removed.');
    } catch {
      toast.error('Delete Failed', 'Could not delete this interview session.');
    }
  };

  const handleToggleUserActive = async (targetUser) => {
    try {
      const { data } = await api.patch(`/auth/admin/users/${targetUser.id}/`, {
        is_active: !targetUser.is_active,
      });
      setAdminData((prev) => ({
        ...prev,
        users: prev.users.map((u) => (u.id === data.id ? { ...u, is_active: data.is_active } : u)),
      }));
      toast.success(
        data.is_active ? 'Account Activated' : 'Account Deactivated',
        `${targetUser.username} is now ${data.is_active ? 'active' : 'inactive'}.`
      );
    } catch {
      toast.error('Update Failed', 'Unable to change account status.');
    }
  };

  useEffect(() => {
    const fetchUserAndData = async () => {
      try {
        const { data: userData } = await api.get('/auth/me/');
        setUser(userData);
        if (userData.role === 'candidate') {
          try {
            const [sessionRes, resRes] = await Promise.all([
              api.get('/interviews/sessions/'),
              api.get('/resumes/'),
            ]);
            setSessions(sessionRes.data || []);
            setResumeCount((resRes.data || []).length);
          } catch (sessionErr) {
            console.warn('Failed to load candidate data:', sessionErr);
          }
        } else if (userData.role === 'recruiter') {
          try {
            const { data: recRes } = await api.get('/auth/recruiter/analytics/');
            setRecruiterData(recRes);
          } catch (recErr) {
            console.warn('Failed to load recruiter analytics:', recErr);
          }
        } else if (userData.role === 'admin') {
          try {
            const { data: admRes } = await api.get('/auth/admin/overview/');
            setAdminData(admRes);
          } catch (admErr) {
            console.warn('Failed to load admin overview:', admErr);
          }
        }
      } catch {
        localStorage.removeItem('access');
        localStorage.removeItem('refresh');
        nav('/');
      } finally {
        setLoading(false);
      }
    };
    fetchUserAndData();
  }, [nav]);

  const candidateMetrics = useMemo(() => {
    const evaluated = sessions
      .filter((s) => s.overall_score !== null && s.overall_score !== undefined)
      .slice()
      .reverse();

    const trendPoints = evaluated.map((s, idx) => ({
      label: `#${idx + 1}`,
      value: Math.round(Number(s.overall_score || 0)),
      sublabel: s.target_role,
    }));

    const avgScore = evaluated.length
      ? Math.round((evaluated.reduce((acc, s) => acc + Number(s.overall_score || 0), 0) / evaluated.length) * 10) / 10
      : 0;

    const completedCount = sessions.filter((s) => s.status === 'completed').length;
    const activeCount = sessions.length - completedCount;

    const filtered = sessions.filter((s) => {
      const q = searchQuery.trim().toLowerCase();
      if (!q) return true;
      return (
        (s.target_role || '').toLowerCase().includes(q) ||
        (s.interview_type || '').toLowerCase().includes(q) ||
        (s.status || '').toLowerCase().includes(q)
      );
    });

    return { evaluated, trendPoints, avgScore, completedCount, activeCount, filtered };
  }, [sessions, searchQuery]);

  const recruiterMetrics = useMemo(() => {
    const list = recruiterData?.candidates || [];
    const filtered = list.filter((c) => {
      const q = searchQuery.trim().toLowerCase();
      const matchesSearch =
        !q ||
        (c.username || '').toLowerCase().includes(q) ||
        (c.email || '').toLowerCase().includes(q) ||
        (c.skills || []).some((sk) => sk.toLowerCase().includes(q));
      const matchesFilter =
        recruiterFilter === 'all'
          ? true
          : recruiterFilter === 'evaluated'
          ? c.overall_score !== null
          : c.overall_score === null;
      return matchesSearch && matchesFilter;
    });

    const evaluatedCands = list.filter((c) => c.overall_score !== null);
    const barItems = evaluatedCands.slice(0, 6).map((c) => ({
      label: c.username,
      value: c.overall_score,
      tone: c.overall_score >= 85 ? 'teal' : c.overall_score >= 70 ? 'indigo' : 'amber',
    }));

    const ratingCounts = { Excellent: 0, Good: 0, Average: 0, Other: 0 };
    evaluatedCands.forEach((c) => {
      if (c.performance_rating === 'Excellent') ratingCounts.Excellent += 1;
      else if (c.performance_rating === 'Good') ratingCounts.Good += 1;
      else if (c.performance_rating === 'Average') ratingCounts.Average += 1;
      else ratingCounts.Other += 1;
    });

    const donutSegments = [
      { label: 'Excellent', value: ratingCounts.Excellent, color: '#20BFA5' },
      { label: 'Good', value: ratingCounts.Good, color: '#635BEB' },
      { label: 'Average', value: ratingCounts.Average, color: '#F5B94C' },
      { label: 'Needs Focus', value: ratingCounts.Other, color: '#F47C88' },
    ].filter((s) => s.value > 0);

    return { filtered, barItems, donutSegments, evaluatedCount: evaluatedCands.length };
  }, [recruiterData, searchQuery, recruiterFilter]);

  const adminUsersFiltered = useMemo(() => {
    const users = adminData?.users || [];
    const q = searchQuery.trim().toLowerCase();
    if (!q) return users;
    return users.filter(
      (u) =>
        (u.username || '').toLowerCase().includes(q) ||
        (u.email || '').toLowerCase().includes(q) ||
        (u.role || '').toLowerCase().includes(q)
    );
  }, [adminData, searchQuery]);

  if (loading) {
    return <WorkspaceSkeleton />;
  }

  if (!user) return null;

  const pageTitle =
    user.role === 'candidate'
      ? 'Candidate Workspace'
      : user.role === 'recruiter'
      ? 'Enterprise Talent Analytics'
      : 'Platform Administration';

  const tourKey =
    user.role === 'candidate'
      ? 'candidate_dashboard'
      : user.role === 'recruiter'
      ? 'recruiter_dashboard'
      : 'admin_dashboard';

  return (
    <AppShell
      user={user}
      pageTitle={pageTitle}
      tourKey={tourKey}
      autoStartTour
      searchValue={searchQuery}
      onSearchChange={setSearchQuery}
      searchPlaceholder={
        user.role === 'candidate'
          ? 'Search sessions by role or round...'
          : user.role === 'recruiter'
          ? 'Filter candidates or skills...'
          : 'Search users by name or role...'
      }
    >
      <PageMotion className="space-y-7">
        {/* Hero Welcome Banner */}
        <section className="relative overflow-hidden rounded-[20px] bg-white border border-[#E8EAF2] p-6 sm:p-8 shadow-[0_6px_24px_rgba(99,91,235,0.05)]">
          <div
            className="absolute -right-12 -top-12 w-64 h-64 rounded-full blur-3xl opacity-35 pointer-events-none"
            style={{ background: 'radial-gradient(circle, #635BEB 0%, #38BDF8 45%, transparent 72%)' }}
          />
          <div className="relative z-10 flex flex-col md:flex-row justify-between items-start md:items-center gap-5">
            <div className="space-y-2">
              <div className="flex items-center gap-2.5 flex-wrap">
                <AIBadge tone={user.role === 'recruiter' ? 'cyan' : 'violet'}>
                  {user.role} Workspace
                </AIBadge>
                <span className="text-xs text-[#737B91]">{user.email}</span>
              </div>
              <h1 className="font-display text-2xl sm:text-3xl font-extrabold text-[#20243A] tracking-tight">
                Welcome back, {user.username}
              </h1>
              <p className="text-sm text-[#737B91] max-w-2xl">
                {user.role === 'candidate'
                  ? 'Sharpen your technical, communication, and composure skills with real-time AI coaching.'
                  : user.role === 'recruiter'
                  ? 'Evaluate candidate readiness, extracted skills, and multi-factor AI interview benchmarks.'
                  : 'Monitor platform adoption, user accounts, and AI inference configuration.'}
              </p>
            </div>

            {user.role === 'candidate' && (
              <div className="flex flex-wrap gap-3 shrink-0">
                <Link to="/resumes">
                  <LuminousButton variant="secondary" icon={FileText}>
                    Manage Resumes
                  </LuminousButton>
                </Link>
                <Link to="/interview/setup">
                  <LuminousButton variant="primary" icon={Mic}>
                    Start Mock Interview
                  </LuminousButton>
                </Link>
              </div>
            )}
          </div>
        </section>

        {/* ===================== CANDIDATE VIEW ===================== */}
        {user.role === 'candidate' && (
          <div className="space-y-7">
            {/* Highlight Feature Row (Asymmetric SaaS Composition) */}
            <div className="grid grid-cols-1 md:grid-cols-12 gap-5">
              {/* Featured AI Interview Launcher */}
              <div data-tour="ai-launcher" className="md:col-span-5 luminous-ai-card p-6 flex flex-col justify-between space-y-5">
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <div className="w-10 h-10 rounded-xl bg-brand-gradient text-white flex items-center justify-center shadow-[0_6px_16px_rgba(99,91,235,0.28)]">
                      <Sparkles className="w-5 h-5" />
                    </div>
                    <AIBadge tone="cyan">Groq + MediaPipe</AIBadge>
                  </div>
                  <h3 className="font-display text-lg font-bold text-[#20243A]">
                    Adaptive AI Mock Interview
                  </h3>
                  <p className="text-xs sm:text-sm text-[#737B91] leading-relaxed">
                    Launch tailored Technical, HR, Behavioral, or Aptitude simulations with Whisper speech analysis and eye-contact tracking.
                  </p>
                </div>
                <Link to="/interview/setup" className="inline-flex">
                  <LuminousButton variant="ai" icon={ArrowRight} className="w-full sm:w-auto">
                    Configure Session
                  </LuminousButton>
                </Link>
              </div>

              {/* Quick Stats + Resume Link */}
              <div className="md:col-span-7 grid grid-cols-1 sm:grid-cols-2 gap-5">
                <div data-tour="resume-card" className="luminous-card luminous-card-interactive p-6 flex flex-col justify-between space-y-4">
                  <div className="flex items-center justify-between">
                    <div className="w-10 h-10 rounded-xl bg-[#F0EEFF] text-[#635BEB] flex items-center justify-center">
                      <FileText className="w-5 h-5" />
                    </div>
                    <span className="text-[11px] font-semibold text-[#737B91]">Module 2</span>
                  </div>
                  <div>
                    <h3 className="font-display text-base font-bold text-[#20243A]">Resume Intelligence</h3>
                    <p className="text-xs text-[#737B91] mt-1 leading-relaxed">
                      Parse PDFs into structured skills, experience timelines, and AI role suggestions.
                    </p>
                  </div>
                  <Link
                    to="/resumes"
                    className="inline-flex items-center gap-1.5 text-xs font-bold text-[#635BEB] hover:text-[#7957E8]"
                  >
                    Open Resume Studio <ArrowRight className="w-3.5 h-3.5" />
                  </Link>
                </div>

                <div className="luminous-card p-6 flex flex-col justify-between space-y-4">
                  <div className="flex items-center justify-between">
                    <div className="w-10 h-10 rounded-xl bg-[#E6FAF6] text-[#20BFA5] flex items-center justify-center">
                      <Award className="w-5 h-5" />
                    </div>
                    <span className="text-[11px] font-semibold text-[#20BFA5]">Weighted Rubric</span>
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <div className="text-[11px] text-[#737B91]">Avg Readiness</div>
                      <div className="text-2xl font-extrabold text-[#20243A] tabular-nums">
                        {candidateMetrics.avgScore}%
                      </div>
                    </div>
                    <div>
                      <div className="text-[11px] text-[#737B91]">Completed</div>
                      <div className="text-2xl font-extrabold text-[#635BEB] tabular-nums">
                        {candidateMetrics.completedCount}
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center justify-between pt-1">
                    <span className="text-[11px] text-[#9AA2B2]">
                      30% • 25% • 30% • 15%
                    </span>
                    <Link
                      to="/analytics"
                      className="inline-flex items-center gap-1 text-xs font-bold text-[#635BEB] hover:text-[#7957E8]"
                    >
                      Skill Analytics <ArrowRight className="w-3.5 h-3.5" />
                    </Link>
                  </div>
                </div>
              </div>
            </div>

            {/* Candidate Readiness Checklist */}
            {(() => {
              const steps = [
                { label: 'Upload PDF Resume', done: resumeCount > 0, to: '/resumes' },
                { label: 'Complete 1st Mock Interview', done: candidateMetrics.completedCount > 0, to: '/interview/setup' },
                { label: 'Reach 75%+ Average Score', done: candidateMetrics.avgScore >= 75, to: '/interview/setup' },
                { label: 'Review Weak-Area Predictions', done: candidateMetrics.evaluated.length > 0, to: '/analytics' },
              ];
              const doneCount = steps.filter((st) => st.done).length;
              const pct = Math.round((doneCount / steps.length) * 100);
              return (
                <div className="luminous-card p-5 space-y-3.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h3 className="font-display text-sm font-bold text-[#20243A]">
                        Interview Readiness Checklist
                      </h3>
                      <p className="text-xs text-[#737B91] tabular-nums">
                        {doneCount} of {steps.length} milestones completed ({pct}%)
                      </p>
                    </div>
                    <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-[#F0EEFF] text-[#635BEB] tabular-nums">
                      {pct}% Ready
                    </span>
                  </div>
                  <div className="w-full h-1.5 bg-[#F0EEFF] rounded-full overflow-hidden">
                    <motion.div
                      initial={{ width: 0 }}
                      animate={{ width: `${pct}%` }}
                      transition={{ duration: 0.55 }}
                      className="h-full bg-ai-gradient rounded-full"
                    />
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
                    {steps.map((st, idx) => (
                      <Link
                        key={idx}
                        to={st.to}
                        className={`flex items-center gap-2.5 p-2.5 rounded-xl border text-xs font-medium transition ${
                          st.done
                            ? 'bg-[#E6FAF6]/70 border-[#A7EDE0] text-[#128A76]'
                            : 'bg-[#F7F8FC] border-[#E8EAF2] text-[#20243A] hover:border-[#DCD7FE]'
                        }`}
                      >
                        <span
                          className={`w-5 h-5 rounded-full flex items-center justify-center shrink-0 ${
                            st.done ? 'bg-[#20BFA5] text-white' : 'bg-white border border-[#E8EAF2] text-[#9AA2B2]'
                          }`}
                        >
                          {st.done ? <Check className="w-3 h-3" /> : idx + 1}
                        </span>
                        <span className="truncate">{st.label}</span>
                      </Link>
                    ))}
                  </div>
                </div>
              );
            })()}

            {/* Data Visualization Row */}
            <div data-tour="analytics-trend" className="grid grid-cols-1 lg:grid-cols-12 gap-5">
              <div className="lg:col-span-7 luminous-card p-6 space-y-4">
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="font-display text-base font-bold text-[#20243A] flex items-center gap-2">
                      <TrendingUp className="w-4 h-4 text-[#635BEB]" />
                      Interview Readiness Trend
                    </h3>
                    <p className="text-xs text-[#737B91]">Overall weighted score trajectory across evaluated sessions</p>
                  </div>
                  <span className="text-xs font-bold text-[#635BEB] bg-[#F0EEFF] px-2.5 py-1 rounded-full tabular-nums">
                    {candidateMetrics.evaluated.length} Evaluated
                  </span>
                </div>
                <TrendLineChart data={candidateMetrics.trendPoints} />
              </div>

              <div className="lg:col-span-5 luminous-card p-6 space-y-4">
                <div>
                  <h3 className="font-display text-base font-bold text-[#20243A] flex items-center gap-2">
                    <Layers className="w-4 h-4 text-[#20BFA5]" />
                    Rubric Weight Allocation
                  </h3>
                  <p className="text-xs text-[#737B91]">How your SmartHire AI score is computed</p>
                </div>
                <DistributionDonutChart
                  centerLabel="Formula"
                  centerValue="100%"
                  segments={[
                    { label: 'Communication', value: 30, displayValue: '30%', color: '#635BEB' },
                    { label: 'Technical Depth', value: 30, displayValue: '30%', color: '#38BDF8' },
                    { label: 'Confidence & Gaze', value: 25, displayValue: '25%', color: '#20BFA5' },
                    { label: 'Professionalism', value: 15, displayValue: '15%', color: '#7957E8' },
                  ]}
                />
              </div>
            </div>

            {/* Recent Mock Interviews */}
            <div className="luminous-card p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="font-display text-base font-bold text-[#20243A]">
                    Recent Mock Interviews ({candidateMetrics.filtered.length})
                  </h3>
                  <p className="text-xs text-[#737B91]">
                    Resume active simulations or inspect full AI assessment breakdowns
                  </p>
                </div>
                <Link to="/interview/setup">
                  <LuminousButton variant="secondary" className="py-1.5 px-3 text-xs">
                    + New Session
                  </LuminousButton>
                </Link>
              </div>

              {candidateMetrics.filtered.length === 0 ? (
                <div className="text-center py-10 bg-[#F7F8FC] rounded-2xl border border-dashed border-[#E8EAF2] space-y-2">
                  <p className="text-sm font-medium text-[#737B91]">
                    {sessions.length === 0
                      ? 'No mock interview sessions recorded yet.'
                      : 'No sessions match your search query.'}
                  </p>
                  {sessions.length === 0 && (
                    <Link to="/interview/setup" className="inline-block text-xs font-bold text-[#635BEB] hover:underline">
                      Start your first AI interview →
                    </Link>
                  )}
                </div>
              ) : (
                <div className="divide-y divide-[#E8EAF2]">
                  {candidateMetrics.filtered.slice(0, 8).map((s) => {
                    const rStyle = RATING_STYLES[s.performance_rating] || RATING_STYLES.Good;
                    return (
                      <div
                        key={s.id}
                        className="py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:bg-[#F7F8FC]/80 px-3 -mx-3 rounded-xl transition"
                      >
                        <div className="space-y-1">
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="font-semibold text-sm text-[#20243A]">
                              {s.target_role || 'General Interview'}
                            </span>
                            <span className="text-[11px] px-2.5 py-0.5 rounded-full capitalize font-medium bg-[#F0EEFF] text-[#635BEB]">
                              {s.interview_type}
                            </span>
                            <span
                              className={`text-[11px] px-2.5 py-0.5 rounded-full font-semibold capitalize ${
                                s.status === 'completed'
                                  ? 'bg-[#E6FAF6] text-[#128A76]'
                                  : 'bg-[#FFF7E6] text-[#B57B12]'
                              }`}
                            >
                              {s.status.replace('_', ' ')}
                            </span>
                            {s.overall_score !== null && s.overall_score !== undefined && (
                              <span
                                className={`text-[11px] px-2.5 py-0.5 rounded-full font-bold border tabular-nums ${rStyle.bg} ${rStyle.text} ${rStyle.border}`}
                              >
                                {s.overall_score}% • {s.performance_rating}
                              </span>
                            )}
                          </div>
                          <p className="text-xs text-[#737B91] tabular-nums">
                            {s.question_count ?? s.total_questions} questions • {s.difficulty} •{' '}
                            {new Date(s.created_at).toLocaleDateString()}
                          </p>
                        </div>

                        <div className="flex items-center gap-2">
                          {s.status === 'completed' ? (
                            <Link to={`/interview/report/${s.id}`}>
                              <LuminousButton variant="primary" className="py-1.5 px-3 text-xs">
                                View AI Report
                              </LuminousButton>
                            </Link>
                          ) : (
                            <Link to={`/interview/room/${s.id}`}>
                              <LuminousButton variant="ai" className="py-1.5 px-3 text-xs">
                                Enter Room
                              </LuminousButton>
                            </Link>
                          )}
                          <LuminousButton
                            type="button"
                            variant="danger"
                            onClick={() => handleDeleteSession(s.id)}
                            className="py-1.5 px-2.5 text-xs"
                            aria-label="Delete session"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </LuminousButton>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        )}

        {/* ===================== RECRUITER ENTERPRISE VIEW ===================== */}
        {user.role === 'recruiter' && (
          <div className="space-y-7">
            {/* KPI Strip */}
            <div data-tour="recruiter-kpis" className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
              <div className="luminous-card p-5 space-y-2">
                <div className="flex items-center justify-between text-xs font-semibold text-[#737B91]">
                  <span>Total Candidates</span>
                  <Users className="w-4 h-4 text-[#635BEB]" />
                </div>
                <div className="text-3xl font-extrabold text-[#20243A] tabular-nums">
                  <AnimatedNumber value={recruiterData?.summary?.total_candidates ?? 0} />
                </div>
              </div>
              <div className="luminous-card p-5 space-y-2">
                <div className="flex items-center justify-between text-xs font-semibold text-[#737B91]">
                  <span>Total Interviews</span>
                  <Activity className="w-4 h-4 text-[#38BDF8]" />
                </div>
                <div className="text-3xl font-extrabold text-[#20243A] tabular-nums">
                  <AnimatedNumber value={recruiterData?.summary?.total_sessions ?? 0} />
                </div>
              </div>
              <div className="luminous-card p-5 space-y-2">
                <div className="flex items-center justify-between text-xs font-semibold text-[#737B91]">
                  <span>Completed Sessions</span>
                  <CheckCircle2 className="w-4 h-4 text-[#20BFA5]" />
                </div>
                <div className="text-3xl font-extrabold text-[#20BFA5] tabular-nums">
                  <AnimatedNumber value={recruiterData?.summary?.completed_sessions ?? 0} />
                </div>
              </div>
              <div className="luminous-ai-card p-5 space-y-2">
                <div className="flex items-center justify-between text-xs font-semibold text-[#635BEB]">
                  <span>Avg Cohort Score</span>
                  <Sparkles className="w-4 h-4 text-[#635BEB]" />
                </div>
                <div className="text-3xl font-extrabold text-[#635BEB] tabular-nums">
                  <AnimatedNumber value={recruiterData?.summary?.avg_overall_score ?? 0} suffix="%" decimals={1} />
                </div>
              </div>
            </div>

            {/* Recruiter Comparative Analytics Charts */}
            <div data-tour="benchmark-chart" className="grid grid-cols-1 lg:grid-cols-12 gap-5">
              <div className="lg:col-span-7 luminous-card p-6 space-y-4">
                <div>
                  <h3 className="font-display text-base font-bold text-[#20243A]">
                    Candidate Benchmark Comparison
                  </h3>
                  <p className="text-xs text-[#737B91]">Overall weighted AI scores across evaluated candidates</p>
                </div>
                <ComparisonBarChart items={recruiterMetrics.barItems} />
              </div>

              <div className="lg:col-span-5 luminous-card p-6 space-y-4">
                <div>
                  <h3 className="font-display text-base font-bold text-[#20243A]">
                    Performance Tier Distribution
                  </h3>
                  <p className="text-xs text-[#737B91]">Candidate breakdown by rubric tier</p>
                </div>
                <DistributionDonutChart
                  centerLabel="Evaluated"
                  centerValue={recruiterMetrics.evaluatedCount}
                  segments={recruiterMetrics.donutSegments}
                />
              </div>
            </div>

            {/* Candidate Pipeline Table */}
            <div id="pipeline" data-tour="pipeline-table" className="luminous-card overflow-hidden">
              <div className="px-6 py-4 border-b border-[#E8EAF2] flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="font-display text-base font-bold text-[#20243A]">
                    Candidate Pipeline ({recruiterMetrics.filtered.length})
                  </h3>
                  <p className="text-xs text-[#737B91]">
                    Verified resume skills and multi-factor AI interview evaluations
                  </p>
                </div>

                <div className="flex items-center gap-2 flex-wrap">
                  <LuminousButton
                    type="button"
                    variant="secondary"
                    icon={Download}
                    className="py-1.5 px-3 text-xs"
                    onClick={() => {
                      const headers = ['Rank', 'Username', 'Email', 'Skills', 'Completed', 'Overall(%)', 'Rating', 'Comm', 'Conf', 'Tech', 'Prof'];
                      const rows = recruiterMetrics.filtered.map((c) => [
                        c.rank ?? '',
                        c.username,
                        c.email,
                        `"${(c.skills || []).join('; ')}"`,
                        `${c.completed_count}/${c.sessions_count}`,
                        c.overall_score ?? '',
                        c.performance_rating ?? 'Pending',
                        c.communication_score ?? '',
                        c.confidence_score ?? '',
                        c.technical_relevance_score ?? '',
                        c.professionalism_score ?? '',
                      ].join(','));
                      const csv = [headers.join(','), ...rows].join('\n');
                      const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
                      const url = URL.createObjectURL(blob);
                      const a = document.createElement('a');
                      a.href = url;
                      a.download = 'smarthire_candidate_pipeline.csv';
                      a.click();
                      URL.revokeObjectURL(url);
                      toast.success('Pipeline Exported', 'Candidate rankings saved as CSV.');
                    }}
                  >
                    Export CSV
                  </LuminousButton>
                  <Link to="/recruiter/templates">
                    <LuminousButton variant="secondary" icon={Layers} className="py-1.5 px-3 text-xs">
                      Templates &amp; Monitor
                    </LuminousButton>
                  </Link>
                  <div className="flex items-center gap-1.5 bg-[#F7F8FC] p-1 rounded-xl border border-[#E8EAF2]">
                    {[
                      { id: 'all', label: 'All' },
                      { id: 'evaluated', label: 'Evaluated' },
                      { id: 'pending', label: 'Pending' },
                    ].map((tab) => (
                      <button
                        key={tab.id}
                        type="button"
                        onClick={() => setRecruiterFilter(tab.id)}
                        className={`px-3 py-1 rounded-lg text-xs font-semibold transition cursor-pointer ${
                          recruiterFilter === tab.id
                            ? 'bg-white text-[#635BEB] shadow-xs'
                            : 'text-[#737B91] hover:text-[#20243A]'
                        }`}
                      >
                        {tab.label}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              {/* Side-by-Side Candidate Radar Comparison */}
              {compareIds.length >= 2 && (
                <div className="px-6 py-5 bg-[#F0EEFF]/45 border-b border-[#DCD7FE] space-y-4">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-[#635BEB] uppercase tracking-wider">
                      Radar Candidate Comparison ({compareIds.length} Selected)
                    </span>
                    <button
                      type="button"
                      onClick={() => setCompareIds([])}
                      className="text-xs font-semibold text-[#737B91] hover:text-[#20243A] cursor-pointer"
                    >
                      Clear Selection
                    </button>
                  </div>
                  <RadarComparisonChart
                    candidates={(recruiterData?.candidates || [])
                      .filter((cand) => compareIds.includes(cand.id))
                      .map((cand, idx) => ({
                        label: cand.username,
                        color: ['#635BEB', '#38BDF8', '#20BFA5'][idx % 3],
                        overall: cand.overall_score !== null ? `${cand.overall_score}%` : 'Pending',
                        values: [
                          cand.communication_score ?? 0,
                          cand.confidence_score ?? 0,
                          cand.technical_relevance_score ?? 0,
                          cand.professionalism_score ?? 0,
                        ],
                      }))}
                  />
                </div>
              )}

              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-[#E8EAF2] text-sm">
                  <thead className="bg-[#F7F8FC] text-[11px] font-semibold text-[#737B91] uppercase tracking-wider">
                    <tr>
                      <th className="px-4 py-3.5 text-left">Compare</th>
                      <th className="px-4 py-3.5 text-left">Rank</th>
                      <th className="px-5 py-3.5 text-left">Candidate</th>
                      <th className="px-5 py-3.5 text-left">Extracted Tech Stack</th>
                      <th className="px-5 py-3.5 text-left">Overall Rating</th>
                      <th className="px-5 py-3.5 text-left">Comm / Conf / Tech / Prof</th>
                      <th className="px-5 py-3.5 text-right">Report</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E8EAF2] bg-white">
                    {recruiterMetrics.filtered.map((c) => {
                      const rStyle = RATING_STYLES[c.performance_rating] || RATING_STYLES.Good;
                      const isCompared = compareIds.includes(c.id);
                      return (
                        <tr key={c.id} className="hover:bg-[#F7F8FC]/80 transition">
                          <td className="px-4 py-3.5">
                            <input
                              type="checkbox"
                              checked={isCompared}
                              onChange={() => toggleCompareCandidate(c.id)}
                              className="rounded border-[#E8EAF2] text-[#635BEB] cursor-pointer"
                              title="Select up to 3 candidates to compare"
                            />
                          </td>
                          <td className="px-4 py-3.5 text-xs font-extrabold text-[#635BEB] tabular-nums">
                            {c.rank ? `#${c.rank}` : '—'}
                          </td>
                          <td className="px-5 py-3.5">
                            <button
                              type="button"
                              onClick={() => setSelectedCandidate(c)}
                              className="text-left group cursor-pointer"
                            >
                              <div className="font-semibold text-[#20243A] group-hover:text-[#635BEB] transition">
                                {c.username}
                              </div>
                              <div className="text-xs text-[#737B91]">{c.email}</div>
                            </button>
                          </td>
                          <td className="px-5 py-3.5">
                            <div className="flex flex-wrap gap-1.5">
                              {c.skills?.length > 0 ? (
                                c.skills.map((sk, i) => (
                                  <span
                                    key={i}
                                    className="px-2 py-0.5 text-[11px] font-medium bg-[#F7F8FC] border border-[#E8EAF2] text-[#20243A] rounded-md"
                                  >
                                    {sk}
                                  </span>
                                ))
                              ) : (
                                <span className="text-xs text-[#9AA2B2]">No resume parsed</span>
                              )}
                            </div>
                          </td>
                          <td className="px-5 py-3.5">
                            {c.overall_score !== null ? (
                              <span
                                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold border tabular-nums ${rStyle.bg} ${rStyle.text} ${rStyle.border}`}
                              >
                                <span className={`w-1.5 h-1.5 rounded-full ${rStyle.dot}`} />
                                {c.overall_score}% • {c.performance_rating}
                              </span>
                            ) : (
                              <span className="text-xs text-[#9AA2B2]">Not evaluated</span>
                            )}
                          </td>
                          <td className="px-5 py-3.5 text-xs text-[#737B91] font-mono tabular-nums">
                            {c.overall_score !== null
                              ? `${c.communication_score}% / ${c.confidence_score}% / ${c.technical_relevance_score}% / ${c.professionalism_score}%`
                              : '—'}
                          </td>
                          <td className="px-5 py-3.5 text-right">
                            {c.latest_session_id ? (
                              <Link
                                to={`/interview/report/${c.latest_session_id}`}
                                className="inline-flex items-center gap-1 text-xs font-semibold text-[#635BEB] hover:underline"
                              >
                                View Report <ArrowRight className="w-3.5 h-3.5" />
                              </Link>
                            ) : (
                              <span className="text-xs text-[#9AA2B2]">—</span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {/* ===================== ADMIN PLATFORM VIEW ===================== */}
        {user.role === 'admin' && (
          <div className="space-y-7">
            <div data-tour="admin-kpis" className="grid grid-cols-2 lg:grid-cols-4 gap-5">
              <div className="luminous-card p-5 space-y-2">
                <div className="flex items-center justify-between text-xs font-semibold text-[#737B91]">
                  <span>Total Users</span>
                  <Users className="w-4 h-4 text-[#635BEB]" />
                </div>
                <div className="text-3xl font-extrabold text-[#20243A] tabular-nums">
                  {adminData?.stats?.total_users ?? 0}
                </div>
              </div>
              <div className="luminous-card p-5 space-y-2">
                <div className="flex items-center justify-between text-xs font-semibold text-[#737B91]">
                  <span>Resumes Parsed</span>
                  <FileText className="w-4 h-4 text-[#38BDF8]" />
                </div>
                <div className="text-3xl font-extrabold text-[#20243A] tabular-nums">
                  {adminData?.stats?.total_resumes ?? 0}
                </div>
              </div>
              <div className="luminous-card p-5 space-y-2">
                <div className="flex items-center justify-between text-xs font-semibold text-[#737B91]">
                  <span>Interview Sessions</span>
                  <Activity className="w-4 h-4 text-[#20BFA5]" />
                </div>
                <div className="text-3xl font-extrabold text-[#20BFA5] tabular-nums">
                  {adminData?.stats?.total_sessions ?? 0}
                </div>
              </div>
              <div className="luminous-ai-card p-5 space-y-2">
                <div className="flex items-center justify-between text-xs font-semibold text-[#635BEB]">
                  <span>AI Evaluations</span>
                  <Sparkles className="w-4 h-4 text-[#635BEB]" />
                </div>
                <div className="text-3xl font-extrabold text-[#635BEB] tabular-nums">
                  {adminData?.stats?.total_evaluations ?? 0}
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              <div id="users" data-tour="users-table" className="lg:col-span-8 luminous-card overflow-hidden">
                <div className="px-6 py-4 border-b border-[#E8EAF2] flex items-center justify-between">
                  <div>
                    <h3 className="font-display text-base font-bold text-[#20243A] flex items-center gap-2">
                      <Shield className="w-4 h-4 text-[#635BEB]" />
                      User Management ({adminUsersFiltered.length})
                    </h3>
                    <p className="text-xs text-[#737B91]">Manage candidate, recruiter, and administrator accounts</p>
                  </div>
                </div>
                <div className="overflow-x-auto max-h-[420px] overflow-y-auto">
                  <table className="min-w-full divide-y divide-[#E8EAF2] text-sm">
                    <thead className="bg-[#F7F8FC] text-[11px] font-semibold text-[#737B91] uppercase tracking-wider">
                      <tr>
                        <th className="px-5 py-3.5 text-left">User</th>
                        <th className="px-5 py-3.5 text-left">Role</th>
                        <th className="px-5 py-3.5 text-left">Status</th>
                        <th className="px-5 py-3.5 text-right">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#E8EAF2] bg-white">
                      {adminUsersFiltered.map((u) => (
                        <tr key={u.id} className="hover:bg-[#F7F8FC]/80 transition">
                          <td className="px-5 py-3.5">
                            <div className="font-semibold text-[#20243A]">{u.username}</div>
                            <div className="text-xs text-[#737B91]">{u.email}</div>
                          </td>
                          <td className="px-5 py-3.5">
                            <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-[#F0EEFF] text-[#635BEB] capitalize">
                              {u.role}
                            </span>
                          </td>
                          <td className="px-5 py-3.5">
                            <span
                              className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                                u.is_active ? 'bg-[#E6FAF6] text-[#128A76]' : 'bg-[#FFF1F3] text-[#C24554]'
                              }`}
                            >
                              {u.is_active ? 'Active' : 'Inactive'}
                            </span>
                          </td>
                          <td className="px-5 py-3.5 text-right">
                            {u.id !== user.id && (
                              <LuminousButton
                                type="button"
                                variant={u.is_active ? 'danger' : 'secondary'}
                                onClick={() => handleToggleUserActive(u)}
                                className="py-1 px-2.5 text-xs"
                              >
                                {u.is_active ? 'Deactivate' : 'Activate'}
                              </LuminousButton>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div id="ai-config" data-tour="ai-config-panel" className="lg:col-span-4 luminous-ai-card p-6 space-y-4">
                <div className="flex items-center gap-2.5">
                  <div className="w-9 h-9 rounded-xl bg-brand-gradient text-white flex items-center justify-center">
                    <Cpu className="w-4 h-4" />
                  </div>
                  <div>
                    <h3 className="font-display text-base font-bold text-[#20243A]">AI Engine Config</h3>
                    <p className="text-xs text-[#737B91]">Active inference stack</p>
                  </div>
                </div>

                <div className="space-y-3 text-xs">
                  <div className="p-3.5 rounded-xl bg-white border border-[#E8EAF2] flex justify-between items-center">
                    <span className="font-semibold text-[#20243A]">Groq API Key</span>
                    <span
                      className={`px-2.5 py-0.5 rounded-full font-bold ${
                        adminData?.ai_config?.groq_configured
                          ? 'bg-[#E6FAF6] text-[#128A76]'
                          : 'bg-[#FFF1F3] text-[#C24554]'
                      }`}
                    >
                      {adminData?.ai_config?.groq_configured ? 'Connected' : 'Missing Key'}
                    </span>
                  </div>
                  <div className="p-3.5 rounded-xl bg-white border border-[#E8EAF2]">
                    <div className="text-[#737B91]">Primary LLM</div>
                    <div className="font-bold text-[#20243A] mt-0.5">
                      {adminData?.ai_config?.llm_model || 'openai/gpt-oss-120b'}
                    </div>
                  </div>
                  <div className="p-3.5 rounded-xl bg-white border border-[#E8EAF2]">
                    <div className="text-[#737B91]">Speech-to-Text</div>
                    <div className="font-bold text-[#20243A] mt-0.5">
                      {adminData?.ai_config?.whisper_model || 'whisper-large-v3-turbo'}
                    </div>
                  </div>
                  <div className="p-3.5 rounded-xl bg-white border border-[#E8EAF2]">
                    <div className="text-[#737B91]">Vision Monitoring</div>
                    <div className="font-bold text-[#20243A] mt-0.5">
                      {adminData?.ai_config?.vision_engine || 'MediaPipe FaceLandmarker + OpenCV 4.14'}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}
      </PageMotion>

      {/* Recruiter Candidate Detail Slide-Over Drawer */}
      <AnimatePresence>
        {selectedCandidate && (
          <div className="fixed inset-0 z-[90] flex justify-end print:hidden">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setSelectedCandidate(null)}
              className="fixed inset-0 bg-[#15172B]/40 backdrop-blur-[2px]"
            />
            <motion.aside
              initial={{ x: 420 }}
              animate={{ x: 0 }}
              exit={{ x: 420 }}
              transition={{ type: 'spring', damping: 28, stiffness: 280 }}
              className="relative w-full max-w-md bg-white h-full border-l border-[#E8EAF2] shadow-2xl p-6 overflow-y-auto space-y-6"
            >
              <div className="flex items-start justify-between border-b border-[#E8EAF2] pb-4">
                <div>
                  <span className="text-[10px] font-bold uppercase tracking-wider text-[#635BEB]">
                    Candidate Profile {selectedCandidate.rank ? `• Rank #${selectedCandidate.rank}` : ''}
                  </span>
                  <h3 className="font-display text-xl font-bold text-[#20243A] mt-0.5">
                    {selectedCandidate.username}
                  </h3>
                  <p className="text-xs text-[#737B91]">{selectedCandidate.email}</p>
                </div>
                <button
                  type="button"
                  onClick={() => setSelectedCandidate(null)}
                  className="p-1.5 rounded-lg border border-[#E8EAF2] text-[#737B91] hover:text-[#20243A] cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="bg-[#F7F8FC] p-3.5 rounded-xl border border-[#E8EAF2]">
                  <div className="text-[#737B91]">Overall Score</div>
                  <div className="text-2xl font-extrabold text-[#635BEB] mt-0.5 tabular-nums">
                    {selectedCandidate.overall_score !== null ? `${selectedCandidate.overall_score}%` : '—'}
                  </div>
                </div>
                <div className="bg-[#F7F8FC] p-3.5 rounded-xl border border-[#E8EAF2]">
                  <div className="text-[#737B91]">Completed Rounds</div>
                  <div className="text-2xl font-extrabold text-[#20243A] mt-0.5 tabular-nums">
                    {selectedCandidate.completed_count} / {selectedCandidate.sessions_count}
                  </div>
                </div>
              </div>

              {selectedCandidate.overall_score !== null && (
                <div className="space-y-3">
                  <h4 className="text-xs font-bold uppercase tracking-wider text-[#737B91]">
                    Rubric Breakdown
                  </h4>
                  {[
                    { label: 'Communication', val: selectedCandidate.communication_score, color: '#635BEB' },
                    { label: 'Confidence', val: selectedCandidate.confidence_score, color: '#20BFA5' },
                    { label: 'Technical Relevance', val: selectedCandidate.technical_relevance_score, color: '#38BDF8' },
                    { label: 'Professionalism', val: selectedCandidate.professionalism_score, color: '#7957E8' },
                  ].map((m) => (
                    <div key={m.label} className="space-y-1">
                      <div className="flex justify-between text-xs font-medium">
                        <span className="text-[#737B91]">{m.label}</span>
                        <span className="font-bold text-[#20243A] tabular-nums">{m.val}%</span>
                      </div>
                      <div className="w-full h-2 bg-[#F0EEFF] rounded-full overflow-hidden">
                        <div
                          className="h-full rounded-full"
                          style={{ width: `${Math.min(100, Math.max(0, m.val || 0))}%`, backgroundColor: m.color }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              )}

              <div className="space-y-2">
                <h4 className="text-xs font-bold uppercase tracking-wider text-[#737B91]">
                  Extracted Resume Skills
                </h4>
                <div className="flex flex-wrap gap-1.5">
                  {selectedCandidate.skills?.length > 0 ? (
                    selectedCandidate.skills.map((sk, idx) => (
                      <span
                        key={idx}
                        className="px-2.5 py-1 rounded-lg bg-[#F0EEFF] text-[#635BEB] text-xs font-semibold"
                      >
                        {sk}
                      </span>
                    ))
                  ) : (
                    <span className="text-xs text-[#9AA2B2]">No parsed skills uploaded yet.</span>
                  )}
                </div>
              </div>

              {selectedCandidate.latest_session_id && (
                <Link to={`/interview/report/${selectedCandidate.latest_session_id}`} className="block pt-2">
                  <LuminousButton variant="primary" icon={ArrowRight} className="w-full py-3">
                    Open Full AI Evaluation Report
                  </LuminousButton>
                </Link>
              )}
            </motion.aside>
          </div>
        )}
      </AnimatePresence>
    </AppShell>
  );
}
