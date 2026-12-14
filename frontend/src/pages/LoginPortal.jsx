import { useEffect, useRef, useState } from "react";
import { Navigate } from "react-router-dom";
import { roleDashboardPath, useAuth } from "../context/AuthContext";
import { requestJson } from "../services/api";

const PORTAL_OPTIONS = [
  {
    role: "CANDIDATE",
    label: "Candidate",
    caption: "Practice & reports",
    variant: "candidate",
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" aria-hidden="true">
        <path d="M20 21v-2a4 4 0 00-4-4H8a4 4 0 00-4 4v2" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="12" cy="7" r="4" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    ),
  },
  {
    role: "RECRUITER",
    label: "Recruiter",
    caption: "Reviews & templates",
    variant: "recruiter",
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" aria-hidden="true">
        <rect x="2" y="7" width="20" height="14" rx="2" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M16 7V5a2 2 0 00-2-2h-4a2 2 0 00-2 2v2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    ),
  },
  {
    role: "ADMIN",
    label: "Admin",
    caption: "Users & platform",
    variant: "admin",
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" aria-hidden="true">
        <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    ),
  },
];

export default function LoginPortal() {
  const {
    accessToken,
    profile,
    authError,
    setAuthError,
    googleOAuthConfig,
    setGoogleOAuthConfig,
    loginWithTokens,
  } = useAuth();

  const [authMode, setAuthMode] = useState("login");
  const [selectedLoginRole, setSelectedLoginRole] = useState("CANDIDATE");
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [gsiButtonRendered, setGsiButtonRendered] = useState(false);
  const googleButtonContainerRef = useRef(null);
  const gsiInitializedClientIdRef = useRef("");
  const gsiScriptPromiseRef = useRef(null);
  const googleLoginInFlightRef = useRef(false);

  function loadGoogleGsiScript() {
    if (typeof window === "undefined") {
      return Promise.reject(new Error("Browser window unavailable."));
    }
    if (window.google?.accounts?.id) {
      return Promise.resolve(window.google.accounts.id);
    }
    if (gsiScriptPromiseRef.current) {
      return gsiScriptPromiseRef.current;
    }
    gsiScriptPromiseRef.current = new Promise((resolve, reject) => {
      const existing = document.querySelector('script[src="https://accounts.google.com/gsi/client"]');
      if (existing) {
        if (window.google?.accounts?.id) {
          resolve(window.google.accounts.id);
          return;
        }
        existing.addEventListener("load", () => resolve(window.google?.accounts?.id), { once: true });
        existing.addEventListener("error", () => reject(new Error("Failed to load Google Sign-In script.")), { once: true });
        return;
      }
      const script = document.createElement("script");
      script.src = "https://accounts.google.com/gsi/client";
      script.async = true;
      script.defer = true;
      script.onload = () => {
        if (window.google?.accounts?.id) {
          resolve(window.google.accounts.id);
        } else {
          reject(new Error("Google Identity Services did not initialize."));
        }
      };
      script.onerror = () => reject(new Error("Failed to load Google Sign-In script."));
      document.head.appendChild(script);
    });
    return gsiScriptPromiseRef.current;
  }

  async function exchangeGoogleIdToken(idToken) {
    if (googleLoginInFlightRef.current) return;
    googleLoginInFlightRef.current = true;
    setAuthError("");
    setIsSubmitting(true);
    try {
      const tokens = await requestJson("/auth/oauth/google/", {
        method: "POST",
        body: JSON.stringify({ id_token: idToken }),
      });
      loginWithTokens(tokens);
    } catch (error) {
      setAuthError(error.message);
    } finally {
      googleLoginInFlightRef.current = false;
      setIsSubmitting(false);
    }
  }

  async function handleGoogleLogin() {
    setAuthError("");
    if (googleLoginInFlightRef.current) return;
    let activeConfig = googleOAuthConfig;
    if (!activeConfig.configured || !activeConfig.client_id) {
      try {
        const fresh = await requestJson("/auth/oauth/google/");
        if (fresh && typeof fresh === "object") {
          activeConfig = fresh;
          setGoogleOAuthConfig(fresh);
        }
      } catch {
        // Fallback below.
      }
    }
    if (!activeConfig.configured || !activeConfig.client_id) {
      setAuthError(
        "Google OAuth2 login is not configured on this server. Set GOOGLE_OAUTH_CLIENT_ID in backend/.env to enable Continue with Google.",
      );
      return;
    }
    try {
      const gsi = await loadGoogleGsiScript();
      if (gsiInitializedClientIdRef.current !== activeConfig.client_id) {
        gsi.initialize({
          client_id: activeConfig.client_id,
          use_fedcm_for_button: false,
          callback: (response) => {
            if (response?.credential) {
              exchangeGoogleIdToken(response.credential);
            } else {
              setAuthError("Google sign-in did not return an ID token.");
            }
          },
        });
        gsiInitializedClientIdRef.current = activeConfig.client_id;
      }
      gsi.prompt();
    } catch (error) {
      setAuthError(error.message);
    }
  }

  useEffect(() => {
    if (
      accessToken ||
      selectedLoginRole !== "CANDIDATE" ||
      !googleOAuthConfig.configured ||
      !googleOAuthConfig.client_id
    ) {
      setGsiButtonRendered(false);
      return undefined;
    }
    let active = true;
    const clientId = googleOAuthConfig.client_id;

    loadGoogleGsiScript()
      .then((gsi) => {
        if (!active || !gsi) return;
        if (gsiInitializedClientIdRef.current !== clientId) {
          gsi.initialize({
            client_id: clientId,
            use_fedcm_for_button: false,
            callback: (response) => {
              if (response?.credential) {
                exchangeGoogleIdToken(response.credential);
              } else {
                setAuthError("Google sign-in did not return an ID token.");
              }
            },
          });
          gsiInitializedClientIdRef.current = clientId;
        }
        if (googleButtonContainerRef.current) {
          googleButtonContainerRef.current.innerHTML = "";
          gsi.renderButton(googleButtonContainerRef.current, {
            theme: "filled_black",
            size: "large",
            text: "continue_with",
            width: 396,
          });
          setGsiButtonRendered(true);
        }
      })
      .catch((error) => {
        if (active) {
          setGsiButtonRendered(false);
          setAuthError(error.message);
        }
      });

    return () => {
      active = false;
      try {
        window.google?.accounts?.id?.cancel?.();
      } catch {
        // Ignore cleanup cancel errors.
      }
    };
  }, [accessToken, googleOAuthConfig.configured, googleOAuthConfig.client_id, selectedLoginRole]);

  async function handleAuthSubmit(event) {
    event.preventDefault();
    setAuthError("");
    setIsSubmitting(true);

    const form = new FormData(event.currentTarget);
    const username = String(form.get("username") || "").trim();
    const password = String(form.get("password") || "");

    try {
      if (authMode === "register") {
        await requestJson("/auth/register/", {
          method: "POST",
          body: JSON.stringify({
            username,
            email: String(form.get("email") || "").trim(),
            password,
            first_name: String(form.get("first_name") || "").trim(),
            last_name: String(form.get("last_name") || "").trim(),
          }),
        });
      }

      const tokens = await requestJson("/auth/login/", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      });

      const verifiedProfile = await requestJson("/auth/profile/", {
        token: tokens.access,
      });
      if (verifiedProfile?.role !== selectedLoginRole) {
        const actualRoleLabel = verifiedProfile?.role || "UNKNOWN";
        throw new Error(
          `Role mismatch: this account is registered as ${actualRoleLabel}, not ${selectedLoginRole}. Please select the ${actualRoleLabel} portal to sign in.`,
        );
      }

      loginWithTokens(tokens, verifiedProfile);
    } catch (error) {
      setAuthError(error.message);
    } finally {
      setIsSubmitting(false);
    }
  }

  if (accessToken && profile?.role) {
    return <Navigate to={roleDashboardPath(profile.role)} replace />;
  }

  return (
    <main className="auth-shell auth-shell--graphite">
      <div className="auth-bg-grid" aria-hidden="true" />
      <svg
        className="auth-bg-waves"
        aria-hidden="true"
        viewBox="0 0 1440 300"
        preserveAspectRatio="none"
      >
        <path
          d="M0 150 C120 40 240 40 360 150 S600 260 720 150 S960 40 1080 150 S1320 260 1440 150"
          fill="none"
          stroke="#F5B83D"
          strokeWidth="2.5"
        />
        <path
          d="M0 150 C130 90 250 90 370 150 S610 210 730 150 S970 90 1090 150 S1330 210 1440 150"
          fill="none"
          stroke="#5A5A63"
          strokeWidth="1.5"
        />
      </svg>

      <section className="auth-card auth-card--graphite">
        <div className="auth-card-header">
          <a className="brand auth-brand" href="#overview" aria-label="SmartHire AI home">
            <span className="brand-mark auth-brand-mark">S</span>
            <span>
              SmartHire<span className="brand-light"> AI</span>
            </span>
          </a>
          <span className="auth-pill-badge">
            {selectedLoginRole === "ADMIN"
              ? "ADMIN PORTAL"
              : selectedLoginRole === "RECRUITER"
                ? "RECRUITER PORTAL"
                : "AI INTERVIEW INTELLIGENCE"}
          </span>
          <h1>
            {authMode === "register" && selectedLoginRole === "CANDIDATE"
              ? "Create your candidate account."
              : selectedLoginRole === "ADMIN"
                ? "Admin sign in."
                : selectedLoginRole === "RECRUITER"
                  ? "Recruiter sign in."
                  : "Welcome back."}
          </h1>
          <p className="auth-description">
            <span className="auth-tagline">Practice with precision. Evaluate with evidence.</span>
            <br />
            {authMode === "register" && selectedLoginRole === "CANDIDATE"
              ? "Set up your account to organize your interview preparation."
              : selectedLoginRole === "ADMIN"
                ? "Sign in with your administrator credentials to manage users, settings, and platform activity."
                : selectedLoginRole === "RECRUITER"
                  ? "Sign in with your recruiter credentials to compare candidates, manage templates, and inspect sessions."
                  : "Sign in to continue preparing for your next interview."}
          </p>
        </div>

        <div className="role-portal-grid role-portal-grid--graphite" role="group" aria-label="Select login portal">
          {PORTAL_OPTIONS.map((portal) => {
            const isSelected = selectedLoginRole === portal.role;
            return (
              <button
                key={portal.role}
                type="button"
                aria-pressed={isSelected}
                className={`role-portal-card role-portal-${portal.variant}${isSelected ? " active" : ""}`}
                onClick={() => {
                  setSelectedLoginRole(portal.role);
                  setAuthError("");
                  if (portal.role !== "CANDIDATE" && authMode === "register") {
                    setAuthMode("login");
                  }
                }}
              >
                <span className="role-portal-icon">{portal.icon}</span>
                <span className="role-portal-text">
                  <strong className="role-portal-title">{portal.label}</strong>
                  <span className="role-portal-caption">{portal.caption}</span>
                </span>
              </button>
            );
          })}
        </div>

        <form className="auth-form auth-form--graphite" onSubmit={handleAuthSubmit}>
          {authMode === "register" && selectedLoginRole === "CANDIDATE" && (
            <div className="auth-register-fields">
              <div className="auth-register-row">
                <div className="auth-field-group">
                  <label htmlFor="auth-first-name">First name</label>
                  <div className="auth-input-wrap">
                    <input id="auth-first-name" autoComplete="given-name" name="first_name" placeholder="First name" required />
                  </div>
                </div>
                <div className="auth-field-group">
                  <label htmlFor="auth-last-name">Last name</label>
                  <div className="auth-input-wrap">
                    <input id="auth-last-name" autoComplete="family-name" name="last_name" placeholder="Last name" required />
                  </div>
                </div>
              </div>
              <div className="auth-field-group">
                <label htmlFor="auth-email">Email</label>
                <div className="auth-input-wrap">
                  <input id="auth-email" autoComplete="email" name="email" type="email" placeholder="you@example.com" required />
                </div>
              </div>
            </div>
          )}

          <div className="auth-field-group">
            <label htmlFor="auth-username">Username</label>
            <div className="auth-input-wrap">
              <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                <circle cx="12" cy="8" r="4" />
                <path d="M4 21c1-4 4-6 8-6s7 2 8 6" />
              </svg>
              <input
                id="auth-username"
                autoComplete="username"
                name="username"
                placeholder="Enter your username or email"
                required
              />
            </div>
          </div>

          <div className="auth-field-group">
            <label htmlFor="auth-password">Password</label>
            <div className="auth-input-wrap auth-input-wrap--password">
              <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                <rect x="4" y="10" width="16" height="11" rx="2" />
                <path d="M8 10V7a4 4 0 018 0v3" />
              </svg>
              <input
                id="auth-password"
                autoComplete={authMode === "login" ? "current-password" : "new-password"}
                minLength={8}
                name="password"
                placeholder="Enter your password"
                type={showPassword ? "text" : "password"}
                required
              />
              <button
                aria-label={showPassword ? "Hide password" : "Show password"}
                aria-pressed={showPassword}
                className="password-toggle password-toggle--graphite"
                onClick={() => setShowPassword((v) => !v)}
                type="button"
              >
                <svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                  <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z" />
                  <circle cx="12" cy="12" r="3" />
                </svg>
                {showPassword ? "Hide" : "Show"}
              </button>
            </div>
          </div>

          {authError && (
            <p className="form-message error auth-error-graphite" role="alert">
              {authError}
            </p>
          )}

          <button className="primary-button auth-submit-btn" disabled={isSubmitting}>
            {isSubmitting ? (
              "Please wait..."
            ) : (
              <>
                {authMode === "login" ? "Sign in" : "Create account"}
                <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
                  <path d="M5 12h14M13 6l6 6-6 6" />
                </svg>
              </>
            )}
          </button>
        </form>

        {selectedLoginRole === "CANDIDATE" && (
          <>
            <div className="oauth-divider oauth-divider--graphite">
              <span>or continue with</span>
            </div>
            {googleOAuthConfig.configured && (
              <div
                ref={googleButtonContainerRef}
                className="google-gsi-container"
                style={{ display: gsiButtonRendered ? "flex" : "none", justifyContent: "center" }}
              />
            )}
            {!gsiButtonRendered && (
              <button
                type="button"
                className="secondary-button google-oauth-button google-oauth-button--graphite"
                disabled={isSubmitting}
                onClick={handleGoogleLogin}
              >
                <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24">
                  <circle cx="12" cy="12" r="10" fill="#fff" />
                  <text x="12" y="16.5" textAnchor="middle" fontSize="13" fontWeight="700" fill="#4285F4">
                    G
                  </text>
                </svg>
                Continue with Google
              </button>
            )}

            <p className="auth-switch auth-switch--graphite">
              {authMode === "login" ? "New to SmartHire AI?" : "Already have an account?"}{" "}
              <button
                className="text-button auth-link-btn"
                onClick={() => {
                  setAuthMode(authMode === "login" ? "register" : "login");
                  setAuthError("");
                }}
                type="button"
              >
                {authMode === "login" ? "Create an account" : "Sign in"}
              </button>
            </p>
          </>
        )}

        <div className="auth-highlights-footer">
          <span>
            <span className="auth-check">✓</span> Whisper speech analytics
          </span>
          <span>
            <span className="auth-check">✓</span> MediaPipe eye-gaze telemetry
          </span>
          <span>
            <span className="auth-check">✓</span> Resume-grounded tracks
          </span>
        </div>
      </section>

      <p className="auth-footnote auth-footnote--graphite">
        {selectedLoginRole === "CANDIDATE"
          ? "Candidate accounts are created with the candidate role."
          : `${selectedLoginRole === "ADMIN" ? "Administrator" : "Recruiter"} access requires an authorized backend account.`}
      </p>
    </main>
  );
}
