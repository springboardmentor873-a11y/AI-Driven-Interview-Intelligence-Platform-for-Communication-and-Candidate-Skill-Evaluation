import {
  BrainCircuit,
  BriefcaseBusiness,
  Users,
  ArrowRight,
  FileText,
  Mic,
  BarChart3,
  LockKeyhole,
  ChevronDown,
  CheckCircle2,
  Video,
  ClipboardCheck,
  UserCheck,
  ShieldCheck,
  Megaphone,
} from "lucide-react";
import { useNavigate } from "react-router-dom";

export default function LandingPage() {
  const navigate = useNavigate();

  const openAuth = (role: "job_seeker" | "recruiter") => {
    navigate(`/auth?role=${role}`);
  };

  const features = [
    {
      icon: FileText,
      title: "AI Resume Analysis",
      description:
        "Extract skills, academic credentials, and experience from resumes through structured AI evaluation.",
      accent: "border-t-[#0f2557] text-[#0f2557]",
    },
    {
      icon: Mic,
      title: "AI Mock Interviews",
      description:
        "Attend structured technical, HR, behavioral, and aptitude assessments with standardized feedback.",
      accent: "border-t-[#8b1e24] text-[#8b1e24]",
    },
    {
      icon: BarChart3,
      title: "Candidate Assessment",
      description:
        "Review candidate performance through transparent scoring, analytics, and official evaluation reports.",
      accent: "border-t-[#0f2557] text-[#0f2557]",
    },
    {
      icon: Users,
      title: "Intelligent Recruitment",
      description:
        "Enable recruiters to benchmark candidate readiness and make data-backed selection decisions.",
      accent: "border-t-[#8b1e24] text-[#8b1e24]",
    },
  ];

  const steps = [
    {
      number: "01",
      icon: FileText,
      title: "Upload Your Resume",
      description:
        "Candidates upload their resumes for automated skill, qualification, and experience verification.",
    },
    {
      number: "02",
      icon: Video,
      title: "Attend AI Interviews",
      description:
        "Complete structured interview sessions and receive detailed performance diagnostics.",
    },
    {
      number: "03",
      icon: ClipboardCheck,
      title: "Evaluate Candidates",
      description:
        "Recruiters inspect session transcripts, scorecards, and candidate assessment reports.",
    },
    {
      number: "04",
      icon: UserCheck,
      title: "Finalize Hiring Decisions",
      description:
        "Shortlist qualified talent objectively using standardized evaluation metrics.",
    },
  ];

  return (
    <main className="min-h-screen bg-[#f4f6f9] text-slate-900">
      {/* Top Institutional Utility Bar */}
      <div className="bg-[#0f2557] text-xs text-blue-100">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 px-4 py-2 sm:px-6">
          <div className="flex items-center gap-2 font-medium">
            <ShieldCheck size={14} className="text-amber-400" />
            <span>SmartHire AI · Official Interview &amp; Recruitment Assessment Portal</span>
          </div>
          <div className="flex items-center gap-4">
            <button
              onClick={() => openAuth("job_seeker")}
              className="hover:text-white hover:underline"
            >
              Candidate Portal
            </button>
            <span className="text-white/30">|</span>
            <button
              onClick={() => openAuth("recruiter")}
              className="hover:text-white hover:underline"
            >
              Recruiter Portal
            </button>
            <span className="text-white/30">|</span>
            <button
              onClick={() => navigate("/admin-login")}
              className="font-semibold text-amber-300 hover:text-amber-200 hover:underline"
            >
              Admin Login
            </button>
          </div>
        </div>
      </div>

      {/* Official Institutional Header */}
      <header className="border-b-4 border-[#8b1e24] bg-white shadow-sm">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-4 sm:px-6">
          <a href="#" className="flex items-center gap-3.5">
            <div className="flex h-12 w-12 items-center justify-center rounded-lg border-2 border-[#0f2557] bg-[#0f2557] text-white shadow-sm">
              <BrainCircuit size={26} />
            </div>
            <div>
              <span className="block text-xl font-extrabold tracking-tight text-[#0f2557] sm:text-2xl">
                SMARTHIRE <span className="text-[#8b1e24]">AI</span>
              </span>
              <span className="block text-xs font-medium text-slate-600">
                Automated Skill Evaluation &amp; Recruitment Management System
              </span>
            </div>
          </a>

          {/* Portal Login Dropdown & Quick Action */}
          <div className="flex items-center gap-3">
            <details className="group relative z-30">
              <summary className="flex cursor-pointer list-none items-center gap-2 rounded border border-slate-300 bg-slate-50 px-4 py-2 text-sm font-semibold text-[#0f2557] transition hover:border-[#0f2557] hover:bg-white">
                Portal Login
                <ChevronDown size={15} className="transition group-open:rotate-180" />
              </summary>

              <div className="absolute right-0 top-full mt-2 w-60 rounded border border-slate-300 bg-white p-1.5 shadow-lg">
                <button
                  onClick={() => openAuth("job_seeker")}
                  className="flex w-full items-center gap-3 rounded px-3 py-2.5 text-left text-sm font-medium text-slate-800 transition hover:bg-blue-50 hover:text-[#0f2557]"
                >
                  <Users size={17} className="text-[#0f2557]" />
                  <span>Candidate Login</span>
                </button>

                <button
                  onClick={() => openAuth("recruiter")}
                  className="flex w-full items-center gap-3 rounded px-3 py-2.5 text-left text-sm font-medium text-slate-800 transition hover:bg-red-50 hover:text-[#8b1e24]"
                >
                  <BriefcaseBusiness size={17} className="text-[#8b1e24]" />
                  <span>Recruiter Login</span>
                </button>

                <div className="my-1 border-t border-slate-200" />

                <button
                  onClick={() => navigate("/admin-login")}
                  className="flex w-full items-center gap-3 rounded px-3 py-2.5 text-left text-sm font-medium text-slate-700 transition hover:bg-slate-100"
                >
                  <LockKeyhole size={17} className="text-slate-600" />
                  <span>Administrator Login</span>
                </button>
              </div>
            </details>

            <button
              onClick={() => openAuth("job_seeker")}
              className="hidden rounded bg-[#8b1e24] px-5 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-[#70161b] sm:block"
            >
              Candidate Registration
            </button>
          </div>
        </div>

        {/* Navigation Strip */}
        <nav className="border-t border-slate-200 bg-[#0f2557] text-white">
          <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-1 px-4 text-sm font-medium sm:px-6">
            <a href="#home" className="border-r border-white/15 px-4 py-2.5 transition hover:bg-[#8b1e24]">
              Home
            </a>
            <a href="#features" className="border-r border-white/15 px-4 py-2.5 transition hover:bg-[#8b1e24]">
              Core Modules
            </a>
            <a href="#how-it-works" className="border-r border-white/15 px-4 py-2.5 transition hover:bg-[#8b1e24]">
              Examination &amp; Hiring Process
            </a>
            <a href="#about" className="px-4 py-2.5 transition hover:bg-[#8b1e24]">
              Portal Access
            </a>
          </div>
        </nav>
      </header>

      {/* Notice / Announcement Strip */}
      <div className="border-b border-amber-300 bg-amber-50">
        <div className="mx-auto flex max-w-7xl items-center gap-3 px-4 py-2.5 text-xs sm:px-6 sm:text-sm">
          <span className="inline-flex shrink-0 items-center gap-1.5 rounded bg-[#8b1e24] px-2.5 py-0.5 text-xs font-bold uppercase tracking-wider text-white">
            <Megaphone size={13} />
            Notice
          </span>
          <p className="font-medium text-slate-800">
            AI Mock Interviews &amp; Recruiter Assessment Templates are live for registered candidates. Upload your latest resume before initiating an evaluation session.
          </p>
        </div>
      </div>

      {/* Hero / Main Portal Section */}
      <section id="home" className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:py-14">
        <div className="grid items-start gap-8 lg:grid-cols-12">
          {/* Left Main Content */}
          <div className="rounded-lg border border-slate-300 bg-white p-6 shadow-sm sm:p-8 lg:col-span-7">
            <div className="mb-4 inline-flex items-center gap-2 rounded border border-blue-200 bg-blue-50 px-3 py-1 text-xs font-bold uppercase tracking-wider text-[#0f2557]">
              AI-Powered Assessment &amp; Recruitment
            </div>

            <h1 className="text-3xl font-extrabold leading-tight text-[#0f2557] sm:text-4xl">
              Smarter Interviews.{" "}
              <span className="text-[#8b1e24]">Smarter Hiring.</span>
            </h1>

            <p className="mt-4 text-base leading-7 text-slate-700">
              Prepare for recruitment drives with standardized AI mock interviews,
              evaluate your technical and communication readiness, and connect
              verified talent with recruiters through structured assessment reports.
            </p>

            <div className="mt-7 flex flex-wrap gap-3">
              <button
                onClick={() => openAuth("job_seeker")}
                className="inline-flex items-center gap-2 rounded bg-[#0f2557] px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-[#19387d]"
              >
                Start Mock Interview
                <ArrowRight size={17} />
              </button>

              <button
                onClick={() => openAuth("recruiter")}
                className="inline-flex items-center gap-2 rounded border border-[#8b1e24] bg-white px-5 py-3 text-sm font-semibold text-[#8b1e24] transition hover:bg-red-50"
              >
                <BriefcaseBusiness size={17} />
                Recruiter Portal
              </button>
            </div>

            <div className="mt-8 grid gap-3 border-t border-slate-200 pt-5 text-sm text-slate-700 sm:grid-cols-3">
              <span className="flex items-center gap-2 font-medium">
                <CheckCircle2 size={16} className="shrink-0 text-emerald-700" />
                AI-Powered Assessment
              </span>
              <span className="flex items-center gap-2 font-medium">
                <CheckCircle2 size={16} className="shrink-0 text-emerald-700" />
                Downloadable Score Reports
              </span>
              <span className="flex items-center gap-2 font-medium">
                <CheckCircle2 size={16} className="shrink-0 text-emerald-700" />
                Role-Based Portal Access
              </span>
            </div>
          </div>

          {/* Right Panel: Assessment Metrics Preview Card */}
          <div className="overflow-hidden rounded-lg border border-slate-300 bg-white shadow-sm lg:col-span-5">
            <div className="flex items-center justify-between border-b border-slate-300 bg-[#0f2557] px-5 py-3.5 text-white">
              <div className="flex items-center gap-2.5">
                <BrainCircuit size={20} className="text-amber-300" />
                <div>
                  <p className="text-sm font-bold">Candidate Evaluation Matrix</p>
                  <p className="text-[11px] text-blue-200">Standardized AI Scorecard</p>
                </div>
              </div>
              <span className="rounded bg-emerald-600 px-2.5 py-0.5 text-xs font-semibold text-white">
                Active
              </span>
            </div>

            <div className="p-5">
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded border border-slate-200 bg-slate-50 p-3.5">
                  <div className="flex items-center gap-2 text-xs font-bold uppercase text-[#0f2557]">
                    <Video size={15} />
                    Interview Analysis
                  </div>
                  <p className="mt-2 text-xs leading-5 text-slate-600">
                    Speech clarity, response structure, and domain accuracy checks.
                  </p>
                </div>

                <div className="rounded border border-slate-200 bg-slate-50 p-3.5">
                  <div className="flex items-center gap-2 text-xs font-bold uppercase text-[#8b1e24]">
                    <BarChart3 size={15} />
                    Performance Insights
                  </div>
                  <p className="mt-2 text-xs leading-5 text-slate-600">
                    Automated parameter scoring and recruiter-ready PDF reports.
                  </p>
                </div>
              </div>

              <div className="mt-4 rounded border border-slate-200 bg-white p-4">
                <p className="mb-3 border-b border-slate-200 pb-2 text-xs font-bold uppercase tracking-wider text-slate-700">
                  Sample Evaluation Parameters
                </p>
                <div className="space-y-3">
                  {[
                    { label: "Communication", width: "80%", color: "bg-[#0f2557]" },
                    { label: "Experimental Delivery Indicator", width: "78%", color: "bg-emerald-700" },
                    { label: "Technical Relevance", width: "72%", color: "bg-[#8b1e24]" },
                    { label: "Professionalism", width: "88%", color: "bg-amber-600" },
                  ].map((item) => (
                    <div key={item.label}>
                      <div className="mb-1 flex justify-between text-xs font-medium text-slate-700">
                        <span>{item.label}</span>
                        <span className="font-semibold text-slate-900">{item.width}</span>
                      </div>
                      <div className="h-2 overflow-hidden rounded-sm bg-slate-200">
                        <div
                          className={`h-full ${item.color}`}
                          style={{ width: item.width }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Platform Features */}
      <section id="features" className="border-y border-slate-300 bg-white py-12">
        <div className="mx-auto max-w-7xl px-4 sm:px-6">
          <div className="mb-8 border-b-2 border-[#0f2557] pb-3">
            <span className="text-xs font-bold uppercase tracking-wider text-[#8b1e24]">
              Platform Modules
            </span>
            <h2 className="mt-1 text-2xl font-bold text-[#0f2557]">
              Everything You Need for Structured Interviews &amp; Hiring
            </h2>
          </div>

          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {features.map((feature) => {
              const Icon = feature.icon;
              return (
                <div
                  key={feature.title}
                  className={`rounded-lg border border-slate-300 border-t-4 bg-[#f8fafc] p-5 shadow-sm ${feature.accent}`}
                >
                  <div className="inline-flex rounded border border-slate-200 bg-white p-2.5">
                    <Icon size={22} />
                  </div>
                  <h3 className="mt-4 text-base font-bold text-slate-900">
                    {feature.title}
                  </h3>
                  <p className="mt-2 text-sm leading-6 text-slate-600">
                    {feature.description}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="mx-auto max-w-7xl px-4 py-12 sm:px-6">
        <div className="mb-8 border-b-2 border-[#8b1e24] pb-3">
          <span className="text-xs font-bold uppercase tracking-wider text-[#0f2557]">
            Standard Operating Procedure
          </span>
          <h2 className="mt-1 text-2xl font-bold text-[#0f2557]">
            How SmartHire AI Works
          </h2>
        </div>

        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {steps.map((step) => {
            const Icon = step.icon;
            return (
              <div
                key={step.number}
                className="rounded-lg border border-slate-300 bg-white p-5 shadow-sm"
              >
                <div className="flex items-center justify-between border-b border-slate-200 pb-3">
                  <div className="rounded bg-blue-50 p-2 text-[#0f2557]">
                    <Icon size={20} />
                  </div>
                  <span className="rounded bg-[#0f2557] px-2.5 py-0.5 text-xs font-bold text-white">
                    STEP {step.number}
                  </span>
                </div>
                <h3 className="mt-4 text-base font-bold text-slate-900">
                  {step.title}
                </h3>
                <p className="mt-2 text-sm leading-6 text-slate-600">
                  {step.description}
                </p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Portal Access Cards */}
      <section id="about" className="mx-auto max-w-7xl px-4 pb-14 sm:px-6">
        <div className="overflow-hidden rounded-lg border border-slate-300 bg-white shadow-sm">
          <div className="bg-[#0f2557] px-6 py-4 text-white">
            <h2 className="text-lg font-bold">Direct Portal Access</h2>
            <p className="text-xs text-blue-200">
              Select your designated role to proceed to authentication
            </p>
          </div>

          <div className="grid gap-6 p-6 md:grid-cols-2">
            <div className="flex flex-col justify-between rounded-lg border border-slate-300 bg-slate-50 p-5">
              <div>
                <div className="inline-flex items-center gap-2 rounded bg-blue-100 px-2.5 py-1 text-xs font-bold text-[#0f2557]">
                  <Users size={15} />
                  CANDIDATE PORTAL
                </div>
                <h3 className="mt-3 text-lg font-bold text-slate-900">
                  For Job Seekers &amp; Students
                </h3>
                <p className="mt-2 text-sm leading-6 text-slate-600">
                  Upload resumes for AI skill parsing, attend mock interviews,
                  and participate in recruiter-created assessment drives.
                </p>
              </div>
              <button
                onClick={() => openAuth("job_seeker")}
                className="mt-5 inline-flex w-fit items-center gap-2 rounded bg-[#0f2557] px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-[#19387d]"
              >
                Enter Candidate Portal <ArrowRight size={15} />
              </button>
            </div>

            <div className="flex flex-col justify-between rounded-lg border border-slate-300 bg-slate-50 p-5">
              <div>
                <div className="inline-flex items-center gap-2 rounded bg-red-100 px-2.5 py-1 text-xs font-bold text-[#8b1e24]">
                  <BriefcaseBusiness size={15} />
                  RECRUITER PORTAL
                </div>
                <h3 className="mt-3 text-lg font-bold text-slate-900">
                  For Recruiters &amp; Hiring Panels
                </h3>
                <p className="mt-2 text-sm leading-6 text-slate-600">
                  Create customized interview templates, monitor candidate
                  submissions, compare analytics, and download evaluation reports.
                </p>
              </div>
              <button
                onClick={() => openAuth("recruiter")}
                className="mt-5 inline-flex w-fit items-center gap-2 rounded bg-[#8b1e24] px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-[#70161b]"
              >
                Enter Recruiter Portal <ArrowRight size={15} />
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* Institutional Footer */}
      <footer className="border-t-4 border-[#8b1e24] bg-[#0f2557] text-blue-100">
        <div className="mx-auto grid max-w-7xl gap-8 px-4 py-10 sm:px-6 md:grid-cols-3">
          <div>
            <div className="flex items-center gap-2.5 text-white">
              <BrainCircuit size={22} className="text-amber-300" />
              <span className="text-lg font-bold">SmartHire AI</span>
            </div>
            <p className="mt-3 text-xs leading-6 text-blue-200">
              AI-powered mock interviews, candidate skill assessment, and
              structured recruitment management portal.
            </p>
          </div>

          <div>
            <h3 className="text-sm font-bold uppercase tracking-wider text-white">
              Quick Links
            </h3>
            <div className="mt-3 flex flex-col gap-2 text-xs">
              <a href="#home" className="hover:text-white hover:underline">Home</a>
              <a href="#features" className="hover:text-white hover:underline">Core Modules</a>
              <a href="#how-it-works" className="hover:text-white hover:underline">Process Guidelines</a>
              <a href="#about" className="hover:text-white hover:underline">Portal Access</a>
            </div>
          </div>

          <div>
            <h3 className="text-sm font-bold uppercase tracking-wider text-white">
              Authentication Links
            </h3>
            <div className="mt-3 flex flex-col gap-2 text-xs">
              <button onClick={() => openAuth("job_seeker")} className="text-left hover:text-white hover:underline">
                Candidate Login
              </button>
              <button onClick={() => openAuth("recruiter")} className="text-left hover:text-white hover:underline">
                Recruiter Login
              </button>
              <button onClick={() => navigate("/admin-login")} className="text-left hover:text-white hover:underline">
                Admin Login
              </button>
            </div>
          </div>
        </div>

        <div className="border-t border-white/15 bg-[#09183a]">
          <div className="mx-auto flex max-w-7xl flex-col justify-between gap-2 px-4 py-4 text-xs text-blue-200 sm:flex-row sm:px-6">
            <span>© 2026 SmartHire AI. All rights reserved.</span>
            <span>Smarter Interviews. Smarter Hiring.</span>
          </div>
        </div>
      </footer>
    </main>
  );
}
