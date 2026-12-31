import { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Sparkles,
  Mic,
  FileText,
  TrendingUp,
  Users,
  Layers,
  Cpu,
  Shield,
  Award,
  Camera,
  CalendarClock,
  ArrowRight,
  ArrowLeft,
  X,
  Compass,
  Lightbulb,
  Command,
  CheckCircle2,
  BarChart3,
} from 'lucide-react';
import { useToast } from './ToastProvider';

const TourContext = createContext(null);

export function useProductTour() {
  const ctx = useContext(TourContext);
  if (!ctx) {
    return {
      isOpen: false,
      startTour: () => {},
      closeTour: () => {},
      resetAllTours: () => {},
    };
  }
  return ctx;
}

const TOUR_STEPS = {
  candidate_dashboard: [
    {
      mode: 'modal',
      icon: Sparkles,
      badge: 'Welcome Tour',
      title: 'Welcome to InterviewAI',
      description:
        'Your Luminous AI coaching studio brings together adaptive mock interviews, Groq Whisper speech diagnostics, and MediaPipe eye-contact tracking — all in one workspace.',
      tip: 'Use arrow keys (← / →) anytime to glide through this tour, or Esc to exit.',
      highlights: [
        { icon: FileText, label: 'AI Resume Parsing', desc: 'Skills, roles & experience' },
        { icon: Mic, label: 'Whisper Speech AI', desc: 'WPM, fillers & grammar' },
        { icon: TrendingUp, label: 'Weighted Rubric', desc: 'Weak-area prediction' },
      ],
    },
    {
      selector: '[data-tour="sidebar-nav"]',
      icon: Compass,
      badge: 'Navigation',
      title: 'Role-Tailored Workspace Sidebar',
      description:
        'Jump seamlessly between your Overview, Resume Intelligence Studio, Mock Interview Setup, Analytics & Reminders, and Account Security.',
      tip: 'On mobile screens, tap the menu button in the top-left to open this drawer.',
      placement: 'right',
    },
    {
      selector: '[data-tour="ai-launcher"]',
      icon: Mic,
      badge: 'Core Feature',
      title: 'Launch Adaptive AI Mock Interviews',
      description:
        'Configure Technical, HR, Behavioral, Aptitude, or Mixed rounds tailored to your target role, resume skills, and chosen difficulty level.',
      tip: 'Allow webcam & mic permissions inside Setup for real-time eye-contact and emotion feedback.',
      placement: 'right',
    },
    {
      selector: '[data-tour="resume-card"]',
      icon: FileText,
      badge: 'AI Intelligence',
      title: 'Resume-to-Question Pipeline',
      description:
        'Upload your PDF resume and let Groq LPU extract categorized skills, experience, education, and one-click recommended job roles.',
      tip: 'Linking a parsed resume makes generated interview questions sharply relevant to your projects.',
      placement: 'bottom',
    },
    {
      selector: '[data-tour="analytics-trend"]',
      icon: TrendingUp,
      badge: 'Insights',
      title: 'Track Readiness & Growth Trends',
      description:
        'Watch your weighted score evolve across evaluated rounds. Click "Skill Analytics" to unlock automated weak-area predictions and schedule reminders.',
      tip: 'Hover over any point on the trend chart to see exact session scores and roles.',
      placement: 'top',
    },
    {
      selector: '[data-tour="command-trigger"]',
      icon: Command,
      badge: 'Power Shortcut',
      title: 'Quick Jump & Live Notifications',
      description:
        'Press Ctrl+K (or click Search) to open the instant Command Palette, and check the bell icon for session alerts and completed AI report notifications.',
      tip: 'Replay this guided walkthrough anytime using the Tour button right next to the bell.',
      placement: 'bottom',
    },
  ],

  recruiter_dashboard: [
    {
      mode: 'modal',
      icon: BarChart3,
      badge: 'Enterprise Tour',
      title: 'Welcome to Talent Intelligence',
      description:
        'Evaluate candidates with objective, multi-factor AI scoring across Communication, Confidence, Technical Relevance, and Professionalism.',
      tip: 'Use keyboard arrows (← / →) to step through your enterprise workspace.',
      highlights: [
        { icon: Users, label: 'Candidate Ranking', desc: 'Objective AI percentiles' },
        { icon: Layers, label: 'Role Templates', desc: 'Standardized screenings' },
        { icon: Award, label: 'Side-by-Side', desc: 'Compare up to 3 finalists' },
      ],
    },
    {
      selector: '[data-tour="recruiter-kpis"]',
      icon: BarChart3,
      badge: 'Overview',
      title: 'Executive Cohort Metrics',
      description:
        'Monitor total candidates, active interviews, completed assessments, and overall cohort score benchmarks in real time.',
      tip: 'Scores update immediately as candidates finish evaluated interview sessions.',
      placement: 'bottom',
    },
    {
      selector: '[data-tour="benchmark-chart"]',
      icon: TrendingUp,
      badge: 'Analytics',
      title: 'Comparative Benchmarks & Tiers',
      description:
        'Spot standout candidates instantly with animated bar benchmarks and rubric tier distributions (Excellent, Good, Average, Needs Focus).',
      tip: 'Hover over chart bars and donut slices to inspect exact candidate metrics.',
      placement: 'top',
    },
    {
      selector: '[data-tour="pipeline-table"]',
      icon: Users,
      badge: 'Hiring Pipeline',
      title: 'Filter, Compare & Open AI Reports',
      description:
        'Filter by Evaluated or Pending, check up to 3 candidates to compare them side-by-side, and click "View Report" for deep transcripts and video replay.',
      tip: 'Use "Templates & Monitor" to publish standardized screenings for candidates.',
      placement: 'top',
    },
  ],

  admin_dashboard: [
    {
      mode: 'modal',
      icon: Shield,
      badge: 'Admin Tour',
      title: 'Platform Administration Center',
      description:
        'Oversee user accounts, platform adoption metrics, interview volume, and live AI inference health from one unified console.',
      tip: 'Use the Tour button in the header anytime to revisit these controls.',
      highlights: [
        { icon: Users, label: 'User Controls', desc: 'Activate or pause accounts' },
        { icon: Cpu, label: 'AI Health', desc: 'Groq, Whisper & Vision' },
        { icon: Shield, label: 'RBAC Guard', desc: 'Isolated role access' },
      ],
    },
    {
      selector: '[data-tour="admin-kpis"]',
      icon: BarChart3,
      badge: 'Telemetry',
      title: 'Live System Activity KPIs',
      description:
        'Track total registered users, parsed PDF resumes, mock interview sessions, and completed AI evaluations across the platform.',
      tip: 'Every figure reflects live PostgreSQL records.',
      placement: 'bottom',
    },
    {
      selector: '[data-tour="users-table"]',
      icon: Users,
      badge: 'Governance',
      title: 'Manage Accounts & Access',
      description:
        'Search users by username, email, or role, and instantly activate or deactivate candidate and recruiter accounts.',
      tip: 'Self-deactivation of your active admin account is safely blocked.',
      placement: 'right',
    },
    {
      selector: '[data-tour="ai-config-panel"]',
      icon: Cpu,
      badge: 'AI Engine',
      title: 'Verify Active AI Stack',
      description:
        'Confirm live Groq API connectivity, active LLM model (`openai/gpt-oss-120b`), Whisper STT engine, and local MediaPipe/OpenCV vision status.',
      tip: 'All sensitive API keys stay strictly on the Django backend.',
      placement: 'left',
    },
  ],

  resumes: [
    {
      selector: '[data-tour="resume-upload-box"]',
      icon: FileText,
      badge: 'Step 1',
      title: 'Upload Your PDF Resume',
      description:
        'Drop any PDF resume up to 5 MB. SmartHire AI automatically extracts text and triggers structured Groq AI parsing.',
      tip: 'You can re-extract insights anytime if you update your API or resume text.',
      placement: 'bottom',
    },
    {
      selector: '[data-tour="resume-list"]',
      icon: Sparkles,
      badge: 'Step 2',
      title: 'Explore Parsed Skills & Launch Interviews',
      description:
        'Review categorized technical skills, experience, education, and click any Recommended Role badge to start a customized mock interview.',
      tip: 'Each role pill automatically links this resume to your new session!',
      placement: 'top',
    },
  ],

  setup: [
    {
      selector: '[data-tour="setup-role"]',
      icon: Sparkles,
      badge: 'Step 1',
      title: 'Choose Target Role or Template',
      description:
        'Select a standard domain, enter a custom job title, or load an active Recruiter Screening Template to auto-configure the session.',
      tip: 'Linking a parsed resume tailors questions directly to your background.',
      placement: 'bottom',
    },
    {
      selector: '[data-tour="setup-rounds"]',
      icon: Layers,
      badge: 'Step 2',
      title: 'Pick Interview Round & Depth',
      description:
        'Switch between Technical, HR, Behavioral, Aptitude, or Mixed rounds and adjust question count, difficulty, and countdown time.',
      tip: 'Behavioral rounds automatically prompt STAR-method evaluation rubrics.',
      placement: 'top',
    },
    {
      selector: '[data-tour="setup-hardware"]',
      icon: Camera,
      badge: 'Step 3',
      title: 'Verify Webcam & Microphone',
      description:
        'Test your camera framing and mic permission before launching so live MediaPipe eye-contact tracking and Groq Whisper run smoothly.',
      tip: 'Look near the webcam lens in good lighting for the highest eye-contact accuracy.',
      placement: 'left',
    },
  ],

  analytics: [
    {
      selector: '[data-tour="analytics-weak-areas"]',
      icon: Sparkles,
      badge: 'AI Prediction',
      title: 'Automated Weak-Area Diagnostics',
      description:
        'Our engine scans your lowest-scoring sub-parameters across sessions and prioritizes high-impact areas to practice next.',
      tip: 'Prioritize "High Priority" metrics to lift your overall rubric score fastest.',
      placement: 'top',
    },
    {
      selector: '[data-tour="analytics-reminders"]',
      icon: CalendarClock,
      badge: 'Consistency',
      title: 'Schedule Practice Reminders',
      description:
        'Pick a date, role, and round type to create a practice reminder with automatic in-app alerts and email dispatch.',
      tip: 'Scheduled alerts appear instantly in the Notification Bell.',
      placement: 'top',
    },
  ],

  recruiter_templates: [
    {
      selector: '[data-tour="template-form"]',
      icon: Layers,
      badge: 'Standardize',
      title: 'Publish Role Screening Templates',
      description:
        'Define role, difficulty, question count, timer, and focus skills so candidates practice against your exact hiring bar.',
      tip: 'Pause a template anytime without deleting past session history.',
      placement: 'right',
    },
    {
      selector: '[data-tour="session-monitor"]',
      icon: Users,
      badge: 'Live Monitor',
      title: 'Monitor Candidate Sessions',
      description:
        'Track active and completed interviews across candidates and jump straight into evaluated AI reports with one click.',
      tip: 'Completed rows reveal direct "View Report" links.',
      placement: 'top',
    },
  ],

  report: [
    {
      selector: '[data-tour="report-hero"]',
      icon: Award,
      badge: 'Overall Score',
      title: 'Your Weighted Rubric Score',
      description:
        'Calculated transparently from Communication (30%), Confidence (25%), Technical Relevance (30%), and Professionalism (15%).',
      tip: 'Use JSON, CSV, or Print PDF exports to share or archive your evaluation.',
      placement: 'bottom',
    },
    {
      selector: '[data-tour="report-charts"]',
      icon: BarChart3,
      badge: 'Visual Insights',
      title: 'Pillar Benchmarks & Emotion Breakdown',
      description:
        'Compare all four scoring pillars side-by-side and inspect observed facial emotions captured during your live video stream.',
      tip: 'Scroll down for question-by-question critique, transcripts, and model answers.',
      placement: 'top',
    },
  ],
};

