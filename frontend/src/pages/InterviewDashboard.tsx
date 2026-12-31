import { motion } from "framer-motion";
import {
  ArrowRight,
  BrainCircuit,
  Code2,
  MessageCircle,
  Target,
  Clock3,
  History,
  Sparkles,
  LogOut,
  BriefcaseBusiness,
} from "lucide-react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

const interviewTypes = [
  {
    title: "Technical Interview",
    description: "Test programming, technical concepts and problem-solving skills.",
    icon: Code2,
    accent: "border-l-[#0b4f8a]",
    iconBg: "bg-blue-50 text-[#0b4f8a]",
    tag: "Technical",
  },
  {
    title: "HR Interview",
    description: "Practice common HR questions and improve communication.",
    icon: MessageCircle,
    accent: "border-l-[#f4b400]",
    iconBg: "bg-amber-50 text-amber-600",
    tag: "HR",
  },
  {
    title: "Behavioral Interview",
    description: "Prepare for questions about teamwork and workplace situations.",
    icon: BrainCircuit,
    accent: "border-l-emerald-600",
    iconBg: "bg-emerald-50 text-emerald-700",
    tag: "Behavioral",
  },
  {
    title: "Aptitude Interview",
    description: "Practice logical reasoning and analytical questions.",
    icon: Target,
    accent: "border-l-[#0b4f8a]",
    iconBg: "bg-blue-50 text-[#0b4f8a]",
    tag: "Aptitude",
  },
];

