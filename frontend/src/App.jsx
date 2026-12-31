import { lazy, Suspense } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { MotionConfig } from 'framer-motion';
import { ToastProvider } from './components/ToastProvider';
import { ProductTourProvider } from './components/ProductTour';
import { ConfirmProvider } from './components/ConfirmProvider';
import { WorkspaceSkeleton } from './components/LuminousUI';
import Login from './pages/Login';
import Register from './pages/Register';
import Dashboard from './pages/Dashboard';

// Route-level code splitting for fast initial bundle loads
const ResumeUpload = lazy(() => import('./pages/ResumeUpload'));
const InterviewSetup = lazy(() => import('./pages/InterviewSetup'));
const InterviewRoom = lazy(() => import('./pages/InterviewRoom'));
const InterviewReport = lazy(() => import('./pages/InterviewReport'));
const Profile = lazy(() => import('./pages/Profile'));
const Analytics = lazy(() => import('./pages/Analytics'));
const RecruiterTemplates = lazy(() => import('./pages/RecruiterTemplates'));

function ProtectedRoute({ children }) {
  const token = localStorage.getItem('access');
  if (!token) {
    return <Navigate to="/login" replace />;
  }
  return children;
}

export default function App() {
  return (
    <MotionConfig reducedMotion="user">
      <ToastProvider>
        <ConfirmProvider>
          <ProductTourProvider>
            <BrowserRouter>
              <Suspense fallback={<WorkspaceSkeleton />}>
                <Routes>
                  <Route path="/" element={<Login />} />
                  <Route path="/login" element={<Login />} />
                  <Route path="/register" element={<Register />} />
                  <Route
                    path="/dashboard"
                    element={
                      <ProtectedRoute>
                        <Dashboard />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="/resumes"
                    element={
                      <ProtectedRoute>
                        <ResumeUpload />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="/interview/setup"
                    element={
                      <ProtectedRoute>
                        <InterviewSetup />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="/interview/room/:id"
                    element={
                      <ProtectedRoute>
                        <InterviewRoom />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="/interview/report/:id"
                    element={
                      <ProtectedRoute>
                        <InterviewReport />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="/profile"
                    element={
                      <ProtectedRoute>
                        <Profile />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="/analytics"
                    element={
                      <ProtectedRoute>
                        <Analytics />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="/recruiter/templates"
                    element={
                      <ProtectedRoute>
                        <RecruiterTemplates />
                      </ProtectedRoute>
                    }
                  />
                  <Route path="*" element={<Navigate to="/login" replace />} />
                </Routes>
              </Suspense>
            </BrowserRouter>
          </ProductTourProvider>
        </ConfirmProvider>
      </ToastProvider>
    </MotionConfig>
  );
}
