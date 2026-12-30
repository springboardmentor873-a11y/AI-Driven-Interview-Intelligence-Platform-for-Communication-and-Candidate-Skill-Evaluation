import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { AlertCircle, ArrowLeft, ArrowRight, CheckCircle2, KeyRound, Lock } from "lucide-react";
import { authApi } from "../lib/api";
import BrandLogo from "../components/BrandLogo";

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
    <div className="min-h-screen auth-atmosphere flex flex-col justify-center items-center px-4 py-12 text-ink-primary">
      <div className="w-full max-w-md bg-white border border-line rounded-3xl p-8 sm:p-9 shadow-hero">
        <div className="flex items-center justify-between mb-6">
          <Link to="/" className="focus:outline-none">
            <BrandLogo size="sm" />
          </Link>
          <Link
            to="/auth/login"
            className="text-xs font-medium text-ink-secondary hover:text-ocean-deep inline-flex items-center gap-1 transition-colors"
          >
            <ArrowLeft size={13} />
            <span>Sign in</span>
          </Link>
        </div>

        <h1 className="text-2xl font-bold tracking-tight text-ocean-deep mb-1.5">
          Choose a new password
        </h1>
        <p className="text-xs sm:text-sm text-ink-secondary mb-6 leading-relaxed">
          Enter a strong password (at least 10 characters) for your SmartHire AI account.
        </p>

        {done ? (
          <div className="space-y-4">
            <div className="p-3.5 rounded-2xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-900 flex items-start gap-2.5">
              <CheckCircle2 size={16} className="mt-0.5 flex-shrink-0" />
              <span>Your password has been updated. Please sign in with your new credentials.</span>
            </div>
            <Link to="/auth/login" className="btn-primary w-full justify-center h-11 text-sm">
              <span>Sign In</span>
              <ArrowRight size={14} />
            </Link>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4">
            {errorMsg && (
              <div
                role="alert"
                className="p-3.5 rounded-2xl bg-red-50 border border-red-200 text-xs text-red-800 flex items-start gap-2"
              >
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
              className="btn-primary w-full justify-center h-11 text-sm mt-2"
            >
              {submitting ? "Updating Password..." : "Update Password"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
