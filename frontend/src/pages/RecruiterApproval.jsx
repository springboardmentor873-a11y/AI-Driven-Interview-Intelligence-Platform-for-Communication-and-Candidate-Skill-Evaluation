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
        setMessage(
          "Your recruiter request is still awaiting administrator approval."
        );
      } else {
        setMessage(
          "No active recruiter request is currently recorded for this account."
        );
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
    <div className="min-h-screen bg-slate-50 flex flex-col justify-between text-slate-900 selection:bg-indigo-500 selection:text-white">
      {/* Header */}
      <header className="h-16 border-b border-slate-200/80 bg-white/90 backdrop-blur-md sticky top-0 z-20">
        <div className="max-w-4xl mx-auto px-6 h-full flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="h-8 w-8 rounded-lg bg-slate-900 text-white flex items-center justify-center font-bold text-sm shadow-sm">
              SH
            </div>
            <span className="font-bold text-sm tracking-tight text-slate-900">
              SmartHire AI
            </span>
          </Link>

          <button
            onClick={handleLogout}
            className="text-xs font-semibold text-slate-500 hover:text-slate-900 transition-colors flex items-center gap-1.5"
          >
            <LogOut size={14} />
            <span>Sign Out</span>
          </button>
        </div>
      </header>

      {/* Main Container */}
      <main className="flex-1 max-w-2xl w-full mx-auto px-6 py-12 flex flex-col justify-center">
        <div className="panel p-8 sm:p-10 bg-white border border-slate-200 shadow-elevated text-center">
          <div className="h-14 w-14 rounded-2xl bg-amber-50 border border-amber-200 text-amber-600 flex items-center justify-center mx-auto mb-5">
            <Clock size={28} />
          </div>

          <Badge variant={hasPendingRequest ? "amber" : "blue"} className="mb-3">
            {hasPendingRequest
              ? "Status: Pending Administrator Review"
              : "Status: Candidate Account"}
          </Badge>

          <h1 className="text-2xl font-bold tracking-tight text-slate-900 mb-2">
            {isJustRegistered || hasPendingRequest
              ? "Recruiter Access Under Review"
              : "Recruiter Authorization Required"}
          </h1>

          <p className="text-sm text-slate-600 leading-relaxed max-w-lg mx-auto mb-6">
            Your account is signed in as{" "}
            <strong className="text-slate-900">{user?.email}</strong>.{" "}
            {hasPendingRequest
              ? "An administrator will review your recruiter request before granting access to candidate directories and assessment summaries."
              : "Access to recruiter candidate pools and talent comparisons requires administrator approval."}
          </p>

          {message && (
            <div className="mb-6 p-3 bg-emerald-50 border border-emerald-200 rounded-xl text-xs text-emerald-900 flex items-center justify-center gap-2">
              <CheckCircle2 size={15} className="shrink-0" />
              <span>{message}</span>
            </div>
          )}

          {errorMsg && (
            <div className="mb-6 p-3 bg-red-50 border border-red-200 rounded-xl text-xs text-red-700 flex items-center justify-center gap-2">
              <AlertCircle size={15} className="shrink-0" />
              <span>{errorMsg}</span>
            </div>
          )}

          {/* Available Access Box */}
          <div className="p-5 bg-slate-50 border border-slate-200 rounded-xl text-left mb-8 space-y-3">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-700">
              <ShieldCheck size={16} className="text-indigo-600" />
              <span>What is available right now</span>
            </div>
            <p className="text-xs text-slate-500 leading-relaxed">
              While recruiter authorization is pending, your account has full access to the{" "}
              <strong>Candidate Workspace</strong> for mock interview practice and personal feedback.
            </p>
          </div>

          {/* Action CTAs */}
          <div className="flex flex-col sm:flex-row items-center justify-center gap-3">
            <Link to="/app" className="btn-brand w-full sm:w-auto h-11 px-6 justify-center">
              <GraduationCap size={16} />
              <span>Go to Candidate Workspace</span>
            </Link>

            {hasPendingRequest ? (
              <button
                type="button"
                onClick={handleCheckStatus}
                disabled={checking}
                className="btn-secondary w-full sm:w-auto h-11 px-6 justify-center"
              >
                <RefreshCw size={15} className={checking ? "animate-spin" : ""} />
                <span>{checking ? "Verifying..." : "Check Approval Status"}</span>
              </button>
            ) : (
              <button
                type="button"
                onClick={handleSubmitRequest}
                disabled={requesting}
                className="btn-secondary w-full sm:w-auto h-11 px-6 justify-center"
              >
                <Briefcase size={15} />
                <span>{requesting ? "Submitting Request..." : "Request Recruiter Access"}</span>
              </button>
            )}
          </div>

          <div className="mt-8 pt-6 border-t border-slate-100 flex items-center justify-between text-xs text-slate-400">
            <span>Current Access: Candidate</span>
            <Link to="/workspace" className="text-indigo-600 hover:text-indigo-700 font-semibold">
              Switch Workspace
            </Link>
          </div>
        </div>
      </main>

      {/* Footer */}
      <footer className="border-t border-slate-200/80 bg-white py-6 px-6 text-center text-xs text-slate-400">
        &copy; {new Date().getFullYear()} SmartHire AI. Enterprise mock interview &amp; talent evaluation.
      </footer>
    </div>
  );
}
