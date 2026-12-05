
import { motion } from "framer-motion";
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
  Target,
  Sparkles,
  ClipboardCheck,
  UserCheck,
  TrendingUp,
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
        "Extract skills, experience and qualifications from resumes with AI-powered analysis.",
      color: "text-blue-400",
      bg: "bg-blue-500/10",
    },
    {
      icon: Mic,
      title: "AI Mock Interviews",
      description:
        "Practice technical, HR, behavioral and aptitude interviews with intelligent feedback.",
      color: "text-purple-400",
      bg: "bg-purple-500/10",
    },
    {
      icon: BarChart3,
      title: "Candidate Assessment",
      description:
        "Understand interview performance through scoring, analytics and detailed reports.",
      color: "text-cyan-400",
      bg: "bg-cyan-500/10",
    },
    {
      icon: Users,
      title: "Intelligent Recruitment",
      description:
        "Help recruiters review candidate performance and make informed hiring decisions.",
      color: "text-violet-400",
      bg: "bg-violet-500/10",
    },
  ];

  const steps = [
    {
      number: "01",
      icon: FileText,
      title: "Upload Your Resume",
      description:
        "Candidates upload their resumes for AI-powered skill and experience analysis.",
    },
    {
      number: "02",
      icon: Video,
      title: "Attend AI Interviews",
      description:
        "Experience structured interviews and receive insights into your performance.",
    },
    {
      number: "03",
      icon: ClipboardCheck,
      title: "Evaluate Candidates",
      description:
        "Recruiters review interview results, candidate reports and performance insights.",
    },
    {
      number: "04",
      icon: UserCheck,
      title: "Make Better Hiring Decisions",
      description:
        "Use candidate assessments to identify suitable talent and support recruitment decisions.",
    },
  ];

  return (
    <main className="min-h-screen overflow-hidden bg-[#080d1a] text-white">
      {/* Background effects */}
      <div className="pointer-events-none fixed -left-40 top-0 h-[500px] w-[500px] rounded-full bg-blue-600/10 blur-[150px]" />
      <div className="pointer-events-none fixed -right-40 top-[30%] h-[500px] w-[500px] rounded-full bg-purple-600/10 blur-[150px]" />

      {/* Navbar */}
      <nav className="relative z-30 border-b border-white/[0.08] bg-[#080d1a]/90 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-5">
          <a href="#" className="flex items-center gap-3">
            <div className="rounded-xl bg-gradient-to-br from-blue-500 to-purple-600 p-2.5 shadow-lg shadow-blue-500/20">
              <BrainCircuit size={26} />
            </div>
            <span className="text-2xl font-bold tracking-tight">
              SmartHire<span className="text-blue-400"> AI</span>
            </span>
          </a>

          <div className="hidden items-center gap-8 text-sm text-gray-400 md:flex">
            <a href="#home" className="transition hover:text-white">Home</a>
            <a href="#features" className="transition hover:text-white">Features</a>
            <a href="#how-it-works" className="transition hover:text-white">How It Works</a>
            <a href="#about" className="transition hover:text-white">About</a>
          </div>

          <div className="flex items-center gap-3">
            <details className="group relative">
              <summary className="flex cursor-pointer list-none items-center gap-2 rounded-xl border border-white/10 bg-white/[0.04] px-4 py-2.5 text-sm font-semibold transition hover:border-blue-400/40 hover:bg-white/[0.08]">
                Login
                <ChevronDown size={15} className="transition group-open:rotate-180" />
              </summary>

              <div className="absolute right-0 top-full mt-3 w-56 rounded-2xl border border-white/10 bg-[#111a2d] p-2 shadow-2xl shadow-black/40">
                <button
                  onClick={() => openAuth("job_seeker")}
                  className="flex w-full items-center gap-3 rounded-xl px-3 py-3 text-left text-sm transition hover:bg-blue-500/10"
                >
                  <Users size={18} className="text-blue-400" />
                  <span>Candidate Login</span>
                </button>

                <button
                  onClick={() => openAuth("recruiter")}
                  className="flex w-full items-center gap-3 rounded-xl px-3 py-3 text-left text-sm transition hover:bg-purple-500/10"
                >
                  <BriefcaseBusiness size={18} className="text-purple-400" />
                  <span>Recruiter Login</span>
                </button>

                <div className="my-1 border-t border-white/10" />

                <button
                  onClick={() => navigate("/admin-login")}
                  className="flex w-full items-center gap-3 rounded-xl px-3 py-3 text-left text-sm transition hover:bg-white/10"
                >
                  <LockKeyhole size={18} className="text-gray-400" />
                  <span>Admin Login</span>
                </button>
              </div>
            </details>

            <button
              onClick={() => openAuth("job_seeker")}
              className="hidden rounded-xl bg-gradient-to-r from-blue-600 to-purple-600 px-5 py-2.5 text-sm font-semibold shadow-lg shadow-blue-600/20 transition hover:scale-[1.03] hover:shadow-blue-600/30 sm:block"
            >
              Get Started
            </button>
          </div>
        </div>
      </nav>

      {/* Hero */}
      <section id="home" className="relative z-10">
        <div className="mx-auto grid max-w-7xl items-center gap-16 px-6 py-20 lg:grid-cols-2 lg:py-28">
          <motion.div
            initial={{ opacity: 0, y: 25 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7 }}
          >
            <div className="mb-7 inline-flex items-center gap-2 rounded-full border border-blue-400/20 bg-blue-500/10 px-4 py-2 text-sm text-blue-300">
              <Sparkles size={16} />
              AI-Powered Interviews & Recruitment
            </div>

            <h1 className="max-w-2xl text-5xl font-bold leading-[1.15] tracking-tight sm:text-6xl xl:text-7xl">
              Smarter Interviews.
              <span className="mt-2 block bg-gradient-to-r from-blue-400 via-indigo-400 to-purple-400 bg-clip-text text-transparent">
                Smarter Hiring.
              </span>
            </h1>

            <p className="mt-7 max-w-xl text-lg leading-8 text-gray-400">
              Prepare for success with AI-powered mock interviews, improve
              your skills, and connect talent with opportunity through
              intelligent candidate assessment and recruitment.
            </p>

            <div className="mt-9 flex flex-wrap gap-4">
              <button
                onClick={() => openAuth("job_seeker")}
                className="group flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 px-6 py-3.5 font-semibold shadow-xl shadow-blue-600/20 transition hover:-translate-y-1 hover:shadow-blue-600/30"
              >
                Start Mock Interview
                <ArrowRight size={18} className="transition group-hover:translate-x-1" />
              </button>

              <button
                onClick={() => openAuth("recruiter")}
                className="flex items-center gap-2 rounded-xl border border-white/15 bg-white/[0.04] px-6 py-3.5 font-semibold transition hover:-translate-y-1 hover:border-purple-400/50 hover:bg-white/[0.08]"
              >
                <BriefcaseBusiness size={18} />
                Recruiter Portal
              </button>
            </div>

            <div className="mt-10 flex flex-wrap gap-x-7 gap-y-3 text-sm text-gray-400">
              <span className="flex items-center gap-2">
                <CheckCircle2 size={16} className="text-blue-400" />
                AI-Powered Assessment
              </span>
              <span className="flex items-center gap-2">
                <CheckCircle2 size={16} className="text-blue-400" />
                Detailed Reports
              </span>
              <span className="flex items-center gap-2">
                <CheckCircle2 size={16} className="text-blue-400" />
                Secure Access
              </span>
            </div>
          </motion.div>

          {/* AI Dashboard visual */}
          <motion.div
            initial={{ opacity: 0, x: 35 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ duration: 0.8, delay: 0.2 }}
            className="relative"
          >
            <div className="absolute -inset-5 rounded-[35px] bg-gradient-to-br from-blue-500/20 to-purple-500/20 blur-2xl" />

            <div className="relative rounded-3xl border border-white/10 bg-[#111a2d] p-5 shadow-2xl shadow-black/40 sm:p-7">
              <div className="flex items-center justify-between border-b border-white/10 pb-5">
                <div className="flex items-center gap-3">
                  <div className="rounded-xl bg-blue-500/15 p-2.5 text-blue-400">
                    <BrainCircuit size={23} />
                  </div>
                  <div>
                    <p className="font-semibold">SmartHire AI</p>
                    <p className="text-xs text-gray-500">Interview Intelligence</p>
                  </div>
                </div>
                <span className="rounded-full border border-green-400/20 bg-green-400/10 px-3 py-1 text-xs text-green-400">
                  AI Assessment
                </span>
              </div>

              <div className="mt-6 grid grid-cols-2 gap-4">
                <div className="rounded-2xl border border-white/10 bg-[#0b1324] p-4">
                  <div className="flex items-center gap-2 text-sm text-gray-400">
                    <Video size={16} className="text-blue-400" />
                    Interview Analysis
                  </div>
                  <div className="mt-5 flex h-24 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500/15 to-purple-500/15">
                    <div className="rounded-full border border-blue-400/30 bg-blue-500/10 p-4">
                      <Mic size={30} className="text-blue-300" />
                    </div>
                  </div>
                  <p className="mt-3 text-xs text-gray-500">Speech & response analysis</p>
                </div>

                <div className="rounded-2xl border border-white/10 bg-[#0b1324] p-4">
                  <div className="flex items-center gap-2 text-sm text-gray-400">
                    <Target size={16} className="text-purple-400" />
                    Performance Insights
                  </div>
                  <div className="mt-5 flex h-24 items-center justify-center">
                    <div className="relative flex h-20 w-20 items-center justify-center rounded-full border-[7px] border-blue-500/30">
                      <div className="absolute inset-0 rounded-full border-[7px] border-transparent border-t-purple-400 border-r-blue-400 -rotate-45" />
                      <BarChart3 size={27} className="text-blue-300" />
                    </div>
                  </div>
                  <p className="mt-3 text-xs text-gray-500">AI-generated evaluation</p>
                </div>
              </div>

              <div className="mt-5 rounded-2xl border border-white/10 bg-[#0b1324] p-5">
                <div className="flex items-center justify-between">
                  <p className="font-semibold">Candidate Evaluation</p>
                  <TrendingUp size={18} className="text-blue-400" />
                </div>
                <div className="mt-5 space-y-4">
                  {[
                    { label: "Communication", width: "80%", color: "bg-blue-500" },
                    { label: "Experimental Delivery Indicator", width: "78%", color: "bg-green-500" },
                    { label: "Technical Relevance", width: "72%", color: "bg-purple-500" },
                    { label: "Professionalism", width: "88%", color: "bg-cyan-500" },
                  ].map((item) => (
                    <div key={item.label}>
                      <div className="mb-2 flex justify-between text-xs text-gray-400">
                        <span>{item.label}</span>
                        <span>Assessment</span>
                      </div>
                      <div className="h-2 overflow-hidden rounded-full bg-white/10">
                        <div
                          className={`h-full rounded-full ${item.color}`}
                          style={{ width: item.width }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="mt-5 flex items-center gap-3 rounded-2xl border border-purple-400/20 bg-purple-500/[0.08] p-4">
                <div className="rounded-xl bg-purple-500/15 p-2 text-purple-300">
                  <Sparkles size={20} />
                </div>
                <div>
                  <p className="text-sm font-semibold">AI-Powered Insights</p>
                  <p className="text-xs text-gray-400">
                    Reports and actionable recommendations
                  </p>
                </div>
              </div>
            </div>
          </motion.div>
        </div>
      </section>

      {/* Features */}
      <section id="features" className="relative z-10 border-y border-white/[0.07] bg-white/[0.02]">
        <div className="mx-auto max-w-7xl px-6 py-20">
          <div className="mx-auto mb-14 max-w-2xl text-center">
            <span className="text-sm font-semibold uppercase tracking-[0.2em] text-blue-400">
              Platform Features
            </span>
            <h2 className="mt-4 text-3xl font-bold sm:text-4xl">
              Everything You Need for
              <span className="block text-transparent bg-gradient-to-r from-blue-400 to-purple-400 bg-clip-text">
                Better Interviews & Hiring
              </span>
            </h2>
            <p className="mt-4 leading-7 text-gray-400">
              A connected platform designed for candidates preparing for
              opportunities and recruiters evaluating talent.
            </p>
          </div>

          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {features.map((feature, index) => {
              const Icon = feature.icon;
              return (
                <motion.div
                  key={feature.title}
                  initial={{ opacity: 0, y: 20 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true }}
                  transition={{ duration: 0.5, delay: index * 0.1 }}
                  className="group rounded-2xl border border-white/10 bg-[#10182a] p-6 transition duration-300 hover:-translate-y-2 hover:border-blue-400/30 hover:shadow-xl hover:shadow-blue-950/30"
                >
                  <div className={`inline-flex rounded-xl p-3 ${feature.bg} ${feature.color}`}>
                    <Icon size={27} />
                  </div>
                  <h3 className="mt-6 text-lg font-semibold">{feature.title}</h3>
                  <p className="mt-3 text-sm leading-7 text-gray-400">
                    {feature.description}
                  </p>
                </motion.div>
              );
            })}
          </div>
        </div>
      </section>

      {/* How it works */}
      <section id="how-it-works" className="relative z-10">
        <div className="mx-auto max-w-7xl px-6 py-20">
          <div className="mx-auto mb-14 max-w-2xl text-center">
            <span className="text-sm font-semibold uppercase tracking-[0.2em] text-purple-400">
              Simple Process
            </span>
            <h2 className="mt-4 text-3xl font-bold sm:text-4xl">
              How SmartHire AI Works
            </h2>
            <p className="mt-4 leading-7 text-gray-400">
              From interview preparation to candidate evaluation, bring
              the hiring journey together in one platform.
            </p>
          </div>

          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {steps.map((step, index) => {
              const Icon = step.icon;
              return (
                <motion.div
                  key={step.number}
                  initial={{ opacity: 0, y: 20 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true }}
                  transition={{ duration: 0.5, delay: index * 0.1 }}
                  className="relative rounded-2xl border border-white/10 bg-[#10182a]/80 p-6"
                >
                  <div className="flex items-center justify-between">
                    <div className="rounded-xl bg-gradient-to-br from-blue-500/20 to-purple-500/20 p-3 text-blue-300">
                      <Icon size={25} />
                    </div>
                    <span className="text-3xl font-bold text-white/10">
                      {step.number}
                    </span>
                  </div>
                  <h3 className="mt-6 text-lg font-semibold">{step.title}</h3>
                  <p className="mt-3 text-sm leading-7 text-gray-400">
                    {step.description}
                  </p>
                </motion.div>
              );
            })}
          </div>
        </div>
      </section>

      {/* About / CTA */}
      <section id="about" className="relative z-10 px-6 pb-20">
        <div className="mx-auto max-w-7xl overflow-hidden rounded-3xl border border-blue-400/20 bg-gradient-to-r from-blue-950/80 via-[#171b3a] to-purple-950/80 p-8 sm:p-12 lg:p-16">
          <div className="grid items-center gap-10 lg:grid-cols-2">
            <div>
              <span className="inline-flex items-center gap-2 text-sm font-semibold text-blue-300">
                <BrainCircuit size={17} />
                One Platform. Two Powerful Goals.
              </span>
              <h2 className="mt-5 text-3xl font-bold leading-tight sm:text-4xl">
                Build Confidence.
                <span className="block text-transparent bg-gradient-to-r from-blue-400 to-purple-400 bg-clip-text">
                  Discover Better Talent.
                </span>
              </h2>
              <p className="mt-5 max-w-xl leading-8 text-gray-300">
                Whether you are preparing for your next opportunity or
                evaluating potential talent, SmartHire AI brings intelligent
                interview experiences and candidate assessment together.
              </p>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <button
                onClick={() => openAuth("job_seeker")}
                className="rounded-2xl border border-blue-300/20 bg-blue-500/10 p-5 text-left transition hover:bg-blue-500/20"
              >
                <Users size={25} className="text-blue-300" />
                <p className="mt-4 font-semibold">For Candidates</p>
                <p className="mt-2 text-sm leading-6 text-gray-400">
                  Practice interviews and improve your readiness.
                </p>
                <span className="mt-4 inline-flex items-center gap-2 text-sm font-semibold text-blue-300">
                  Get Started <ArrowRight size={15} />
                </span>
              </button>

              <button
                onClick={() => openAuth("recruiter")}
                className="rounded-2xl border border-purple-300/20 bg-purple-500/10 p-5 text-left transition hover:bg-purple-500/20"
              >
                <BriefcaseBusiness size={25} className="text-purple-300" />
                <p className="mt-4 font-semibold">For Recruiters</p>
                <p className="mt-2 text-sm leading-6 text-gray-400">
                  Evaluate talent and support better hiring decisions.
                </p>
                <span className="mt-4 inline-flex items-center gap-2 text-sm font-semibold text-purple-300">
                  Recruiter Portal <ArrowRight size={15} />
                </span>
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="relative z-10 border-t border-white/10 bg-[#060a14]">
        <div className="mx-auto grid max-w-7xl gap-10 px-6 py-12 md:grid-cols-3">
          <div>
            <div className="flex items-center gap-3">
              <div className="rounded-xl bg-gradient-to-br from-blue-500 to-purple-600 p-2">
                <BrainCircuit size={23} />
              </div>
              <span className="text-xl font-bold">
                SmartHire<span className="text-blue-400"> AI</span>
              </span>
            </div>
            <p className="mt-4 max-w-sm text-sm leading-7 text-gray-500">
              AI-powered mock interviews, candidate assessment and
              intelligent recruitment in one platform.
            </p>
          </div>

          <div>
            <h3 className="font-semibold">Explore</h3>
            <div className="mt-4 flex flex-col gap-3 text-sm text-gray-500">
              <a href="#home" className="transition hover:text-white">Home</a>
              <a href="#features" className="transition hover:text-white">Features</a>
              <a href="#how-it-works" className="transition hover:text-white">How It Works</a>
              <a href="#about" className="transition hover:text-white">About SmartHire AI</a>
            </div>
          </div>

          <div>
            <h3 className="font-semibold">Portal Access</h3>
            <div className="mt-4 flex flex-col gap-3 text-sm text-gray-500">
              <button onClick={() => openAuth("job_seeker")} className="text-left transition hover:text-white">
                Candidate Login
              </button>
              <button onClick={() => openAuth("recruiter")} className="text-left transition hover:text-white">
                Recruiter Login
              </button>
              <button onClick={() => navigate("/admin-login")} className="text-left transition hover:text-white">
                Admin Login
              </button>
            </div>
          </div>
        </div>

        <div className="border-t border-white/[0.07]">
          <div className="mx-auto flex max-w-7xl flex-col justify-between gap-3 px-6 py-6 text-xs text-gray-600 sm:flex-row">
            <span>© 2026 SmartHire AI. All rights reserved.</span>
            <span>Smarter Interviews. Smarter Hiring.</span>
          </div>
        </div>
      </footer>
    </main>
  );
}
