import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { clearStoredAuthentication, requestJson } from "../services/api";

const AuthContext = createContext(null);

export function roleDashboardPath(role) {
  if (role === "ADMIN") return "/admin";
  if (role === "RECRUITER") return "/recruiter";
  return "/candidate";
}

export function AuthProvider({ children }) {
  const [accessToken, setAccessToken] = useState(() =>
    sessionStorage.getItem("smarthire.access"),
  );
  const [authChecking, setAuthChecking] = useState(() =>
    Boolean(sessionStorage.getItem("smarthire.access")),
  );
  const [profile, setProfile] = useState(null);
  const [authError, setAuthError] = useState("");
  const [googleOAuthConfig, setGoogleOAuthConfig] = useState({
    configured: false,
    client_id: "",
  });

  useEffect(() => {
    requestJson("/auth/oauth/google/")
      .then((data) => {
        if (data && typeof data === "object") {
          setGoogleOAuthConfig({
            configured: Boolean(data.configured),
            client_id: String(data.client_id || ""),
          });
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    function handleAuthExpired() {
      setAccessToken(null);
      setProfile(null);
      setAuthChecking(false);
      setAuthError("Your session expired. Please sign in again.");
    }
    window.addEventListener("smarthire-auth-expired", handleAuthExpired);
    return () => {
      window.removeEventListener("smarthire-auth-expired", handleAuthExpired);
    };
  }, []);

  useEffect(() => {
    if (!accessToken) {
      setAuthChecking(false);
      return undefined;
    }
    let active = true;
    setAuthChecking(true);
    requestJson("/auth/profile/", { token: accessToken })
      .then((user) => {
        if (!active) return;
        setProfile(user);
      })
      .catch((error) => {
        if (!active) return;
        clearStoredAuthentication();
        setAccessToken(null);
        setProfile(null);
        setAuthError(
          error.status === 401
            ? "Your session expired. Please sign in again."
            : error.message,
        );
      })
      .finally(() => {
        if (active) setAuthChecking(false);
      });
    return () => {
      active = false;
    };
  }, [accessToken]);

  const loginWithTokens = useCallback((tokens, resolvedProfile = null) => {
    sessionStorage.setItem("smarthire.access", tokens.access);
    sessionStorage.setItem("smarthire.refresh", tokens.refresh);
    if (resolvedProfile) {
      setProfile(resolvedProfile);
    }
    setAuthError("");
    setAuthChecking(true);
    setAccessToken(tokens.access);
  }, []);

  const logout = useCallback(() => {
    clearStoredAuthentication();
    setAccessToken(null);
    setProfile(null);
    setAuthChecking(false);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        accessToken,
        profile,
        authChecking,
        authError,
        setAuthError,
        googleOAuthConfig,
        setGoogleOAuthConfig,
        loginWithTokens,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
