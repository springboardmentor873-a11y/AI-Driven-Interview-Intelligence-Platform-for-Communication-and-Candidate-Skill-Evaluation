import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { AlertCircle, ArrowRight, CheckCircle2, KeyRound, Lock } from "lucide-react";
import { authApi } from "../lib/api";

export default function ResetPassword() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token") || "";

  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [done, setDone] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg("");

    if (!token) {
      setErrorMsg("Reset link is missing or invalid. Please request a new password reset.");
      return;
    }
    if (newPassword.length < 10) {
      setErrorMsg("Password must be at least 10 characters long.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setErrorMsg("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      await authApi.resetPassword({ token, new_password: newPassword });
      setDone(true);
    } catch (err) {
      setErrorMsg(
        err?.message || "Unable to reset password. The link may have expired or already been used."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col justify-center items-center px-4 py-12 text-slate-900">
      <div className="w-full max-w-md bg-white border border-slate-200 rounded-2xl p-8 shadow-sm">
        <div className="flex items-center gap-2.5 mb-6">
          <div className="h-8 w-8 rounded-lg bg-slate-900 text-white flex items-center justify-center font-bold text-sm">
            SH
          </div>
          <span className="font-bold text-sm tracking-tight text-slate-900">SmartHire AI</span>
        </div>

        <h1 className="text-xl font-bold text-slate-900 mb-1">Choose a new password</h1>
        <p className="text-xs text-slate-500 mb-6">
          Enter a strong password (at least 10 characters) for your SmartHire AI account.
        </p>

        {done ? (
          <div className="space-y-4">
            <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-900 flex items-start gap-2">
              <CheckCircle2 size={16} className="mt-0.5 flex-shrink-0" />
              <span>Your password has been updated. Please sign in with your new credentials.</span>
            </div>
            <Link to="/auth/login" className="btn-primary w-full justify-center text-xs">
              <span>Sign In</span>
              <ArrowRight size={14} />
            </Link>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4">
            {errorMsg && (
              <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700 flex items-start gap-2">
                <AlertCircle size={15} className="mt-0.5 flex-shrink-0" />
                <span>{errorMsg}</span>
              </div>
            )}

            <div>
              <label htmlFor="reset-new-pw" className="field-label">
                New Password
              </label>
              <div className="field-wrap">
                <Lock size={15} />
                <input
                  id="reset-new-pw"
                  type="password"
                  required
                  minLength={10}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="At least 10 characters"
                />
              </div>
            </div>

            <div>
              <label htmlFor="reset-confirm-pw" className="field-label">
                Confirm New Password
              </label>
              <div className="field-wrap">
                <KeyRound size={15} />
                <input
                  id="reset-confirm-pw"
                  type="password"
                  required
                  minLength={10}
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="Repeat new password"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="btn-primary w-full justify-center text-xs py-2.5"
            >
              {submitting ? "Updating Password..." : "Update Password"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