function computeTooltipPosition(rect, placement, isMobile) {
  const gap = 16;
  const cardW = isMobile ? Math.min(window.innerWidth - 32, 380) : 390;
  const estH = 290;

  if (!rect || isMobile) {
    return {
      top: Math.max(16, window.innerHeight - estH - 24),
      left: Math.max(16, (window.innerWidth - cardW) / 2),
      width: cardW,
    };
  }

  let top = rect.bottom + gap;
  let left = rect.left + rect.width / 2 - cardW / 2;

  if (placement === 'right' && rect.right + gap + cardW < window.innerWidth - 16) {
    left = rect.right + gap;
    top = rect.top + rect.height / 2 - estH / 2;
  } else if (placement === 'left' && rect.left - gap - cardW > 16) {
    left = rect.left - gap - cardW;
    top = rect.top + rect.height / 2 - estH / 2;
  } else if (placement === 'top' && rect.top - gap - estH > 16) {
    top = rect.top - gap - estH;
    left = rect.left + rect.width / 2 - cardW / 2;
  } else if (rect.bottom + gap + estH > window.innerHeight - 16 && rect.top - gap - estH > 16) {
    top = rect.top - gap - estH;
  }

  left = Math.max(16, Math.min(window.innerWidth - cardW - 16, left));
  top = Math.max(16, Math.min(window.innerHeight - estH - 16, top));

  return { top, left, width: cardW };
}

