import { lazy, Suspense, useEffect } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { MotionConfig } from 'framer-motion';
import { AuthProvider } from './context/AuthContext';
import ProtectedRoute from './components/ProtectedRoute';
import AuthLayout from './components/AuthLayout';
import { Loading } from './components/ui';
import { AuthCallback, AuthPage, ForgotPassword, ResetPassword } from './pages/AuthPages';

const AppLayout = lazy(() => import('./components/AppLayout'));
const Dashboard = lazy(() => import('./pages/Dashboard'));
const Reports = lazy(() => import('./pages/Reports'));
const ReportDetail = lazy(() => import('./pages/Reports').then(m => ({ default: m.ReportDetail })));
const Evaluator = lazy(() => import('./pages/Evaluator'));
const Admin = lazy(() => import('./pages/Admin'));
const Notifications = lazy(() => import('./pages/Notifications'));
const InterviewSetup = lazy(() => import('./pages/Interviews').then(m => ({ default: m.InterviewSetup })));
const InterviewHistory = lazy(() => import('./pages/Interviews').then(m => ({ default: m.InterviewHistory })));
const InterviewRoom = lazy(() => import('./pages/Interviews').then(m => ({ default: m.InterviewRoom })));
const Resume = lazy(() => import('./pages/Resume'));
const Profile = lazy(() => import('./pages/Profile'));
const Settings = lazy(() => import('./pages/Settings'));
const Legal = lazy(() => import('./pages/Legal'));

function RouteEffects() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
    const label = pathname.split('/').filter(Boolean).pop()?.replaceAll('-', ' ') || 'Create account';
    document.title = `${label.charAt(0).toUpperCase() + label.slice(1)} | SmartHire AI`;
  }, [pathname]);
  return null;
}

export default function App() {
  return (
    <BrowserRouter>
      <MotionConfig reducedMotion="user">
        <AuthProvider>
          <RouteEffects />
          <Suspense fallback={<Loading />}>
            <Routes>
              <Route path="/" element={<Navigate to="/login" replace />} />
              <Route element={<AuthLayout />}>
                <Route path="/register" element={<AuthPage mode="register" />} />
                <Route path="/login" element={<AuthPage mode="login" />} />
              </Route>
              <Route path="/forgot-password" element={<ForgotPassword />} />
              <Route path="/reset-password" element={<ResetPassword />} />
              <Route path="/auth/callback" element={<AuthCallback />} />
              <Route path="/terms" element={<Legal />} />
              <Route path="/privacy" element={<Legal privacy />} />
              <Route element={<ProtectedRoute />}>
                <Route element={<AppLayout />}>
                  <Route path="/dashboard" element={<Dashboard />} />
                  <Route path="/interview" element={<InterviewSetup />} />
                  <Route path="/interviews" element={<InterviewHistory />} />
                  <Route path="/interviews/:id" element={<InterviewRoom />} />
                  <Route path="/resume" element={<Resume />} />
                  <Route path="/profile" element={<Profile />} />
                  <Route path="/settings" element={<Settings />} />
                  <Route path="/analytics" element={<Reports analytics />} />
                  <Route path="/reports" element={<Reports />} />
                  <Route path="/reports/:id" element={<ReportDetail />} />
                  <Route path="/evaluator" element={<Evaluator />} />
                  <Route path="/admin" element={<Admin />} />
                  <Route path="/notifications" element={<Notifications />} />
                </Route>
              </Route>
              <Route path="*" element={
                <main className="not-found">
                  <h1>This page took a different path.</h1>
                  <p>Let’s get you back to your next chapter.</p>
                  <a className="button" href="/dashboard">Back to your workspace</a>
                </main>
              } />
            </Routes>
          </Suspense>
        </AuthProvider>
      </MotionConfig>
    </BrowserRouter>
  );
}
