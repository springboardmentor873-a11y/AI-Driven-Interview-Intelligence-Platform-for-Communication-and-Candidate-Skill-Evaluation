import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  AlertCircle,
  Briefcase,
  CheckCircle2,
  Clock,
  GraduationCap,
  LogOut,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { candidateApi } from "../lib/api";
import BrandLogo from "../components/BrandLogo";
import { Badge } from "../components/UI";

export default function RecruiterApproval() {
  const { user, refreshUser, logout } = useAuth();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const [checking, setChecking] = useState(false);
  const [requesting, setRequesting] = useState(false);
  const [message, setMessage] = useState("");
  const [errorMsg, setErrorMsg] = useState("");

  const isJustRegistered = searchParams.get("new") === "1";
  const hasPendingRequest = Boolean(user?.recruiter_approval_requested);

  const handleCheckStatus = async () => {
    setChecking(true);
    setMessage("");
    setErrorMsg("");
    try {
      const updated = await refreshUser();
      const updatedRoles = updated?.roles || [];
      if (updatedRoles.includes("recruiter") || updatedRoles.includes("admin")) {
        navigate("/recruiter");
      } else if (updated?.recruiter_approval_requested) {
        setMessage("Your recruiter request is still awaiting administrator approval.");
      } else {
        setMessage("No active recruiter request is currently recorded for this account.");
      }
    } catch {
      setErrorMsg("Unable to verify approval status right now. Please try again.");
    } finally {
      setChecking(false);
    }
  };

  const handleSubmitRequest = async () => {
    setRequesting(true);
    setMessage("");
    setErrorMsg("");
    try {
      const res = await candidateApi.requestRecruiterApproval();
      await refreshUser();
      if (res.data?.already_approved) {
        navigate("/recruiter");
        return;
      }
      setMessage(
        res.data?.message ||
        "Your recruiter access request has been submitted for administrator review."
      );
    } catch (err) {
      setErrorMsg(err?.message || "Could not submit recruiter access request.");
    } finally {
      setRequesting(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/workspace");
  };

  return (
    <div className="min-h-screen auth-atmosphere flex flex-col justify-between text-ink-primary">
      <header className="pt-4 px-4 sm:px-6 sticky top-0 z-20">
        <div className="max-w-4xl mx-auto h-14 px-5 rounded-full bg-white/90 backdrop-blur-md border border-line shadow-card flex items-center justify-between">
          <Link to="/" className="focus:outline-none">
            <BrandLogo size="sm" />
          </Link>
          <button
            type="button"
            onClick={handleLogout}
            className="text-xs font-semibold text-ink-secondary hover:text-ocean-deep transition-colors flex items-center gap-1.5"
          >
            <LogOut size={14} />
            <span>Sign Out</span>
          </button>
        </div>
      </header>

      <main className="flex-1 max-w-2xl w-full mx-auto px-4 sm:px-6 py-12 flex flex-col justify-center">
        <div className="bg-white border border-line rounded-3xl p-7 sm:p-10 shadow-elevated text-center">
          <div className="h-14 w-14 rounded-2xl bg-blush border border-blush-border text-blush-deep flex items-center justify-center mx-auto mb-5">
            <Clock size={26} />
          </div>

          <div className="mb-3">
            <Badge variant={hasPendingRequest ? "amber" : "blue"}>
              {hasPendingRequest
                ? "Status: Pending Administrator Review"
                : "Status: Candidate Account"}
            </Badge>
          </div>

          <h1 className="text-2xl font-bold tracking-tight text-ocean-deep mb-2">
            {isJustRegistered || hasPendingRequest
              ? "Recruiter Access Under Review"
              : "Recruiter Authorization Required"}
          </h1>

          <p className="text-sm text-ink-secondary leading-relaxed max-w-lg mx-auto mb-6">
            Your account is signed in as{" "}
            <strong className="text-ink-primary">{user?.email}</strong>.{" "}
            {hasPendingRequest
              ? "Your account is active with candidate interview practice capabilities. Access to the recruiter directory and candidate assessment analytics requires administrator approval."
              : "Recruiter workspace tools require explicit administrator authorization. Submit a recruiter access request below if you intend to review candidate pipelines."}
          </p>

          <div className="p-4 rounded-xl bg-ocean-mist border border-line mb-6 text-xs space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-ink-secondary font-medium">Registered Account</span>
              <span className="font-semibold text-ink-primary">{user?.email || "—"}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-ink-secondary font-medium">Active Permissions</span>
              <span className="font-semibold text-ink-primary capitalize">
                {user?.roles?.join(", ") || "Candidate"}
              </span>
            </div>
          </div>

          {message && (
            <div className="mb-6 p-3.5 bg-emerald-50 border border-emerald-200 rounded-2xl text-xs text-emerald-900 flex items-center justify-center gap-2">
              <CheckCircle2 size={15} className="shrink-0" />
              <span>{message}</span>
            </div>
          )}

          {errorMsg && (
            <div className="mb-6 p-3.5 bg-red-50 border border-red-200 rounded-2xl text-xs text-red-800 flex items-center justify-center gap-2">
              <AlertCircle size={15} className="shrink-0" />
              <span>{errorMsg}</span>
            </div>
          )}

          <div className="p-5 bg-ocean-mist/60 border border-line rounded-2xl text-left mb-8 space-y-2">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-ocean-deep">
              <ShieldCheck size={16} className="text-ocean-mid" />
              <span>What is available right now</span>
            </div>
            <p className="text-xs text-ink-secondary leading-relaxed">
              While recruiter authorization is pending, your account has full access to the{" "}
              <strong className="text-ink-primary">Candidate Workspace</strong> for mock interview practice and personal feedback.
            </p>
          </div>

          <div className="flex flex-col sm:flex-row items-center justify-center gap-3">
            <Link to="/app" className="btn-primary w-full sm:w-auto h-11 px-6 justify-center">
              <GraduationCap size={16} />
              <span>Go to Candidate Workspace</span>
            </Link>

            {hasPendingRequest ? (
              <button
                type="button"
                onClick={handleCheckStatus}
                disabled={checking}
                className="btn-secondary w-full sm:w-auto h-11 px-5 justify-center"
              >
                <RefreshCw size={15} className={checking ? "animate-spin" : ""} />
                <span>{checking ? "Checking Status..." : "Refresh Approval Status"}</span>
              </button>
            ) : (
              <button
                type="button"
                onClick={handleSubmitRequest}
                disabled={requesting}
                className="btn-brand w-full sm:w-auto h-11 px-5 justify-center"
              >
                <Briefcase size={15} />
                <span>{requesting ? "Submitting Request..." : "Request Recruiter Access"}</span>
              </button>
            )}
          </div>

          <div className="mt-8 pt-6 border-t border-line flex items-center justify-between text-xs text-ink-secondary">
            <span>Current Access: Candidate</span>
            <Link to="/workspace" className="text-ocean-mid hover:text-ocean-deep font-semibold">
              Switch Workspace
            </Link>
          </div>
        </div>
      </main>

      <footer className="border-t border-line bg-white/80 py-5 px-6 text-center text-xs text-ink-secondary">
        &copy; {new Date().getFullYear()} SmartHire AI
      </footer>
    </div>
  );
}
