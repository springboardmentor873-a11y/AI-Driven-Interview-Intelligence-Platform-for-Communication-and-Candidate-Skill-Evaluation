import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { GoogleOAuthProvider } from "@react-oauth/google";
import { AuthProvider } from "./context/AuthContext";
import ProtectedRoute from "./components/ProtectedRoute";
import Resumes from "./pages/Resumes";
import Login from "./pages/Login";
import Register from "./pages/Register";
import Dashboard from "./pages/Dashboard";
import AdminAnalytics from "./pages/AdminAnalytics";
import AdminUsers from "./pages/AdminUsers";
import Templates from "./pages/Templates";
import InterviewSetup from "./pages/InterviewSetup";
import InterviewRoom from "./pages/InterviewRoom";
import Analytics from "./pages/Analytics";
import History from "./pages/History";
import NotificationSettings from "./pages/NotificationSettings";
import Notifications from "./pages/Notifications";
import Unsubscribe from "./pages/Unsubscribe";
import CandidateReport from "./pages/CandidateReport";
import RecruiterAnalytics from "./pages/RecruiterAnalytics";

export default function App() {
  return (
    <GoogleOAuthProvider clientId={import.meta.env.VITE_GOOGLE_CLIENT_ID}>
      <BrowserRouter>
        <AuthProvider>
          <Routes>
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />
            <Route path="/unsubscribe" element={<Unsubscribe />} />

            <Route element={<ProtectedRoute />}>
              <Route path="/dashboard" element={<Dashboard />} />
              <Route path="/notifications" element={<Notifications />} />
              <Route path="/notifications/settings" element={<NotificationSettings />} />
            </Route>
               <Route element={<ProtectedRoute roles={["candidate"]} />}>
              <Route path="/resumes" element={<Resumes />} />
              <Route path="/interview" element={<InterviewSetup />} />
              <Route path="/interview/:id" element={<InterviewRoom />} />
              <Route path="/analytics" element={<Analytics />} />
              <Route path="/history" element={<History />} />
            </Route>
            <Route element={<ProtectedRoute roles={["recruiter"]} />}>
              <Route path="/templates" element={<Templates />} />
              <Route path="/recruiter/analytics" element={<RecruiterAnalytics />} />
              <Route path="/recruiter/candidates/:id" element={<CandidateReport />} />
            </Route>
            <Route element={<ProtectedRoute roles={["admin"]} />}>
              <Route path="/admin/users" element={<AdminUsers />} />
              <Route path="/admin/analytics" element={<AdminAnalytics />} />
            </Route>

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </AuthProvider>
      </BrowserRouter>
    </GoogleOAuthProvider>
  );
}