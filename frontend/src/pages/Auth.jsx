import { useEffect, useRef, useState } from "react";
import { Link, Navigate, useNavigate, useParams, useSearchParams } from "react-router-dom";
import {
  AlertCircle,
  ArrowLeft,
  Briefcase,
  Check,
  CheckCircle2,
  Eye,
  EyeOff,
  GraduationCap,
  Info,
  KeyRound,
  Loader2,
  Lock,
  Mail,
  ShieldCheck,
  User,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { authApi } from "../lib/api";
import BrandLogo from "../components/BrandLogo";
import { Modal } from "../components/UI";

export default function Auth({ mode: initialMode, workspace: initialWorkspace }) {
  const { workspaceType } = useParams();
  const [searchParams] = useSearchParams();

  const [workspace, setWorkspace] = useState(() => {
    if (initialWorkspace) return initialWorkspace;
    const urlWs = searchParams.get("workspace");
    if (urlWs) return urlWs;
    if (workspaceType === "recruiter") return "recruiter";
    return "candidate";
  });
  const isRecruiterWorkspace = workspace === "recruiter";

  const [mode, setMode] = useState(() => {
    if (initialMode) return initialMode;
    const tab = searchParams.get("tab");
    if (tab === "register" || workspaceType === "register") return "register";
    return "login";
  });
  const isRegister = mode === "register";

  const {
    user,
    login,
    register,
    loginWithGoogle,
    requestPasswordReset,
    defaultDashboardPath,
  } = useAuth();
  const navigate = useNavigate();

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [inviteCode, setInviteCode] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const [forgotOpen, setForgotOpen] = useState(false);
  const [forgotEmail, setForgotEmail] = useState("");
  const [forgotStatus, setForgotStatus] = useState("");
  const [forgotBusy, setForgotBusy] = useState(false);

  const [publicConfig, setPublicConfig] = useState(null);
  const googleTargetRef = useRef(null);
  const inviteCodeRef = useRef("");
  const isRegisterRef = useRef(isRegister);
  const isRecruiterWorkspaceRef = useRef(isRecruiterWorkspace);
  isRegisterRef.current = isRegister;
  isRecruiterWorkspaceRef.current = isRecruiterWorkspace;

  const googleClientId = (
    (publicConfig ? publicConfig.google_client_id : import.meta.env.VITE_GOOGLE_CLIENT_ID) || ""
  ).trim();
  const registrationMode =
    publicConfig?.registration_mode ||
    (publicConfig?.invite_code_required
      ? "invite_only"
      : publicConfig?.registration_open === false
        ? "closed"
        : "open");
  const inviteCodeRequired = registrationMode === "invite_only";
  const registrationOpen = publicConfig?.registration_open !== false;
  const registrationClosed =
    registrationMode === "closed" || (inviteCodeRequired && !registrationOpen);

  const switchMode = (nextMode) => {
    setMode(nextMode);
    setError("");
    setForgotStatus("");
  };

  useEffect(() => {
    authApi
      .getPublicConfig()
      .then((res) => setPublicConfig(res.data || null))
      .catch(() => { });
  }, []);

  const handlePostAuth = (profile) => {
    const userRoles = profile?.roles || [];
    if (userRoles.includes("admin")) {
      navigate("/admin");
      return;
    }
    if (userRoles.includes("recruiter")) {
      navigate("/recruiter");
      return;
    }

    if (isRecruiterWorkspaceRef.current && isRegisterRef.current) {
      navigate("/recruiter/pending-approval?new=1");
      return;
    }

    navigate("/app");
  };

  useEffect(() => {
    if (!googleClientId || typeof window === "undefined" || (isRegister && registrationClosed)) {
      return;
    }

    let cancelled = false;
    let pollTimer = null;

    const renderGoogleButton = () => {
      if (cancelled || !window.google?.accounts?.id || !googleTargetRef.current) {
        return false;
      }

      try {
        window.google.accounts.id.initialize({
          client_id: googleClientId,
          callback: async (response) => {
            if (!response?.credential) {
              setError("Google Sign-In did not return a valid credential. Please try again.");
              return;
            }
            setSubmitting(true);
            setError("");
            try {
              const profile = await loginWithGoogle(
                response.credential,
                inviteCodeRef.current
              );
              handlePostAuth(profile);
            } catch (err) {
              setError(
                err.message ||
                "Google Sign-In could not be completed. Please try again or use your email and password."
              );
            } finally {
              setSubmitting(false);
            }
          },
        });

        googleTargetRef.current.innerHTML = "";
        const targetWidth = Math.min(
          340,
          Math.max(240, (googleTargetRef.current.offsetWidth || 320) - 8)
        );
        window.google.accounts.id.renderButton(googleTargetRef.current, {
          theme: "outline",
          size: "large",
          width: targetWidth,
          text: isRegister ? "signup_with" : "signin_with",
          shape: "pill",
          logo_alignment: "left",
        });
        return true;
      } catch (err) {
        console.warn("Google Identity Services setup:", err);
        return true;
      }
    };

    if (!renderGoogleButton()) {
      let attempts = 0;
      pollTimer = window.setInterval(() => {
        attempts += 1;
        if (renderGoogleButton() || attempts >= 60) {
          window.clearInterval(pollTimer);
          pollTimer = null;
        }
      }, 150);
    }

    return () => {
      cancelled = true;
      if (pollTimer !== null) {
        window.clearInterval(pollTimer);
      }
    };
  }, [googleClientId, isRegister, isRecruiterWorkspace, registrationClosed]);

  if (user) {
    return <Navigate to={defaultDashboardPath} replace />;
  }

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");

    const trimmedEmail = email.trim();
    if (isRegister) {
      if (registrationClosed) {
        setError(
          "New account registration is currently closed. Existing accounts can still sign in."
        );
        return;
      }
      if (!name.trim()) {
        setError("Please enter your full name.");
        return;
      }
      if (!trimmedEmail || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)) {
        setError("Please enter a valid email address.");
        return;
      }
      if (password.length < 10) {
        setError("Password must be at least 10 characters long.");
        return;
      }
      if (inviteCodeRequired && !inviteCode.trim()) {
        setError("Please enter a valid invitation code to create an account.");
        return;
      }
    } else if (!trimmedEmail || !password) {
      setError("Please enter your email and password.");
      return;
    }

    setSubmitting(true);

    try {
      let profile;
      if (isRegister) {
        profile = await register(
          name.trim(),
          trimmedEmail,
          password,
          isRecruiterWorkspace,
          inviteCodeRequired ? inviteCode.trim() : undefined
        );
      } else {
        profile = await login(trimmedEmail, password);
      }
      handlePostAuth(profile);
    } catch (err) {
      setError(
        isRegister
          ? err.message || "Registration failed. Please verify your details and try again."
          : err.message || "Invalid email or password."
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleForgotPassword = async (e) => {
    e.preventDefault();
    setForgotStatus("");
    setForgotBusy(true);
    try {
      const res = await requestPasswordReset(forgotEmail.trim());
      setForgotStatus(res.message || "Password reset request recorded.");
    } catch {
      setForgotStatus("If an account exists with this email, a reset notice has been sent.");
    } finally {
      setForgotBusy(false);
    }
  };

  const visualTiles = [
    "bg-blush",
    "bg-ocean-mid",
    "bg-blush",
    "bg-ocean-ice",
    "bg-blush",
    "bg-ocean-mid",
    "bg-ocean-sky",
    "bg-blush",
    "bg-ocean-ice",
  ];

  return (
    <div className="min-h-screen auth-atmosphere flex flex-col justify-center items-center py-8 px-4 sm:px-6 overflow-x-hidden selection:bg-ocean-deep selection:text-white">
      {/* Main Split-Screen Container */}
      <div className="w-full max-w-[980px] min-w-0 bg-white border border-line rounded-3xl shadow-hero overflow-hidden grid grid-cols-1 lg:grid-cols-12">
        {/* Left Form Column */}
        <div className="lg:col-span-7 p-6 sm:p-10 lg:p-12 flex flex-col justify-between min-w-0">
          <div>
            {/* Top Bar inside Auth Card */}
            <div className="flex items-center justify-between gap-3 mb-8">
              <Link to="/" className="focus:outline-none">
                <BrandLogo size="sm" />
              </Link>
              <Link
                to="/"
                className="text-xs font-medium text-ink-secondary hover:text-ocean-deep inline-flex items-center gap-1.5 transition-colors"
              >
                <ArrowLeft size={13} />
                <span>Home</span>
              </Link>
            </div>

            {/* Title & Subtitle */}
            <div className="mb-6">
              <h1 className="text-2xl sm:text-[28px] font-extrabold tracking-tight text-ocean-deep">
                {isRegister ? "Create an account" : "Welcome back"}
              </h1>
              <p className="text-xs sm:text-sm text-ink-secondary mt-1.5 leading-relaxed">
                {isRegister
                  ? "Start structured mock interview practice or authorized candidate evaluation."
                  : "Sign in to continue to your SmartHire AI workspace."}
              </p>
            </div>

            {/* Role Selection for Registration */}
            {isRegister && (
              <div className="mb-5">
                <label className="field-label text-ink-secondary mb-2">
                  I want to use SmartHire AI as:
                </label>
                <div className="grid grid-cols-2 gap-1.5 p-1 bg-ocean-mist rounded-full border border-line">
                  <button
                    type="button"
                    onClick={() => {
                      setWorkspace("candidate");
                      setError("");
                    }}
                    className={`py-2 px-3 text-xs font-semibold rounded-full flex items-center justify-center gap-1.5 transition-all ${!isRecruiterWorkspace
                      ? "bg-ocean-deep text-white shadow-subtle"
                      : "text-ink-secondary hover:text-ocean-deep"
                      }`}
                  >
                    <GraduationCap size={14} />
                    <span>Candidate</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setWorkspace("recruiter");
                      setError("");
                    }}
                    className={`py-2 px-3 text-xs font-semibold rounded-full flex items-center justify-center gap-1.5 transition-all ${isRecruiterWorkspace
                      ? "bg-ocean-deep text-white shadow-subtle"
                      : "text-ink-secondary hover:text-ocean-deep"
                      }`}
                  >
                    <Briefcase size={14} />
                    <span>Recruiter</span>
                  </button>
                </div>
                {isRecruiterWorkspace && (
                  <p className="mt-2 text-xs text-ink-secondary">
                    Recruiter accounts require administrator approval before accessing candidate directories.
                  </p>
                )}
              </div>
            )}

          {/* Registration Mode Status (shown only for invite-only or closed modes) */}
          {isRegister && (registrationClosed || inviteCodeRequired) && (
            <div className="mb-4 px-3.5 py-2.5 rounded-2xl bg-ocean-mist/70 border border-line text-xs text-ink-secondary flex items-start gap-2">
              <Info size={14} className="text-ocean-mid flex-shrink-0 mt-0.5" />
              <div className="space-y-0.5 leading-snug">
                {registrationClosed ? (
                  <p className="text-ink-primary font-medium">
                    New account registration is currently closed. Existing accounts can sign in normally.
                  </p>
                ) : (
                  <p>
                    Invitation code required for new email or first-time Google sign-ups.
                  </p>
                )}
              </div>
            </div>
          )}

          {/* Invitation Code for Invite-Only Registrations */}
          {isRegister && inviteCodeRequired && !registrationClosed && (
            <div className="mb-5">
              <label htmlFor="invite-code" className="field-label">
                Invitation Code
              </label>
              <div className="field-wrap">
                <KeyRound size={15} />
                <input
                  id="invite-code"
                  type="password"
                  required
                  autoComplete="off"
                  value={inviteCode}
                  onChange={(e) => {
                    setInviteCode(e.target.value);
                    inviteCodeRef.current = e.target.value;
                  }}
                  placeholder="Enter invitation code"
                />
              </div>
              {googleClientId && (
                <p className="mt-1.5 text-[11px] text-ink-secondary">
                  Enter your invitation code above before signing up with Google or email.
                </p>
              )}
            </div>
          )}

          {/* Google Authentication — rendered only when configured */}
          {googleClientId && (!isRegister || !registrationClosed) && (
            <>
              <div className="mb-5 overflow-hidden">
                <div ref={googleTargetRef} className="w-full flex justify-center overflow-hidden" />
              </div>

              <div className="relative flex items-center justify-center my-5">
                <div className="absolute inset-0 flex items-center">
                  <div className="w-full border-t border-line" />
                </div>
                <div className="relative bg-white px-3 text-[11px] font-semibold text-ink-muted uppercase tracking-wider">
                  or continue with email
                </div>
              </div>
            </>
          )}

          {/* Error Alert */}
          {error && (
            <div
              role="alert"
              className="mb-4 p-3 bg-red-50 border border-red-200 text-red-800 text-xs rounded-2xl flex items-start gap-2"
            >
              <AlertCircle size={15} className="flex-shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {/* Credentials Form */}
          <form onSubmit={handleSubmit} noValidate className="space-y-4">
            {isRegister && (
              <div>
                <label className="field-label">Full Name</label>
                <div className="field-wrap">
                  <User size={15} />
                  <input
                    type="text"
                    required
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="e.g. Jane Doe"
                  />
                </div>
              </div>
            )}

            <div>
              <label className="field-label">Email address</label>
              <div className="field-wrap">
                <Mail size={15} />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@example.com"
                  autoComplete="email"
                />
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="field-label mb-0">Password</label>
                {!isRegister && (
                  <button
                    type="button"
                    onClick={() => {
                      setForgotEmail(email);
                      setForgotStatus("");
                      setForgotOpen(true);
                    }}
                    className="text-xs text-ocean-mid hover:text-ocean-deep underline font-medium"
                  >
                    Forgot password?
                  </button>
                )}
              </div>
              <div className="field-wrap">
                <Lock size={15} />
                <input
                  type={showPassword ? "text" : "password"}
                  required
                  minLength={isRegister ? 10 : 1}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={isRegister ? "Minimum 10 characters" : "Enter your password"}
                  autoComplete={isRegister ? "new-password" : "current-password"}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="text-ink-muted hover:text-ocean-deep focus:outline-none"
                  aria-label="Toggle password visibility"
                >
                  {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting || (isRegister && registrationClosed)}
              className="btn-primary w-full justify-center mt-2 h-11 text-sm font-semibold"
            >
              {submitting ? (
                <Loader2 size={16} className="animate-spin" />
              ) : (
                <span>
                  {isRegister
                    ? registrationClosed
                      ? "Registration Closed"
                      : "Create Account"
                    : "Sign In"}
                </span>
              )}
            </button>
          </form>
        </div>

          {/* Switch Mode Footer */}
          <div className="mt-6 pt-5 border-t border-line flex flex-col sm:flex-row items-center justify-between gap-2 text-xs text-ink-secondary">
            <div>
              {isRegister ? (
                <span>
                  Already have an account?{" "}
                  <button
                    type="button"
                    onClick={() => switchMode("login")}
                    className="font-semibold text-ocean-deep hover:underline"
                  >
                    Sign in
                  </button>
                </span>
              ) : (
                <span>
                  Don&apos;t have an account?{" "}
                  <button
                    type="button"
                    onClick={() => switchMode("register")}
                    className="font-semibold text-ocean-deep hover:underline"
                  >
                    Create one
                  </button>
                </span>
              )}
            </div>
            <Link to="/workspace" className="text-ocean-mid hover:text-ocean-deep font-medium">
              Switch workspace
            </Link>
          </div>
        </div>

      {/* Right Editorial Ocean Panel (Desktop Split-Screen) */}
      <aside className="hidden lg:flex lg:col-span-5 bg-ocean-deep text-white p-10 flex-col justify-between relative overflow-hidden">
        <div
          className="absolute -top-16 -right-16 w-56 h-56 rounded-full bg-ocean-mid/35 blur-2xl pointer-events-none"
          aria-hidden="true"
        />
        <div
          className="absolute -bottom-20 -left-16 w-60 h-60 rounded-full bg-blush/15 blur-2xl pointer-events-none"
          aria-hidden="true"
        />

        <div className="relative z-10">
          <span className="inline-block text-[11px] font-bold uppercase tracking-widest text-ocean-ice mb-6">
            {isRecruiterWorkspace ? "Recruiter Evaluation Suite" : "Candidate Preparation"}
          </span>

          {/* Geometric Tile Grid Motif inspired by clean Swiss editorial design */}
          <div className="grid grid-cols-3 gap-3 w-36 mb-8" aria-hidden="true">
            <div className="h-10 w-10 rounded-full bg-blush/90" />
            <div className="h-10 w-10 rounded-xl bg-ocean-sky/80" />
            <div className="h-10 w-10 rounded-full bg-ocean-ice/90" />
            <div className="h-10 w-10 rounded-xl bg-ocean-ice/80" />
            <div className="h-10 w-10 rounded-full bg-blush" />
            <div className="h-10 w-10 rounded-xl bg-blush/85" />
          </div>

          <h2 className="text-2xl font-bold leading-snug tracking-tight mb-3">
            {isRecruiterWorkspace
              ? "Structured evaluation workflows built for fair comparison."
              : "Thoughtful practice before the conversation that matters."}
          </h2>
          <p className="text-xs text-ocean-ice/85 leading-relaxed">
            {isRecruiterWorkspace
              ? "Review verified candidate resumes, standardized competency coverage, and detailed four-pillar reports."
              : "Tailor mock sessions to your resume, record spoken or written responses with clear consent controls, and track improvement over time."}
          </p>
        </div>

        <div className="relative z-10 pt-6 border-t border-white/15 space-y-2.5 text-xs text-ocean-ice">
          <div className="flex items-center gap-2">
            <Check size={14} className="text-ocean-sky flex-shrink-0" />
            <span>Four-pillar weighted rubric breakdown</span>
          </div>
          <div className="flex items-center gap-2">
            <Check size={14} className="text-ocean-sky flex-shrink-0" />
            <span>Written-only and spoken modes supported</span>
          </div>
          <div className="flex items-center gap-2">
            <Check size={14} className="text-ocean-sky flex-shrink-0" />
            <span>Exportable A4 assessment PDFs</span>
          </div>
        </div>
      </aside>
    </div>

      {/* Forgot Password Modal */ }
  <Modal
    isOpen={forgotOpen}
    onClose={() => setForgotOpen(false)}
    title="Reset Password"
    description="Enter your registered email address to receive password recovery instructions."
  >
    <form onSubmit={handleForgotPassword} className="space-y-4 text-xs">
      {forgotStatus && (
        <div className="p-3 bg-emerald-50 text-emerald-800 border border-emerald-200 rounded-xl flex items-start gap-2">
          <CheckCircle2 size={15} className="flex-shrink-0 mt-0.5" />
          <span>{forgotStatus}</span>
        </div>
      )}

      <div>
        <label className="field-label">Email Address</label>
        <div className="field-wrap">
          <Mail size={15} />
          <input
            type="email"
            required
            value={forgotEmail}
            onChange={(e) => setForgotEmail(e.target.value)}
            placeholder="name@example.com"
          />
        </div>
      </div>

      <div className="flex justify-end gap-2 pt-2">
        <button type="button" onClick={() => setForgotOpen(false)} className="btn-secondary">
          Close
        </button>
        <button type="submit" disabled={forgotBusy} className="btn-primary">
          {forgotBusy ? (
            <Loader2 size={14} className="animate-spin" />
          ) : (
            "Send Reset Instructions"
          )}
        </button>
      </div>
    </form>
  </Modal>
    </div >
  );
}
