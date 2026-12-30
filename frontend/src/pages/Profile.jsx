import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  KeyRound,
  CheckCircle2,
  AlertCircle,
  LogOut,
  Link2,
  Loader2,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import * as apiModule from "../lib/api";
import { PageHeading, Badge, SectionTitle } from "../components/UI";

export default function Profile() {
  const { user, logout, changePassword, linkGoogleAccount } = useAuth();
  const navigate = useNavigate();

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [statusMsg, setStatusMsg] = useState("");
  const [errorMsg, setErrorMsg] = useState("");
  const [submitting, setSubmitting] = useState(false);

  // Google account connection state
  const [publicConfig, setPublicConfig] = useState(null);
  const [connectOpen, setConnectOpen] = useState(false);
  const [linkPassword, setLinkPassword] = useState("");
  const [linkBusy, setLinkBusy] = useState(false);
  const [linkSuccess, setLinkSuccess] = useState("");
  const [linkError, setLinkError] = useState("");
  const linkPasswordRef = useRef("");
  const googleLinkRef = useRef(null);

  const isLocalAccount =
    user?.auth_provider === "local" || user?.auth_provider === "google+local";
  const isGoogleConnected =
    user?.auth_provider === "google" || user?.auth_provider === "google+local";
  const requiresCurrentPassword = user?.auth_provider === "local";
  const googleClientId = (
    (publicConfig ? publicConfig.google_client_id : import.meta.env.VITE_GOOGLE_CLIENT_ID) || ""
  ).trim();

  useEffect(() => {
    if (Object.keys(apiModule).includes("authApi")) {
      apiModule.authApi
        .getPublicConfig()
        .then((res) => setPublicConfig(res.data || null))
        .catch(() => {});
    }
  }, []);

  useEffect(() => {
    if (!connectOpen || isGoogleConnected || !googleClientId || typeof window === "undefined") {
      return;
    }

    let cancelled = false;
    let pollTimer = null;

    const renderGoogleLinkButton = () => {
      if (cancelled || !window.google?.accounts?.id || !googleLinkRef.current) {
        return false;
      }

      try {
        window.google.accounts.id.initialize({
          client_id: googleClientId,
          callback: async (response) => {
            if (!response?.credential) {
              setLinkError("Google verification did not return a valid credential. Please try again.");
              return;
            }
            if (requiresCurrentPassword && !linkPasswordRef.current) {
              setLinkError(
                "Please enter your current password before connecting your Google account."
              );
              return;
            }

            setLinkBusy(true);
            setLinkError("");
            setLinkSuccess("");
            try {
              await linkGoogleAccount(response.credential, linkPasswordRef.current);
              setLinkPassword("");
              linkPasswordRef.current = "";
              setConnectOpen(false);
              setLinkSuccess(
                "Google account connected. You can now sign in with Google or your email and password."
              );
            } catch (err) {
              setLinkError(
                err.message ||
                  "Unable to connect your Google account. Please verify your password and try again."
              );
            } finally {
              setLinkBusy(false);
            }
          },
        });

        googleLinkRef.current.innerHTML = "";
        window.google.accounts.id.renderButton(googleLinkRef.current, {
          theme: "outline",
          size: "large",
          width: 280,
          text: "continue_with",
          shape: "rectangular",
          logo_alignment: "left",
        });
        return true;
      } catch (err) {
        console.warn("Google Identity Services link setup:", err);
        return true;
      }
    };

    if (!renderGoogleLinkButton()) {
      let attempts = 0;
      pollTimer = window.setInterval(() => {
        attempts += 1;
        if (renderGoogleLinkButton() || attempts >= 60) {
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
  }, [connectOpen, isGoogleConnected, googleClientId, requiresCurrentPassword, linkGoogleAccount]);

  const handlePasswordChange = async (e) => {
    e.preventDefault();
    setStatusMsg("");
    setErrorMsg("");

    if (newPassword !== confirmPassword) {
      setErrorMsg("New passwords do not match.");
      return;
    }
    if (newPassword.length < 10) {
      setErrorMsg("New password must be at least 10 characters.");
      return;
    }

    setSubmitting(true);
    try {
      await changePassword(currentPassword, newPassword);
      setStatusMsg("Password updated successfully.");
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
    } catch (err) {
      setErrorMsg(err.message || "Failed to update password.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <div className="max-w-4xl">
      <PageHeading
        eyebrow="ACCOUNT SETTINGS"
        title="Profile & Authentication"
        description="Manage your identity credentials, assigned platform roles, and security preferences."
        action={
          <button onClick={handleLogout} className="btn-secondary text-xs">
            <LogOut size={14} className="text-red-600" />
            <span>Sign Out</span>
          </button>
        }
      />

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
        {/* User Card */}
        <div className="panel md:col-span-1 text-center flex flex-col items-center justify-center p-6">
          {user?.avatar_url ? (
            <img
              src={user.avatar_url}
              alt={user.full_name}
              className="h-20 w-20 rounded-full object-cover border-2 border-line mb-3"
            />
          ) : (
            <div className="h-20 w-20 rounded-full bg-ocean-deep text-white flex items-center justify-center text-2xl font-bold mb-3">
              {(user?.full_name || "U").charAt(0).toUpperCase()}
            </div>
          )}
          <h2 className="text-base font-bold text-ink-primary">{user?.full_name}</h2>
          <p className="text-xs text-ink-secondary mb-4">{user?.email}</p>
          <div className="flex flex-wrap gap-1.5 justify-center">
            {user?.roles?.map((r) => (
              <Badge key={r} variant={r === "admin" ? "slate" : r === "recruiter" ? "purple" : "blue"}>
                {r.charAt(0).toUpperCase() + r.slice(1)}
              </Badge>
            ))}
          </div>
        </div>

        {/* Identity Details */}
        <div className="panel md:col-span-2">
          <SectionTitle
            title="Account Information"
            subtitle="Verified identity parameters stored on the platform"
          />

          <div className="divide-y divide-line text-xs">
            <div className="py-3 flex items-center justify-between">
              <span className="text-ink-secondary font-medium">Email Address</span>
              <div className="flex items-center gap-2">
                <span className="font-medium text-ink-primary">{user?.email}</span>
                {user?.email_verified && (
                  <Badge variant="green" icon={CheckCircle2}>
                    Verified
                  </Badge>
                )}
              </div>
            </div>
            <div className="py-3 flex items-center justify-between">
              <span className="text-ink-secondary font-medium">Authentication Provider</span>
              <span className="font-semibold text-ink-primary capitalize">
                {user?.auth_provider === "google"
                  ? "Google Account"
                  : user?.auth_provider === "google+local"
                  ? "Google & Password"
                  : "Email & Password"}
              </span>
            </div>
            <div className="py-3 flex items-center justify-between">
              <span className="text-ink-secondary font-medium">Google Sign-In</span>
              <Badge variant={isGoogleConnected ? "green" : "slate"}>
                {isGoogleConnected ? "Connected" : "Not connected"}
              </Badge>
            </div>
            <div className="py-3 flex items-center justify-between">
              <span className="text-ink-secondary font-medium">Account Status</span>
              <Badge variant={user?.status === "active" ? "green" : "amber"}>
                {user?.status === "active" ? "Active" : "Suspended"}
              </Badge>
            </div>
            <div className="py-3 flex items-center justify-between">
              <span className="text-ink-secondary font-medium">Member Since</span>
              <span className="text-ink-primary">
                {user?.created_at
                  ? new Date(user.created_at).toLocaleDateString(undefined, {
                      year: "numeric",
                      month: "long",
                      day: "numeric",
                    })
                  : "Recent"}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Connected Accounts (Google Ownership-Verified Linking) */}
      <div className="panel max-w-2xl mb-6" data-testid="connected-google-panel">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-3">
          <div>
            <SectionTitle
              title="Connected Google Account"
              subtitle="Enable Google Sign-In after verifying ownership of your existing account"
            />
          </div>
          <Badge variant={isGoogleConnected ? "green" : "slate"}>
            {isGoogleConnected ? "Google Connected" : "Not Connected"}
          </Badge>
        </div>

        {linkSuccess && (
          <div className="mb-4 p-3 bg-emerald-50 text-emerald-800 text-xs rounded-lg flex items-center gap-2 border border-emerald-200">
            <CheckCircle2 size={16} className="flex-shrink-0" />
            <span>{linkSuccess}</span>
          </div>
        )}

        {linkError && (
          <div className="mb-4 p-3 bg-red-50 text-red-700 text-xs rounded-lg flex items-center gap-2 border border-red-200">
            <AlertCircle size={16} className="flex-shrink-0" />
            <span>{linkError}</span>
          </div>
        )}

        {isGoogleConnected ? (
          <div className="p-3.5 bg-surface rounded-lg border border-line text-xs text-ink-secondary">
            {user?.auth_provider === "google+local"
              ? "Your Google account is connected. You can sign in using either Google Sign-In or your email and password."
              : "Your account uses Google Sign-In."}
          </div>
        ) : !connectOpen ? (
          <div className="space-y-3 text-xs text-ink-secondary">
            <p>
              For account security, matching Google emails do not link automatically. Verify your
              current password and sign in with your matching Google account ({user?.email}) to
              connect it.
            </p>
            {googleClientId ? (
              <button
                type="button"
                onClick={() => {
                  setConnectOpen(true);
                  setLinkError("");
                  setLinkSuccess("");
                }}
                className="btn-secondary text-xs"
              >
                <Link2 size={14} />
                <span>Connect Google Account</span>
              </button>
            ) : (
              <p className="text-ink-secondary">
                Google Sign-In is not configured on this server.
              </p>
            )}
          </div>
        ) : (
          <div className="space-y-4 max-w-md mt-2">
            {requiresCurrentPassword && (
              <div>
                <label htmlFor="connect-google-password" className="field-label">
                  Current Password
                </label>
                <div className="field-wrap">
                  <KeyRound size={15} />
                  <input
                    id="connect-google-password"
                    type="password"
                    required
                    autoComplete="current-password"
                    value={linkPassword}
                    onChange={(e) => {
                      setLinkPassword(e.target.value);
                      linkPasswordRef.current = e.target.value;
                    }}
                    placeholder="Enter current password to verify ownership"
                  />
                </div>
                <p className="mt-1.5 text-[11px] text-ink-secondary">
                  Enter your current password above, then continue with Google ({user?.email}).
                </p>
              </div>
            )}

            <div className="flex flex-col items-start gap-3">
              {linkBusy ? (
                <div className="inline-flex items-center gap-2 text-xs text-ink-secondary py-2">
                  <Loader2 size={15} className="animate-spin" />
                  <span>Verifying and connecting Google account...</span>
                </div>
              ) : (
                <div ref={googleLinkRef} className="min-h-[42px]" data-testid="google-link-button-slot" />
              )}

              <button
                type="button"
                onClick={() => {
                  setConnectOpen(false);
                  setLinkPassword("");
                  linkPasswordRef.current = "";
                  setLinkError("");
                }}
                className="btn-secondary text-xs"
              >
                Cancel
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Password Management */}
      <div className="panel max-w-2xl">
        <SectionTitle
          title="Security & Password"
          subtitle={
            isLocalAccount
              ? "Update your master password credentials"
              : "Your account is managed via Google Single Sign-On"
          }
        />

        {isLocalAccount ? (
          <form onSubmit={handlePasswordChange} className="space-y-4 max-w-md mt-4">
            {statusMsg && (
              <div className="p-3 bg-emerald-50 text-emerald-800 text-xs rounded-lg flex items-center gap-2 border border-emerald-200">
                <CheckCircle2 size={16} />
                <span>{statusMsg}</span>
              </div>
            )}
            {errorMsg && (
              <div className="p-3 bg-red-50 text-red-700 text-xs rounded-lg flex items-center gap-2 border border-red-200">
                <AlertCircle size={16} />
                <span>{errorMsg}</span>
              </div>
            )}

            <div>
              <label className="field-label">Current Password</label>
              <div className="field-wrap">
                <KeyRound size={15} />
                <input
                  type="password"
                  required
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  placeholder="Enter current password"
                />
              </div>
            </div>

            <div>
              <label className="field-label">New Password (10+ characters)</label>
              <div className="field-wrap">
                <KeyRound size={15} />
                <input
                  type="password"
                  required
                  minLength={10}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="Minimum 10 characters"
                />
              </div>
            </div>

            <div>
              <label className="field-label">Confirm New Password</label>
              <div className="field-wrap">
                <KeyRound size={15} />
                <input
                  type="password"
                  required
                  minLength={10}
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="Repeat new password"
                />
              </div>
            </div>

            <button type="submit" disabled={submitting} className="btn-primary mt-2">
              {submitting ? "Updating..." : "Update Password"}
            </button>
          </form>
        ) : (
          <div className="p-4 bg-surface rounded-lg border border-line text-xs text-ink-secondary space-y-2 mt-4">
            <p>
              You signed in using Google Single Sign-On. Your password and two-factor
              authentication are securely handled by your Google account.
            </p>
            <p className="text-ink-secondary">
              To change your login credentials, manage them directly within your
              Google Account security settings.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}

