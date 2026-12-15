import React, { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { ArrowRight, CheckCircle2, Mic, Shield, Sparkles, TrendingUp, Users } from "lucide-react";
import BrandLogo from "../components/BrandLogo";
import HiroMascot from "../components/HiroMascot";
import HiroStage from "../components/HiroStage";

gsap.registerPlugin(ScrollTrigger);

const JOURNEY_STEPS = [
  {
    step: "01",
    title: "Resume Intelligence",
    desc: "Upload any single or two-column PDF. SmartHire extracts verified education, experience, projects, and skills separately from AI-generated insights.",
    accent: "bg-[#FBE477]",
  },
  {
    step: "02",
    title: "Personalized Questions",
    desc: "Local Ollama (Qwen 2.5) tailors technical, HR, behavioral, and aptitude questions to your actual resume and target domain.",
    accent: "bg-[#C4B5FD]",
  },
  {
    step: "03",
    title: "AI Interview",
    desc: "Practise in a calm, distraction-free room with voice dictation, Faster-Whisper transcription, adaptive follow-ups, and consent-based webcam cues.",
    accent: "bg-[#FF9275]",
  },
  {
    step: "04",
    title: "Intelligent Evaluation",
    desc: "Every response is scored across 19 rubric criteria with explicit measured, estimated, and AI-assessed labels plus improved answer examples.",
    accent: "bg-[#3454D1] text-white",
  },
  {
    step: "05",
    title: "Career Growth",
    desc: "Track score trends, identify weak areas with statistical transparency, set personal goals, and export recruiter-ready PDF reports.",
    accent: "bg-[#FBE477]",
  },
];

const SHOWCASE_TABS = [
  {
    id: "resume",
    label: "Resume Intelligence",
    title: "Grounded Extraction, Zero Hallucinations",
    desc: "Layout-aware PDF parsing with Tesseract OCR fallback separates factual resume entries from AI-synthesized strengths and interview focus areas.",
    preview: [
      { k: "Extracted Skills", v: "Python, FastAPI, PostgreSQL, React, Docker" },
      { k: "Focus Areas (AI)", v: "Query indexing trade-offs, REST API auth flows" },
      { k: "Validation", v: "Cross-checked against source PDF text" },
    ],
  },
  {
    id: "speech",
    label: "Speech & Clarity",
    title: "Real-Time Audio & Structural Grammar",
    desc: "CPU-optimized Faster-Whisper transcribes spoken answers with timestamped segments, filler-word frequency, WPM pacing, and offline grammar checks.",
    preview: [
      { k: "Speaking Pace", v: "142 WPM (Balanced 120–160 target)" },
      { k: "Filler Detection", v: "0 fillers detected in spoken mode" },
      { k: "Typed Mode Guard", v: "Speech metrics marked Inapplicable when typed" },
    ],
  },
  {
    id: "evaluation",
    label: "Rubric Evaluation",
    title: "Evidence-Backed Scoring & Coaching",
    desc: "Transparent 30/25/30/15 rubric weighting with question-wise evidence, hypothetical answer improvements, and verified learning resources.",
    preview: [
      { k: "Rubric Coverage", v: "Measured vs AI-Assessed vs Inapplicable" },
      { k: "Question Evidence", v: "Cites candidate's actual technical trade-offs" },
      { k: "Exportable PDF", v: "Paginated Career Studio report" },
    ],
  },
];

export default function LandingPage() {
  const pageRef = useRef<HTMLDivElement>(null);
  const [activeTab, setActiveTab] = useState(SHOWCASE_TABS[0].id);

  useEffect(() => {
    const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
    if (reduced || !pageRef.current) return;

    const ctx = gsap.context(() => {
      gsap.from(".hero-reveal", {
        y: 24,
        opacity: 0,
        duration: 0.7,
        stagger: 0.1,
        ease: "power3.out",
      });
      gsap.from(".journey-card", {
        y: 28,
        opacity: 0,
        duration: 0.6,
        stagger: 0.12,
        ease: "power2.out",
        scrollTrigger: {
          trigger: "#journey",
          start: "top 80%",
          once: true,
        },
      });
    }, pageRef);

    return () => ctx.revert();
  }, []);

  const currentTab = SHOWCASE_TABS.find((t) => t.id === activeTab) || SHOWCASE_TABS[0];

  return (
    <div ref={pageRef} className="min-h-screen bg-[#FFFDF5] text-[#172033]">
      {/* Top Studio Header */}
      <header className="sticky top-0 z-30 border-b border-[#172033]/10 bg-[#FFFDF5]/90 backdrop-blur">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <Link to="/" className="flex items-center">
            <BrandLogo variant="full" theme="light" size="sm" />
          </Link>
          <nav className="hidden md:flex items-center gap-6 text-sm font-medium text-[#172033]/80">
            <a href="#journey" className="hover:text-[#3454D1] transition-colors">Workflow</a>
            <a href="#showcase" className="hover:text-[#3454D1] transition-colors">Platform</a>
            <a href="#roles" className="hover:text-[#3454D1] transition-colors">For Teams</a>
          </nav>
          <div className="flex items-center gap-3">
            <Link to="/login" className="text-sm font-medium text-[#172033] hover:text-[#3454D1] px-3 py-1.5">
              Sign In
            </Link>
            <Link
              to="/login"
              className="px-4 py-2 rounded-xl bg-[#3454D1] hover:bg-[#2742B0] text-white text-sm font-semibold shadow-sm transition-colors"
            >
              Start Practising
            </Link>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 pt-12 pb-16 lg:pt-20 lg:pb-24">
        <div className="grid lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-6 space-y-6">
            <div className="hero-reveal inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#FBE477]/60 border border-[#172033]/10 text-xs font-semibold text-[#172033]">
              <Sparkles className="w-3.5 h-3.5 text-[#3454D1]" />
              Career Studio • AI Interview Intelligence
            </div>
            <h1 className="hero-reveal text-4xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight text-[#172033] leading-[1.08]">
              Prepare smarter.{" "}
              <span className="text-[#3454D1]">Interview better.</span>
            </h1>
            <p className="hero-reveal text-base sm:text-lg text-[#172033]/75 max-w-xl leading-relaxed">
              An AI-powered interview intelligence platform designed to strengthen communication, develop technical skills and accelerate career readiness.
            </p>
            <div className="hero-reveal flex flex-wrap items-center gap-3 pt-1">
              <Link
                to="/login"
                className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-[#3454D1] hover:bg-[#2742B0] text-white font-semibold text-sm shadow-md shadow-[#3454D1]/20 transition-all"
              >
                Start Practising
                <ArrowRight className="w-4 h-4" />
              </Link>
              <a
                href="#journey"
                className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl border border-[#172033]/15 bg-white hover:bg-[#FBE477]/20 text-[#172033] font-semibold text-sm transition-colors"
              >
                Explore Platform
              </a>
            </div>
          </div>

          {/* Interactive 3D Hiro + Product Studio Composition */}
          <div className="lg:col-span-6 relative">
            <div className="rounded-3xl border border-[#172033]/10 bg-white shadow-xl shadow-[#172033]/5 p-5 sm:p-6 relative overflow-hidden">
              <div className="flex items-center justify-between border-b border-[#172033]/10 pb-3 mb-3">
                <div className="flex items-center gap-2">
                  <span className="w-2.5 h-2.5 rounded-full bg-[#FF9275]" />
                  <span className="w-2.5 h-2.5 rounded-full bg-[#FBE477]" />
                  <span className="w-2.5 h-2.5 rounded-full bg-[#3454D1]" />
                  <span className="text-xs font-semibold text-[#172033]/70 ml-2">Career Studio • Companion Preview</span>
                </div>
                <span className="text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-[#C4B5FD]/35 text-[#172033]">
                  Meet Hiro
                </span>
              </div>

              <div className="grid sm:grid-cols-5 gap-4 items-center">
                <div className="sm:col-span-3">
                  <HiroStage className="h-[310px] w-full" />
                </div>
                <div className="sm:col-span-2 space-y-2.5 text-xs">
                  <div className="rounded-2xl bg-[#FFFDF5] border border-[#172033]/10 p-3 space-y-1">
                    <div className="font-semibold text-[#172033]">Hiro, Career Companion</div>
                    <p className="text-[#172033]/70">
                      Guides your onboarding, tracks skill growth, and celebrates milestones.
                    </p>
                  </div>
                  <div className="rounded-2xl bg-[#FBE477]/35 border border-[#172033]/10 p-3 flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-[#3454D1] shrink-0" />
                    <span className="font-medium text-[#172033]">19-point rubric transparency</span>
                  </div>
                  <div className="rounded-2xl bg-[#C4B5FD]/25 border border-[#172033]/10 p-3 flex items-center gap-2">
                    <Mic className="w-4 h-4 text-[#3454D1] shrink-0" />
                    <span className="font-medium text-[#172033]">Local AI &amp; Faster-Whisper</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Intelligent Interview Journey */}
      <section id="journey" className="border-t border-[#172033]/10 bg-white py-16 lg:py-24">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 space-y-10">
          <div className="max-w-2xl space-y-2">
            <div className="text-xs font-bold uppercase tracking-wider text-[#3454D1]">
              Intelligent Interview Journey
            </div>
            <h2 className="text-3xl sm:text-4xl font-bold text-[#172033]">
              Five connected stages from resume to readiness
            </h2>
          </div>

          <div className="grid md:grid-cols-5 gap-4">
            {JOURNEY_STEPS.map((s) => (
              <div
                key={s.step}
                className="journey-card rounded-2xl border border-[#172033]/10 bg-[#FFFDF5] p-5 flex flex-col justify-between gap-4 hover:border-[#3454D1]/40 transition-colors"
              >
                <div className="space-y-3">
                  <span className={`inline-flex items-center justify-center w-9 h-9 rounded-xl font-bold text-xs ${s.accent}`}>
                    {s.step}
                  </span>
                  <h3 className="text-base font-bold text-[#172033]">{s.title}</h3>
                  <p className="text-xs leading-relaxed text-[#172033]/75">{s.desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Interactive Product Showcase */}
      <section id="showcase" className="border-t border-[#172033]/10 py-16 lg:py-24">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 space-y-8">
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
            <div className="space-y-2">
              <div className="text-xs font-bold uppercase tracking-wider text-[#3454D1]">
                Interactive Product Preview (Demo Data)
              </div>
              <h2 className="text-3xl font-bold text-[#172033]">
                Built for measurable, transparent coaching
              </h2>
            </div>
            <div className="flex flex-wrap gap-2">
              {SHOWCASE_TABS.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setActiveTab(t.id)}
                  className={`px-4 py-2 rounded-xl text-xs font-semibold transition-colors ${
                    activeTab === t.id
                      ? "bg-[#3454D1] text-white"
                      : "bg-white border border-[#172033]/15 text-[#172033] hover:bg-[#FBE477]/30"
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>
          </div>

          <div className="rounded-3xl border border-[#172033]/10 bg-white p-6 sm:p-8 grid lg:grid-cols-12 gap-8 items-center shadow-sm">
            <div className="lg:col-span-6 space-y-3">
              <h3 className="text-2xl font-bold text-[#172033]">{currentTab.title}</h3>
              <p className="text-sm text-[#172033]/75 leading-relaxed">{currentTab.desc}</p>
            </div>
            <div className="lg:col-span-6 space-y-2.5">
              {currentTab.preview.map((row) => (
                <div
                  key={row.k}
                  className="rounded-xl border border-[#172033]/10 bg-[#FFFDF5] px-4 py-3 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-1 text-xs"
                >
                  <span className="font-semibold text-[#172033]/70">{row.k}</span>
                  <span className="font-semibold text-[#172033]">{row.v}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Role-Based Showcase */}
      <section id="roles" className="border-t border-[#172033]/10 bg-white py-16 lg:py-24">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 space-y-10">
          <div className="max-w-2xl space-y-2">
            <div className="text-xs font-bold uppercase tracking-wider text-[#3454D1]">Role-Based Workspaces</div>
            <h2 className="text-3xl font-bold text-[#172033]">Tailored for Candidates, Recruiters &amp; Admins</h2>
          </div>

          <div className="grid md:grid-cols-3 gap-6">
            <div className="rounded-2xl border border-[#172033]/10 bg-[#FFFDF5] p-6 space-y-3">
              <div className="w-10 h-10 rounded-xl bg-[#FBE477] flex items-center justify-center">
                <TrendingUp className="w-5 h-5 text-[#172033]" />
              </div>
              <h3 className="text-lg font-bold">Candidates</h3>
              <p className="text-xs text-[#172033]/75 leading-relaxed">
                Upload resumes, practise adaptive AI interviews, review question-wise evidence, set personal goals, and export progress PDFs.
              </p>
            </div>

            <div className="rounded-2xl border border-[#172033]/10 bg-[#FFFDF5] p-6 space-y-3">
              <div className="w-10 h-10 rounded-xl bg-[#C4B5FD]/60 flex items-center justify-center">
                <Users className="w-5 h-5 text-[#172033]" />
              </div>
              <h3 className="text-lg font-bold">Recruiters</h3>
              <p className="text-xs text-[#172033]/75 leading-relaxed">
                Review consented candidates, compare comparable assessments (with behavioral proxies excluded), assign scheduled interviews, and export CSV/PDFs.
              </p>
            </div>

            <div className="rounded-2xl border border-[#172033]/10 bg-[#FFFDF5] p-6 space-y-3">
              <div className="w-10 h-10 rounded-xl bg-[#FF9275]/50 flex items-center justify-center">
                <Shield className="w-5 h-5 text-[#172033]" />
              </div>
              <h3 className="text-lg font-bold">Administrators</h3>
              <p className="text-xs text-[#172033]/75 leading-relaxed">
                Manage user roles, monitor PostgreSQL/Redis health, inspect LLM fallback rates, configure AI settings, and audit security logs.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Final CTA */}
      <section className="border-t border-[#172033]/10 py-16">
        <div className="max-w-5xl mx-auto px-4 sm:px-6">
          <div className="rounded-3xl border border-[#172033]/10 bg-[#FBE477]/45 p-8 sm:p-10 flex flex-col sm:flex-row items-center justify-between gap-6">
            <div className="space-y-2 text-center sm:text-left">
              <h2 className="text-2xl sm:text-3xl font-bold text-[#172033]">
                Ready for your next interview?
              </h2>
              <p className="text-sm text-[#172033]/80 max-w-md">
                Start practising with structured rubric feedback, speech coaching, and Hiro by your side.
              </p>
              <div className="pt-2">
                <Link
                  to="/login"
                  className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-[#3454D1] hover:bg-[#2742B0] text-white text-sm font-semibold"
                >
                  Start Practising
                  <ArrowRight className="w-4 h-4" />
                </Link>
              </div>
            </div>
            <HiroMascot expression="encouraging" size="lg" />
          </div>
        </div>
      </section>

      <footer className="border-t border-[#172033]/10 py-6 px-4 sm:px-6 text-xs text-[#172033]/65">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-3">
          <BrandLogo variant="full" theme="light" size="xs" />
          <span>SmartHire AI Career Studio • Infosys Springboard Project • Practice Decision-Support Only</span>
        </div>
      </footer>
    </div>
  );
}
