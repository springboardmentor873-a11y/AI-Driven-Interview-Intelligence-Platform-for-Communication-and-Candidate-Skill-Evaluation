import React, { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Building2, CheckCircle2, Lock, Mail, Shield, Sparkles, User as UserIcon, Users } from "lucide-react";
import BrandLogo from "../components/BrandLogo";
import HiroMascot from "../components/HiroMascot";
import { useAuth } from "../lib/auth";
import { api, ApiError } from "../lib/api";

export default function LoginPage() {
  const { login, demoLogin, register, completeOAuthLogin } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [oauth, setOauth] = useState<{ google: boolean; github: boolean }>({ google: false, github: false });
  const [demoEnabled, setDemoEnabled] = useState(false);
  const [showRecruiterRequest, setShowRecruiterRequest] = useState(false);
  const [reqOrg, setReqOrg] = useState("");
  const [reqNote, setReqNote] = useState("");

  useEffect(() => {
    api<{ google: boolean; github: boolean }>("/api/auth/oauth/providers")
      .then(setOauth)
      .catch(() => {});
    api<{ enabled: boolean }>("/api/auth/demo-status")
      .then((r) => setDemoEnabled(Boolean(r.enabled)))
      .catch(() => {});

    const params = new URLSearchParams(location.search);
    const accessToken = params.get("access_token");
    const refreshToken = params.get("refresh_token");
    const oauthErr = params.get("oauth_error");
    if (oauthErr) {
      setError(`OAuth sign-in failed: ${oauthErr.replace(/_/g, " ")}`);
    } else if (accessToken && refreshToken) {
      setBusy(true);
      completeOAuthLogin(accessToken, refreshToken)
        .then((u) => {
          navigate(u.role === "recruiter" ? "/recruiter" : u.role === "admin" ? "/admin" : "/", { replace: true });
        })
        .catch(() => setError("Failed to complete OAuth sign-in"))
        .finally(() => setBusy(false));
    }
  }, [location.search]);

  async function handleDemo(role: "candidate" | "recruiter" | "admin") {
    setError(null);
    setNotice(null);
    setBusy(true);
    try {
      const user = await demoLogin(role);
      if (user?.role === "recruiter") navigate("/recruiter");
      else if (user?.role === "admin") navigate("/admin");
      else navigate("/");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Demo sign-in unavailable");
    } finally {
      setBusy(false);
    }
  }

  async function handleRecruiterRequest(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setBusy(true);
    try {
      const res = await api<{ message: string }>("/api/auth/recruiter-request", {
        method: "POST",
        body: JSON.stringify({ email, full_name: fullName, organization: reqOrg, note: reqNote }),
      });
      setNotice(res.message);
      setShowRecruiterRequest(false);
      setReqOrg("");
      setReqNote("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not submit recruiter request");
    } finally {
      setBusy(false);
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const user =
        mode === "login"
          ? await login(email, password)
          : await register(email, password, fullName);
      if (user?.role === "recruiter") navigate("/recruiter");
      else if (user?.role === "admin") navigate("/admin");
      else navigate("/");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Authentication failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#FFFDF5] text-[#172033] flex items-center justify-center px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center space-y-2.5">
          <div className="flex items-center justify-center gap-3">
            <BrandLogo variant="full" theme="light" size="lg" />
          </div>
          <h1 className="sr-only">SmartHire AI</h1>
          <p className="text-sm text-[#172033]/70">
            AI-powered mock interview and candidate assessment platform
          </p>
        </div>

        <div className="rounded-3xl border border-[#172033]/12 bg-white p-6 shadow-xl shadow-[#172033]/5 space-y-5">
          <div className="flex items-center gap-3 rounded-2xl bg-[#FBE477]/35 border border-[#172033]/10 px-3.5 py-2.5">
            <HiroMascot expression="waving" size="xs" />
            <div className="text-xs text-[#172033]">
              <strong>Hi, I&apos;m Hiro!</strong> Sign in or create a candidate account to enter Career Studio.
            </div>
          </div>

          <div className="grid grid-cols-2 gap-1 p-1 rounded-xl bg-[#FFFDF5] border border-[#172033]/10">
            <button
              type="button"
              onClick={() => {
                setMode("login");
                setError(null);
              }}
              className={`py-2 rounded-lg text-sm font-semibold transition-colors ${
                mode === "login" ? "bg-[#3454D1] text-white" : "text-[#172033]/65 hover:text-[#172033]"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode("register");
                setError(null);
              }}
              className={`py-2 rounded-lg text-sm font-semibold transition-colors ${
                mode === "register" ? "bg-[#3454D1] text-white" : "text-[#172033]/65 hover:text-[#172033]"
              }`}
            >
              Create Account
            </button>
          </div>

          {error && (
            <div className="rounded-xl border border-rose-300 bg-rose-50 px-3 py-2 text-sm text-rose-700">
              {error}
            </div>
          )}
          {notice && (
            <div className="rounded-xl border border-emerald-300 bg-emerald-50 px-3 py-2 text-sm text-emerald-800 flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 shrink-0" />
              <span>{notice}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === "register" && (
              <div>
                <label className="block text-xs font-semibold text-[#172033]/80 mb-1.5">Full Name</label>
                <div className="relative">
                  <UserIcon className="w-4 h-4 text-[#172033]/40 absolute left-3 top-3" />
                  <input
                    type="text"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Alex Rivera"
                    className="w-full rounded-xl bg-[#FFFDF5] border border-[#172033]/15 pl-9 pr-3 py-2.5 text-sm text-[#172033] placeholder-[#172033]/40 focus:outline-none focus:border-[#3454D1]"
                  />
                </div>
              </div>
            )}

            <div>
              <label className="block text-xs font-semibold text-[#172033]/80 mb-1.5">Email</label>
              <div className="relative">
                <Mail className="w-4 h-4 text-[#172033]/40 absolute left-3 top-3" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full rounded-xl bg-[#FFFDF5] border border-[#172033]/15 pl-9 pr-3 py-2.5 text-sm text-[#172033] placeholder-[#172033]/40 focus:outline-none focus:border-[#3454D1]"
                />
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label className="block text-xs font-semibold text-[#172033]/80">Password</label>
                {mode === "login" && (
                  <Link to="/forgot-password" className="text-xs font-medium text-[#3454D1] hover:underline">
                    Forgot password?
                  </Link>
                )}
              </div>
              <div className="relative">
                <Lock className="w-4 h-4 text-[#172033]/40 absolute left-3 top-3" />
                <input
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Minimum 8 characters"
                  className="w-full rounded-xl bg-[#FFFDF5] border border-[#172033]/15 pl-9 pr-3 py-2.5 text-sm text-[#172033] placeholder-[#172033]/40 focus:outline-none focus:border-[#3454D1]"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={busy}
              className="w-full py-2.5 rounded-xl bg-[#3454D1] hover:bg-[#2742B0] disabled:opacity-50 text-white font-semibold text-sm transition-colors"
            >
              {busy ? "Please wait..." : mode === "login" ? "Sign In" : "Register as Candidate"}
            </button>
          </form>

          <div className="space-y-3 pt-1">
            <div className="relative flex items-center justify-center">
              <div className="border-t border-[#172033]/10 w-full" />
              <span className="bg-white px-2.5 text-xs text-[#172033]/50 whitespace-nowrap">
                Or continue with
              </span>
              <div className="border-t border-[#172033]/10 w-full" />
            </div>

            <div className="grid grid-cols-2 gap-2.5">
              <a
                href={oauth.google ? "/api/auth/oauth/google/login" : "#"}
                onClick={(e) => {
                  if (!oauth.google) {
                    e.preventDefault();
                    setError("Google OAuth is not configured on this server.");
                  }
                }}
                className="flex items-center justify-center gap-2 py-2 px-3 rounded-xl border border-[#172033]/15 bg-[#FFFDF5] hover:bg-[#FBE477]/25 text-xs font-semibold text-[#172033] transition-colors"
              >
                Google
              </a>
              <a
                href={oauth.github ? "/api/auth/oauth/github/login" : "#"}
                onClick={(e) => {
                  if (!oauth.github) {
                    e.preventDefault();
                    setError("GitHub OAuth is not configured on this server.");
                  }
                }}
                className="flex items-center justify-center gap-2 py-2 px-3 rounded-xl border border-[#172033]/15 bg-[#FFFDF5] hover:bg-[#FBE477]/25 text-xs font-semibold text-[#172033] transition-colors"
              >
                GitHub
              </a>
            </div>
          </div>

          {mode === "register" && (
            <div className="pt-2 border-t border-[#172033]/10 space-y-2.5 text-xs text-[#172033]/70">
              <div className="flex items-center justify-between gap-2">
                <span>Hiring for a team?</span>
                <button
                  type="button"
                  onClick={() => setShowRecruiterRequest((v) => !v)}
                  className="font-semibold text-[#3454D1] hover:underline"
                >
                  {showRecruiterRequest ? "Hide Recruiter Request" : "Request Recruiter Access"}
                </button>
              </div>
              {showRecruiterRequest && (
                <form onSubmit={handleRecruiterRequest} className="space-y-2 rounded-xl bg-[#FFFDF5] border border-[#172033]/10 p-3">
                  <div className="text-[11px] font-semibold text-[#172033]">
                    Recruiter Workspace Approval Request
                  </div>
                  <input
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Your Full Name"
                    className="w-full rounded-lg bg-white border border-[#172033]/12 px-2.5 py-1.5 text-xs text-[#172033]"
                  />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="Work Email"
                    className="w-full rounded-lg bg-white border border-[#172033]/12 px-2.5 py-1.5 text-xs text-[#172033]"
                  />
                  <div className="relative">
                    <Building2 className="w-3.5 h-3.5 text-[#172033]/40 absolute left-2.5 top-2" />
                    <input
                      type="text"
                      required
                      value={reqOrg}
                      onChange={(e) => setReqOrg(e.target.value)}
                      placeholder="Company / Organization"
                      className="w-full rounded-lg bg-white border border-[#172033]/12 pl-8 pr-2.5 py-1.5 text-xs text-[#172033]"
                    />
                  </div>
                  <input
                    type="text"
                    value={reqNote}
                    onChange={(e) => setReqNote(e.target.value)}
                    placeholder="Role or hiring note (optional)"
                    className="w-full rounded-lg bg-white border border-[#172033]/12 px-2.5 py-1.5 text-xs text-[#172033]"
                  />
                  <button
                    type="submit"
                    disabled={busy}
                    className="w-full py-1.5 rounded-lg bg-[#3454D1] hover:bg-[#2742B0] text-white font-semibold text-xs"
                  >
                    Submit Request for Admin Review
                  </button>
                </form>
              )}
              <p className="text-[11px] text-[#172033]/55">
                Administrator accounts are provisioned exclusively by authorized platform administrators.
              </p>
            </div>
          )}
        </div>

        {demoEnabled && (
          <div className="rounded-3xl border border-[#172033]/12 bg-white p-5 shadow-lg shadow-[#172033]/5 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#3454D1]">
                <Sparkles className="w-3.5 h-3.5" />
                Explore Demo Workspaces
              </div>
              <span className="px-2 py-0.5 rounded-full bg-[#FBE477]/60 text-[10px] font-semibold text-[#172033]">
                Local Dev Only
              </span>
            </div>
            <p className="text-xs text-[#172033]/65">
              One-click access to preview each role without entering credentials.
            </p>
            <div className="grid grid-cols-3 gap-2">
              <button
                type="button"
                disabled={busy}
                onClick={() => handleDemo("candidate")}
                className="flex flex-col items-center gap-1.5 py-2.5 px-2 rounded-xl border border-[#172033]/12 bg-[#FFFDF5] hover:border-[#3454D1]/50 hover:bg-[#FBE477]/25 text-xs font-semibold text-[#172033] transition-colors disabled:opacity-50"
              >
                <UserIcon className="w-4 h-4 text-[#3454D1]" />
                <span>Candidate Demo</span>
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => handleDemo("recruiter")}
                className="flex flex-col items-center gap-1.5 py-2.5 px-2 rounded-xl border border-[#172033]/12 bg-[#FFFDF5] hover:border-[#3454D1]/50 hover:bg-[#FBE477]/25 text-xs font-semibold text-[#172033] transition-colors disabled:opacity-50"
              >
                <Users className="w-4 h-4 text-[#3454D1]" />
                <span>Recruiter Demo</span>
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => handleDemo("admin")}
                className="flex flex-col items-center gap-1.5 py-2.5 px-2 rounded-xl border border-[#172033]/12 bg-[#FFFDF5] hover:border-[#3454D1]/50 hover:bg-[#FBE477]/25 text-xs font-semibold text-[#172033] transition-colors disabled:opacity-50"
              >
                <Shield className="w-4 h-4 text-[#3454D1]" />
                <span>Admin Demo</span>
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
