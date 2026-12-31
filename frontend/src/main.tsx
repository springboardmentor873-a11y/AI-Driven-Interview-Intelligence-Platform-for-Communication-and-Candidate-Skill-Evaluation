
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  Routes,
  Route,
  Navigate,
} from "react-router-dom";

import App from "./App";
import "./index.css";

import { AuthProvider, useAuth } from "./context/AuthContext";
import ProtectedRoute from "./components/ProtectedRoute";

import JobSeekerDashboard from "./pages/JobSeekerDashboard";
import RecruiterDashboard from "./pages/RecruiterDashboard";
import AdminDashboard from "./pages/AdminDashboard";
import FaceLandmarkTest from "./pages/FaceLandmarkTest";

import InterviewDashboard from "./pages/InterviewDashboard";
import InterviewSetup from "./pages/InterviewSetup";
import InterviewRoom from "./pages/InterviewRoom";
import InterviewHistory from "./pages/InterviewHistory";
import LandingPage from "./pages/LandingPage";
import AdminLogin from "./pages/AdminLogin";
import RecruiterInterviewsRoom from "./pages/RecruiterInterviewsRoom";

const DashboardRedirect = () => {
  const { user, loading, isAuthenticated } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen bg-[#080d1a] text-white flex items-center justify-center">
        Loading SmartHire AI...
      </div>
    );
  }

  if (!isAuthenticated || !user) {
    return <Navigate to="/" replace />;
  }

  if (user.role === "job_seeker") {
    return <Navigate to="/job-seeker" replace />;
  }

  if (user.role === "recruiter") {
    return <Navigate to="/recruiter" replace />;
  }

  if (user.role === "admin") {
  return <Navigate to="/admin" replace />;
}

return <Navigate to="/" replace />;
};

const AppRoutes = () => {
  return (
    <Routes>
     <Route path="/" element={<LandingPage />} />
     <Route path="/auth" element={<App />} />
     <Route path="/admin-login" element={<AdminLogin />} />
      {/* Candidate-only routes */}
      <Route
        element={
          <ProtectedRoute allowedRoles={["job_seeker"]} />
        }
      >
        <Route path="/job-seeker" element={<JobSeekerDashboard />} />
        <Route
  path="/recruiter-interviews"
  element={<RecruiterInterviewsRoom />}
/>
        <Route path="/interviews" element={<InterviewDashboard />} />
        <Route path="/interviews/setup" element={<InterviewSetup />} />
        <Route path="/interviews/room/preview" element={<InterviewRoom />} />
        <Route path="/interviews/room/:sessionId" element={<InterviewRoom />} />
        <Route path="/interviews/history" element={<InterviewHistory />} />

      </Route>

      {/* Recruiter-only routes */}
      <Route
        element={
          <ProtectedRoute allowedRoles={["recruiter"]} />
        }
      >
        <Route path="/recruiter" element={<RecruiterDashboard />} />
      </Route>

      {/* Admin-only routes */}
<Route
  element={
    <ProtectedRoute allowedRoles={["admin"]} />
  }
>
  <Route path="/admin" element={<AdminDashboard />} />
</Route>

      {/* Dashboard redirect */}
      <Route path="/dashboard" element={<DashboardRedirect />} />

      {/* Existing face landmark test route */}
      <Route path="/face-landmark-test" element={<FaceLandmarkTest />} />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
};

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>
);