export function ProductTourProvider({ children }) {
  const [activeKey, setActiveKey] = useState(null);
  const [stepIndex, setStepIndex] = useState(0);
  const [targetRect, setTargetRect] = useState(null);
  const [viewport, setViewport] = useState({ w: window.innerWidth, h: window.innerHeight });
  const toast = useToast();

  const steps = activeKey ? TOUR_STEPS[activeKey] || [] : [];
  const currentStep = steps[stepIndex] || null;
  const isOpen = Boolean(activeKey && currentStep);

  const measureTarget = useCallback(() => {
    setViewport({ w: window.innerWidth, h: window.innerHeight });
    if (!currentStep || currentStep.mode === 'modal' || !currentStep.selector) {
      setTargetRect(null);
      return;
    }
    const el = document.querySelector(currentStep.selector);
    if (!el) {
      setTargetRect(null);
      return;
    }
    const rect = el.getBoundingClientRect();
    setTargetRect({
      top: rect.top,
      left: rect.left,
      right: rect.right,
      bottom: rect.bottom,
      width: rect.width,
      height: rect.height,
    });
  }, [currentStep]);

  const startTour = useCallback((tourKey, { force = false } = {}) => {
    if (!TOUR_STEPS[tourKey]) return;
    const storageKey = `interviewai_tour_done_${tourKey}`;
    if (!force && localStorage.getItem(storageKey) === 'true') {
      return;
    }
    setActiveKey(tourKey);
    setStepIndex(0);
  }, []);

  const finishTour = useCallback(
    (skipped = false) => {
      if (activeKey) {
        localStorage.setItem(`interviewai_tour_done_${activeKey}`, 'true');
      }
      setActiveKey(null);
      setStepIndex(0);
      setTargetRect(null);
      if (!skipped) {
        toast.success('Tour Completed!', 'You can replay the guided tour anytime from the top bar.');
      }
    },
    [activeKey, toast]
  );

  const resetAllTours = useCallback(() => {
    Object.keys(TOUR_STEPS).forEach((k) => localStorage.removeItem(`interviewai_tour_done_${k}`));
    toast.info('Tours Reset', 'Onboarding popups will appear again on your next visit.');
  }, [toast]);

  const nextStep = useCallback(() => {
    if (stepIndex + 1 >= steps.length) {
      finishTour(false);
    } else {
      setStepIndex((i) => i + 1);
    }
  }, [stepIndex, steps.length, finishTour]);

  const prevStep = useCallback(() => {
    setStepIndex((i) => Math.max(0, i - 1));
  }, []);

  // Scroll target smoothly into view & track resize/scroll
  useEffect(() => {
    if (!isOpen) return undefined;

    if (currentStep?.selector && currentStep?.mode !== 'modal') {
      const el = document.querySelector(currentStep.selector);
      if (el) {
        el.scrollIntoView({ behavior: 'smooth', block: 'center', inline: 'nearest' });
      }
    }

    const t1 = setTimeout(measureTarget, 80);
    const t2 = setTimeout(measureTarget, 320);

    window.addEventListener('resize', measureTarget);
    window.addEventListener('scroll', measureTarget, true);
    return () => {
      clearTimeout(t1);
      clearTimeout(t2);
      window.removeEventListener('resize', measureTarget);
      window.removeEventListener('scroll', measureTarget, true);
    };
  }, [isOpen, currentStep, measureTarget]);

  // Keyboard shortcuts
  useEffect(() => {
    if (!isOpen) return undefined;
    const onKeyDown = (e) => {
      if (e.key === 'Escape') finishTour(true);
      else if (e.key === 'ArrowRight' || e.key === 'Enter') {
        e.preventDefault();
        nextStep();
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        prevStep();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen, finishTour, nextStep, prevStep]);

  const pad = 8;
  const isModalMode = !currentStep || currentStep.mode === 'modal' || !targetRect;
  const isMobile = viewport.w < 768;
  const pos = computeTooltipPosition(targetRect, currentStep?.placement || 'bottom', isMobile);
  const StepIcon = currentStep?.icon || Sparkles;
  const progressPct = steps.length > 0 ? ((stepIndex + 1) / steps.length) * 100 : 0;

  return (
    <TourContext.Provider value={{ isOpen, startTour, closeTour: () => finishTour(true), resetAllTours }}>
      {children}

      <AnimatePresence>
        {isOpen && currentStep && (
          <div className="fixed inset-0 z-[100] print:hidden" role="dialog" aria-modal="true">
            {/* Animated Spotlight Cutout Backdrop */}
            {!isModalMode && targetRect ? (
              <svg className="fixed inset-0 w-full h-full pointer-events-auto" onClick={() => finishTour(true)}>
                <defs>
                  <mask id="luminous-tour-mask">
                    <rect x="0" y="0" width="100%" height="100%" fill="white" />
                    <motion.rect
                      initial={false}
                      animate={{
                        x: Math.max(0, targetRect.left - pad),
                        y: Math.max(0, targetRect.top - pad),
                        width: targetRect.width + pad * 2,
                        height: targetRect.height + pad * 2,
                      }}
                      transition={{ type: 'spring', damping: 28, stiffness: 260 }}
                      rx="16"
                      fill="black"
                    />
                  </mask>
                </defs>
                <rect
                  x="0"
                  y="0"
                  width="100%"
                  height="100%"
                  fill="rgba(21, 23, 43, 0.56)"
                  mask="url(#luminous-tour-mask)"
                />
                {/* Glowing Accent Frame Around Spotlight */}
                <motion.rect
                  initial={false}
                  animate={{
                    x: Math.max(0, targetRect.left - pad),
                    y: Math.max(0, targetRect.top - pad),
                    width: targetRect.width + pad * 2,
                    height: targetRect.height + pad * 2,
                  }}
                  transition={{ type: 'spring', damping: 28, stiffness: 260 }}
                  rx="16"
                  fill="none"
                  stroke="#38BDF8"
                  strokeWidth="2.5"
                  strokeOpacity="0.85"
                />
              </svg>
            ) : (
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                onClick={() => finishTour(true)}
                className="fixed inset-0 bg-[#15172B]/60 backdrop-blur-[3px]"
              />
            )}

            {/* Stylish Popup Card (Centered Welcome Modal OR Anchored Spotlight Card) */}
            {isModalMode ? (
              <div className="fixed inset-0 flex items-center justify-center p-4 pointer-events-none">
                <motion.div
                  key={`${activeKey}-${stepIndex}`}
                  initial={{ opacity: 0, scale: 0.92, y: 18 }}
                  animate={{ opacity: 1, scale: 1, y: 0 }}
                  exit={{ opacity: 0, scale: 0.94, y: 12 }}
                  transition={{ type: 'spring', damping: 24, stiffness: 300 }}
                  className="pointer-events-auto relative w-full max-w-lg luminous-gradient-border shadow-[0_24px_64px_rgba(21,23,43,0.34)] overflow-hidden"
                >
                  {/* Midnight Header Band */}
                  <div className="bg-dark-gradient p-6 pb-7 text-white relative overflow-hidden">
                    <div
                      className="absolute -right-12 -top-12 w-44 h-44 rounded-full blur-3xl opacity-45 pointer-events-none"
                      style={{ background: 'radial-gradient(circle, #38BDF8 0%, transparent 70%)' }}
                    />
                    <button
                      type="button"
                      onClick={() => finishTour(true)}
                      className="absolute top-4 right-4 p-1.5 rounded-lg bg-white/10 hover:bg-white/20 text-white/80 transition cursor-pointer"
                      aria-label="Skip tour"
                    >
                      <X className="w-4 h-4" />
                    </button>

                    <div className="relative z-10 flex items-center gap-3.5">
                      <div className="w-12 h-12 rounded-2xl bg-ai-gradient flex items-center justify-center shadow-[0_8px_20px_rgba(56,189,248,0.35)] shrink-0">
                        <StepIcon className="w-6 h-6 text-white" />
                      </div>
                      <div>
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-white/12 border border-white/15 text-[10px] font-bold uppercase tracking-wider text-[#38BDF8]">
                          <Sparkles className="w-3 h-3" />
                          {currentStep.badge} • Step {stepIndex + 1} of {steps.length}
                        </span>
                        <h3 className="font-display text-xl font-extrabold tracking-tight mt-1">
                          {currentStep.title}
                        </h3>
                      </div>
                    </div>
                  </div>

                  {/* Body */}
                  <div className="p-6 bg-white space-y-5">
                    <p className="text-sm text-[#737B91] leading-relaxed">{currentStep.description}</p>

                    {Array.isArray(currentStep.highlights) && (
                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                        {currentStep.highlights.map((h, i) => {
                          const HIcon = h.icon;
                          return (
                            <div
                              key={i}
                              className="p-3 rounded-xl bg-[#F7F8FC] border border-[#E8EAF2] space-y-1"
                            >
                              <div className="w-7 h-7 rounded-lg bg-[#F0EEFF] text-[#635BEB] flex items-center justify-center">
                                <HIcon className="w-4 h-4" />
                              </div>
                              <div className="text-xs font-bold text-[#20243A]">{h.label}</div>
                              <div className="text-[11px] text-[#737B91] leading-tight">{h.desc}</div>
                            </div>
                          );
                        })}
                      </div>
                    )}

                    {currentStep.tip && (
                      <div className="flex items-start gap-2 p-3 rounded-xl bg-[#F0EEFF]/70 border border-[#DCD7FE] text-[11px] text-[#635BEB]">
                        <Lightbulb className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                        <span>
                          <strong>Pro Tip:</strong> {currentStep.tip}
                        </span>
                      </div>
                    )}

                    {/* Progress & Controls */}
                    <div className="space-y-3 pt-1">
                      <div className="h-1.5 w-full bg-[#F0EEFF] rounded-full overflow-hidden">
                        <motion.div
                          initial={false}
                          animate={{ width: `${progressPct}%` }}
                          className="h-full bg-ai-gradient rounded-full"
                        />
                      </div>

                      <div className="flex items-center justify-between gap-2">
                        <button
                          type="button"
                          onClick={() => finishTour(true)}
                          className="text-xs font-semibold text-[#9AA2B2] hover:text-[#20243A] transition cursor-pointer"
                        >
                          Skip Tour
                        </button>

                        <div className="flex items-center gap-2">
                          {stepIndex > 0 && (
                            <button
                              type="button"
                              onClick={prevStep}
                              className="inline-flex items-center gap-1 px-3 py-2 rounded-xl border border-[#E8EAF2] bg-white text-xs font-semibold text-[#20243A] hover:bg-[#F7F8FC] transition cursor-pointer"
                            >
                              <ArrowLeft className="w-3.5 h-3.5" /> Back
                            </button>
                          )}
                          <button
                            type="button"
                            onClick={nextStep}
                            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-brand-gradient text-white text-xs font-bold shadow-[0_6px_16px_rgba(99,91,235,0.28)] hover:shadow-[0_10px_22px_rgba(99,91,235,0.36)] transition cursor-pointer"
                          >
                            <span>{stepIndex + 1 === steps.length ? 'Finish Tour' : 'Start Guided Steps'}</span>
                            {stepIndex + 1 === steps.length ? (
                              <CheckCircle2 className="w-3.5 h-3.5" />
                            ) : (
                              <ArrowRight className="w-3.5 h-3.5" />
                            )}
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>
                </motion.div>
              </div>
            ) : (
              <motion.div
                key={`${activeKey}-${stepIndex}`}
                initial={{ opacity: 0, y: 12, scale: 0.96 }}
                animate={{ opacity: 1, y: 0, scale: 1, top: pos.top, left: pos.left }}
                exit={{ opacity: 0, scale: 0.95 }}
                transition={{ type: 'spring', damping: 26, stiffness: 280 }}
                style={{ width: pos.width, position: 'fixed' }}
                className="luminous-gradient-border bg-white shadow-[0_22px_54px_rgba(21,23,43,0.28)] p-5 space-y-3.5 z-[101]"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <div className="w-9 h-9 rounded-xl bg-ai-gradient text-white flex items-center justify-center shadow-[0_4px_12px_rgba(99,91,235,0.3)] shrink-0">
                      <StepIcon className="w-4 h-4" />
                    </div>
                    <div>
                      <span className="text-[10px] font-bold uppercase tracking-wider text-[#635BEB] tabular-nums">
                        {currentStep.badge} • {stepIndex + 1} / {steps.length}
                      </span>
                      <h4 className="font-display text-sm font-extrabold text-[#20243A] leading-snug">
                        {currentStep.title}
                      </h4>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => finishTour(true)}
                    className="p-1 rounded-lg text-[#9AA2B2] hover:bg-[#F7F8FC] hover:text-[#20243A] transition cursor-pointer"
                    aria-label="Close tour"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>

                <p className="text-xs text-[#737B91] leading-relaxed">{currentStep.description}</p>

                {currentStep.tip && (
                  <div className="flex items-start gap-2 p-2.5 rounded-xl bg-[#F0EEFF]/65 border border-[#DCD7FE] text-[11px] text-[#635BEB]">
                    <Lightbulb className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                    <span>{currentStep.tip}</span>
                  </div>
                )}

                {/* Dots + Action Footer */}
                <div className="pt-1 space-y-2.5">
                  <div className="flex items-center gap-1.5">
                    {steps.map((_, idx) => (
                      <button
                        key={idx}
                        type="button"
                        onClick={() => setStepIndex(idx)}
                        className={`h-1.5 rounded-full transition-all cursor-pointer ${
                          idx === stepIndex
                            ? 'w-5 bg-brand-gradient'
                            : idx < stepIndex
                            ? 'w-1.5 bg-[#20BFA5]'
                            : 'w-1.5 bg-[#E8EAF2]'
                        }`}
                        aria-label={`Go to step ${idx + 1}`}
                      />
                    ))}
                  </div>

                  <div className="flex items-center justify-between">
                    <button
                      type="button"
                      onClick={() => finishTour(true)}
                      className="text-[11px] font-semibold text-[#9AA2B2] hover:text-[#20243A] cursor-pointer"
                    >
                      Skip
                    </button>

                    <div className="flex items-center gap-1.5">
                      {stepIndex > 0 && (
                        <button
                          type="button"
                          onClick={prevStep}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-[#E8EAF2] text-[11px] font-semibold text-[#20243A] hover:bg-[#F7F8FC] cursor-pointer"
                        >
                          <ArrowLeft className="w-3 h-3" /> Back
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={nextStep}
                        className="inline-flex items-center gap-1 px-3.5 py-1.5 rounded-lg bg-brand-gradient text-white text-[11px] font-bold shadow-[0_4px_12px_rgba(99,91,235,0.28)] cursor-pointer"
                      >
                        <span>{stepIndex + 1 === steps.length ? 'Done' : 'Next'}</span>
                        {stepIndex + 1 === steps.length ? (
                          <CheckCircle2 className="w-3 h-3" />
                        ) : (
                          <ArrowRight className="w-3 h-3" />
                        )}
                      </button>
                    </div>
                  </div>
                </div>
              </motion.div>
            )}
          </div>
        )}
      </AnimatePresence>
    </TourContext.Provider>
  );
}
