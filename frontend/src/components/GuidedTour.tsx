import React, { useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { ChevronLeft, ChevronRight, X } from "lucide-react";
import HiroMascot, { HiroExpression } from "./HiroMascot";
import { User } from "../lib/api";
import { tourStorageKey } from "../lib/auth";

export interface TourStep {
  id: string;
  route?: string;
  selector?: string;
  fallbackSelector?: string;
  title: string;
  body: string;
  expression: HiroExpression;
  centerStage?: boolean;
}

function getFirstName(user?: User | null): string {
  const raw = user?.full_name?.trim() || user?.email?.split("@")[0] || "there";
  return raw.split(/\s+/)[0];
}

function buildSteps(user?: User | null): TourStep[] {
  const first = getFirstName(user);
  const role = user?.role;

  if (role === "recruiter") {
    return [
      {
        id: "rec-welcome",
        route: "/recruiter",
        centerStage: true,
        title: `Hey, ${first}! I'm Hiro!`,
        body: "Welcome to your Recruiter Workspace. Let me show you how everything is organized in the sidebar!",
        expression: "waving",
      },
      {
        id: "rec-overview",
        route: "/recruiter",
        selector: '[data-tour="recruiter-overview-kpis"]',
        fallbackSelector: '[data-tour="recruiter-sidebar"]',
        title: "Workspace Overview",
        body: "See consented candidates, completed interviews, average scores, and jump straight to common actions.",
        expression: "happy",
      },
      {
        id: "rec-candidates",
        route: "/recruiter",
        selector: '[data-tour="recruiter-nav-candidates"]',
        fallbackSelector: '[data-tour="recruiter-sidebar"]',
        title: "Candidates & Profiles",
        body: "Open Candidates to search, filter by score, and inspect resumes and shared reports in a clean profile drawer.",
        expression: "curious",
      },
      {
        id: "rec-compare",
        route: "/recruiter",
        selector: '[data-tour="recruiter-nav-comparison"]',
        fallbackSelector: '[data-tour="recruiter-sidebar"]',
        title: "Interviews, Comparison & Templates",
        body: "Use Interviews to schedule assessments, Candidate Comparison to review rubric evidence side-by-side, and Templates to standardize roles.",
        expression: "focused",
      },
      {
        id: "rec-reports",
        route: "/recruiter",
        selector: '[data-tour="recruiter-nav-reports"]',
        fallbackSelector: '[data-tour="notifications-btn"]',
        title: "Reports & Notifications",
        body: "Download CSV summaries and PDF reports from Reports, and check notifications in the top bar anytime!",
        expression: "celebrating",
      },
    ];
  }

  if (role === "admin") {
    return [
      {
        id: "adm-welcome",
        route: "/admin",
        centerStage: true,
        title: `Hey, ${first}! I'm Hiro!`,
        body: "Welcome to the SmartHire Admin Console. Let's take a quick tour of your platform management tools!",
        expression: "waving",
      },
      {
        id: "adm-overview",
        route: "/admin",
        selector: '[data-tour="admin-overview"]',
        fallbackSelector: '[data-tour="admin-sidebar"]',
        title: "Platform Overview",
        body: "Check active users, evaluation averages, storage usage, and whether your database and cache are healthy at a glance.",
        expression: "happy",
      },
      {
        id: "adm-users",
        route: "/admin",
        selector: '[data-tour="admin-nav-users"]',
        fallbackSelector: '[data-tour="admin-sidebar"]',
        title: "User Management & Requests",
        body: "Open User Management to review recruiter access requests, provision accounts, and manage roles or account status.",
        expression: "focused",
      },
      {
        id: "adm-ai-health",
        route: "/admin",
        selector: '[data-tour="admin-nav-ai"]',
        fallbackSelector: '[data-tour="admin-sidebar"]',
        title: "Monitoring, AI & System Health",
        body: "Track live interviews, adjust AI settings with progressive disclosure, and clean up expired tokens in System Health.",
        expression: "curious",
      },
      {
        id: "adm-logs",
        route: "/admin",
        selector: '[data-tour="admin-nav-logs"]',
        fallbackSelector: '[data-tour="admin-sidebar"]',
        title: "Notifications & Audit Logs",
        body: "Send scheduled reminders from Notifications and review administrative activity and security events in Audit Logs.",
        expression: "celebrating",
      },
    ];
  }

  return [
    {
      id: "intro",
      route: "/",
      centerStage: true,
      title: `Hey, ${first}! I'm Hiro!`,
      body: `Hey, ${first}! I'm Hiro, your career companion. Let me show you around SmartHire AI!`,
      expression: "waving",
    },
    {
      id: "dashboard",
      route: "/",
      selector: '[data-tour="nav-dashboard"]',
      title: "Dashboard & Analytics",
      body: "Track completed sessions, score trends, skill gaps, weak-area predictions, and your personal improvement goals.",
      expression: "happy",
    },
    {
      id: "resumes",
      route: "/resumes",
      selector: '[data-tour="nav-resumes"]',
      title: "Resume Intelligence",
      body: "Upload your PDF resume for layout-aware fact extraction and AI-synthesized interview focus areas.",
      expression: "curious",
    },
    {
      id: "interview-setup",
      route: "/interview",
      selector: '[data-tour="interview-config"]',
      fallbackSelector: '[data-tour="nav-interview"]',
      title: "Interview Configuration & Difficulty",
      body: "Choose Technical, HR, Behavioral, or Aptitude mode, pick Easy, Medium, or Hard difficulty, and optionally attach your resume before starting.",
      expression: "focused",
    },
    {
      id: "interview-controls",
      route: "/interview",
      selector: '[data-tour="interview-difficulty"]',
      fallbackSelector: '[data-tour="nav-interview"]',
      title: "Webcam, Mic, Timer & Controls",
      body: "Before questions begin, you'll confirm consent and test your webcam & microphone. Live sessions include a countdown timer, pause/resume, and dictation—and I'll step away so you stay focused.",
      expression: "encouraging",
    },
    {
      id: "results-scores",
      route: "/results",
      selector: '[data-tour="results-breakdown"]',
      fallbackSelector: '[data-tour="results-overview"]',
      title: "Scores, Breakdown & Question Feedback",
      body: "Review your 0–100 overall score, Communication, Technical, Confidence-related, and Professionalism category breakdowns, plus question-wise AI feedback.",
      expression: "happy",
    },
    {
      id: "results-reports",
      route: "/results",
      selector: '[data-tour="results-report-btn"]',
      fallbackSelector: '[data-tour="results-overview"]',
      title: "Recommendations & PDF Reports",
      body: "Explore personalized improvement recommendations, improved answer examples, and download formatted PDF evaluation reports anytime.",
      expression: "celebrating",
    },
    {
      id: "notifs",
      selector: '[data-tour="notifications-btn"]',
      title: "Notifications & Ready to Grow!",
      body: "You're all set! Check notifications for reminders and replay this tour anytime from the header.",
      expression: "celebrating",
    },
  ];
}

export default function GuidedTour({
  open,
  user,
  onClose,
}: {
  open: boolean;
  user?: User | null;
  onClose: () => void;
}) {
  const steps = useMemo(() => buildSteps(user), [user?.id, user?.role, user?.full_name]);
  const [idx, setIdx] = useState(0);
  const [rect, setRect] = useState<DOMRect | null>(null);
  const [leaving, setLeaving] = useState(false);
  const [vp, setVp] = useState(() => ({
    w: typeof window !== "undefined" ? window.innerWidth : 1280,
    h: typeof window !== "undefined" ? window.innerHeight : 800,
  }));
  const navigate = useNavigate();
  const location = useLocation();
  const reduced = useReducedMotion();

  const finish = () => {
    if (user) localStorage.setItem(tourStorageKey(user.id), "1");
    setLeaving(true);
    window.setTimeout(() => {
      setLeaving(false);
      setIdx(0);
      onClose();
    }, reduced ? 10 : 380);
  };

  useEffect(() => {
    if (!open) {
      setIdx(0);
      setRect(null);
      return;
    }
    const step = steps[idx];
    if (!step) return;

    if (step.route && location.pathname !== step.route) {
      navigate(step.route);
    }

    const resolveTarget = () => {
      if (!step.selector || step.centerStage) return null;
      return (
        (document.querySelector(step.selector) as HTMLElement | null) ||
        (step.fallbackSelector ? (document.querySelector(step.fallbackSelector) as HTMLElement | null) : null)
      );
    };

    const timer = window.setTimeout(() => {
      const el = resolveTarget();
      if (el) {
        el.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "nearest" });
        setRect(el.getBoundingClientRect());
      } else {
        setRect(null);
      }
    }, 160);

    const onResize = () => {
      setVp({ w: window.innerWidth, h: window.innerHeight });
      const el = resolveTarget();
      if (el) setRect(el.getBoundingClientRect());
    };
    window.addEventListener("resize", onResize);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("resize", onResize);
    };
  }, [open, idx, steps, location.pathname, navigate, reduced]);

  useEffect(() => {
    if (!open) return;
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") finish();
      else if (e.key === "ArrowRight") {
        if (idx < steps.length - 1) setIdx((i) => i + 1);
        else finish();
      } else if (e.key === "ArrowLeft") {
        setIdx((i) => Math.max(0, i - 1));
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, idx, steps.length]);

  if (!open || !steps[idx]) return null;
  const step = steps[idx];

  const vw = vp.w;
  const vh = vp.h;
  const isMobile = vw < 640;

  // Intelligent non-overlapping viewport coordinates for floating full-body Hiro + bubble
  let targetX = Math.max(16, vw / 2 - (isMobile ? 160 : 260));
  let targetY = Math.max(76, vh / 2 - (isMobile ? 140 : 120));

  if (!step.centerStage && rect) {
    const preferBelow = rect.bottom + (isMobile ? 250 : 280) < vh;
    targetY = preferBelow ? rect.bottom + 14 : Math.max(76, rect.top - 260);
    targetX = Math.min(Math.max(16, rect.left - 20), Math.max(16, vw - (isMobile ? 330 : 540)));
  }

  return (
    <div
      className="fixed inset-0 z-50 pointer-events-none"
      role="dialog"
      aria-modal="false"
      aria-label="Hiro Guided Tour"
    >
      {/* Subtle non-blocking highlight outline around active element */}
      {rect && (
        <motion.div
          layoutId="hiro-spotlight"
          initial={false}
          animate={{
            top: Math.max(4, rect.top - 4),
            left: Math.max(4, rect.left - 4),
            width: rect.width + 8,
            height: rect.height + 8,
          }}
          transition={{ type: "spring", stiffness: 260, damping: 24 }}
          className="fixed pointer-events-none rounded-xl border-2 border-[#3454D1] ring-4 ring-[#FBE477]/70"
        />
      )}

      {/* Floating Full-Body Hiro + Connected Speech Bubble */}
      <AnimatePresence>
        <motion.div
          key="floating-hiro-tour"
          initial={reduced ? undefined : { x: vw * 0.85, y: -120, opacity: 0, scale: 0.75 }}
          animate={
            leaving
              ? { x: vw + 120, y: -100, opacity: 0, scale: 0.75 }
              : { x: targetX, y: targetY, opacity: 1, scale: 1 }
          }
          transition={
            reduced
              ? { duration: 0.01 }
              : { type: "spring", stiffness: 130, damping: 18, mass: 0.9 }
          }
          className="fixed top-0 left-0 z-50 flex flex-col sm:flex-row items-center sm:items-end gap-3 pointer-events-none"
        >
          {/* Full-body animated Hiro (no card/modal container!) */}
          <motion.div
            animate={reduced ? undefined : { y: [0, -8, 0] }}
            transition={{ duration: 3.0, repeat: Infinity, ease: "easeInOut" }}
            className="shrink-0"
          >
            <HiroMascot expression="waving" size="tour" />
          </motion.div>

          {/* Connected Speech Bubble */}
          <div className="pointer-events-auto w-[300px] sm:w-[320px] rounded-2xl border border-[#172033]/15 bg-[#FFFDF5] text-[#172033] shadow-2xl shadow-[#172033]/15 p-4 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[11px] font-bold uppercase tracking-wider text-[#3454D1]">
                Step {idx + 1} of {steps.length}
              </span>
              <button
                type="button"
                onClick={finish}
                aria-label="Close tour"
                className="p-1 rounded-lg text-[#172033]/60 hover:text-[#172033] hover:bg-[#172033]/5"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div>
              <h3 className="text-sm font-bold text-[#172033]">{step.title}</h3>
              <p className="text-xs text-[#172033]/80 mt-1 leading-relaxed">{step.body}</p>
            </div>

            <div className="flex items-center justify-between pt-2 border-t border-[#172033]/10">
              <button
                type="button"
                onClick={finish}
                className="text-xs font-medium text-[#172033]/60 hover:text-[#172033]"
              >
                Skip tour
              </button>
              <div className="flex items-center gap-1.5">
                {idx > 0 && (
                  <button
                    type="button"
                    onClick={() => setIdx((i) => i - 1)}
                    className="inline-flex items-center gap-0.5 px-2.5 py-1.5 rounded-lg border border-[#172033]/15 text-xs font-semibold hover:bg-[#172033]/5"
                  >
                    <ChevronLeft className="w-3.5 h-3.5" />
                    Back
                  </button>
                )}
                {idx < steps.length - 1 ? (
                  <button
                    type="button"
                    onClick={() => setIdx((i) => i + 1)}
                    className="inline-flex items-center gap-0.5 px-3 py-1.5 rounded-lg bg-[#3454D1] hover:bg-[#2742B0] text-white text-xs font-semibold"
                  >
                    Next
                    <ChevronRight className="w-3.5 h-3.5" />
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={finish}
                    className="px-3 py-1.5 rounded-lg bg-[#3454D1] hover:bg-[#2742B0] text-white text-xs font-semibold"
                  >
                    Finish
                  </button>
                )}
              </div>
            </div>
          </div>
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
