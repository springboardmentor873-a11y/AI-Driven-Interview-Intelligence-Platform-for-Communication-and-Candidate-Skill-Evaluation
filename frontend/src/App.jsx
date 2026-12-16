import { Suspense, lazy } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { homeFor, useAuth } from './auth'
import Layout from './components/Layout'
import { SkeletonPage } from './components/ui'
import { Login, Register } from './pages/Auth'

// Each area loads on first visit, so sign-in never downloads the interview room or the recruiter console.
const named = (loader, name) => lazy(() => loader().then((m) => ({ default: m[name] })))
const loadAdmin = () => import('./pages/Admin')
const loadRecruiter = () => import('./pages/Recruiter')
const loadReport = () => import('./pages/Report')
const loadLegal = () => import('./pages/Legal')
const loadPassword = () => import('./pages/Password')

const Account = lazy(() => import('./pages/Account'))
const AdminActivity = named(loadAdmin, 'AdminActivity')
const AdminOverview = named(loadAdmin, 'AdminOverview')
const AdminSettings = named(loadAdmin, 'AdminSettings')
const AdminUsers = named(loadAdmin, 'AdminUsers')
const Dashboard = lazy(() => import('./pages/Dashboard'))
const History = lazy(() => import('./pages/History'))
const InterviewRoom = lazy(() => import('./pages/InterviewRoom'))
const Privacy = named(loadLegal, 'Privacy')
const Terms = named(loadLegal, 'Terms')
const ForgotPassword = named(loadPassword, 'ForgotPassword')
const ResetPassword = named(loadPassword, 'ResetPassword')
const NewInterview = lazy(() => import('./pages/NewInterview'))
const Calibration = lazy(() => import('./pages/Calibration'))
const QuestionBank = lazy(() => import('./pages/QuestionBank'))
const CandidateDetail = named(loadRecruiter, 'CandidateDetail')
const Candidates = named(loadRecruiter, 'Candidates')
const Compare = named(loadRecruiter, 'Compare')
const LiveMonitor = named(loadRecruiter, 'LiveMonitor')
const Sessions = named(loadRecruiter, 'Sessions')
const Templates = named(loadRecruiter, 'Templates')
const Report = lazy(loadReport)
const SharedReport = named(loadReport, 'SharedReport')
const Review = lazy(() => import('./pages/Review'))
const Verify = lazy(() => import('./pages/Verify'))
const Resumes = lazy(() => import('./pages/Resumes'))

const Fallback = () => <div className="mx-auto max-w-6xl px-4 py-10"><SkeletonPage /></div>

function Protected({ roles, children }) {
  const { user, loading } = useAuth()
  if (loading) return <div className="mx-auto max-w-6xl px-4 py-10"><SkeletonPage /></div>
  if (!user) return <Navigate to="/login" replace />
  if (roles && !roles.includes(user.role)) return <Navigate to={homeFor(user.role)} replace />
  return children
}

export default function App() {
  const { user } = useAuth()
  const staff = ['recruiter', 'admin']
  return (
    <Suspense fallback={<Fallback />}>
    <Routes>
      <Route path="/login" element={user ? <Navigate to={homeFor(user.role)} /> : <Login />} />
      <Route path="/register" element={user ? <Navigate to={homeFor(user.role)} /> : <Register />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />
      <Route path="/reset-password" element={<ResetPassword />} />
      <Route path="/privacy" element={<Privacy />} />
      <Route path="/terms" element={<Terms />} />
      <Route path="/share/:token" element={<SharedReport />} />
      <Route path="/verify" element={<Verify />} />
      <Route path="/verify/:code" element={<Verify />} />
      <Route path="/interview/:id" element={<Protected roles={['candidate']}><InterviewRoom /></Protected>} />
      <Route element={<Protected><Layout /></Protected>}>
        <Route index element={<Navigate to={user ? homeFor(user.role) : '/login'} replace />} />
        <Route path="/dashboard" element={<Protected roles={['candidate']}><Dashboard /></Protected>} />
        <Route path="/interviews/new" element={<Protected roles={['candidate']}><NewInterview /></Protected>} />
        <Route path="/history" element={<Protected roles={['candidate']}><History /></Protected>} />
        <Route path="/resumes" element={<Protected roles={['candidate']}><Resumes /></Protected>} />
        <Route path="/interviews/:id/report" element={<Report />} />
        <Route path="/account" element={<Account />} />
        <Route path="/recruiter" element={<Protected roles={staff}><Candidates /></Protected>} />
        <Route path="/recruiter/candidates/:id" element={<Protected roles={staff}><CandidateDetail /></Protected>} />
        <Route path="/recruiter/compare" element={<Protected roles={staff}><Compare /></Protected>} />
        <Route path="/recruiter/templates" element={<Protected roles={staff}><Templates /></Protected>} />
        <Route path="/recruiter/sessions" element={<Protected roles={staff}><Sessions /></Protected>} />
        <Route path="/recruiter/live" element={<Protected roles={staff}><LiveMonitor /></Protected>} />
        <Route path="/recruiter/calibration" element={<Protected roles={staff}><Calibration /></Protected>} />
        <Route path="/recruiter/question-bank" element={<Protected roles={staff}><QuestionBank /></Protected>} />
        <Route path="/recruiter/review" element={<Protected roles={staff}><Review /></Protected>} />
        <Route path="/admin" element={<Protected roles={['admin']}><AdminOverview /></Protected>} />
        <Route path="/admin/users" element={<Protected roles={['admin']}><AdminUsers /></Protected>} />
        <Route path="/admin/settings" element={<Protected roles={['admin']}><AdminSettings /></Protected>} />
        <Route path="/admin/activity" element={<Protected roles={['admin']}><AdminActivity /></Protected>} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
    </Suspense>
  )
}
