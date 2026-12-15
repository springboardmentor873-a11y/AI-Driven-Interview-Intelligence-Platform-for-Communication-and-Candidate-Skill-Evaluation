import React, { createContext, useContext, useEffect, useState } from "react";
import { api, getRefreshToken, getToken, setRefreshToken, setToken, User } from "./api";

export type AuthEvent = "none" | "registered" | "logged_in";

export function tourStorageKey(userId: number): string {
  return `smarthire_tour_done_u_${userId}`;
}

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  authEvent: AuthEvent;
  consumeAuthEvent: () => void;
  login: (email: string, password: string) => Promise<User>;
  demoLogin: (role: "candidate" | "recruiter" | "admin") => Promise<User>;
  register: (email: string, password: string, fullName: string) => Promise<void>;
  completeOAuthLogin: (accessToken: string, refreshToken: string) => Promise<User>;
  logout: () => Promise<void>;
  deleteAccount: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [authEvent, setAuthEvent] = useState<AuthEvent>("none");

  useEffect(() => {
    const token = getToken();
    const refresh = getRefreshToken();
    if (!token && !refresh) {
      setLoading(false);
      return;
    }
    api<User>("/api/auth/me")
      .then(setUser)
      .catch(() => {
        setToken(null);
        setRefreshToken(null);
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  async function _doLogin(email: string, password: string, eventType: AuthEvent): Promise<User> {
    const form = new URLSearchParams();
    form.set("username", email);
    form.set("password", password);
    const res = await api<{ access_token: string; refresh_token?: string; user: User }>(
      "/api/auth/login",
      { method: "POST", body: form }
    );
    setToken(res.access_token);
    if (res.refresh_token) setRefreshToken(res.refresh_token);
    setAuthEvent(eventType);
    setUser(res.user);
    return res.user;
  }

  async function login(email: string, password: string): Promise<User> {
    return _doLogin(email, password, "logged_in");
  }

  async function demoLogin(role: "candidate" | "recruiter" | "admin"): Promise<User> {
    const res = await api<{ access_token: string; refresh_token?: string; user: User }>(
      "/api/auth/demo-login",
      { method: "POST", body: JSON.stringify({ role }) }
    );
    setToken(res.access_token);
    if (res.refresh_token) setRefreshToken(res.refresh_token);
    const hasSeenTour = !!localStorage.getItem(tourStorageKey(res.user.id));
    setAuthEvent(hasSeenTour ? "logged_in" : "registered");
    setUser(res.user);
    return res.user;
  }

  async function register(email: string, password: string, fullName: string) {
    await api("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password, full_name: fullName }),
    });
    await _doLogin(email, password, "registered");
  }

  async function completeOAuthLogin(accessToken: string, refreshToken: string): Promise<User> {
    setToken(accessToken);
    if (refreshToken) setRefreshToken(refreshToken);
    const u = await api<User>("/api/auth/me");
    const hasSeenTour = !!localStorage.getItem(tourStorageKey(u.id));
    setAuthEvent(hasSeenTour ? "logged_in" : "registered");
    setUser(u);
    return u;
  }

  async function logout() {
    try {
      await api("/api/auth/logout", {
        method: "POST",
        body: JSON.stringify({ refresh_token: getRefreshToken() }),
      });
    } catch {
      // ignore if token already expired
    }
    setToken(null);
    setRefreshToken(null);
    setAuthEvent("none");
    setUser(null);
  }

  async function deleteAccount() {
    if (user) localStorage.removeItem(tourStorageKey(user.id));
    await api("/api/auth/me", { method: "DELETE" });
    setToken(null);
    setRefreshToken(null);
    setAuthEvent("none");
    setUser(null);
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        authEvent,
        consumeAuthEvent: () => setAuthEvent("none"),
        login,
        demoLogin,
        register,
        completeOAuthLogin,
        logout,
        deleteAccount,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
