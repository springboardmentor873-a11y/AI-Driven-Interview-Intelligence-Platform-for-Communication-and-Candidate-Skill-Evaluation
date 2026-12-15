import React from "react";
import { BrowserRouter, Link, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./lib/auth";
import { User } from "./lib/api";
import BrandLogo from "./components/BrandLogo";
import Layout from "./components/Layout";
import LandingPage from "./pages/LandingPage";
import LoginPage from "./pages/LoginPage";
import ForgotPasswordPage from "./pages/ForgotPasswordPage";
import ResetPasswordPage from "./pages/ResetPasswordPage";
import VerifyEmailPage from "./pages/VerifyEmailPage";
import DashboardPage from "./pages/DashboardPage";
import ResumesPage from "./pages/ResumesPage";
import InterviewRoomPage from "./pages/InterviewRoomPage";
import ResultsPage from "./pages/ResultsPage";
import RecruiterPage from "./pages/RecruiterPage";
import AdminPage from "./pages/AdminPage";

function Protected({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen bg-[#FFFDF5] flex flex-col items-center justify-center gap-3 text-[#172033]/70 text-sm">
        <BrandLogo variant="symbol" size="lg" />
        <span>Loading SmartHire AI...</span>
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

function RootEntry() {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen bg-[#FFFDF5] flex flex-col items-center justify-center gap-3 text-[#172033]/70 text-sm">
        <BrandLogo variant="symbol" size="lg" />
        <span>Loading SmartHire AI...</span>
      </div>
    );
  }
  if (!user) return <LandingPage />;
  return <Layout />;
}

function roleHome(role?: User["role"]) {
  if (role === "recruiter") return "/recruiter";
  if (role === "admin") return "/admin";
  return "/";
}

function RequireRole({
  roles,
  children,
}: {
  roles: Array<User["role"]>;
  children: React.ReactNode;
}) {
  const { user } = useAuth();
  if (!user) return <Navigate to="/login" replace />;
  if (!roles.includes(user.role)) {
    return <Navigate to={roleHome(user.role)} replace />;
  }
  return <>{children}</>;
}

function HomeRedirect() {
  const { user } = useAuth();
  if (user?.role === "recruiter") return <Navigate to="/recruiter" replace />;
  if (user?.role === "admin") return <Navigate to="/admin" replace />;
  return <DashboardPage />;
}

function NotFoundPage() {
  return (
    <div className="min-h-screen bg-[#FFFDF5] flex flex-col items-center justify-center px-4 text-center space-y-5">
      <BrandLogo variant="full" theme="light" size="lg" />
      <div className="space-y-1.5">
        <h1 className="text-2xl font-bold text-[#172033]">Page Not Found</h1>
        <p className="text-sm text-[#172033]/70">
          The page you requested does not exist or you do not have access.
        </p>
      </div>
      <Link
        to="/"
        className="px-4 py-2 rounded-xl bg-[#3454D1] hover:bg-[#2742B0] text-white text-sm font-semibold"
      >
        Return to SmartHire AI
      </Link>
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />
          <Route path="/reset-password" element={<ResetPasswordPage />} />
          <Route path="/verify-email" element={<VerifyEmailPage />} />
          <Route path="/" element={<RootEntry />}>
            <Route index element={<HomeRedirect />} />
            <Route
              path="resumes"
              element={
                <Protected>
                  <RequireRole roles={["candidate"]}>
                    <ResumesPage />
                  </RequireRole>
                </Protected>
              }
            />
            <Route
              path="interview"
              element={
                <Protected>
                  <RequireRole roles={["candidate"]}>
                    <InterviewRoomPage />
                  </RequireRole>
                </Protected>
              }
            />
            <Route
              path="results"
              element={
                <Protected>
                  <RequireRole roles={["candidate"]}>
                    <ResultsPage />
                  </RequireRole>
                </Protected>
              }
            />
            <Route
              path="recruiter"
              element={
                <Protected>
                  <RequireRole roles={["recruiter", "admin"]}>
                    <RecruiterPage />
                  </RequireRole>
                </Protected>
              }
            />
            <Route
              path="admin"
              element={
                <Protected>
                  <RequireRole roles={["admin"]}>
                    <AdminPage />
                  </RequireRole>
                </Protected>
              }
            />
          </Route>
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
