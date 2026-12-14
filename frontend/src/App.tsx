
import {
  BrowserRouter,
  Routes,
  Route,
  Navigate,
} from "react-router-dom";

import Login from "./pages/auth/Login";
import Register from "./pages/auth/Register";

import CandidateDashboard from "./pages/candidate/CandidateDashboard";
import RecruiterDashboard from "./pages/recruiter/RecruiterDashboard";
import AdminDashboard from "./pages/admin/AdminDashboard";

import UserManagement from "./pages/admin/UserManagement";
import RecruiterOverview from "./pages/admin/RecruiterOverview";
import PlatformActivity from "./pages/admin/PlatformActivity";
import PlatformAnalytics from "./pages/admin/PlatformAnalytics";

import ProtectedRoute from "./components/ProtectedRoute";
import PublicRoute from "./components/PublicRoute";

import MyResume from "./pages/candidate/MyResume";
import MyProfile from "./pages/shared/MyProfile";
import ForgotPassword from "./pages/auth/ForgotPassword";
import ResetPassword from "./pages/auth/ResetPassword";
import Settings from "./pages/shared/Settings";

// Interview Pages
import InterviewSetup from "./pages/candidate/InterviewSetup";
import InterviewRoom from "./pages/candidate/InterviewRoom";
import InterviewResult from "./pages/candidate/InterviewResult";
import InterviewHistory from "./pages/candidate/InterviewHistory";
import SkillAssessment from "./pages/candidate/SkillAssessment";

import PostJob from "./pages/recruiter/PostJob";
import RecruiterInterviewReport from "./pages/recruiter/RecruiterInterviewReport";
import RecruiterCandidates from "./pages/recruiter/RecruiterCandidates";
import RecruiterJobs from "./pages/recruiter/RecruiterJobs";
import CandidateApplications from "./pages/candidate/CandidateApplications";
import RecruiterApplications from "./pages/recruiter/RecruiterApplications";

function App() {
  return (
    <BrowserRouter>
      <Routes>

        {/* Public Routes */}
        <Route
          path="/login"
          element={
            <PublicRoute>
              <Login />
            </PublicRoute>
          }
        />

        <Route
          path="/register"
          element={
            <PublicRoute>
              <Register />
            </PublicRoute>
          }
        />

        {/* Forgot and Reset Password */}
        <Route
          path="/forgot-password"
          element={<ForgotPassword />}
        />

        <Route
          path="/reset-password"
          element={<ResetPassword />}
        />

        <Route
          path="/"
          element={<Navigate to="/login" replace />}
        />

        {/* Candidate Dashboard */}
        <Route
          path="/candidate/dashboard"
          element={
            <ProtectedRoute allowedRoles={["candidate"]}>
              <CandidateDashboard />
            </ProtectedRoute>
          }
        />

        {/* Candidate Resume */}
        <Route
          path="/candidate/resume"
          element={
            <ProtectedRoute allowedRoles={["candidate"]}>
              <MyResume />
            </ProtectedRoute>
          }
        />

        {/* AI Interview Setup */}
        <Route
          path="/candidate/interview"
          element={
            <ProtectedRoute allowedRoles={["candidate"]}>
              <InterviewSetup />
            </ProtectedRoute>
          }
        />

        {/* AI Interview Room */}
        <Route
          path="/candidate/interview/room"
          element={
            <ProtectedRoute allowedRoles={["candidate"]}>
              <InterviewRoom />
            </ProtectedRoute>
          }
        />

        {/* AI Interview Result */}
        <Route
          path="/candidate/interview/result"
          element={
            <ProtectedRoute allowedRoles={["candidate"]}>
              <InterviewResult />
            </ProtectedRoute>
          }
        />

        {/* Candidate Interview History */}
        <Route
          path="/candidate/interview/history"
          element={
            <ProtectedRoute allowedRoles={["candidate"]}>
              <InterviewHistory />
            </ProtectedRoute>
          }
        />

        {/* Candidate Skill Assessment */}
        <Route
          path="/candidate/skill-assessment"
          element={
            <ProtectedRoute allowedRoles={["candidate"]}>
              <SkillAssessment />
            </ProtectedRoute>
          }
        />

        {/* Candidate Applications */}
        <Route
          path="/candidate/applications"
          element={
            <ProtectedRoute allowedRoles={["candidate"]}>
              <CandidateApplications />
            </ProtectedRoute>
          }
        />

        {/* Recruiter Applications */}
        <Route
          path="/recruiter/applications"
          element={
            <ProtectedRoute allowedRoles={["recruiter"]}>
              <RecruiterApplications />
            </ProtectedRoute>
          }
        />

        {/* Recruiter Dashboard */}
        <Route
          path="/recruiter/dashboard"
          element={
            <ProtectedRoute allowedRoles={["recruiter"]}>
              <RecruiterDashboard />
            </ProtectedRoute>
          }
        />

        {/* Recruiter Interview Report */}
        <Route
          path="/recruiter/interview-report/:sessionId"
          element={
            <ProtectedRoute allowedRoles={["recruiter"]}>
              <RecruiterInterviewReport />
            </ProtectedRoute>
          }
        />

        {/* Recruiter Candidates */}
        <Route
          path="/recruiter/candidates"
          element={
            <ProtectedRoute allowedRoles={["recruiter"]}>
              <RecruiterCandidates />
            </ProtectedRoute>
          }
        />

        {/* Recruiter - Post Job */}
        <Route
          path="/recruiter/jobs/post"
          element={
            <ProtectedRoute allowedRoles={["recruiter"]}>
              <PostJob />
            </ProtectedRoute>
          }
        />

        {/* Recruiter - My Jobs */}
        <Route
          path="/recruiter/jobs"
          element={
            <ProtectedRoute allowedRoles={["recruiter"]}>
              <RecruiterJobs />
            </ProtectedRoute>
          }
        />

        {/* Admin Dashboard */}
        <Route
          path="/admin/dashboard"
          element={
            <ProtectedRoute allowedRoles={["admin"]}>
              <AdminDashboard />
            </ProtectedRoute>
          }
        />

        {/* Admin User Management */}
        <Route
          path="/admin/users"
          element={
            <ProtectedRoute allowedRoles={["admin"]}>
              <UserManagement />
            </ProtectedRoute>
          }
        />

        {/* Admin Recruiter Overview */}
        <Route
          path="/admin/recruiters"
          element={
            <ProtectedRoute allowedRoles={["admin"]}>
              <RecruiterOverview />
            </ProtectedRoute>
          }
        />

        {/* Admin Platform Activity */}
        <Route
          path="/admin/activity"
          element={
            <ProtectedRoute allowedRoles={["admin"]}>
              <PlatformActivity />
            </ProtectedRoute>
          }
        />

        {/* Admin Platform Analytics */}
        <Route
          path="/admin/analytics"
          element={
            <ProtectedRoute allowedRoles={["admin"]}>
              <PlatformAnalytics />
            </ProtectedRoute>
          }
        />

        {/* Common Profile */}
        <Route
          path="/profile"
          element={
            <ProtectedRoute
              allowedRoles={["candidate", "recruiter", "admin"]}
            >
              <MyProfile />
            </ProtectedRoute>
          }
        />

        {/* Common Settings */}
        <Route
          path="/settings"
          element={
            <ProtectedRoute
              allowedRoles={["candidate", "recruiter", "admin"]}
            >
              <Settings />
            </ProtectedRoute>
          }
        />

        {/* Invalid Route */}
        <Route
          path="*"
          element={<Navigate to="/login" replace />}
        />

      </Routes>
    </BrowserRouter>
  );
}

export default App;
