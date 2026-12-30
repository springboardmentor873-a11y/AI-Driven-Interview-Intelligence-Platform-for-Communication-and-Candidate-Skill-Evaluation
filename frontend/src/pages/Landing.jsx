import { useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  BarChart3,
  Briefcase,
  Check,
  Clock,
  FileText,
  GraduationCap,
  Menu,
  MessageSquare,
  Mic,
  Search,
  ShieldCheck,
  UserCheck,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import BrandLogo from "../components/BrandLogo";
import heroPortrait from "../assets/hero-interview.jpg";

const rubricPillars = [
  { name: "Communication", weight: "30%", barWidth: "72%", barClass: "bg-ocean-deep" },
  { name: "Technical Relevance", weight: "30%", barWidth: "76%", barClass: "bg-ocean-mid" },
  { name: "Confidence & Pacing", weight: "25%", barWidth: "64%", barClass: "bg-ocean-sky" },
  { name: "Professionalism", weight: "15%", barWidth: "82%", barClass: "bg-blush-deep" },
];

export default function Landing() {
  const { user, defaultDashboardPath } = useAuth();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <div className="min-h-screen bg-ocean-canvas text-ink-primary selection:bg-ocean-deep selection:text-white overflow-x-hidden">
      {/* 1. Hero Atmosphere & Floating Pill Navigation */}
      <div className="hero-atmosphere border-b border-line">
        <header className="pt-4 sm:pt-6 px-4 sm:px-6 sticky top-0 z-40">
          <nav
            aria-label="Primary navigation"
            className="max-w-6xl mx-auto h-14 sm:h-16 px-4 sm:px-6 rounded-full bg-white/90 backdrop-blur-md border border-line shadow-card flex items-center justify-between gap-4"
          >
            <Link to="/" className="focus:outline-none flex-shrink-0">
              <BrandLogo size="sm" />
            </Link>

            <div className="hidden md:flex items-center gap-7 text-xs font-semibold text-ink-secondary">
              <a href="#how-it-works" className="hover:text-ocean-deep transition-colors">
                How it works
              </a>
              <a href="#assessment" className="hover:text-ocean-deep transition-colors">
                Assessment rubric
              </a>
              <a href="#candidates" className="hover:text-ocean-deep transition-colors">
                Candidates
              </a>
              <a href="#recruiters" className="hover:text-ocean-deep transition-colors">
                Recruiters
              </a>
            </div>

            <div className="hidden sm:flex items-center gap-2.5 flex-shrink-0">
              {user ? (
                <Link to={defaultDashboardPath} className="btn-primary text-xs py-2 px-4">
                  <span>Open Workspace</span>
                  <ArrowRight size={13} />
                </Link>
              ) : (
                <>
                  <Link
                    to="/auth/login"
                    className="btn-quiet text-xs px-3.5 py-2"
                  >
                    Sign in
                  </Link>
                  <Link to="/workspace" className="btn-primary text-xs py-2 px-4">
                    <span>Start practising</span>
                    <ArrowRight size={13} />
                  </Link>
                </>
              )}
            </div>

            <button
              type="button"
              onClick={() => setMobileMenuOpen((v) => !v)}
              className="md:hidden icon-btn"
              aria-label="Toggle navigation menu"
              aria-expanded={mobileMenuOpen}
            >
              {mobileMenuOpen ? <X size={19} /> : <Menu size={19} />}
            </button>
          </nav>

          {mobileMenuOpen && (
            <div className="md:hidden max-w-6xl mx-auto mt-2 rounded-3xl border border-line bg-white shadow-elevated px-5 py-4 space-y-2.5 text-xs font-semibold text-ink-primary">
              <a
                href="#how-it-works"
                onClick={() => setMobileMenuOpen(false)}
                className="block py-1.5 hover:text-ocean-mid"
              >
                How it works
              </a>
              <a
                href="#assessment"
                onClick={() => setMobileMenuOpen(false)}
                className="block py-1.5 hover:text-ocean-mid"
              >
                Assessment rubric
              </a>
              <a
                href="#candidates"
                onClick={() => setMobileMenuOpen(false)}
                className="block py-1.5 hover:text-ocean-mid"
              >
                Candidates
              </a>
              <a
                href="#recruiters"
                onClick={() => setMobileMenuOpen(false)}
                className="block py-1.5 hover:text-ocean-mid"
              >
                Recruiters
              </a>
              <div className="pt-3 border-t border-line-subtle flex flex-col gap-2">
                {user ? (
                  <Link
                    to={defaultDashboardPath}
                    onClick={() => setMobileMenuOpen(false)}
                    className="btn-primary text-xs justify-center"
                  >
                    Open Workspace
                  </Link>
                ) : (
                  <>
                    <Link
                      to="/auth/login"
                      onClick={() => setMobileMenuOpen(false)}
                      className="btn-secondary text-xs justify-center"
                    >
                      Sign in
                    </Link>
                    <Link
                      to="/workspace"
                      onClick={() => setMobileMenuOpen(false)}
                      className="btn-primary text-xs justify-center"
                    >
                      Start practising
                    </Link>
                  </>
                )}
              </div>
            </div>
          )}
        </header>

        {/* Hero Section */}
        <section className="max-w-6xl mx-auto px-4 sm:px-6 pt-12 pb-16 sm:pt-16 sm:pb-20 lg:pt-20 lg:pb-24">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
            {/* Left Copy */}
            <div className="lg:col-span-6">
              <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white/85 border border-line text-[11px] font-bold text-ocean-deep tracking-wider uppercase mb-6 shadow-subtle">
                <span className="w-2 h-2 rounded-full bg-ocean-mid" />
                <span>Interview Practice &amp; Evaluation</span>
              </div>

              <h1 className="text-4xl sm:text-5xl lg:text-[56px] font-extrabold text-ocean-deep tracking-tight leading-[1.06] mb-5">
                Make Every <br className="hidden sm:inline" />
                Interview Count.
              </h1>

              <p className="text-base sm:text-lg text-ink-secondary max-w-xl leading-relaxed mb-8">
                Practise with purpose. Understand your strengths. Walk into your next interview with confidence.
              </p>

              <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3 mb-9">
                {user ? (
                  <Link
                    to={defaultDashboardPath}
                    className="btn-primary h-12 px-7 text-sm justify-center"
                  >
                    <span>Open Your Workspace</span>
                    <ArrowRight size={15} />
                  </Link>
                ) : (
                  <>
                    <Link
                      to="/workspace"
                      className="btn-primary h-12 px-7 text-sm justify-center"
                    >
                      <span>Start practising</span>
                      <ArrowRight size={15} />
                    </Link>
                    <Link
                      to="/workspace"
                      className="btn-secondary h-12 px-6 text-sm justify-center"
                    >
                      <span>Explore for recruiters</span>
                    </Link>
                  </>
                )}
              </div>

              <div className="pt-6 border-t border-line/80 flex flex-wrap items-center gap-y-2 gap-x-6 text-xs text-ink-secondary font-medium">
                <span className="inline-flex items-center gap-1.5">
                  <Check size={14} className="text-ocean-mid flex-shrink-0" />
                  <span>Four-pillar weighted rubric</span>
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Check size={14} className="text-ocean-mid flex-shrink-0" />
                  <span>Written &amp; spoken response modes</span>
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Check size={14} className="text-ocean-mid flex-shrink-0" />
                  <span>Private workspace controls</span>
                </span>
              </div>
            </div>

            {/* Right Asymmetric Product Preview Composition */}
            <div className="lg:col-span-6">
              <div className="relative bg-white/95 border border-line rounded-3xl p-4 sm:p-5 shadow-hero">
                <div className="relative rounded-2xl overflow-hidden bg-ocean-mist aspect-[16/10]">
                  <img
                    src={heroPortrait}
                    alt="Candidate preparing calmly during a structured mock interview session"
                    className="w-full h-full object-cover object-center"
                  />
                  <div className="absolute inset-0 bg-gradient-to-t from-ocean-deep/65 via-transparent to-transparent" />
                  <div className="absolute bottom-3 left-3 right-3 flex items-center justify-between gap-2 text-white">
                    <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-ocean-deep/80 backdrop-blur-sm text-[11px] font-semibold">
                      <Mic size={12} className="text-ocean-sky" />
                      <span>Consent-governed interview room</span>
                    </span>
                    <span className="px-2.5 py-1 rounded-full bg-white/90 text-ocean-deep text-[10px] font-bold uppercase tracking-wider">
                      Illustrative View
                    </span>
                  </div>
                </div>

                {/* Below Portrait: Genuine Rubric Weight Overview Cards */}
                <div className="mt-4 grid grid-cols-1 sm:grid-cols-12 gap-3.5 items-stretch">
                  <div className="sm:col-span-7 rounded-2xl border border-line bg-ocean-canvas p-4">
                    <div className="flex items-center justify-between gap-2 mb-3">
                      <span className="text-xs font-bold text-ocean-deep">
                        Assessment Weights
                      </span>
                      <span className="badge badge-blue">4 Pillars</span>
                    </div>
                    <div className="space-y-2.5">
                      {rubricPillars.map((pillar) => (
                        <div key={pillar.name}>
                          <div className="flex items-center justify-between text-[11px] mb-1">
                            <span className="font-medium text-ink-primary">{pillar.name}</span>
                            <span className="font-mono font-semibold text-ink-secondary">
                              {pillar.weight}
                            </span>
                          </div>
                          <div className="h-1.5 w-full rounded-full bg-line-subtle overflow-hidden">
                            <div
                              className={`h-full rounded-full ${pillar.barClass}`}
                              style={{ width: pillar.barWidth }}
                            />
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="sm:col-span-5 rounded-2xl border border-blush-border bg-blush-soft p-4 flex flex-col justify-between">
                    <div>
                      <span className="text-[10px] font-bold uppercase tracking-wider text-blush-deep block mb-1.5">
                        Honest Scoring
                      </span>
                      <p className="text-xs font-bold text-ocean-deep leading-snug mb-1.5">
                        Missing metrics stay transparent
                      </p>
                      <p className="text-[11px] text-ink-secondary leading-relaxed">
                        Written-only sessions remain fully supported. Unavailable audio or visual signals are never scored as zero.
                      </p>
                    </div>
                    <div className="mt-3 pt-2.5 border-t border-blush-border/70 text-[10px] font-semibold text-blush-deep">
                      Actual reports reflect your real answers
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>
      </div>

      {/* 2. Platform Capabilities Bento */}
      <section className="py-16 sm:py-20 bg-white border-b border-line">
        <div className="max-w-6xl mx-auto px-4 sm:px-6">
          <div className="max-w-2xl mb-10">
            <span className="eyebrow block mb-2">PLATFORM ARCHITECTURE</span>
            <h2 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-ocean-deep mb-3">
              Designed for purposeful preparation and clear evidence.
            </h2>
            <p className="text-sm text-ink-secondary leading-relaxed">
              Every module works together inside a single preparation loop — from parsing your background to generating printable feedback reports.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-12 gap-5">
            <div className="md:col-span-7 rounded-3xl border border-line bg-ocean-mist/60 p-6 sm:p-7 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between gap-2 mb-4">
                  <span className="badge badge-blue">
                    <FileText size={12} />
                    <span>Resume Intelligence</span>
                  </span>
                  <span className="text-[11px] font-semibold text-ink-secondary">PDF &amp; DOCX</span>
                </div>
                <h3 className="text-lg font-bold text-ocean-deep mb-2">
                  Questions tailored to what you have actually built
                </h3>
                <p className="text-xs sm:text-sm text-ink-secondary leading-relaxed max-w-xl">
                  Upload your resume to extract verified skills, role experience, and growth opportunities, then configure mock interviews directly around your background.
                </p>
              </div>
              <div className="mt-6 pt-4 border-t border-line flex flex-wrap gap-2">
                {["Technical", "Behavioral", "System Design", "Mixed"].map((track) => (
                  <span key={track} className="badge badge-slate">
                    {track}
                  </span>
                ))}
              </div>
            </div>

            <div className="md:col-span-5 rounded-3xl border border-blush-border bg-blush-soft p-6 sm:p-7 flex flex-col justify-between">
              <div>
                <span className="badge badge-blush mb-4">
                  <Mic size={12} />
                  <span>Consent Controls</span>
                </span>
                <h3 className="text-lg font-bold text-ocean-deep mb-2">
                  Spoken or written, on your terms
                </h3>
                <p className="text-xs sm:text-sm text-ink-secondary leading-relaxed">
                  Enable microphone and optional camera checks per session, review spoken transcripts separately from typed answers, or revoke monitoring at any point without losing progress.
                </p>
              </div>
              <div className="mt-5 text-[11px] font-semibold text-blush-deep">
                Written-only interviews supported end to end
              </div>
            </div>

            <div className="md:col-span-5 rounded-3xl border border-line bg-white p-6 sm:p-7 shadow-card">
              <span className="badge badge-slate mb-4">
                <Clock size={12} />
                <span>Pacing &amp; Delivery</span>
              </span>
              <h3 className="text-base font-bold text-ocean-deep mb-2">
                Clear communication metrics
              </h3>
              <p className="text-xs sm:text-sm text-ink-secondary leading-relaxed">
                Track speaking pace, filler-word patterns, answer structure, and question timing without reducing complex answers to misleading shortcuts.
              </p>
            </div>

            <div className="md:col-span-7 rounded-3xl border border-line bg-white p-6 sm:p-7 shadow-card">
              <span className="badge badge-blue mb-4">
                <BarChart3 size={12} />
                <span>Longitudinal Progress</span>
              </span>
              <h3 className="text-base font-bold text-ocean-deep mb-2">
                Readiness trends, reminders, and A4 PDF reports
              </h3>
              <p className="text-xs sm:text-sm text-ink-secondary leading-relaxed">
                Follow score progression across attempts, schedule practice reminders in your timezone, and export structured A4 reports with question-by-question feedback.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* 3. How It Works */}
      <section id="how-it-works" className="py-16 sm:py-20 bg-ocean-canvas border-b border-line">
        <div className="max-w-6xl mx-auto px-4 sm:px-6">
          <div className="max-w-2xl mb-12">
            <span className="eyebrow block mb-2">HOW IT WORKS</span>
            <h2 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-ocean-deep mb-3">
              Three focused stages from resume upload to review.
            </h2>
            <p className="text-sm text-ink-secondary leading-relaxed">
              Every session saves progress continuously so you can complete full practice rounds reliably.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {[
              {
                step: "01",
                title: "Configure your session",
                body: "Select your parsed resume, target role, difficulty tier, and track — Technical, Behavioral, System Design, or Mixed.",
                tag: "Personalized prompts",
              },
              {
                step: "02",
                title: "Respond under realistic pacing",
                body: "Type structured answers, record spoken explanations, or enable optional delivery insights with explicit permission.",
                tag: "Timed practice room",
              },
              {
                step: "03",
                title: "Inspect actionable feedback",
                body: "Review question-level feedback, four-pillar coverage, communication metrics, and benchmark answer guidance.",
                tag: "Printable A4 report",
              },
            ].map((item) => (
              <div
                key={item.step}
                className="bg-white border border-line rounded-3xl p-6 sm:p-7 shadow-card flex flex-col justify-between"
              >
                <div>
                  <span className="inline-flex items-center justify-center h-9 px-3 rounded-full bg-ocean-ice/75 text-ocean-deep font-mono text-xs font-bold mb-4">
                    Step {item.step}
                  </span>
                  <h3 className="text-base font-bold text-ocean-deep mb-2">{item.title}</h3>
                  <p className="text-xs sm:text-sm text-ink-secondary leading-relaxed">
                    {item.body}
                  </p>
                </div>
                <div className="mt-5 pt-4 border-t border-line-subtle text-[11px] font-semibold text-ocean-mid">
                  {item.tag}
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 4. Assessment Standard */}
      <section id="assessment" className="py-16 sm:py-20 bg-white border-b border-line">
        <div className="max-w-6xl mx-auto px-4 sm:px-6">
          <div className="max-w-2xl mb-12">
            <span className="eyebrow block mb-2">EVALUATION CRITERIA</span>
            <h2 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-ocean-deep mb-3">
              Transparent weights across four core competencies.
            </h2>
            <p className="text-sm text-ink-secondary leading-relaxed">
              Every evaluation separates substantive answer reasoning from delivery signals and displays effective coverage whenever a modality is omitted.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
            {[
              {
                title: "Communication Clarity (30%)",
                text: "Examines conciseness, structural clarity, and spoken pace or filler-word discipline when audio is recorded.",
              },
              {
                title: "Technical Relevance (30%)",
                text: "Assesses whether responses directly address core domain requirements, trade-offs, and practical engineering details.",
              },
              {
                title: "Confidence & Engagement (25%)",
                text: "Evaluates observable pacing and delivery cues without inferring psychological states or internal traits.",
              },
              {
                title: "Professionalism (15%)",
                text: "Considers thoughtful tone, clarity of ownership, and balanced explanation of decisions and outcomes.",
              },
              {
                title: "Separate Typed & Spoken Paths",
                text: "Manually edited written responses and spoken audio transcripts remain distinct so nothing is overwritten or double-counted.",
              },
            ].map((card) => (
              <div key={card.title} className="rounded-2xl border border-line bg-ocean-canvas p-6">
                <h3 className="text-sm font-bold text-ocean-deep mb-2">{card.title}</h3>
                <p className="text-xs text-ink-secondary leading-relaxed">{card.text}</p>
              </div>
            ))}

            <div className="rounded-2xl bg-ocean-deep text-white p-6 flex flex-col justify-between">
              <div>
                <span className="text-[10px] font-mono uppercase tracking-wider text-ocean-sky block mb-2">
                  REPORTING STANDARD
                </span>
                <h3 className="text-sm font-bold mb-2">No fabricated scores</h3>
                <p className="text-xs text-ocean-ice/90 leading-relaxed">
                  Unavailable signals stay explicitly labelled as unavailable, and automated hiring ranking from facial or gaze cues is strictly prohibited.
                </p>
              </div>
              <div className="text-[11px] text-ocean-sky font-semibold mt-4">
                Human-centered evaluation design
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 5. Candidates & Recruiters */}
      <section id="candidates" className="py-16 sm:py-20 bg-ocean-canvas border-b border-line">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 grid grid-cols-1 lg:grid-cols-2 gap-8">
          <div className="bg-white border border-line rounded-3xl p-7 sm:p-9 shadow-card flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between gap-2 mb-5">
                <span className="badge badge-blue">
                  <GraduationCap size={13} />
                  <span>For Candidates</span>
                </span>
                <span className="text-xs font-semibold text-ink-muted">Self-paced</span>
              </div>
              <h2 className="text-2xl font-bold text-ocean-deep tracking-tight mb-3">
                Build interview fluency before speaking with hiring teams.
              </h2>
              <p className="text-sm text-ink-secondary leading-relaxed mb-6">
                Practice difficult prompts in private, compare answers against strong benchmarks, and see concrete growth areas across sessions.
              </p>
              <ul className="space-y-2.5 text-xs text-ink-primary mb-8">
                <li className="flex items-center gap-2">
                  <Check size={14} className="text-ocean-mid" />
                  <span>Resume-grounded question sets across difficulty levels</span>
                </li>
                <li className="flex items-center gap-2">
                  <Check size={14} className="text-ocean-mid" />
                  <span>Full session history with saved responses &amp; timestamps</span>
                </li>
                <li className="flex items-center gap-2">
                  <Check size={14} className="text-ocean-mid" />
                  <span>Practice reminders and exportable assessment reports</span>
                </li>
              </ul>
            </div>
            <div>
              <Link to="/workspace" className="btn-primary text-xs h-10 px-6">
                <span>Start Candidate Practice</span>
                <ArrowRight size={14} />
              </Link>
            </div>
          </div>

          <div
            id="recruiters"
            className="bg-white border border-line rounded-3xl p-7 sm:p-9 shadow-card flex flex-col justify-between"
          >
            <div>
              <div className="flex items-center justify-between gap-2 mb-5">
                <span className="badge badge-blush">
                  <Briefcase size={13} />
                  <span>For Recruiters</span>
                </span>
                <span className="text-xs font-semibold text-ink-muted">Admin approved</span>
              </div>
              <h2 className="text-2xl font-bold text-ocean-deep tracking-tight mb-3">
                Review verified readiness beyond surface resume keywords.
              </h2>
              <p className="text-sm text-ink-secondary leading-relaxed mb-6">
                Discover qualified candidates, review technical competency breakdowns cleanly, and access resumes and PDF assessments inside governed access controls.
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5 mb-8">
                <div className="p-3.5 rounded-2xl bg-ocean-canvas border border-line">
                  <div className="text-xs font-bold text-ocean-deep mb-1 flex items-center gap-1.5">
                    <Search size={13} className="text-ocean-mid" />
                    <span>Candidate discovery</span>
                  </div>
                  <p className="text-[11px] text-ink-secondary leading-relaxed">
                    Filter across tracks, difficulty tiers, and verified rubric benchmarks.
                  </p>
                </div>
                <div className="p-3.5 rounded-2xl bg-ocean-canvas border border-line">
                  <div className="text-xs font-bold text-ocean-deep mb-1 flex items-center gap-1.5">
                    <UserCheck size={13} className="text-ocean-mid" />
                    <span>Governed access</span>
                  </div>
                  <p className="text-[11px] text-ink-secondary leading-relaxed">
                    Recruiter permissions require administrator verification to safeguard privacy.
                  </p>
                </div>
                <div className="p-3.5 rounded-2xl bg-ocean-canvas border border-line">
                  <div className="text-xs font-bold text-ocean-deep mb-1 flex items-center gap-1.5">
                    <MessageSquare size={13} className="text-ocean-mid" />
                    <span>Question context</span>
                  </div>
                  <p className="text-[11px] text-ink-secondary leading-relaxed">
                    Review technical responses and strengths alongside resume records.
                  </p>
                </div>
                <div className="p-3.5 rounded-2xl bg-ocean-canvas border border-line">
                  <div className="text-xs font-bold text-ocean-deep mb-1 flex items-center gap-1.5">
                    <ShieldCheck size={13} className="text-ocean-mid" />
                    <span>Privacy boundaries</span>
                  </div>
                  <p className="text-[11px] text-ink-secondary leading-relaxed">
                    Raw practice audio and video frames remain strictly unexposed.
                  </p>
                </div>
              </div>
            </div>
            <div>
              <Link to="/workspace" className="btn-secondary text-xs h-10 px-6">
                <span>Explore Recruiter Console</span>
                <ArrowRight size={14} />
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* 6. Final CTA Banner */}
      <section className="py-16 sm:py-20 bg-ocean-deep text-white relative overflow-hidden">
        <div
          className="absolute -top-24 -right-24 w-72 h-72 rounded-full bg-ocean-mid/35 blur-3xl pointer-events-none"
          aria-hidden="true"
        />
        <div
          className="absolute -bottom-24 -left-20 w-72 h-72 rounded-full bg-blush/15 blur-3xl pointer-events-none"
          aria-hidden="true"
        />
        <div className="relative z-10 max-w-4xl mx-auto px-4 sm:px-6 text-center">
          <h2 className="text-2xl sm:text-3xl font-extrabold tracking-tight mb-4">
            Start preparing for your next interview today.
          </h2>
          <p className="text-sm text-ocean-ice/90 max-w-xl mx-auto mb-8 leading-relaxed">
            Choose your workspace to practise role-specific questions, inspect structured assessments, or evaluate candidate readiness.
          </p>
          <div className="flex flex-col sm:flex-row items-center justify-center gap-3.5">
            <Link
              to="/workspace"
              className="w-full sm:w-auto h-11 px-7 rounded-full bg-white text-ocean-deep hover:bg-ocean-ice text-sm font-semibold inline-flex items-center justify-center gap-2 transition-colors shadow-subtle"
            >
              <span>Start as Candidate</span>
              <ArrowRight size={14} />
            </Link>
            <Link
              to="/workspace"
              className="w-full sm:w-auto h-11 px-6 rounded-full border border-white/25 hover:border-white/50 hover:bg-white/10 text-white text-sm font-semibold inline-flex items-center justify-center gap-2 transition-colors"
            >
              <span>Continue as Recruiter</span>
            </Link>
          </div>
        </div>
      </section>

      {/* 7. Footer */}
      <footer className="py-12 bg-white border-t border-line text-xs text-ink-secondary">
        <div className="max-w-6xl mx-auto px-4 sm:px-6">
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-8 pb-10 border-b border-line-subtle">
            <div className="space-y-3">
              <BrandLogo size="sm" />
              <p className="text-xs text-ink-secondary leading-relaxed">
                Structured interview preparation and transparent candidate skill evaluation.
              </p>
            </div>

            <div>
              <span className="font-bold text-ocean-deep block mb-3 text-xs">Platform</span>
              <ul className="space-y-2">
                <li>
                  <a href="#how-it-works" className="hover:text-ocean-deep transition-colors">
                    How it works
                  </a>
                </li>
                <li>
                  <a href="#assessment" className="hover:text-ocean-deep transition-colors">
                    Assessment rubric
                  </a>
                </li>
                <li>
                  <Link to="/workspace" className="hover:text-ocean-deep transition-colors">
                    Candidate workspace
                  </Link>
                </li>
                <li>
                  <Link to="/workspace" className="hover:text-ocean-deep transition-colors">
                    Recruiter console
                  </Link>
                </li>
              </ul>
            </div>

            <div>
              <span className="font-bold text-ocean-deep block mb-3 text-xs">Tracks</span>
              <ul className="space-y-2 text-ink-secondary">
                <li>Technical Engineering</li>
                <li>System Design</li>
                <li>Behavioral &amp; Leadership</li>
                <li>Mixed Interviews</li>
              </ul>
            </div>

            <div>
              <span className="font-bold text-ocean-deep block mb-3 text-xs">Access</span>
              <ul className="space-y-2">
                <li>
                  <Link to="/workspace" className="hover:text-ocean-deep transition-colors">
                    Choose workspace
                  </Link>
                </li>
                <li>
                  <Link to="/auth/login" className="hover:text-ocean-deep transition-colors">
                    Sign in
                  </Link>
                </li>
                <li>
                  <Link to="/auth/register" className="hover:text-ocean-deep transition-colors">
                    Create account
                  </Link>
                </li>
              </ul>
            </div>
          </div>

          <div className="pt-6 flex flex-col sm:flex-row items-center justify-between gap-3 text-[11px] text-ink-muted">
            <span>&copy; {new Date().getFullYear()} SmartHire AI. All rights reserved.</span>
            <span>Genuine feedback built on transparent rubric weights.</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
