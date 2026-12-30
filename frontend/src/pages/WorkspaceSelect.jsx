import { Link } from "react-router-dom";
import {
  ArrowLeft,
  ArrowRight,
  Briefcase,
  Check,
  GraduationCap,
  ShieldCheck,
  UserCheck,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import BrandLogo from "../components/BrandLogo";
import { Badge } from "../components/UI";

export default function WorkspaceSelect() {
  const { user, defaultDashboardPath, roles } = useAuth();

  const candidateFeatures = [
    "Resume parsing & skill mapping",
    "Personalized AI mock interviews",
    "Audio, transcript & written practice",
    "Weighted four-pillar assessment reports",
    "Progress analytics & practice reminders",
  ];

  const recruiterFeatures = [
    "Authorized candidate discovery",
    "Verified resume & background review",
    "Four-pillar competency comparisons",
    "Exportable A4 assessment reports",
    "Pipeline readiness analytics",
  ];

  return (
    <div className="min-h-screen auth-atmosphere flex flex-col justify-between text-ink-primary selection:bg-ocean-deep selection:text-white">
      {/* Top Floating Pill Navigation */}
      <header className="pt-4 px-4 sm:px-6 sticky top-0 z-20">
        <div className="max-w-5xl mx-auto h-14 px-5 rounded-full bg-white/90 backdrop-blur-md border border-line shadow-card flex items-center justify-between gap-4">
          <Link to="/" className="focus:outline-none">
            <BrandLogo size="sm" />
          </Link>

          <div className="flex items-center gap-3 sm:gap-4">
            <Link
              to="/"
              className="text-xs font-semibold text-ink-secondary hover:text-ocean-deep transition-colors inline-flex items-center gap-1.5"
            >
              <ArrowLeft size={14} />
              <span>Back to Home</span>
            </Link>

            {user && (
              <Link to={defaultDashboardPath} className="btn-primary text-xs py-2 px-4">
                <span>Open Dashboard</span>
                <ArrowRight size={13} />
              </Link>
            )}
          </div>
        </div>
      </header>

      {/* Main Workspace Selection Body */}
      <main className="flex-1 max-w-5xl w-full mx-auto px-4 sm:px-6 py-12 md:py-16 flex flex-col justify-center">
        <div className="text-center max-w-2xl mx-auto mb-10">
          <span className="eyebrow block mb-2">WORKSPACE ONBOARDING</span>
          <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-ocean-deep mb-3">
            Choose your workspace
          </h1>
          <p className="text-sm sm:text-base text-ink-secondary leading-relaxed">
            Select how you want to use SmartHire AI. Each workspace provides role-tailored tools while keeping candidate practice private.
          </p>
        </div>

        {/* Existing Session Notice */}
        {user && (
          <div className="max-w-xl mx-auto mb-8 px-4 py-3 bg-ocean-ice/60 border border-line-strong rounded-2xl flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
            <div className="flex items-center gap-2.5 text-ocean-deep font-medium">
              <UserCheck size={16} className="text-ocean-mid shrink-0" />
              <span>
                Signed in as <strong>{user.email}</strong> (Roles: {roles.join(", ")})
              </span>
            </div>
            <Link
              to={defaultDashboardPath}
              className="font-bold text-ocean-deep hover:text-ocean-mid underline shrink-0"
            >
              Open Workspace
            </Link>
          </div>
        )}

        {/* Two Cards Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 max-w-4xl mx-auto w-full">
          {/* Candidate Card */}
          <div className="bg-white border border-line rounded-3xl p-7 sm:p-8 shadow-card hover:border-ocean-sky hover:shadow-elevated transition-all flex flex-col justify-between group">
            <div>
              <div className="flex items-center justify-between mb-5 gap-3">
                <div className="h-12 w-12 rounded-2xl bg-ocean-ice/70 border border-line text-ocean-deep flex items-center justify-center group-hover:scale-105 transition-transform">
                  <GraduationCap size={24} />
                </div>
                <Badge variant="blue">Candidate Preparation</Badge>
              </div>

              <h2 className="text-xl font-bold text-ocean-deep tracking-tight mb-2">
                Candidate Workspace
              </h2>
              <p className="text-sm text-ink-secondary leading-relaxed mb-6">
                Prepare for technical and behavioural interviews, track communication clarity, and review detailed reports.
              </p>

              <div className="space-y-2.5 mb-8 border-t border-line-subtle pt-5">
                <span className="text-[11px] font-bold uppercase tracking-wider text-ink-muted block mb-3">
                  Included capabilities
                </span>
                {candidateFeatures.map((feat) => (
                  <div key={feat} className="flex items-center gap-2.5 text-xs text-ink-primary">
                    <div className="h-4 w-4 rounded-full bg-emerald-50 text-emerald-700 flex items-center justify-center shrink-0 border border-emerald-200">
                      <Check size={10} strokeWidth={3} />
                    </div>
                    <span>{feat}</span>
                  </div>
                ))}
              </div>
            </div>

            <Link
              to="/auth/candidate"
              className="btn-primary w-full h-11 text-sm justify-center"
            >
              <span>Continue as Candidate</span>
              <ArrowRight size={15} />
            </Link>
          </div>

          {/* Recruiter Card */}
          <div className="bg-white border border-line rounded-3xl p-7 sm:p-8 shadow-card hover:border-ocean-sky hover:shadow-elevated transition-all flex flex-col justify-between group">
            <div>
              <div className="flex items-center justify-between mb-5 gap-3">
                <div className="h-12 w-12 rounded-2xl bg-blush border border-blush-border text-blush-deep flex items-center justify-center group-hover:scale-105 transition-transform">
                  <Briefcase size={22} />
                </div>
                <Badge variant="blush">Talent Evaluation</Badge>
              </div>

              <h2 className="text-xl font-bold text-ocean-deep tracking-tight mb-2">
                Recruiter Workspace
              </h2>
              <p className="text-sm text-ink-secondary leading-relaxed mb-6">
                Discover qualified candidates, inspect resumes, and compare four-pillar technical readiness.
              </p>

              <div className="space-y-2.5 mb-8 border-t border-line-subtle pt-5">
                <span className="text-[11px] font-bold uppercase tracking-wider text-ink-muted block mb-3">
                  Included capabilities
                </span>
                {recruiterFeatures.map((feat) => (
                  <div key={feat} className="flex items-center gap-2.5 text-xs text-ink-primary">
                    <div className="h-4 w-4 rounded-full bg-emerald-50 text-emerald-700 flex items-center justify-center shrink-0 border border-emerald-200">
                      <Check size={10} strokeWidth={3} />
                    </div>
                    <span>{feat}</span>
                  </div>
                ))}
              </div>
            </div>

            <Link
              to="/auth/recruiter"
              className="btn-brand w-full h-11 text-sm justify-center"
            >
              <span>Continue as Recruiter</span>
              <ArrowRight size={15} />
            </Link>
          </div>
        </div>

        {/* Workspace Guidance Note */}
        <div className="mt-10 text-center text-xs text-ink-secondary max-w-lg mx-auto flex items-center justify-center gap-2">
          <ShieldCheck size={16} className="text-ocean-mid shrink-0" />
          <span>
            Candidate and recruiter workspaces enforce strict role boundaries and administrator approval for hiring teams.
          </span>
        </div>
      </main>

      {/* Footer */}
      <footer className="border-t border-line bg-white/85 py-6 px-6 text-center text-xs text-ink-secondary">
        <div className="max-w-5xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-3">
          <span>&copy; {new Date().getFullYear()} SmartHire AI. Interview readiness &amp; evaluation platform.</span>
          <div className="flex items-center gap-4">
            <Link to="/" className="hover:text-ocean-deep transition-colors">Home</Link>
            <Link to="/auth/candidate" className="hover:text-ocean-deep transition-colors">Candidate Sign In</Link>
            <Link to="/auth/recruiter" className="hover:text-ocean-deep transition-colors">Recruiter Sign In</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