const InterviewDashboard = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  return (
    <div className="min-h-screen bg-[#eef2f6] text-slate-800">
      {/* Top JKBOSE-style Latest Update Ticker */}
      <div className="flex items-center border-b border-amber-500 bg-[#f4b400] text-slate-900">
        <div className="shrink-0 bg-[#083b68] px-4 py-2 text-[11px] font-bold uppercase tracking-wider text-white">
          Latest Update
        </div>
        <div className="flex items-center gap-2 overflow-x-auto whitespace-nowrap px-4 py-1.5 text-xs font-semibold">
          <span className="rounded-full bg-red-600 px-2 py-0.5 text-[10px] font-bold uppercase text-white">
            New
          </span>
          <span>
            SmartHire AI Interview Portal — Practice Technical, HR, Behavioral &amp; Aptitude rounds.
          </span>
        </div>
      </div>

      {/* Top Portal Header */}
      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-slate-200 bg-[#0b4f8a] px-4 py-3.5 text-white shadow-sm sm:px-8">
        <button
          type="button"
          onClick={() => navigate("/job-seeker")}
          className="flex items-center gap-2.5 text-left"
        >
          <div className="flex h-9 w-9 items-center justify-center rounded bg-[#f4b400] text-slate-950 shadow-sm">
            <BrainCircuit size={20} />
          </div>
          <span className="text-lg font-bold tracking-tight sm:text-xl">
            SmartHire <span className="text-amber-300">AI</span>
          </span>
        </button>

        <div className="flex items-center gap-3 sm:gap-4">
          <button
            type="button"
            onClick={() => navigate("/job-seeker")}
            className="hidden rounded bg-white/10 px-3 py-1.5 text-xs font-semibold text-blue-100 transition hover:bg-white/20 hover:text-white sm:block"
          >
            Dashboard
          </button>

          <button
            type="button"
            onClick={logout}
            className="flex items-center gap-1.5 rounded bg-white/10 px-3.5 py-2 text-xs font-semibold text-amber-200 transition hover:bg-red-600 hover:text-white"
          >
            <LogOut size={15} />
            Logout
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-6 px-4 py-7 sm:px-8">
        {/* Hero / Notice Card */}
        <motion.section
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45 }}
          className="overflow-hidden rounded border border-slate-200 bg-white shadow-sm"
        >
          <div className="flex items-center justify-between bg-[#0b4f8a] px-5 py-2.5 text-white">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider">
              <Sparkles size={15} className="text-[#f4b400]" />
              <span>AI-Powered Interview Preparation</span>
            </div>
            <span className="rounded bg-[#f4b400] px-2.5 py-0.5 text-[10px] font-bold text-slate-950">
              CANDIDATE DESK
            </span>
          </div>

          <div className="border-l-4 border-l-[#f4b400] p-6 sm:p-8">
            <div className="max-w-2xl">
              <h1 className="text-2xl font-bold leading-tight text-[#0b4f8a] sm:text-4xl">
                Welcome back,{" "}
                <span className="text-slate-900">
                  {user?.full_name?.split(" ")[0] || "User"}
                </span>
              </h1>

              <p className="mt-3 text-sm leading-7 text-slate-600 sm:text-base">
                Build your confidence, practice interview questions and prepare
                for your next career opportunity with SmartHire AI.
              </p>

              <button
                type="button"
                onClick={() => navigate("/interviews/setup")}
                className="mt-6 inline-flex items-center gap-2.5 rounded bg-[#0b4f8a] px-6 py-3 text-sm font-bold uppercase tracking-wide text-white shadow-sm transition hover:bg-[#083b68]"
              >
                Start New Interview
                <ArrowRight size={18} />
              </button>
            </div>
          </div>
        </motion.section>

        {/* Choose Interview Type Section */}
        <section className="overflow-hidden rounded border border-slate-200 bg-white shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3 bg-[#0b4f8a] px-5 py-3 text-white">
            <div>
              <p className="text-[11px] font-bold uppercase tracking-wider text-amber-300">
                Practice Zone
              </p>
              <h2 className="text-sm font-bold uppercase tracking-wide sm:text-base">
                Choose Your Interview Type
              </h2>
            </div>

            <button
              type="button"
              onClick={() => navigate("/interviews/history")}
              className="inline-flex items-center gap-1.5 rounded bg-white px-3.5 py-1.5 text-xs font-bold text-[#0b4f8a] transition hover:bg-amber-50"
            >
              <History size={15} />
              Interview History
              <ArrowRight size={14} />
            </button>
          </div>

          <div className="p-5 sm:p-6">
            <p className="mb-5 text-xs text-slate-500 sm:text-sm">
              Select the type of interview you want to practice.
            </p>

            <div className="grid gap-4 sm:grid-cols-2">
              {interviewTypes.map((item, index) => (
                <motion.button
                  key={item.title}
                  type="button"
                  onClick={() =>
                    navigate("/interviews/setup", {
                      state: { interviewType: item.tag },
                    })
                  }
                  initial={{ opacity: 0, y: 14 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: index * 0.08 }}
                  className={`group rounded border border-slate-200 border-l-4 ${item.accent} bg-slate-50/70 p-5 text-left transition hover:bg-blue-50/40`}
                >
                  <div className="flex items-start justify-between">
                    <div className={`rounded p-2.5 ${item.iconBg}`}>
                      <item.icon size={22} />
                    </div>

                    <ArrowRight
                      size={18}
                      className="text-slate-400 transition group-hover:translate-x-1 group-hover:text-[#0b4f8a]"
                    />
                  </div>

                  <h3 className="mt-4 text-lg font-bold text-slate-900">
                    {item.title}
                  </h3>

                  <p className="mt-1.5 text-xs leading-6 text-slate-600 sm:text-sm">
                    {item.description}
                  </p>

                  <p className="mt-4 text-xs font-bold uppercase tracking-wide text-[#0b4f8a]">
                    Practice now →
                  </p>
                </motion.button>
              ))}
            </div>
          </div>
        </section>

        {/* Highlights Row */}
        <section className="grid gap-4 md:grid-cols-2">
          <div className="rounded border border-slate-200 border-l-4 border-l-[#0b4f8a] bg-white p-5 shadow-sm">
            <div className="flex items-center gap-3.5">
              <div className="rounded bg-blue-50 p-3 text-[#0b4f8a]">
                <Clock3 size={22} />
              </div>
              <div>
                <h3 className="font-bold text-slate-900">Practice at Your Pace</h3>
                <p className="mt-0.5 text-xs text-slate-600 sm:text-sm">
                  Prepare whenever you are ready.
                </p>
              </div>
            </div>
          </div>

          <div className="rounded border border-slate-200 border-l-4 border-l-[#f4b400] bg-white p-5 shadow-sm">
            <div className="flex items-center gap-3.5">
              <div className="rounded bg-amber-50 p-3 text-amber-600">
                <BriefcaseBusiness size={22} />
              </div>
              <div>
                <h3 className="font-bold text-slate-900">Career Preparation</h3>
                <p className="mt-0.5 text-xs text-slate-600 sm:text-sm">
                  Improve your readiness for job interviews.
                </p>
              </div>
            </div>
          </div>
        </section>

        <footer className="border-t border-slate-300 py-5 text-center text-xs text-slate-500">
          SmartHire AI · Intelligent Interview Preparation
        </footer>
      </main>
    </div>
  );
};

export default InterviewDashboard;
