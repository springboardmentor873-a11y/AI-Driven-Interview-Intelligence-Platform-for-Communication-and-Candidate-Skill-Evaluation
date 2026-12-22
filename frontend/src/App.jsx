
import { useEffect, useRef, useState } from 'react'
import {
  FaceLandmarker,
  FilesetResolver,
} from '@mediapipe/tasks-vision'
import './App.css'
import Auth from './Auth'
import { getCurrentUser, logoutUser } from './services/auth'

// ==========================================
// ROLE-BASED NAVIGATION
// ==========================================

const navigationByRole = {
  candidate: [
    {
      title: 'WORKSPACE',
      items: [
        { id: 'dashboard', icon: '▦', label: 'Dashboard' },
        { id: 'resume', icon: '▤', label: 'Resume Manager' },
        { id: 'interview', icon: '◉', label: 'AI Interview' },
        { id: 'history', icon: '◷', label: 'Interview History' },
      ],
    },
    {
      title: 'ANALYTICS',
      items: [
        { id: 'performance', icon: '▥', label: 'Performance' },
        { id: 'profile', icon: '♙', label: 'My Profile' },
      ],
    },
  ],

  recruiter: [
    {
      title: 'RECRUITER WORKSPACE',
      items: [
        { id: 'dashboard', icon: '▦', label: 'Dashboard' },
        { id: 'candidates', icon: '♙', label: 'Candidate Management' },
        { id: 'templates', icon: '▤', label: 'Interview Templates' },
        { id: 'sessions', icon: '◉', label: 'Interview Sessions' },
      ],
    },
    {
      title: 'INSIGHTS',
      items: [
        { id: 'reports', icon: '▥', label: 'Reports & Analytics' },
        { id: 'profile', icon: '♙', label: 'My Profile' },
      ],
    },
  ],

  admin: [
    {
      title: 'ADMINISTRATION',
      items: [
        { id: 'dashboard', icon: '▦', label: 'Admin Dashboard' },
        { id: 'users', icon: '♙', label: 'User Management' },
        { id: 'approvals', icon: '✓', label: 'Recruiter Approvals' },
      ],
    },
    {
      title: 'SYSTEM',
      items: [
        { id: 'activity', icon: '◷', label: 'System Activity' },
        { id: 'ai-settings', icon: '⚙', label: 'AI Settings' },
        { id: 'profile', icon: '♙', label: 'My Profile' },
      ],
    },
  ],
}

// ==========================================
// SHARED DATA
// ==========================================

const scores = [
  { label: 'Technical Skills', value: 86, color: '#9275ff' },
  { label: 'Communication', value: 78, color: '#4ba9f5' },
  { label: 'Confidence', value: 82, color: '#35c9a1' },
  { label: 'Professionalism', value: 91, color: '#f1ad59' },
]

const API_BASE = 'http://127.0.0.1:8000'

function getAuthHeaders() {
  const token = localStorage.getItem('smarthire_token')

  return {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  }
}

// ==========================================
// MAIN APPLICATION
// ==========================================

function App() {
  const [activePage, setActivePage] = useState('dashboard')
  const [sidebarOpen, setSidebarOpen] = useState(false)

  const [user, setUser] = useState(null)
  const [authLoading, setAuthLoading] = useState(true)

  // Check existing login session
  useEffect(() => {
    async function checkAuthentication() {
      const token = localStorage.getItem('smarthire_token')

      if (!token) {
        setAuthLoading(false)
        return
      }

      try {
        const currentUser = await getCurrentUser()
        setUser(currentUser)
      } catch (error) {
        console.error('Authentication check failed:', error)
        logoutUser()
        setUser(null)
      } finally {
        setAuthLoading(false)
      }
    }

    checkAuthentication()
  }, [])

  // Successful login
  async function handleLogin() {
    const currentUser = await getCurrentUser()
    setUser(currentUser)
    setActivePage('dashboard')
  }

  // Logout
  function handleLogout() {
    logoutUser()
    setUser(null)
    setActivePage('dashboard')
    setSidebarOpen(false)
  }

  // Loading screen
  if (authLoading) {
    return (
      <div className="auth-screen">
        <div className="brand-mark">S</div>
        <h2>SmartHire AI</h2>
        <p>Checking your account...</p>
      </div>
    )
  }

  // Login screen
  if (!user) {
    return <Auth onLogin={handleLogin} />
  }

  // Select navigation according to authenticated role
  const navigation =
    navigationByRole[user.role] || navigationByRole.candidate

  const allItems = navigation.flatMap((group) => group.items)
  const activeItem = allItems.find((item) => item.id === activePage)

  const pageTitle = activeItem?.label || 'Dashboard'

  const workspaceName =
    user.role === 'admin'
      ? 'Admin Space'
      : user.role === 'recruiter'
        ? 'Recruiter Space'
        : 'Candidate Space'

  const workspaceDescription =
    user.role === 'admin'
      ? 'Platform administration'
      : user.role === 'recruiter'
        ? 'Recruitment workspace'
        : 'Personal workspace'

  // ==========================================
  // PAGE ROUTING
  // ==========================================

  function renderPage() {
    if (activePage === 'profile') {
      return <ProfilePage user={user} onLogout={handleLogout} />
    }

    if (user.role === 'candidate') {
      switch (activePage) {
        case 'resume':
          return <CandidateResumePage />

        case 'interview':
          return <CandidateInterviewPage />

        case 'history':
          return <CandidateHistoryPage />

        case 'performance':
          return <CandidatePerformancePage />

        default:
          return (
            <CandidateDashboard
              user={user}
              setActivePage={setActivePage}
            />
          )
      }
    }

    if (user.role === 'recruiter') {
      switch (activePage) {
        case 'candidates':
          return <RecruiterCandidatesPage />

        case 'templates':
          return <RecruiterTemplatesPage />

        case 'sessions':
          return <RecruiterSessionsPage />

        case 'reports':
          return <RecruiterReportsPage />

        default:
          return (
            <RecruiterDashboard
              user={user}
              setActivePage={setActivePage}
            />
          )
      }
    }

    if (user.role === 'admin') {
      switch (activePage) {
        case 'users':
          return <AdminUsersPage />

        case 'approvals':
          return <RecruiterApprovalsPage />

        case 'activity':
          return <AdminActivityPage />

        case 'ai-settings':
          return <AdminAISettingsPage />

        default:
          return (
            <AdminDashboard
              user={user}
              setActivePage={setActivePage}
            />
          )
      }
    }

    return (
      <section className="content-card">
        <h2>Unknown account role</h2>
        <p>Please contact the administrator.</p>
      </section>
    )
  }

  // ==========================================
  // APPLICATION LAYOUT
  // ==========================================

  return (
    <div className="app-shell">
      {sidebarOpen && (
        <button
          className="mobile-overlay"
          aria-label="Close navigation"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <aside className={`sidebar ${sidebarOpen ? 'sidebar-open' : ''}`}>
        <div className="brand">
          <div className="brand-mark">S</div>

          <div>
            <h2>
              SmartHire<span> AI</span>
            </h2>
            <p>INTERVIEW INTELLIGENCE</p>
          </div>

          <button
            className="close-sidebar"
            onClick={() => setSidebarOpen(false)}
          >
            x
          </button>
        </div>

        <div className="workspace-label">WORKSPACE</div>

        <div className="workspace-select">
          <div className="workspace-avatar">
            {user.full_name?.charAt(0).toUpperCase() || 'U'}
          </div>

          <div>
            <strong>{workspaceName}</strong>
            <small>{workspaceDescription}</small>
          </div>

          <span>●</span>
        </div>

        <nav className="sidebar-nav">
          {navigation.map((group) => (
            <div className="nav-group" key={group.title}>
              <p className="nav-heading">{group.title}</p>

              {group.items.map((item) => (
                <button
                  key={item.id}
                  className={`nav-item ${
                    activePage === item.id ? 'active' : ''
                  }`}
                  onClick={() => {
                    setActivePage(item.id)
                    setSidebarOpen(false)
                  }}
                >
                  <span className="nav-icon">{item.icon}</span>
                  {item.label}

                  {item.id === 'interview' && (
                    <span className="new-tag">AI</span>
                  )}
                </button>
              ))}
            </div>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="help-card">
            <div className="help-icon">❓</div>
            <strong>Need assistance?</strong>
            <p>
              {user.role === 'admin'
                ? 'Manage your platform and monitor system activity.'
                : user.role === 'recruiter'
                  ? 'Manage candidates and organize interviews.'
                  : 'Explore tips to improve your interview performance.'}
            </p>

            <button
              onClick={() =>
                setActivePage(
                  user.role === 'admin'
                    ? 'activity'
                    : user.role === 'recruiter'
                      ? 'reports'
                      : 'performance'
                )
              }
            >
              Explore insights {'?'}
            </button>
          </div>

          <div className="user-mini">
            <div className="avatar">
              {user.full_name?.charAt(0).toUpperCase() || 'U'}
            </div>

            <div className="user-info">
              <strong>{user.full_name}</strong>
              <small>{user.role} account</small>
            </div>

            <button
              title="Profile"
              onClick={() => setActivePage('profile')}
            >
              ...
            </button>
          </div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <button
            className="menu-toggle"
            onClick={() => setSidebarOpen(true)}
          >
            *
          </button>

          <div className="breadcrumb">
            <span>Workspace</span>
            <span>/</span>
            <strong>{pageTitle}</strong>
          </div>

          <div className="topbar-right">
            <div className="system-status">
              <i /> System operational
            </div>

            <button className="icon-button" title="Notifications">
              *
            </button>

            <button
              className="avatar"
              title="Open profile"
              onClick={() => setActivePage('profile')}
            >
              {user.full_name?.charAt(0).toUpperCase() || 'U'}
            </button>
          </div>
        </header>

        <div className="page-content">
          {renderPage()}

          <footer className="footer">
            <span>(c) 2026 SmartHire AI</span>
            <span>
              Built for smarter interviews <b>✦</b>
            </span>
          </footer>
        </div>
      </main>
    </div>
  )
}

// ==========================================
// SHARED COMPONENTS
// ==========================================

function PageHeading({ title, description, children }) {
  return (
    <div className="section-heading">
      <div>
        <h2>{title}</h2>
        <p>{description}</p>
      </div>
      {children}
    </div>
  )
}

function StatCard({ icon, label, value, change, tone }) {
  return (
    <div className="stat-card">
      <div className={`stat-icon ${tone}`}>{icon}</div>
      <p>{label}</p>
      <strong>{value}</strong>
      <small>{change}</small>
    </div>
  )
}

function QuickAction({ icon, title, description, onClick }) {
  return (
    <button className="quick-action" onClick={onClick}>
      <span className="quick-icon">{icon}</span>
      <span className="quick-text">
        <strong>{title}</strong>
        <small>{description}</small>
      </span>
      <span className="quick-arrow">→</span>
    </button>
  )
}

function EmptyState({ icon = '*', title, description }) {
  return (
    <div className="empty-state">
      <span>{icon}</span>
      <h3>{title}</h3>
      <p>{description}</p>
    </div>
  )
}

function ProfilePage({ user, onLogout }) {
  return (
    <section className="content-card">
      <PageHeading
        title="My Profile"
        description="Your registered SmartHire AI account information."
      />

      <div className="profile-panel">
        <div className="avatar large">
          {user.full_name?.charAt(0).toUpperCase() || 'U'}
        </div>

        <div>
          <h3>{user.full_name}</h3>
          <p>{user.email}</p>
          <span className="status-pill">
            {user.role} Account
          </span>
        </div>
      </div>

      <div className="content-card">
        <h3>Account Details</h3>
        <p><strong>User ID:</strong> {user.id}</p>
        <p><strong>Full Name:</strong> {user.full_name}</p>
        <p><strong>Email:</strong> {user.email}</p>
        <p><strong>Role:</strong> {user.role}</p>
        <p>
          <strong>Account Status:</strong>{' '}
          {user.is_active ? 'Active' : 'Inactive'}
        </p>
      </div>

      <button className="secondary-btn" onClick={onLogout}>
        Log Out
      </button>
    </section>
  )
}

// ==========================================
// CANDIDATE DASHBOARD
// ==========================================

function CandidateDashboard({ user, setActivePage }) {
  const firstName =
    user?.full_name?.trim().split(/\s+/)[0] || 'Candidate'

  const [attempts, setAttempts] = useState([])
  const [resumes, setResumes] = useState([])
  const [reports, setReports] = useState([])
  const [loading, setLoading] = useState(true)
  const [dashboardError, setDashboardError] = useState('')

  useEffect(() => {
    let cancelled = false

    async function loadDashboard() {
      try {
        setLoading(true)
        setDashboardError('')

        const [attemptResponse, resumeResponse] = await Promise.all([
          fetch(`${API_BASE}/candidate/attempts`, {
            headers: getAuthHeaders(),
          }),
          fetch(`${API_BASE}/resumes/my-resumes`, {
            headers: getAuthHeaders(),
          }),
        ])

        const [attemptData, resumeData] = await Promise.all([
          attemptResponse.json().catch(() => []),
          resumeResponse.json().catch(() => []),
        ])

        if (!attemptResponse.ok) {
          throw new Error(
            attemptData.detail || 'Unable to load interview history.'
          )
        }

        if (!resumeResponse.ok) {
          throw new Error(
            resumeData.detail || 'Unable to load uploaded resumes.'
          )
        }

        const attemptList = Array.isArray(attemptData) ? attemptData : []
        const resumeList = Array.isArray(resumeData) ? resumeData : []

        const completedAttempts = attemptList.filter(
          (attempt) => attempt.status === 'completed'
        )

        const reportResults = await Promise.all(
          completedAttempts.map(async (attempt) => {
            try {
              const response = await fetch(
                `${API_BASE}/candidate/attempts/${attempt.attempt_id}/report`,
                { headers: getAuthHeaders() }
              )

              if (!response.ok) return null

              const report = await response.json()

              return {
                attempt,
                report,
              }
            } catch {
              return null
            }
          })
        )

        if (!cancelled) {
          setAttempts(attemptList)
          setResumes(resumeList)
          setReports(reportResults.filter(Boolean))
        }
      } catch (error) {
        if (!cancelled) {
          setDashboardError(
            error.message || 'Unable to load dashboard information.'
          )
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    loadDashboard()

    return () => {
      cancelled = true
    }
  }, [])

  const completedCount = attempts.filter(
    (attempt) => attempt.status === 'completed'
  ).length

  const averageScore = reports.length
    ? Math.round(
        reports.reduce(
          (total, item) =>
            total + (Number(item.report.percentage) || 0),
          0
        ) / reports.length
      )
    : null

  const answeredQuestions = attempts.reduce(
    (total, attempt) =>
      total + (Number(attempt.answered_count) || 0),
    0
  )

  const practiceMinutes = attempts.reduce((total, attempt) => {
    if (!attempt.started_at || !attempt.completed_at) return total

    const elapsed =
      (new Date(attempt.completed_at) - new Date(attempt.started_at)) /
      60000

    return total + (Number.isFinite(elapsed) ? Math.max(0, elapsed) : 0)
  }, 0)

  const recentActivities = [
    ...attempts.map((attempt) => ({
      id: `attempt-${attempt.attempt_id}`,
      title: attempt.title || 'Interview',
      description:
        attempt.status === 'completed'
          ? 'Interview completed'
          : `Interview ${attempt.status || 'in progress'}`,
      date: attempt.completed_at || attempt.created_at || attempt.started_at,
      type: 'interview',
    })),
    ...resumes.map((resume, index) => ({
      id: `resume-${resume.id ?? index}`,
      title: resume.filename || resume.file_name || 'Resume uploaded',
      description: 'Resume added to your profile',
      date: resume.uploaded_at || resume.created_at,
      type: 'resume',
    })),
  ]
    .sort((a, b) => {
      return new Date(b.date || 0) - new Date(a.date || 0)
    })
    .slice(0, 5)

  return (
    <>
      <section className="welcome-row">
        <div>
          <div className="eyebrow">
            <span /> YOUR INTERVIEW COMMAND CENTER
          </div>

          <h1>
            Welcome back, <span>{firstName}</span> !
          </h1>

          <p>
            Let's make your next interview your best one yet.
          </p>
        </div>

        <button
          className="primary-btn"
          onClick={() => setActivePage('interview')}
        >
          <span>▶</span> Start AI Interview
        </button>
      </section>

      <section className="hero-banner">
        <div className="hero-content">
          <span className="hero-tag">
            * AI-POWERED PREPARATION
          </span>

          <h2>
            Turn your potential
            <br />
            into <span>performance.</span>
          </h2>

          <p>
            Practice smarter, discover your strengths, and get ready
            to stand out in every interview.
          </p>

          <button onClick={() => setActivePage('interview')}>
            Explore AI Interview <span>?</span>
          </button>
        </div>

        <div className="hero-art">
          <div className="orbit orbit-one" />
          <div className="orbit orbit-two" />
          <div className="hero-core">AI</div>
          <div className="floating-chip chip-one">AI Analysis</div>
          <div className="floating-chip chip-two">Smart Feedback</div>
          <div className="floating-chip chip-three">Skill Growth</div>
        </div>
      </section>

      {dashboardError && (
        <div className="sample-note">
          {dashboardError}
        </div>
      )}

      <section className="stats-grid">
        <StatCard
          icon="✓"
          label="Interviews completed"
          value={loading ? '...' : String(completedCount)}
          change="Completed interview attempts"
          tone="purple"
        />

        <StatCard
          icon="▤"
          label="Resumes uploaded"
          value={loading ? '...' : String(resumes.length)}
          change="Your uploaded resumes"
          tone="blue"
        />

        <StatCard
          icon="◉"
          label="Average score"
          value={
            loading
              ? '...'
              : averageScore === null
                ? '-'
                : `${averageScore}%`
          }
          change={`${reports.length} assessment reports`}
          tone="orange"
        />

        <StatCard
          icon="◷"
          label="Practice time"
          value={loading ? '...' : `${Math.round(practiceMinutes)} min`}
          change="Based on recorded interview duration"
          tone="green"
        />
      </section>

      <section className="dashboard-grid">
        <div className="content-card performance-card">
          <PageHeading
            title="Performance overview"
            description="Your actual interview assessment metrics"
          >
            <button
              className="text-button"
              onClick={() => setActivePage('performance')}
            >
              View details ?
            </button>
          </PageHeading>

          <div className="performance-content">
            <div className="score-circle">
              <div className="score-inner">
                <strong>
                  {loading
                    ? '...'
                    : averageScore === null
                      ? '-'
                      : `${averageScore}%`}
                </strong>
                <span>
                  {averageScore === null ? 'NO SCORE' : 'AVERAGE'}
                </span>
              </div>
            </div>

            <div className="score-breakdown">
              {[
                {
                  label: 'Completed interviews',
                  value: completedCount,
                  color: '#9275ff',
                },
                {
                  label: 'Assessment reports',
                  value: reports.length,
                  color: '#4ba9f5',
                },
                {
                  label: 'Questions answered',
                  value: answeredQuestions,
                  color: '#35c9a1',
                },
                {
                  label: 'Average score',
                  value: averageScore === null ? '-' : `${averageScore}%`,
                  color: '#f1ad59',
                },
              ].map((item) => (
                <div className="score-item" key={item.label}>
                  <span style={{ background: item.color }} />
                  <p>{item.label}</p>
                  <strong>{loading ? '...' : item.value}</strong>
                </div>
              ))}
            </div>
          </div>

          <div className="sample-note">
            {loading
              ? 'Loading your assessment information...'
              : reports.length
                ? 'Metrics are calculated from your saved assessment reports.'
                : 'Complete an interview and generate an assessment report to see your score.'}
          </div>
        </div>

        <div className="content-card activity-card">
          <PageHeading
            title="Recent activity"
            description="Your latest workspace updates"
          />

          {loading ? (
            <div className="empty-activity">
              <span>◷</span>
              <h3>Loading activity...</h3>
            </div>
          ) : recentActivities.length === 0 ? (
            <div className="empty-activity">
              <span>◷</span>
              <h3>No recent activity</h3>
              <p>
                Your uploads and interview attempts will appear here.
              </p>
            </div>
          ) : (
            <div className="activity-list">
              {recentActivities.map((activity) => (
                <div className="activity-item" key={activity.id}>
                  <span>
                    {activity.type === 'resume' ? '▤' : '✓'}
                  </span>
                  <div>
                    <strong>{activity.title}</strong>
                    <p>{activity.description}</p>
                    <small>
                      {activity.date &&
                        !Number.isNaN(new Date(activity.date).getTime())
                        ? new Date(activity.date).toLocaleString()
                        : 'Date unavailable'}
                    </small>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      <section className="content-card quick-card">
        <PageHeading
          title="Jump back in"
          description="Continue building your interview readiness"
        />

        <div className="quick-grid">
          <QuickAction
            icon="↑"
            title="Upload resume"
            description="Add your latest CV"
            onClick={() => setActivePage('resume')}
          />

          <QuickAction
            icon="◉"
            title="Practice interview"
            description="Start an AI mock interview"
            onClick={() => setActivePage('interview')}
          />

          <QuickAction
            icon="▥"
            title="View performance"
            description="Explore your progress"
            onClick={() => setActivePage('performance')}
          />
        </div>
      </section>
    </>
  )
}


// ==========================================
// CANDIDATE PAGES
// ==========================================


function CandidateResumePage() {
  const [resumes, setResumes] = useState([])
  const [loading, setLoading] = useState(true)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [parsedResume, setParsedResume] = useState(null)
  const [parsingId, setParsingId] = useState(null)

  async function loadResumes() {
    try {
      setLoading(true)
      setError('')

      const response = await fetch(`${API_BASE}/resumes/my-resumes`, {
        headers: getAuthHeaders(),
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Unable to load resumes')
      }

      setResumes(Array.isArray(data) ? data : [])
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadResumes()
  }, [])

  async function handleUpload(event) {
    const file = event.target.files?.[0]
    event.target.value = ''

    if (!file) return

    setError('')
    setSuccess('')
    setParsedResume(null)

    if (
      file.type !== 'application/pdf' &&
      !file.name.toLowerCase().endsWith('.pdf')
    ) {
      setError('Please select a PDF file.')
      return
    }

    if (file.size > 5 * 1024 * 1024) {
      setError('File size must not exceed 5 MB.')
      return
    }

    try {
      setUploading(true)

      const formData = new FormData()
      formData.append('file', file)

      const token = localStorage.getItem('smarthire_token')

      const response = await fetch(`${API_BASE}/resumes/upload`, {
        method: 'POST',
        headers: token
          ? { Authorization: `Bearer ${token}` }
          : {},
        body: formData,
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Resume upload failed')
      }

      setSuccess('Resume uploaded successfully!')
      await loadResumes()
    } catch (err) {
      setError(err.message)
    } finally {
      setUploading(false)
    }
  }

 
  async function handleParse(resumeId) {
    try {
      setError('')
      setSuccess('')
      setParsingId(resumeId)
      setParsedResume(null)

      const response = await fetch(
  `${API_BASE}/resumes/${resumeId}/ai-analysis`,
  {
    method: 'POST',
    headers: getAuthHeaders(),
  }
)

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'AI resume analysis failed')
      }

      console.log('Gemini AI Analysis Response:', data)
console.log('Analysis response keys:', Object.keys(data || {}))

setParsedResume(data)
setSuccess('Gemini AI resume analysis completed successfully!')
    } catch (err) {
      setError(err.message)
    } finally {
      setParsingId(null)
    }
  }


  async function handleDownload(resumeId, filename) {
    try {
      setError('')

      const response = await fetch(
        `${API_BASE}/resumes/${resumeId}/download`,
        { headers: getAuthHeaders() }
      )

      if (!response.ok) {
        const data = await response.json()
        throw new Error(data.detail || 'Download failed')
      }

      const blob = await response.blob()
      const url = window.URL.createObjectURL(blob)
      const link = document.createElement('a')

      link.href = url
      link.download = filename || 'resume.pdf'
      document.body.appendChild(link)
      link.click()
      link.remove()

      window.URL.revokeObjectURL(url)
    } catch (err) {
      setError(err.message)
    }
  }

  async function handleDelete(resumeId) {
    if (!window.confirm('Are you sure you want to delete this resume?')) {
      return
    }

    try {
      setError('')
      setSuccess('')

      const response = await fetch(
        `${API_BASE}/resumes/${resumeId}`,
        {
          method: 'DELETE',
          headers: getAuthHeaders(),
        }
      )

      if (!response.ok) {
        const data = await response.json()
        throw new Error(data.detail || 'Unable to delete resume')
      }

      if (parsedResume && parsedResume.id === resumeId) {
        setParsedResume(null)
      }

      setSuccess('Resume deleted successfully.')
      await loadResumes()
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <section className="content-card resume-manager">
      <PageHeading
        title="Resume Manager"
        description="Upload your resume and let AI analyze your skills and experience."
      />

      {error && <div className="resume-message resume-error">{error}</div>}
      {success && <div className="resume-message resume-success">{success}</div>}

      <div className="upload-area resume-upload-area">
        <div className="upload-icon">^</div>
        <h3>{uploading ? 'Uploading resume...' : 'Upload your resume'}</h3>
        <p>Choose a PDF resume from your computer.</p>
        <span>PDF files  |  Maximum size 5 MB</span>

        <label className="primary-btn resume-upload-button">
          {uploading ? 'Uploading...' : '＋ Browse PDF'}
          <input
            type="file"
            accept=".pdf,application/pdf"
            onChange={handleUpload}
            disabled={uploading}
            hidden
          />
        </label>
      </div>

      <div className="resume-section">
        <div className="section-heading">
          <div>
            <h2>Your Resumes</h2>
            <p>Manage and analyze your uploaded documents.</p>
          </div>
          <span className="resume-count">{resumes.length} files</span>
        </div>

        {loading ? (
          <div className="resume-placeholder">Loading your resumes...</div>
        ) : resumes.length === 0 ? (
          <EmptyState
            icon="▤"
            title="No resumes uploaded yet"
            description="Upload your first PDF resume to get started with AI analysis."
          />
        ) : (
          <div className="resume-list">
            {resumes.map((resume) => (
              <div className="resume-item" key={resume.id}>
                <div className="resume-file-icon">PDF</div>

                <div className="resume-file-info">
                  <strong>{resume.original_filename}</strong>
                  <small>
                    Uploaded: {resume.uploaded_at
                      ? new Date(resume.uploaded_at).toLocaleDateString()
                      : 'Date unavailable'}
                  </small>
                </div>

                <div className="resume-actions">
                  <button
                    className="resume-action analyze"
                    onClick={() => handleParse(resume.id)}
                    disabled={parsingId !== null}
                  >
                    {parsingId === resume.id ? 'Analyzing...' : 'AI Analyze'}
                  </button>

                  <button
                    className="resume-action"
                    onClick={() =>
                      handleDownload(resume.id, resume.original_filename)
                    }
                  >
                    Download
                  </button>

                  <button
                    className="resume-action delete"
                    onClick={() => handleDelete(resume.id)}
                  >
                    Delete
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      
{parsedResume && (
  <div className="resume-analysis">
    <div className="section-heading">
      <div>
        <h2>AI Resume Analysis</h2>
        <p>Powered by Gemini AI  |  Resume intelligence report</p>
      </div>
      <span className="status-pill">
        <i /> Analysis Complete
      </span>
    </div>

    <div className="resume-details-grid">
      <div className="resume-detail">
        <small>Candidate Name</small>
        <strong>{parsedResume.candidate_name || 'Not detected'}</strong>
      </div>

      <div className="resume-detail">
        <small>Email</small>
        <strong>{parsedResume.email || 'Not provided'}</strong>
      </div>

      <div className="resume-detail">
        <small>Phone</small>
        <strong>{parsedResume.phone || 'Not provided'}</strong>
      </div>

      <div className="resume-detail">
        <small>Experience</small>
        <strong>
          {parsedResume.experience_years != null
            ? `${parsedResume.experience_years} years`
            : 'Not specified'}
        </strong>
      </div>
    </div>

    <div className="resume-analysis-section skills-section">
      <h3>Technical Skills</h3>
      {parsedResume.skills?.length ? (
        <div className="resume-skills-list">
          {parsedResume.skills.map((skill, index) => (
            <span className="resume-skill-chip" key={index}>
              {skill}
            </span>
          ))}
        </div>
      ) : (
        <p>No skills detected.</p>
      )}
    </div>


          
          <div className="resume-analysis-section">
            <h3>Education</h3>
            {parsedResume.education?.length ? (
              <ul>
                {parsedResume.education.map((item, index) => (
                  <li key={index}>
                    {typeof item === 'string' ? (
                      item
                    ) : (
                      <>
                        <strong>
                          {item.degree || item.title || 'Education'}
                        </strong>
                        {item.institution && ` - ${item.institution}`}
                        {item.year && ` (${item.year})`}
                      </>
                    )}
                  </li>
                ))}
              </ul>
            ) : (
              <p>No education details detected.</p>
            )}
          </div>

          <div className="resume-analysis-section">
            <h3>Experience Details</h3>
            {parsedResume.experience_details?.length ? (
              <ul>
                {parsedResume.experience_details.map((item, index) => (
                  <li key={index}>
                    {typeof item === 'string' ? (
                      item
                    ) : (
                      <>
                        <strong>
                          {item.role || item.title || 'Experience'}
                        </strong>
                        {item.company && ` - ${item.company}`}
                        {item.duration && ` (${item.duration})`}
                        {item.description && (
                          <p>{item.description}</p>
                        )}
                      </>
                    )}
                  </li>
                ))}
              </ul>
            ) : (
              <p>No experience details detected.</p>
            )}
          </div>

          <div className="resume-analysis-section">
            <h3>Projects ({parsedResume.projects?.length || 0})</h3>
            {parsedResume.projects?.length ? (
              <ul>
                {parsedResume.projects.map((item, index) => (
                  <li key={index}>
                    {typeof item === 'string' ? (
                      item
                    ) : (
                      <>
                        <strong>{item.name || 'Project'}</strong>
                        {item.technologies && (
                          <p>
                            Technologies:{' '}
                            {Array.isArray(item.technologies)
                              ? item.technologies.join(', ')
                              : item.technologies}
                          </p>
                        )}
                        {item.description && (
                          <p>{item.description}</p>
                        )}
                      </>
                    )}
                  </li>
                ))}
              </ul>
            ) : (
              <p>No projects detected.</p>
             )}
          </div>


<div className="resume-analysis-section summary-section">
  <h3>AI-Generated Professional Summary</h3>
  <p>
    {parsedResume.summary || 'No professional summary available.'}
  </p>
</div>

        </div>
      )}
    </section>
  )
}



function CandidateInterviewPage() {
  const [postings, setPostings] = useState([])
  const [selectedSession, setSelectedSession] = useState(null)
  const [loading, setLoading] = useState(true)
  const [openingId, setOpeningId] = useState(null)
  const [error, setError] = useState('')

  async function fetchPostings() {
    try {
      setLoading(true)
      setError('')

      const response = await fetch(
        `${API_BASE}/candidate/postings`,
        { headers: getAuthHeaders() }
      )

      if (!response.ok) {
        throw new Error(`Unable to load interview opportunities (${response.status})`)
      }

      const data = await response.json()
      setPostings(Array.isArray(data) ? data : [])
    } catch (err) {
      setError(err.message || 'Failed to load interview opportunities.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchPostings()
  }, [])

  async function openInterview(posting) {
    try {
      setOpeningId(posting.id)
      setError('')

      let attemptId = posting.attempt_id

      if (!attemptId) {
        const response = await fetch(
          `${API_BASE}/candidate/postings/${posting.id}/attempts`,
          {
            method: 'POST',
            headers: getAuthHeaders(),
          }
        )

        const data = await response.json()

        if (!response.ok) {
          throw new Error(data.detail || 'Unable to create interview attempt.')
        }

        attemptId = data.attempt_id
      }

      if (!attemptId) {
        throw new Error('The server did not return a valid interview attempt ID.')
      }

      setSelectedSession({
        id: attemptId,
        posting_id: posting.id,
        title: posting.title,
        duration_minutes: posting.duration_minutes,
        status: posting.attempt_status || 'scheduled',
      })
    } catch (err) {
      setError(err.message || 'Unable to open interview.')
    } finally {
      setOpeningId(null)
    }
  }

  if (selectedSession) {
    return (
      <CandidateInterviewRoom
        session={selectedSession}
        onBack={() => {
          setSelectedSession(null)
          fetchPostings()
        }}
      />
    )
  }

  return (
    <section className="content-card">
      <PageHeading
        title="Interview Opportunities"
        description="Explore published interview opportunities and complete your own independent interview attempts."
      >
        <span className="status-pill"><i /> AI READY</span>
      </PageHeading>

      <div className="assigned-interviews-section">
        <div className="interview-domain-heading">
          <div>
            <h2>Available Interviews</h2>
            <p>Published opportunities available to all registered candidates.</p>
          </div>

          <span>{postings.length} Available</span>
        </div>

        {loading && <p>Loading interview opportunities...</p>}

        {error && <p className="error-message">{error}</p>}

        {!loading && postings.length === 0 && !error && (
          <EmptyState
            title="No interview opportunities available"
            description="Published recruiter interview opportunities will appear here."
          />
        )}

        {!loading && postings.length > 0 && (
          <div className="interview-grid">
            {postings.map((posting) => {
              const status = posting.attempt_status || 'not_started'

              const completed = status === 'completed'
              const expired = status === 'expired'
              const inProgress = status === 'in_progress'

              return (
                <div className="interview-card" key={posting.id}>
                  <div className="interview-icon">◉</div>

                  <h3>{posting.title}</h3>

                  <p>Public Interview Opportunity</p>

                  <p>
                    {posting.duration_minutes} minutes
                    {'  | '}
                    {posting.question_count} questions
                  </p>

                  <p>
                    Scheduled:{' '}
                    {new Date(posting.scheduled_at).toLocaleString()}
                  </p>

                  {posting.notes && <p>{posting.notes}</p>}

                  <p>
                    Status:{' '}
                    {status.replace('_', ' ').toUpperCase()}
                  </p>

                  <button
                    className="primary-btn"
                    disabled={completed || expired || openingId === posting.id}
                    onClick={() => openInterview(posting)}
                  >
                    {openingId === posting.id
                      ? 'Opening...'
                      : completed
                        ? 'Completed'
                        : expired
                          ? 'Expired'
                          : inProgress
                            ? 'Resume Interview'
                            : 'Start Interview'}
                  </button>
                </div>
              )
            })}
          </div>
        )}
      </div>
    </section>
  )
}

function CandidateInterviewRoom({ session, onBack }) {
  const [room, setRoom] = useState(null)
  const [answers, setAnswers] = useState({})
  const answersRef = useRef({})
  const [currentIndex, setCurrentIndex] = useState(0)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [remainingSeconds, setRemainingSeconds] = useState(0)
  const [expired, setExpired] = useState(false)
    const [mediaStream, setMediaStream] = useState(null)
  const [cameraOn, setCameraOn] = useState(false)
  const [micOn, setMicOn] = useState(false)
  const [mediaError, setMediaError] = useState('')
    const [eyeContactStatus, setEyeContactStatus] = useState('Not started')
  const [eyeContactPercentage, setEyeContactPercentage] = useState(0)
  const [faceLandmarkerReady, setFaceLandmarkerReady] = useState(false)
  const [gazeX, setGazeX] = useState(0)
  const [gazeY, setGazeY] = useState(0)
  const [gazeDirection, setGazeDirection] = useState('Waiting for face')
  const [isEyeCalibrated, setIsEyeCalibrated] = useState(false)
const [eyeCalibrationMessage, setEyeCalibrationMessage] =
  useState('Calibration required')

const eyeCalibrationRef = useRef({
  horizontal: null,
  vertical: null,
})

const gazeSmoothingRef = useRef({
  x: 0,
  y: 0,
})

  const faceLandmarkerRef = useRef(null)
  const eyeContactAnimationRef = useRef(null)

  const eyeContactStatsRef = useRef({
    looking: 0,
    total: 0,
  })
  const eyeTrackingByQuestionRef = useRef({})

  const videoRef = useRef(null)
  const recognitionRef = useRef(null)
  const recognitionStopResolverRef = useRef(null)
  const recognitionStopTimeoutRef = useRef(null)
  const recognitionStopPromiseRef = useRef(null)
const dictationBaseRef = useRef('')
const [isDictating, setIsDictating] = useState(false)
const [speechError, setSpeechError] = useState('')
const [interimTranscript, setInterimTranscript] = useState('')
const [speechMetrics, setSpeechMetrics] = useState({})
const speechMetricsRef = useRef({})
const dictationStartedAtRef = useRef(null)
const dictationQuestionRef = useRef(null)
const activeSpeechStartedAtRef = useRef(null)
const activeSpeechDurationRef = useRef(0)
const lastSpeechAtRef = useRef(null)
const speechSilenceTimerRef = useRef(null)

function closeActiveSpeechSegment() {
  if (activeSpeechStartedAtRef.current === null) return

  const endTime = lastSpeechAtRef.current ?? Date.now()

  activeSpeechDurationRef.current += Math.max(0, (endTime - activeSpeechStartedAtRef.current) / 1000)

  activeSpeechStartedAtRef.current = null
  lastSpeechAtRef.current = null

  if (speechSilenceTimerRef.current) {
    clearTimeout(speechSilenceTimerRef.current)
    speechSilenceTimerRef.current = null
  }
}
function calibrateEyeTracking() {
  const samples = eyeContactStatsRef.current.rawSamples || []

  if (samples.length < 15) {
    setEyeCalibrationMessage(
      'Keep your face visible and look at the camera, then try again.'
    )
    return
  }

  const recentSamples = samples.slice(-30)

  const horizontalAverage =
    recentSamples.reduce(
      (sum, sample) => sum + sample.horizontal,
      0
    ) / recentSamples.length

  const verticalAverage =
    recentSamples.reduce(
      (sum, sample) => sum + sample.vertical,
      0
    ) / recentSamples.length

  eyeCalibrationRef.current = {
    horizontal: horizontalAverage,
    vertical: verticalAverage,
  }

  gazeSmoothingRef.current = { x: 0, y: 0 }

  setIsEyeCalibrated(true)
  setEyeCalibrationMessage('Calibration complete')
  setEyeContactStatus('Calibrated')
}

function finishDictationSession() {
  if (dictationStartedAtRef.current === null) return

  const elapsed = Math.max(
    0,
    (Date.now() - dictationStartedAtRef.current) / 1000
  )

  const questionIndex = dictationQuestionRef.current

  closeActiveSpeechSegment()

  const activeSpeechSeconds = Number(
    activeSpeechDurationRef.current.toFixed(2)
  )

  dictationStartedAtRef.current = null
  dictationQuestionRef.current = null

  if (questionIndex === null) return

  const previous = speechMetricsRef.current[questionIndex] || {
    transcript: '',
    duration_seconds: 0,
    active_speech_seconds: 0,
  }

  const updated = {
    ...previous,
    duration_seconds: Number(
      (previous.duration_seconds + elapsed).toFixed(2)
    ),
    active_speech_seconds: Number(
      (
        (previous.active_speech_seconds || 0) +
        activeSpeechSeconds
      ).toFixed(2)
    ),
  }

  const next = {
    ...speechMetricsRef.current,
    [questionIndex]: updated,
  }

  speechMetricsRef.current = next
  setSpeechMetrics(next)

  activeSpeechDurationRef.current = 0
}


function stopDictation() {
  finishDictationSession()

  if (recognitionRef.current) {
    try {
      recognitionRef.current.stop()
    } catch (err) {
      console.log('Speech recognition already stopped.')
    }
  }

  setIsDictating(false)
  setInterimTranscript('')
}

function startDictation() {
  const SpeechRecognition =
    window.SpeechRecognition || window.webkitSpeechRecognition

  if (!SpeechRecognition) {
    setSpeechError(
      'Speech recognition is not supported. Please use the latest Google Chrome or Microsoft Edge.'
    )
    return
  }

  if (recognitionRef.current) {
    stopDictation()
  }

  const questionIndex = currentIndex
  const recognition = new SpeechRecognition()

  recognition.lang = 'en-IN'
  recognition.continuous = true
  recognition.interimResults = true

  recognition.onstart = () => {
  dictationQuestionRef.current = questionIndex
  dictationStartedAtRef.current = Date.now()

  activeSpeechStartedAtRef.current = null
  activeSpeechDurationRef.current = 0
  lastSpeechAtRef.current = null

  if (speechSilenceTimerRef.current) {
    clearTimeout(speechSilenceTimerRef.current)
    speechSilenceTimerRef.current = null
  }

  setIsDictating(true)
  setSpeechError('')
}

  recognition.onresult = (event) => {
    const now = Date.now()

if (activeSpeechStartedAtRef.current === null) {
  activeSpeechStartedAtRef.current = now
}
    let finalText = ''
    let interimText = ''

    for (let i = event.resultIndex; i < event.results.length; i++) {
      const transcript = event.results[i][0].transcript
      console.log(`[Speech Debug] Result ${i}:`, {
  isFinal: event.results[i].isFinal,
  transcript: transcript,
  resultIndex: event.resultIndex
})

      if (event.results[i].isFinal) {
        finalText += transcript
      } else {
        interimText += transcript
      }
    }

    console.log("[Speech Debug] Final:", finalText)
    console.log("[Speech Debug] Interim:", interimText)
    // Track active speech and detect pauses
if ((finalText + interimText).trim()) {
  const now = Date.now()

  if (activeSpeechStartedAtRef.current === null) {
    activeSpeechStartedAtRef.current = now
  }

  lastSpeechAtRef.current = now

  if (speechSilenceTimerRef.current) {
    clearTimeout(speechSilenceTimerRef.current)
  }

  speechSilenceTimerRef.current = setTimeout(() => {
    closeActiveSpeechSegment()
  }, 1200)
}

    if (finalText.trim()) {
      const previous = speechMetricsRef.current[questionIndex] || {
        transcript: '',
        duration_seconds: 0,
      }

      const updated = {
        ...previous,
        transcript: [
          previous.transcript,
          finalText.trim(),
        ].filter(Boolean).join(' '),
      }

      const next = {
        ...speechMetricsRef.current,
        [questionIndex]: updated,
      }

      speechMetricsRef.current = next
      setSpeechMetrics(next)

      setAnswers((previousAnswers) => {
        const existing = previousAnswers[questionIndex] || ''
        const separator = existing.trim() ? ' ' : ''

        return {
          ...previousAnswers,
          [questionIndex]: existing + separator + finalText.trim(),
        }
      })
    }

    setInterimTranscript(interimText)
    if (interimText.trim()) {
  activeSpeechStartedAtRef.current = Date.now()
} else if (activeSpeechStartedAtRef.current !== null) {
  activeSpeechDurationRef.current +=
    (Date.now() - activeSpeechStartedAtRef.current) / 1000

  activeSpeechStartedAtRef.current = null
}
  }

  recognition.onerror = (event) => {
    finishDictationSession()

    setSpeechError(
      event.error === 'not-allowed'
        ? 'Microphone permission denied. Allow microphone access in your browser.'
        : `Speech recognition error: ${event.error}`
    )
    setIsDictating(false)
  }

  recognition.onend = () => {
    finishDictationSession()
    setIsDictating(false)
    setInterimTranscript('')
  }

  recognitionRef.current = recognition
  recognition.start()
}


    async function enableCamera() {
    try {
      setMediaError('')

      const stream = await navigator.mediaDevices.getUserMedia({
        video: true,
        audio: micOn,
      })

      setMediaStream(stream)
      setCameraOn(true)
      setMicOn(stream.getAudioTracks().length > 0)
    } catch (err) {
      setMediaError(
        err.name === 'NotAllowedError'
          ? 'Camera permission was denied. Allow camera access in your browser.'
          : 'Unable to access the camera. Check your device connection.'
      )
    }
  }

  async function enableMicrophone() {
    try {
      setMediaError('')

      const stream = await navigator.mediaDevices.getUserMedia({
        video: cameraOn,
        audio: true,
      })

      setMediaStream(stream)
      setCameraOn(stream.getVideoTracks().length > 0)
      setMicOn(true)
    } catch (err) {
      setMediaError(
        err.name === 'NotAllowedError'
          ? 'Microphone permission was denied. Allow microphone access in your browser.'
          : 'Unable to access the microphone. Check your device connection.'
      )
    }
  }

  function stopCamera() {
    mediaStream?.getVideoTracks().forEach((track) => track.stop())
    setCameraOn(false)
  }

  function stopMicrophone() {
    mediaStream?.getAudioTracks().forEach((track) => track.stop())
    setMicOn(false)
  }

  function stopAllMedia() {
    mediaStream?.getTracks().forEach((track) => track.stop())
    setMediaStream(null)
    setCameraOn(false)
    setMicOn(false)
  }

  useEffect(() => {
    return () => {
      mediaStream?.getTracks().forEach((track) => track.stop())
    }
  }, [mediaStream])
      useEffect(() => {
    if (videoRef.current) {
      videoRef.current.srcObject = mediaStream
    }

    return () => {
      if (videoRef.current) {
        videoRef.current.srcObject = null
      }
    }
  }, [mediaStream])

  function stopAllMedia() {
    mediaStream?.getTracks().forEach((track) => track.stop())
    setMediaStream(null)
    setCameraOn(false)
    setMicOn(false)
  }

  useEffect(() => {
    return () => {
      mediaStream?.getTracks().forEach((track) => track.stop())
    }
  }, [mediaStream])
      useEffect(() => {
    if (videoRef.current) {
      videoRef.current.srcObject = mediaStream
    }

    return () => {
      if (videoRef.current) {
        videoRef.current.srcObject = null
      }
    }
  }, [mediaStream])

  useEffect(() => {
    let cancelled = false

    async function initializeFaceLandmarker() {
      try {
        const vision = await FilesetResolver.forVisionTasks(
          'https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@latest/wasm'
        )

        const landmarker = await FaceLandmarker.createFromOptions(
          vision,
          {
            baseOptions: {
              modelAssetPath:
                'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task',
              delegate: 'GPU',
            },
            runningMode: 'VIDEO',
            numFaces: 1,
          }
        )

        if (cancelled) {
          landmarker.close()
          return
        }

        faceLandmarkerRef.current = landmarker
        setFaceLandmarkerReady(true)
        setEyeContactStatus('Ready')
      } catch (error) {
        console.error('Face Landmarker initialization failed:', error)
        setEyeContactStatus('Unavailable')
      }
    }

    initializeFaceLandmarker()

    return () => {
      cancelled = true
      faceLandmarkerRef.current?.close()
      faceLandmarkerRef.current = null
    }
  }, [])

  // Real-time 2D gaze tracking using MediaPipe iris landmarks.
  useEffect(() => {
    if (
      !cameraOn ||
      !faceLandmarkerReady ||
      !faceLandmarkerRef.current
    ) {
      return
    }

    let frameId
    let frameCount = 0
    const windowMs = 5000
    const clamp = (value) => Math.max(-100, Math.min(100, value))

    eyeContactStatsRef.current = {
  samples: [],
  rawSamples: [],
}

    const detectEyeContact = () => {
      const video = videoRef.current
      const landmarker = faceLandmarkerRef.current

      if (
        !video ||
        video.readyState < 2 ||
        !video.videoWidth ||
        !landmarker
      ) {
        frameId = requestAnimationFrame(detectEyeContact)
        return
      }

      try {
        const now = performance.now()
        const results = landmarker.detectForVideo(video, now)
        const landmarks = results.faceLandmarks?.[0]

        if (!landmarks) {
          setEyeContactStatus('Face not detected')
          setGazeDirection('Waiting for face')
          setGazeX(0)
          setGazeY(0)
          setEyeContactPercentage(0)
        } else {
          const leftIris = landmarks[468]
          const rightIris = landmarks[473]

          const leftOuter = landmarks[33]
          const leftInner = landmarks[133]
          const rightOuter = landmarks[263]
          const rightInner = landmarks[362]

          const leftUpper = landmarks[159]
          const leftLower = landmarks[145]
          const rightUpper = landmarks[386]
          const rightLower = landmarks[374]

          const required = [
            leftIris, rightIris,
            leftOuter, leftInner,
            rightOuter, rightInner,
            leftUpper, leftLower,
            rightUpper, rightLower
          ]

          if (required.every(Boolean)) {
            const leftWidth = leftInner.x - leftOuter.x
            const rightWidth = rightInner.x - rightOuter.x
            const leftHeight = leftLower.y - leftUpper.y
            const rightHeight = rightLower.y - rightUpper.y

            if (
              Math.abs(leftWidth) > 0.0001 &&
              Math.abs(rightWidth) > 0.0001 &&
              Math.abs(leftHeight) > 0.0001 &&
              Math.abs(rightHeight) > 0.0001
            ) {
              const horizontal = (
                (leftIris.x - leftOuter.x) / leftWidth +
                (rightIris.x - rightOuter.x) / rightWidth
              ) / 2

              const vertical = (
                (leftIris.y - leftUpper.y) / leftHeight +
                (rightIris.y - rightUpper.y) / rightHeight
              ) / 2

              if (
                Number.isFinite(horizontal) &&
                Number.isFinite(vertical)
              ) {
                const rawSamples =
  eyeContactStatsRef.current.rawSamples || []

rawSamples.push({
  horizontal,
  vertical,
})

if (rawSamples.length > 120) {
  rawSamples.shift()
}

eyeContactStatsRef.current.rawSamples = rawSamples
                const calibration = eyeCalibrationRef.current

const horizontalBaseline =
  calibration.horizontal ?? 0.5

const verticalBaseline =
  calibration.vertical ?? 0.5

const x = clamp(
  (horizontal - horizontalBaseline) * 200
)

const rawY = clamp(
  (verticalBaseline - vertical) * 350
)

// Smooth the pointer without suppressing real movement.
const previousY = gazeSmoothingRef.current.y

const smoothY = previousY * 0.65 + rawY * 0.35

gazeSmoothingRef.current = {
  ...gazeSmoothingRef.current,
  y: smoothY,
}

const y = smoothY

                const horizontalLabel =
                  x < -15 ? 'Left' : x > 15 ? 'Right' : ''

                const verticalLabel =
                  y < -15 ? 'Up' : y > 15 ? 'Down' : ''

                const direction = [verticalLabel, horizontalLabel]
                  .filter(Boolean)
                  .join('-')

                const lookingAtCamera =
                  Math.abs(x) <= 15 && Math.abs(y) <= 25
                  const questionIndex = currentIndex

if (!eyeTrackingByQuestionRef.current[questionIndex]) {
  eyeTrackingByQuestionRef.current[questionIndex] = {
    total: 0,
    looking: 0,
    left: 0,
    right: 0,
    up: 0,
    down: 0,
  }
}

const questionStats =
  eyeTrackingByQuestionRef.current[questionIndex]

questionStats.total += 1

if (lookingAtCamera) questionStats.looking += 1
if (x < -15) questionStats.left += 1
if (x > 15) questionStats.right += 1
if (y < -15) questionStats.up += 1
if (y > 15) questionStats.down += 1

                const samples = eyeContactStatsRef.current.samples || []

                samples.push({
                  time: now,
                  looking: lookingAtCamera
                })

                const recentSamples = samples.filter(
                  sample => now - sample.time <= windowMs
                )

                eyeContactStatsRef.current.samples = recentSamples

                frameCount += 1

                // Refresh the React UI approximately 10 times per second.
                if (frameCount % 6 === 0) {
                  setGazeX(x)
                  setGazeY(y)

                  setGazeDirection(
                    direction
                      ? `Looking ${direction}`
                      : 'Looking at camera'
                  )

                  const lookingCount = recentSamples.filter(
                    sample => sample.looking
                  ).length

                  const percentage = recentSamples.length
                    ? Math.round(
                        (lookingCount / recentSamples.length) * 100
                      )
                    : 0

                  setEyeContactPercentage(percentage)
                  setEyeContactStatus(
                    lookingAtCamera
                      ? 'Looking at camera'
                      : 'Looking away'
                  )
                }
              } else {
                setEyeContactStatus('Eyes not detected')
              }
            } else {
              setEyeContactStatus('Eyes not detected')
            }
          } else {
            setEyeContactStatus('Eyes not detected')
          }
        }
      } catch (error) {
        console.error('Eye-contact detection error:', error)
        setEyeContactStatus('Detection error')
      }

      frameId = requestAnimationFrame(detectEyeContact)
    }

    frameId = requestAnimationFrame(detectEyeContact)

    return () => {
      cancelAnimationFrame(frameId)
    }
  }, [cameraOn, mediaStream, faceLandmarkerReady, currentIndex])

      useEffect(() => {
    let cancelled = false

    async function loadRoom() {
      try {
        setLoading(true)
        setError('')

        let response = await fetch(
          `${API_BASE}/candidate/attempts/${session.id}/room`,
          { headers: getAuthHeaders() }
        )

        if (!response.ok) {
          throw new Error('Unable to load interview room.')
        }

        let data = await response.json()

        if (data.status === 'scheduled') {
          const startResponse = await fetch(
            `${API_BASE}/candidate/attempts/${session.id}/start`,
            {
              method: 'POST',
              headers: getAuthHeaders(),
            }
          )

          if (!startResponse.ok) {
            const result = await startResponse.json()
            throw new Error(result.detail || 'Unable to start interview.')
          }

          response = await fetch(
            `${API_BASE}/candidate/attempts/${session.id}/room`,
            { headers: getAuthHeaders() }
          )

          if (!response.ok) {
            throw new Error('Unable to reload interview room.')
          }

          data = await response.json()
        }

        if (cancelled) return

        setRoom(data)

        const savedAnswers = {}
        const savedSpeechMetrics = {}

        ;(data.answers || []).forEach((answer) => {
          savedAnswers[answer.question_index] = answer.answer_text || ''

          if (answer.speech_metrics) {
            savedSpeechMetrics[answer.question_index] =
              answer.speech_metrics
          }
        })

        setAnswers(savedAnswers)
        speechMetricsRef.current = savedSpeechMetrics
        setSpeechMetrics(savedSpeechMetrics)
      } catch (err) {
        if (!cancelled) {
          setError(err.message || 'Something went wrong.')
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    loadRoom()

    return () => {
      cancelled = true
    }
  }, [session.id])

  useEffect(() => {
    if (!room?.started_at || room.status === 'completed') return

    const updateTimer = () => {
      const deadline =
        new Date(room.started_at).getTime() +
        room.duration_minutes * 60 * 1000

      const seconds = Math.max(
        0,
        Math.floor((deadline - Date.now()) / 1000)
      )

      setRemainingSeconds(seconds)
      setExpired(seconds === 0)
    }

    updateTimer()
    const timer = setInterval(updateTimer, 1000)

    return () => clearInterval(timer)
  }, [room])

  const questions = room?.questions || []
  const currentQuestion = questions[currentIndex]

  const formatTime = (seconds) => {
    const minutes = Math.floor(seconds / 60)
    const remaining = seconds % 60

    return `${String(minutes).padStart(2, '0')}:${String(remaining).padStart(2, '0')}`
  }

  async function saveCurrentAnswer() {
    if (!room || room.status === 'completed') return true

    try {
      setSaving(true)

      const response = await fetch(
        `${API_BASE}/candidate/attempts/${session.id}/answers/${currentIndex}`,
        {
          method: 'PUT',
          headers: getAuthHeaders(),
          body: JSON.stringify({
            answer_text: answers[currentIndex] || '',
            speech_metrics: (() => {
  const metrics = speechMetricsRef.current[currentIndex]

  if (!metrics) return null

  if (
    !metrics.transcript?.trim() &&
    !(metrics.duration_seconds > 0)
  ) {
    return null
  }

  return {
    transcript: metrics.transcript || '',
    duration_seconds: metrics.duration_seconds || 0,
  }
})(),

eye_tracking: (() => {
  const stats = eyeTrackingByQuestionRef.current[currentIndex]

  if (!stats || stats.total === 0) return null

  const percentage = (count) =>
    Math.round((count / stats.total) * 100)

  return {
    total_samples: stats.total,
    eye_contact_percentage: percentage(stats.looking),
    looking_left_percentage: percentage(stats.left),
    looking_right_percentage: percentage(stats.right),
    looking_up_percentage: percentage(stats.up),
    looking_down_percentage: percentage(stats.down),
  }
})(),
          }),
        }
      )

      if (!response.ok) {
        const result = await response.json()
        throw new Error(result.detail || 'Unable to save answer.')
      }

      return true
    } catch (err) {
      setError(err.message || 'Answer could not be saved.')
      return false
    } finally {
      setSaving(false)
    }
  }

  async function goToQuestion(index) {
  stopDictation()

  const saved = await saveCurrentAnswer()

    if (saved) {
      setError('')
      setCurrentIndex(index)
    }
  }

 async function submitInterview() {
  if (!window.confirm('Are you sure you want to submit your interview?')) {
    return
  }

  stopDictation()

  const saved = await saveCurrentAnswer()
    if (!saved) return

    try {
      setSaving(true)

      const response = await fetch(
        `${API_BASE}/candidate/attempts/${session.id}/submit`,
        {
          method: 'POST',
          headers: getAuthHeaders(),
        }
      )

      if (!response.ok) {
        const result = await response.json()
        throw new Error(result.detail || 'Interview submission failed.')
      }

      setRoom((previous) => ({
        ...previous,
        status: 'completed',
      }))

      window.alert('Interview submitted successfully!')
    } catch (err) {
      setError(err.message || 'Unable to submit interview.')
    } finally {
      setSaving(false)
    }
  }

  if (loading) {
    return (
      <section className="content-card">
        <p>Preparing your interview room...</p>
      </section>
    )
  }

  if (error && !room) {
    return (
      <section className="content-card">
        <p className="error-message">{error}</p>
        <button className="secondary-btn" onClick={onBack}>
          Back to interviews
        </button>
      </section>
    )
  }

  if (!room) return null

  if (room.status === 'completed') {
    return (
      <section className="content-card">
        <PageHeading
          title="Interview Completed"
          description="Your interview has been submitted successfully."
        />
        <button className="secondary-btn" onClick={onBack}>
          Back to interviews
        </button>
      </section>
    )
  }

  return (
    <section className="content-card interview-room">
      <PageHeading
        title={room.title}
        description={`${room.category}  |  ${room.difficulty}  |  ${room.duration_minutes} minutes`}
      >
        <span className="status-pill">
          <i /> {room.status.toUpperCase()}
        </span>
      </PageHeading>

      <div className="interview-focus-layout">
        <main className="interview-focus-main">
          <div className="interview-room-toolbar">
            <span>Question {currentIndex + 1} of {questions.length}</span>
            <span className="interview-progress">
              {questions.length > 0
                ? Math.round(((currentIndex + 1) / questions.length) * 100)
                : 0}% completed
            </span>
          </div>

          {expired && (
            <p className="error-message">
              Your interview time has expired. Please submit your answers.
            </p>
          )}

          {error && <p className="error-message">{error}</p>}

          {questions.length === 0 ? (
            <p>No questions are available for this interview.</p>
          ) : (
            <>
              <div className="interview-question-panel">
                <span>QUESTION {currentIndex + 1}</span>
                <h2>{currentQuestion?.question || currentQuestion}</h2>

                <div className="speech-controls">
                  <button
                    type="button"
                    className="primary-btn"
                    onClick={isDictating ? stopDictation : startDictation}
                    disabled={expired || saving}
                  >
                    {isDictating ? 'Stop Dictation' : 'Start Dictation'}
                  </button>
                  <span>
                    {isDictating
                      ? 'Listening... Speak now.'
                      : 'Click to answer using your voice.'}
                  </span>
                </div>

                {speechError && (
                  <p className="error-message">{speechError}</p>
                )}

                <textarea
                  rows={12}
                  value={
                    (answers[currentIndex] || '') +
                    (interimTranscript
                      ? `${answers[currentIndex] ? ' ' : ''}${interimTranscript}`
                      : '')
                  }
                  disabled={expired}
                  placeholder="Type your answer or click Start Dictation..."
                  onChange={(event) => {
                    setAnswers((previous) => ({
                      ...previous,
                      [currentIndex]: event.target.value,
                    }))
                    setInterimTranscript('')
                  }}
                />

                {(() => {
  const metrics = speechMetrics[currentIndex] || {}

  const transcript = [
    metrics.transcript || '',
    interimTranscript || '',
  ].filter(Boolean).join(' ').toLowerCase()

  const words = transcript.match(/\b[\w']+\b/g) || []

  const fillerPattern =
  /\b(?:um+|umm+|uh+|uhm+|erm+|er+|ah+|aah+|eh+|ehm+|hm+|hmm+|humm+|huh+|hah+|haah+|basically|actually|literally|obviously|well|so)\b|\byou\s+know\b|\bi\s+mean\b/gi

  const fillerMatches = transcript.match(fillerPattern) || []
  console.log("[Filler Debug] Transcript:", transcript)
console.log("[Filler Debug] Matches:", fillerMatches)

  const repeatedMatches = [
    ...transcript.matchAll(/\b([a-z']+)\s+\1\b/g)
  ]

const duration = metrics.duration_seconds || 0

const speakingDuration =
  metrics.active_speech_seconds > 0
    ? metrics.active_speech_seconds
    : duration

const pace = speakingDuration > 0
  ? Math.round((words.length / speakingDuration) * 60)
  : 0

  return (
    <div className="speech-analysis-panel">
      <h4>Speech Analysis</h4>

      <div className="speech-analysis-stats">
        <div>
          <strong>{words.length}</strong>
          <span>Spoken words</span>
        </div>

        <div>
          <strong>{fillerMatches.length}</strong>
          <span>Filler words</span>
        </div>

        <div>
          <strong>{repeatedMatches.length}</strong>
          <span>Repeated words</span>
        </div>

        <div>
          <strong>{pace}</strong>
          <span>Words / min</span>
        </div>

        <div>
          <strong>{Math.round(duration)}s</strong>
          <span>Dictation time</span>
        </div>
      </div>

      <p>
        <strong>Recognized speech:</strong> {transcript || 'Waiting for speech...'}
      </p>
    </div>
  )
})()}
              </div>

              <div className="interview-room-navigation">
                <button
                  className="secondary-btn"
                  disabled={currentIndex === 0 || saving}
                  onClick={() => goToQuestion(currentIndex - 1)}
                >
                  ? Previous
                </button>

                <span>
                  {saving ? 'Saving...' : 'Answers are saved when you navigate'}
                </span>

                {currentIndex < questions.length - 1 && (
                  <button
                    className="primary-btn"
                    disabled={saving}
                    onClick={() => goToQuestion(currentIndex + 1)}
                  >
                    Next ?
                  </button>
                )}
              </div>
            </>
          )}
        </main>

        <aside className="interview-focus-sidebar">
          <div className="interview-sidebar-card live-camera-card">
            <div className="interview-sidebar-heading">
              <strong>Live Camera</strong>
              <span className={cameraOn ? 'media-status-active' : ''}>
                {cameraOn ? 'Camera On' : 'Camera Off'}
              </span>
            </div>

            <div className="interview-video-container">
              {cameraOn ? (
                <>
                  <video
                    ref={videoRef}
                    autoPlay
                    muted
                    playsInline
                    className="interview-video"
                  />

                  <div className="eye-contact-indicator">
                    <span>Eye Contact</span>
                    <strong>{eyeContactPercentage}%</strong>
                    <small>{eyeContactStatus}</small>

                    <div className="gaze-tracking-panel">
                      <strong>Live 2D Eye Tracking</strong>
                      <button
  type="button"
  className="secondary-btn"
  onClick={calibrateEyeTracking}
  disabled={!faceLandmarkerReady || !cameraOn}
>
  {isEyeCalibrated ? 'Recalibrate Eyes' : 'Calibrate Eye Tracking'}
</button>

<small>{eyeCalibrationMessage}</small>

                      <div
                        className="gaze-tracking-grid"
                        style={{
                          position: 'relative',
                          width: '100%',
                          maxWidth: '220px',
                          height: '150px',
                          margin: '12px auto',
                          border: '1px solid #8b929d',
                          borderRadius: '8px',
                          background:
                            'linear-gradient(to right, transparent 49.5%, #8b929d 50%, transparent 50.5%), linear-gradient(to bottom, transparent 49.5%, #8b929d 50%, transparent 50.5%)',
                        }}
                      >
                        <span style={{
                          position: 'absolute',
                          left: '4px',
                          top: '4px',
                          fontSize: '10px'
                        }}>LEFT / UP</span>

                        <span style={{
                          position: 'absolute',
                          right: '4px',
                          bottom: '4px',
                          fontSize: '10px'
                        }}>RIGHT / DOWN</span>

                        <div
                          style={{
                            position: 'absolute',
                            width: '12px',
                            height: '12px',
                            borderRadius: '50%',
                            background: '#16a34a',
                            border: '2px solid white',
                            boxShadow: '0 0 5px #16a34a',
                            left: `${50 + gazeX / 2}%`,
                            top: `${50 + gazeY / 2}%`,
                            transform: 'translate(-50%, -50%)',
                            transition: 'left 80ms linear, top 80ms linear',
                          }}
                        />
                      </div>

                      <div style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        gap: '8px',
                        fontSize: '12px'
                      }}>
                        <span>X: {gazeX.toFixed(1)}</span>
                        <span>Y: {gazeY.toFixed(1)}</span>
                      </div>

                      <strong style={{
                        display: 'block',
                        marginTop: '8px',
                        textAlign: 'center'
                      }}>
                        {gazeDirection}
                      </strong>
                    </div>
                  </div>
                </>
              ) : (
                <div className="interview-video-placeholder">
                  <span>??</span>
                  <p>Camera is off</p>
                </div>
              )}
            </div>

            <div className="interview-media-controls">
              <button
                type="button"
                className="secondary-btn"
                onClick={cameraOn ? stopCamera : enableCamera}
              >
                {cameraOn ? 'Turn Camera Off' : 'Turn Camera On'}
              </button>

              <button
                type="button"
                className="secondary-btn"
                onClick={micOn ? stopMicrophone : enableMicrophone}
              >
                {micOn ? 'Mute Microphone' : 'Enable Microphone'}
              </button>

              <p>
                Camera: {cameraOn ? 'On' : 'Off'} |
                Microphone: {micOn ? 'On' : 'Off'}
              </p>

              {mediaError && (
                <p className="error-message">{mediaError}</p>
              )}
            </div>
          </div>

          <div className="interview-sidebar-card interview-timer-card">
            <span>TIME REMAINING</span>
            <strong className={remainingSeconds < 300 ? 'timer-warning' : ''}>
              {formatTime(remainingSeconds)}
            </strong>
          </div>

          {currentIndex === questions.length - 1 && questions.length > 0 && (
            <button
              className="primary-btn interview-submit-btn"
              disabled={saving}
              onClick={submitInterview}
            >
              {saving ? 'Submitting...' : 'Submit Interview'}
            </button>
          )}

          <button
            className="secondary-btn interview-exit-btn"
            onClick={onBack}
          >
            Exit Interview Room
          </button>
        </aside>
      </div>

      <button className="secondary-btn" onClick={onBack}>
        Exit Interview Room
      </button>
    </section>
  )
}

function CandidateHistoryPage() {
  const [attempts, setAttempts] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")
  const [reports, setReports] = useState({})
const [reportLoading, setReportLoading] = useState({})
const [reportErrors, setReportErrors] = useState({})

  const loadHistory = async () => {
    setLoading(true)
    setError("")

    try {
      const response = await fetch(`${API_BASE}/candidate/attempts`, {
        headers: getAuthHeaders(),
      })

      const data = await response.json().catch(() => [])

      if (!response.ok) {
        throw new Error(data.detail || "Unable to load interview history.")
      }

      setAttempts(Array.isArray(data) ? data : [])
    } catch (err) {
      setError(err.message || "Something went wrong.")
    } finally {
      setLoading(false)
    }
  }
  const loadAssessmentReport = async (attemptId) => {
  setReportLoading((prev) => ({ ...prev, [attemptId]: true }))
  setReportErrors((prev) => ({ ...prev, [attemptId]: "" }))

  try {
    const response = await fetch(
      `${API_BASE}/candidate/attempts/${attemptId}/report`,
      { headers: getAuthHeaders() }
    )

    const data = await response.json().catch(() => ({}))

    if (!response.ok) {
      throw new Error(data.detail || "Unable to load assessment report.")
    }

    setReports((prev) => ({ ...prev, [attemptId]: data }))
  } catch (err) {
    setReportErrors((prev) => ({
      ...prev,
      [attemptId]: err.message || "Unable to load report.",
    }))
  } finally {
    setReportLoading((prev) => ({ ...prev, [attemptId]: false }))
  }
}

  useEffect(() => {
    loadHistory()
  }, [])

  const formatDate = (value) => {
    if (!value) return "Not started"

    const date = new Date(value)

    if (Number.isNaN(date.getTime())) return "Date unavailable"

    return date.toLocaleString("en-IN", {
      day: "numeric",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    })
  }

  const getStatusColor = (status) => {
    switch ((status || "").toLowerCase()) {
      case "completed":
        return { background: "#dcfce7", color: "#166534" }
      case "in_progress":
        return { background: "#dbeafe", color: "#1d4ed8" }
      case "expired":
        return { background: "#fee2e2", color: "#b91c1c" }
      default:
        return { background: "#f1f5f9", color: "#475569" }
    }
  }

  return (
    <section className="content-card">
      <PageHeading
        title="Interview History"
        description="Review your previous interview attempts and their progress."
      />

      {loading ? (
        <p>Loading your interview history...</p>
      ) : error ? (
        <div className="empty-state">
          <p>{error}</p>
          <button className="primary-btn" onClick={loadHistory}>
            Try Again
          </button>
        </div>
      ) : attempts.length === 0 ? (
        <EmptyState
          icon="?"
          title="No interviews recorded yet"
          description="Your interview attempts will appear here when you join an interview opportunity."
        />
      ) : (
        <div style={{
          display: "grid",
          gap: "16px",
          marginTop: "24px",
        }}>
          {attempts.map((attempt) => {
            const statusStyle = getStatusColor(attempt.status)
            const answered = attempt.answered_count || 0
            const total = attempt.question_count || 0
            const progress = total > 0
              ? Math.min(100, Math.round((answered / total) * 100))
              : 0

            return (
              <article
                key={attempt.attempt_id}
                className="interview-card"
                style={{ padding: "22px" }}
              >
                <div style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "flex-start",
                  flexWrap: "wrap",
                  gap: "12px",
                }}>
                  <div>
                    <h3 style={{ margin: "0 0 8px" }}>
                      {attempt.title}
                    </h3>
                    <p style={{ margin: 0, opacity: 0.75 }}>
                      Interview date: {formatDate(attempt.scheduled_at)}
                    </p>
                  </div>

                  <span style={{
                    ...statusStyle,
                    padding: "6px 12px",
                    borderRadius: "20px",
                    fontSize: "12px",
                    fontWeight: 600,
                    textTransform: "capitalize",
                  }}>
                    {(attempt.status || "scheduled").replace("_", " ")}
                  </span>
                </div>

                <div style={{
                  display: "flex",
                  flexWrap: "wrap",
                  gap: "20px",
                  marginTop: "20px",
                }}>
                  <span>Duration: {attempt.duration_minutes} minutes</span>
                  <span>Questions answered: {answered}/{total}</span>
                  <span>Started: {formatDate(attempt.started_at)}</span>
                </div>

                <div style={{ marginTop: "18px" }}>
                  <div style={{
                    display: "flex",
                    justifyContent: "space-between",
                    marginBottom: "7px",
                    fontSize: "13px",
                  }}>
                    <span>Answer progress</span>
                    <strong>{progress}%</strong>
                  </div>

                  <div style={{
                    height: "7px",
                    background: "var(--border-color, #e5e7eb)",
                    borderRadius: "10px",
                    overflow: "hidden",
                  }}>
                    <div style={{
                      width: `${progress}%`,
                      height: "100%",
                      background: "var(--primary, #7657e8)",
                      borderRadius: "10px",
                    }} />
                  </div>
                </div>

                {attempt.status === "completed" && (
  <div style={{ marginTop: "18px" }}>
    <button
      className="primary-btn"
      onClick={() => loadAssessmentReport(attempt.attempt_id)}
      disabled={!!reportLoading[attempt.attempt_id]}
    >
      {reportLoading[attempt.attempt_id]
        ? "Loading Report..."
        : reports[attempt.attempt_id]
          ? "Refresh Report"
          : "View Assessment Report"}
    </button>

    <button
      className="secondary-btn"
      style={{ marginTop: "10px", marginLeft: "8px" }}
      onClick={async () => {
        try {
          const response = await fetch(
            `${API_BASE}/candidate/attempts/${attempt.attempt_id}/report/download`,
            { headers: getAuthHeaders() }
          )

          if (!response.ok) {
            const data = await response.json().catch(() => ({}))
            throw new Error(data.detail || "Unable to download PDF.")
          }

          const blob = await response.blob()
          const url = window.URL.createObjectURL(blob)
          const link = document.createElement("a")
          link.href = url
          link.download = `smarthire_assessment_${attempt.attempt_id}.pdf`
          document.body.appendChild(link)
          link.click()
          link.remove()
          window.URL.revokeObjectURL(url)
        } catch (err) {
          setReportErrors(prev => ({
            ...prev,
            [attempt.attempt_id]: err.message || "PDF download failed."
          }))
        }
      }}
    >
      Download Assessment PDF
    </button>

    {reportErrors[attempt.attempt_id] && (
      <p style={{ color: "#dc2626" }}>
        {reportErrors[attempt.attempt_id]}
      </p>
    )}

    {reports[attempt.attempt_id] && (
      <div style={{
        marginTop: "18px",
        padding: "20px",
        border: "1px solid var(--border-color, #e5e7eb)",
        borderRadius: "12px",
      }}>
        <h3>Assessment Results</h3>

        <h2>
          {reports[attempt.attempt_id].score}/
          {reports[attempt.attempt_id].max_score}
        </h2>

        <p>
          Overall Score: {reports[attempt.attempt_id].percentage}%
        </p>

        <p>{reports[attempt.attempt_id].summary}</p>

        <h4>Question-wise Feedback</h4>

        {(reports[attempt.attempt_id].question_results || []).map(
          (result, index) => (
            <div
              key={index}
              style={{
                padding: "14px 0",
                borderTop: "1px solid var(--border-color, #e5e7eb)",
              }}
            >
              <strong>
                Question {index + 1}: {result.question}
              </strong>

              <p>
                Your answer: {result.candidate_answer || "Not answered"}
              </p>

              <p>
                Score: {result.score}/10
              </p>

              <p>Feedback: {result.feedback}</p>

              {result.improvement_suggestion && (
                <p>
                  Improvement: {result.improvement_suggestion}
                </p>
              )}
            </div>
          )
        )}

        <h4>Strengths</h4>
        {(reports[attempt.attempt_id].strengths || []).length > 0 ? (
          <ul>
            {reports[attempt.attempt_id].strengths.map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        ) : (
          <p>No strengths identified yet.</p>
        )}

        <h4>Areas for Improvement</h4>
        {(reports[attempt.attempt_id].improvement_areas || []).length > 0 ? (
          <ul>
            {reports[attempt.attempt_id].improvement_areas.map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        ) : (
          <p>No improvement areas listed.</p>
        )}
      </div>
    )}
  </div>
)}
              </article>
            )
          })}
        </div>
      )}
    </section>
  )
}

function CandidatePerformancePage() {
  const [results, setResults] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [selectedReport, setSelectedReport] = useState(null)

  useEffect(() => {
    let cancelled = false

    async function loadPerformance() {
      setLoading(true)
      setError('')

      try {
        const response = await fetch(
          `${API_BASE}/candidate/attempts`,
          { headers: getAuthHeaders() }
        )

        const attempts = await response.json().catch(() => [])

        if (!response.ok) {
          throw new Error(
            attempts.detail || 'Unable to load interview history.'
          )
        }

        const completed = (Array.isArray(attempts) ? attempts : [])
          .filter((attempt) => attempt.status === 'completed')

        const reportResults = await Promise.all(
          completed.map(async (attempt) => {
            const reportResponse = await fetch(
              `${API_BASE}/candidate/attempts/${attempt.attempt_id}/report`,
              { headers: getAuthHeaders() }
            )

            const report = await reportResponse.json().catch(() => ({}))

            if (!reportResponse.ok) {
              throw new Error(
                report.detail ||
                `Unable to load report for ${attempt.title}.`
              )
            }

            return { attempt, report }
          })
        )

        if (!cancelled) setResults(reportResults)
      } catch (err) {
        if (!cancelled) {
          setError(err.message || 'Unable to load performance analytics.')
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    loadPerformance()

    return () => {
      cancelled = true
    }
  }, [])

  const averageScore = results.length
    ? Math.round(
        results.reduce(
          (sum, item) => sum + (Number(item.report.percentage) || 0),
          0
        ) / results.length
      )
    : 0

  const highestScore = results.length
    ? Math.max(
        ...results.map((item) => Number(item.report.percentage) || 0)
      )
    : 0

  const strengths = [
    ...new Set(
      results.flatMap((item) => item.report.strengths || [])
    ),
  ]

  const improvements = [
    ...new Set(
      results.flatMap((item) => item.report.improvement_areas || [])
    ),
  ]

  return (
    <section className="content-card">
      <PageHeading
        title="Performance Analytics"
        description="Track your actual interview scores, strengths and areas for improvement."
      />

      {loading ? (
        <p>Analyzing your interview performance...</p>
      ) : error ? (
        <div className="empty-state">
          <p>{error}</p>
          <button
            className="primary-btn"
            onClick={() => window.location.reload()}
          >
            Retry
          </button>
        </div>
      ) : (
        <>
          <div className="stats-grid" style={{ marginTop: '24px' }}>
            <StatCard
              icon="✓"
              label="Completed Interviews"
              value={results.length}
              change="Successfully submitted"
              tone="green"
            />

            <StatCard
              icon="◉"
              label="Average Score"
              value={`${averageScore}%`}
              change="Across completed assessments"
              tone="blue"
            />

            <StatCard
              icon="★"
              label="Highest Score"
              value={`${highestScore}%`}
              change="Best assessment performance"
              tone="orange"
            />

            <StatCard
              icon="↗"
              label="Strengths Identified"
              value={strengths.length}
              change="Based on AI evaluation"
              tone="purple"
            />
          </div>

          <div style={{ marginTop: '32px' }}>
            <PageHeading
              title="Performance Trend"
              description="Your assessment scores across completed interviews."
            />

            {results.length === 0 ? (
              <p>Complete an interview to start tracking your performance.</p>
            ) : (
              <div style={{
                display: 'grid',
                gap: '18px',
                marginTop: '20px',
              }}>
                {results.map(({ attempt, report }, index) => (
                  <div key={attempt.attempt_id}>
                    <div style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      gap: '12px',
                      marginBottom: '8px',
                    }}>
                      <strong>
                        {attempt.title || `Interview ${index + 1}`}
                      </strong>
                      <strong>{report.percentage}%</strong>
                    </div>

                    <div className="progress-track">
                      <div
                        style={{
                          width: `${Math.min(
                            100,
                            Math.max(0, Number(report.percentage) || 0)
                          )}%`,
                          height: '100%',
                          background: '#16a34a',
                          borderRadius: 'inherit',
                        }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))',
            gap: '20px',
            marginTop: '32px',
          }}>
            <div className="interview-card" style={{ padding: '20px' }}>
              <h3>My Strengths</h3>

              {strengths.length > 0 ? (
                <ul>
                  {strengths.map((item, index) => (
                    <li key={index}>{item}</li>
                  ))}
                </ul>
              ) : (
                <p>No strengths identified yet.</p>
              )}
            </div>

            <div className="interview-card" style={{ padding: '20px' }}>
              <h3>Areas to Improve</h3>

              {improvements.length > 0 ? (
                <ul>
                  {improvements.map((item, index) => (
                    <li key={index}>{item}</li>
                  ))}
                </ul>
              ) : (
                <p>No improvement areas identified yet.</p>
              )}
            </div>
          </div>

          <div style={{ marginTop: '32px' }}>
            <PageHeading
              title="Interview-wise Analysis"
              description="Explore your individual assessment reports and question feedback."
            />

            {results.length === 0 ? (
              <p>No completed interview reports are available yet.</p>
            ) : (
              <div style={{
                display: 'grid',
                gap: '16px',
                marginTop: '20px',
              }}>
                {results.map(({ attempt, report }) => (
                  <article
                    className="interview-card"
                    key={attempt.attempt_id}
                    style={{ padding: '20px' }}
                  >
                    <div style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      flexWrap: 'wrap',
                      gap: '12px',
                    }}>
                      <div>
                        <h3>{attempt.title}</h3>
                        <p>Attempt #{attempt.attempt_id}</p>
                      </div>

                      <div>
                        <h2 style={{ margin: 0 }}>
                          {report.score}/{report.max_score}
                        </h2>
                        <p>{report.percentage}% overall</p>
                      </div>
                    </div>

                    <button
                      className="primary-btn"
                      style={{ marginTop: '12px' }}
                      onClick={() =>
                        setSelectedReport(
                          selectedReport === attempt.attempt_id
                            ? null
                            : attempt.attempt_id
                        )
                      }
                    >
                      {selectedReport === attempt.attempt_id
                        ? 'Hide Report'
                        : 'View Detailed Analysis'}
                    </button>

                    {selectedReport === attempt.attempt_id && (
                      <div style={{
                        marginTop: '20px',
                        paddingTop: '16px',
                        borderTop: '1px solid var(--border-color, #ddd)',
                      }}>
                        <h4>AI Assessment Summary</h4>
                        <p>{report.summary}</p>

                        <h4>Question-wise Performance</h4>

                        {(report.question_results || []).map(
                          (question, index) => (
                            <div
                              key={index}
                              style={{
                                padding: '14px 0',
                                borderTop: '1px solid var(--border-color, #ddd)',
                              }}
                            >
                              <strong>
                                Question {index + 1}: {question.question}
                              </strong>

                              <p>
                                Your answer: {question.candidate_answer || 'Not answered'}
                              </p>

                              <p>Score: {question.score}/10</p>
                              <p>Feedback: {question.feedback}</p>

                              {question.improvement_suggestion && (
                                <p>
                                  Suggestion: {question.improvement_suggestion}
                                </p>
                              )}
                            </div>
                          )
                        )}
                      </div>
                    )}
                  </article>
                ))}
              </div>
            )}
          </div>
        </>
      )}
    </section>
  )
}


function RecruiterDashboard({ user, setActivePage }) {
  const firstName =
    user?.full_name?.trim().split(/\s+/)[0] || 'Recruiter'

  const [candidates, setCandidates] = useState([])
  const [postings, setPostings] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false

    async function loadDashboard() {
      try {
        setLoading(true)
        setError('')

        const [candidateResponse, postingResponse] = await Promise.all([
          fetch(`${API_BASE}/recruiter/candidates`, {
            headers: getAuthHeaders(),
          }),
          fetch(`${API_BASE}/recruiter/postings`, {
            headers: getAuthHeaders(),
          }),
        ])

        const [candidateData, postingData] = await Promise.all([
          candidateResponse.json().catch(() => ({})),
          postingResponse.json().catch(() => []),
        ])

        if (!candidateResponse.ok) {
          throw new Error(
            candidateData.detail || 'Unable to load candidates.'
          )
        }

        if (!postingResponse.ok) {
          throw new Error(
            postingData.detail || 'Unable to load interview postings.'
          )
        }

        if (!cancelled) {
          setCandidates(
            Array.isArray(candidateData.candidates)
              ? candidateData.candidates
              : []
          )
          setPostings(Array.isArray(postingData) ? postingData : [])
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || 'Unable to load recruiter dashboard.')
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    loadDashboard()

    return () => {
      cancelled = true
    }
  }, [])

  const totalCandidates = candidates.length

  const publishedPostings = postings.filter(
    (posting) => posting.is_published
  ).length

  const totalAttempts = postings.reduce(
    (total, posting) => total + (Number(posting.total_attempts) || 0),
    0
  )

  const completedAttempts = postings.reduce(
    (total, posting) =>
      total + (Number(posting.completed_attempts) || 0),
    0
  )

  const completionRate = totalAttempts
    ? Math.round((completedAttempts / totalAttempts) * 100)
    : 0

  const recentCandidates = [...candidates]
    .sort(
      (a, b) =>
        new Date(b.created_at || 0) - new Date(a.created_at || 0)
    )
    .slice(0, 5)

  const recentPostings = [...postings]
    .sort(
      (a, b) =>
        new Date(b.created_at || 0) - new Date(a.created_at || 0)
    )
    .slice(0, 5)

  function formatDate(value) {
    if (!value) return 'Date unavailable'

    const date = new Date(value)

    return Number.isNaN(date.getTime())
      ? 'Date unavailable'
      : date.toLocaleDateString()
  }

  return (
    <>
      <section className="welcome-row">
        <div>
          <div className="eyebrow">
            <span /> RECRUITER COMMAND CENTER
          </div>

          <h1>
            Welcome back, <span>{firstName}</span> !
          </h1>

          <p>
            Track your interview opportunities and candidate engagement.
          </p>
        </div>

        <button
          className="primary-btn"
          onClick={() => setActivePage('sessions')}
        >
          + Create Interview
        </button>
      </section>

      {error && (
        <div className="sample-note">
          {error}
        </div>
      )}

      <section className="stats-grid">
        <StatCard
          icon="♙"
          label="Total candidates"
          value={loading ? '...' : String(totalCandidates)}
          change="Registered candidate accounts"
          tone="purple"
        />

        <StatCard
          icon="▤"
          label="Published interviews"
          value={loading ? '...' : String(publishedPostings)}
          change={`${postings.length} total postings`}
          tone="blue"
        />

        <StatCard
          icon="◉"
          label="Total attempts"
          value={loading ? '...' : String(totalAttempts)}
          change="Candidate interview attempts"
          tone="orange"
        />

        <StatCard
          icon="✓"
          label="Completed interviews"
          value={loading ? '...' : String(completedAttempts)}
          change={`${completionRate}% completion rate`}
          tone="green"
        />
      </section>

      <section className="dashboard-grid">
        <div className="content-card">
          <PageHeading
            title="Interview overview"
            description="Performance of your published opportunities"
          >
            <button
              className="text-button"
              onClick={() => setActivePage('sessions')}
            >
              View all
            </button>
          </PageHeading>

          {loading ? (
            <EmptyState
              icon="◷"
              title="Loading interviews..."
              description="Retrieving your posting information."
            />
          ) : recentPostings.length === 0 ? (
            <EmptyState
              icon="◉"
              title="No interview postings"
              description="Create your first interview opportunity."
            />
          ) : (
            <div className="activity-list">
              {recentPostings.map((posting) => (
                <div className="activity-item" key={posting.id}>
                  <span>◉</span>
                  <div>
                    <strong>{posting.title}</strong>
                    <p>
                      {posting.completed_attempts || 0} completed /
                      {' '}{posting.total_attempts || 0} attempts
                    </p>
                    <small>
                      {posting.is_published ? 'Published' : 'Unpublished'}
                      {' · '}
                      {formatDate(posting.scheduled_at)}
                    </small>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="content-card activity-card">
          <PageHeading
            title="Recent candidates"
            description="Recently registered candidates"
          >
            <button
              className="text-button"
              onClick={() => setActivePage('candidates')}
            >
              View all
            </button>
          </PageHeading>

          {loading ? (
            <EmptyState
              icon="◷"
              title="Loading candidates..."
              description="Retrieving candidate information."
            />
          ) : recentCandidates.length === 0 ? (
            <EmptyState
              icon="♙"
              title="No candidates found"
              description="Registered candidates will appear here."
            />
          ) : (
            <div className="activity-list">
              {recentCandidates.map((candidate) => (
                <div
                  className="activity-item"
                  key={candidate.candidate_id}
                >
                  <span>
                    {candidate.full_name?.charAt(0).toUpperCase() || 'C'}
                  </span>
                  <div>
                    <strong>{candidate.full_name}</strong>
                    <p>{candidate.email}</p>
                    <small>
                      {candidate.resume_count || 0} resumes
                      {' · '}
                      Joined {formatDate(candidate.created_at)}
                    </small>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      <section className="content-card quick-card">
        <PageHeading
          title="Quick actions"
          description="Manage your recruitment workspace"
        />

        <div className="quick-grid">
          <QuickAction
            icon="+"
            title="Create interview"
            description="Publish a new interview opportunity"
            onClick={() => setActivePage('sessions')}
          />

          <QuickAction
            icon="♙"
            title="Manage candidates"
            description="Browse registered candidates"
            onClick={() => setActivePage('candidates')}
          />

          <QuickAction
            icon="▥"
            title="View reports"
            description="Review candidate assessment reports"
            onClick={() => setActivePage('reports')}
          />
        </div>
      </section>
    </>
  )
}


// ==========================================
// RECRUITER PAGES
// ==========================================

function RecruiterCandidatesPage() {
  const [candidates, setCandidates] = useState([])
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [selectedCandidate, setSelectedCandidate] = useState(null)
  const [loadingProfile, setLoadingProfile] = useState(false)
  const [analysis, setAnalysis] = useState(null)
  const [analyzingId, setAnalyzingId] = useState(null)
  const [downloadingId, setDownloadingId] = useState(null)
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    let cancelled = false

    async function fetchCandidates() {
      setLoading(true)
      setError('')

      try {
        const response = await fetch(
          `${API_BASE}/recruiter/candidates?search=${encodeURIComponent(search)}`,
          {
            headers: getAuthHeaders(),
          }
        )

        const data = await response.json()

        if (!response.ok) {
          throw new Error(data.detail || 'Unable to load candidates')
        }

        if (!cancelled) {
          setCandidates(data.candidates || [])
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || 'Something went wrong')
        }
      } finally {
        if (!cancelled) {
          setLoading(false)
        }
      }
    }

    fetchCandidates()

    return () => {
      cancelled = true
    }
  }, [search, refreshKey])

  async function viewCandidate(candidateId) {
    setLoadingProfile(true)
    setError('')
    setAnalysis(null)

    try {
      const response = await fetch(
        `${API_BASE}/recruiter/candidates/${candidateId}`,
        {
          headers: getAuthHeaders(),
        }
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Unable to load candidate profile')
      }

      setSelectedCandidate(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoadingProfile(false)
    }
  }

  async function downloadResume(resumeId) {
    setDownloadingId(resumeId)
    setError('')

    try {
      const response = await fetch(
        `${API_BASE}/recruiter/resumes/${resumeId}/download`,
        {
          headers: {
            Authorization: `Bearer ${localStorage.getItem('smarthire_token')}`,
          },
        }
      )

      if (!response.ok) {
        const data = await response.json()
        throw new Error(data.detail || 'Resume download failed')
      }

      const blob = await response.blob()
      const url = window.URL.createObjectURL(blob)
      const link = document.createElement('a')

      link.href = url
      link.download = `candidate_resume_${resumeId}.pdf`
      document.body.appendChild(link)
      link.click()
      link.remove()

      window.URL.revokeObjectURL(url)
    } catch (err) {
      setError(err.message)
    } finally {
      setDownloadingId(null)
    }
  }

  async function analyzeResume(resumeId) {
    setAnalyzingId(resumeId)
    setAnalysis(null)
    setError('')

    try {
      const response = await fetch(
        `${API_BASE}/recruiter/resumes/${resumeId}/parse`,
        {
          headers: getAuthHeaders(),
        }
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Resume analysis failed')
      }

      setAnalysis({
        resumeId,
        data,
      })
    } catch (err) {
      setError(err.message)
    } finally {
      setAnalyzingId(null)
    }
  }

  function closeProfile() {
    setSelectedCandidate(null)
    setAnalysis(null)
  }

  return (
    <section className="content-card recruiter-candidates-page">
      <PageHeading
        title="Candidate Management"
        description="Discover candidates, review their profiles, and analyze their resumes."
      />

      <div className="candidate-toolbar">
        <div className="candidate-search">
          <span>⌕</span>
          <input
            type="search"
            placeholder="Search by name, email, education or bio..."
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </div>

        <button
          className="secondary-btn"
          onClick={() => setRefreshKey((value) => value + 1)}
          disabled={loading}
        >
          {loading ? 'Loading...' : 'Refresh'}
        </button>
      </div>

      {error && (
        <div className="resume-message error-message">
          {error}
        </div>
      )}

      <div className="candidate-results-heading">
        <div>
          <h3>Available Candidates</h3>
          <p>Candidate profiles and uploaded resumes</p>
        </div>

        <span className="candidate-count">
          {candidates.length} Candidates
        </span>
      </div>

      {loading ? (
        <div className="candidate-empty-state">
          Loading candidates...
        </div>
      ) : candidates.length === 0 ? (
        <div className="candidate-empty-state">
          <div className="candidate-empty-icon">♙</div>
          <h3>No candidates found</h3>
          <p>
            Registered candidates will appear here when they are available.
          </p>
        </div>
      ) : (
        <div className="candidate-grid">
          {candidates.map((candidate) => (
            <article
              className="candidate-card"
              key={candidate.candidate_id}
            >
              <div className="candidate-card-top">
                <div className="candidate-avatar">
                  {(candidate.full_name || 'C')
                    .trim()
                    .charAt(0)
                    .toUpperCase()}
                </div>

                <div className="candidate-card-identity">
                  <h3>{candidate.full_name}</h3>
                  <p>{candidate.email}</p>
                </div>
              </div>

              <div className="candidate-card-info">
                <div>
                  <span>Education</span>
                  <strong>
                    {candidate.profile?.education || 'Not provided'}
                  </strong>
                </div>

                <div>
                  <span>Experience</span>
                  <strong>
                    {candidate.profile?.experience_years ?? 0} years
                  </strong>
                </div>

                <div>
                  <span>Uploaded resumes</span>
                  <strong>{candidate.resume_count}</strong>
                </div>
              </div>

              {candidate.profile?.bio && (
                <p className="candidate-bio">
                  {candidate.profile.bio}
                </p>
              )}

              <div className="candidate-card-actions">
                <button
                  className="primary-btn"
                  onClick={() => viewCandidate(candidate.candidate_id)}
                  disabled={loadingProfile}
                >
                  View Profile
                </button>
              </div>
            </article>
          ))}
        </div>
      )}

      {selectedCandidate && (
        <div className="candidate-modal-overlay">
          <div className="candidate-modal">
            <div className="candidate-modal-header">
              <div>
                <h2>{selectedCandidate.full_name}</h2>
                <p>{selectedCandidate.email}</p>
              </div>

              <button
                className="candidate-close-btn"
                onClick={closeProfile}
              >
                x
              </button>
            </div>

            <div className="candidate-profile-details">
              <div>
                <span>Phone</span>
                <strong>
                  {selectedCandidate.profile?.phone || 'Not provided'}
                </strong>
              </div>

              <div>
                <span>Education</span>
                <strong>
                  {selectedCandidate.profile?.education || 'Not provided'}
                </strong>
              </div>

              <div>
                <span>Experience</span>
                <strong>
                  {selectedCandidate.profile?.experience_years ?? 0} years
                </strong>
              </div>

              <div>
                <span>Bio</span>
                <strong>
                  {selectedCandidate.profile?.bio || 'Not provided'}
                </strong>
              </div>
            </div>

            <div className="candidate-resumes-section">
              <h3>Uploaded Resumes</h3>

              {!selectedCandidate.resumes?.length ? (
                <p className="candidate-muted">
                  This candidate has not uploaded a resume yet.
                </p>
              ) : (
                selectedCandidate.resumes.map((resume) => (
                  <div className="recruiter-resume-item" key={resume.id}>
                    <div>
                      <strong>{resume.original_filename}</strong>
                      <span>
                        Uploaded:{' '}
                        {new Date(resume.uploaded_at).toLocaleDateString()}
                      </span>
                    </div>

                    <div className="recruiter-resume-actions">
                      <button
                        className="secondary-btn"
                        onClick={() => downloadResume(resume.id)}
                        disabled={downloadingId === resume.id}
                      >
                        {downloadingId === resume.id
                          ? 'Downloading...'
                          : 'Download'}
                      </button>

                      <button
                        className="primary-btn"
                        onClick={() => analyzeResume(resume.id)}
                        disabled={analyzingId === resume.id}
                      >
                        {analyzingId === resume.id
                          ? 'Analyzing...'
                          : 'AI Analyze'}
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>

            {analysis && (
              <div className="recruiter-analysis">
                <h3>AI Resume Analysis</h3>

                <div className="candidate-profile-details">
                  <div>
                    <span>Detected name</span>
                    <strong>{analysis.data.candidate_name || 'Not found'}</strong>
                  </div>

                  <div>
                    <span>Email</span>
                    <strong>{analysis.data.email || 'Not provided'}</strong>
                  </div>

                  <div>
                    <span>Phone</span>
                    <strong>{analysis.data.phone || 'Not provided'}</strong>
                  </div>

                  <div>
                    <span>Experience</span>
                    <strong>
                      {analysis.data.experience_years ?? 'Not specified'}
                      {analysis.data.experience_years != null ? ' years' : ''}
                    </strong>
                  </div>
                </div>

                <h4>Detected Skills</h4>
                <div className="recruiter-skill-list">
                  {analysis.data.skills?.length ? (
                    analysis.data.skills.map((skill, index) => (
                      <span key={`${skill}-${index}`}>{skill}</span>
                    ))
                  ) : (
                    <p>No skills detected.</p>
                  )}
                </div>

                <h4>Education</h4>
                <ul className="recruiter-analysis-list">
                  {analysis.data.education?.length ? (
                    analysis.data.education.map((item, index) => (
                      <li key={index}>{item}</li>
                    ))
                  ) : (
                    <li>No education details detected.</li>
                  )}
                </ul>

                <h4>Experience Details</h4>
                <ul className="recruiter-analysis-list">
                  {analysis.data.experience_details?.length ? (
                    analysis.data.experience_details.map((item, index) => (
                      <li key={index}>{item}</li>
                    ))
                  ) : (
                    <li>No experience details detected.</li>
                  )}
                </ul>

                <h4>Resume Summary</h4>
                <p className="recruiter-analysis-summary">
                  {analysis.data.summary || 'No summary available.'}
                </p>
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  )
}


function RecruiterTemplatesPage() {
  const emptyForm = {
    title: '',
    description: '',
    category: 'Technical',
    difficulty: 'Medium',
    duration_minutes: 30,
    questions: [{ question: '' }],
  }

  const [templates, setTemplates] = useState([])
  const [formData, setFormData] = useState(emptyForm)
  const [search, setSearch] = useState('')
  const [categoryFilter, setCategoryFilter] = useState('All')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [generatingQuestions, setGeneratingQuestions] = useState(false)
const [jobRole, setJobRole] = useState('')
const [requiredSkills, setRequiredSkills] = useState('')
const [questionCount, setQuestionCount] = useState(5)
  const [error, setError] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [editingId, setEditingId] = useState(null)

  async function fetchTemplates() {
    setLoading(true)
    setError('')

    try {
      const response = await fetch(
        `${API_BASE}/recruiter/templates`,
        { headers: getAuthHeaders() }
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Unable to load templates')
      }

      setTemplates(data)
    } catch (err) {
      setError(err.message || 'Unable to load templates')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchTemplates()
  }, [])

  function updateField(field, value) {
    setFormData((previous) => ({
      ...previous,
      [field]: value,
    }))
  }
  function handleTemplateChange(templateId) {
  const selectedTemplate = templates.find(
    (template) => String(template.id) === templateId
  )

  setFormData((previous) => ({
    ...previous,
    template_id: templateId,
    title: selectedTemplate ? selectedTemplate.title : previous.title,
    duration_minutes: selectedTemplate
      ? selectedTemplate.duration_minutes
      : previous.duration_minutes,
  }))
}

  function updateQuestion(index, value) {
  setFormData((previous) => ({
    ...previous,
    questions: previous.questions.map((item, i) =>
      i === index ? { ...item, question: value } : item
    ),
  }))
}

  function addQuestion() {
    setFormData((previous) => ({
      ...previous,
      questions: [...previous.questions, { question: '' }],
    }))
  }

  function removeQuestion(index) {
    setFormData((previous) => ({
      ...previous,
      questions: previous.questions.filter((_, i) => i !== index),
    }))
  }

  function openCreateForm() {
    setEditingId(null)
    setFormData({
      ...emptyForm,
      questions: [{ question: '' }],
    })
    setError('')
    setShowForm(true)
  }

  function openEditForm(template) {
    setEditingId(template.id)
    setFormData({
      title: template.title,
      description: template.description || '',
      category: template.category,
      difficulty: template.difficulty,
      duration_minutes: template.duration_minutes,
      questions: template.questions?.length
  ? template.questions.map((item) => ({
      question: item.question,
      suggested_answer: item.suggested_answer || '',
      evaluation_criteria: item.evaluation_criteria || [],
    }))
  : [{ question: '' }],
    })
    setError('')
    setShowForm(true)
  }

  function closeForm() {
    setShowForm(false)
    setEditingId(null)
    setFormData(emptyForm)
    setError('')
  }


async function generateQuestions() {
  if (!jobRole.trim()) {
    setError('Please enter a job role before generating questions.')
    return
  }

  setGeneratingQuestions(true)
  setError('')

  try {
    const response = await fetch(
      `${API_BASE}/recruiter/templates/generate-questions`,
      {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify({
          job_role: jobRole.trim(),
          required_skills: requiredSkills
            .split(',')
            .map((skill) => skill.trim())
            .filter(Boolean),
          category: formData.category,
          difficulty: formData.difficulty,
          question_count: Number(questionCount),
        }),
      }
    )

    const data = await response.json()

    if (!response.ok) {
      throw new Error(data.detail || 'AI question generation failed.')
    }

    setFormData((previous) => ({
      ...previous,
      questions: data.questions,
    }))
  } catch (err) {
    setError(err.message || 'AI question generation failed.')
  } finally {
    setGeneratingQuestions(false)
  }
}


  async function saveTemplate(event) {
    event.preventDefault()
    setSaving(true)
    setError('')

    const payload = {
      ...formData,
      duration_minutes: Number(formData.duration_minutes),
      questions: formData.questions.filter(
        (item) => item.question.trim().length > 0
      ),
    }

    try {
      const response = await fetch(
        editingId
          ? `${API_BASE}/recruiter/templates/${editingId}`
          : `${API_BASE}/recruiter/templates`,
        {
          method: editingId ? 'PUT' : 'POST',
          headers: getAuthHeaders(),
          body: JSON.stringify(payload),
        }
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Unable to save template')
      }

      closeForm()
      await fetchTemplates()
    } catch (err) {
      setError(
        Array.isArray(err.message)
          ? err.message.join(', ')
          : err.message || 'Unable to save template'
      )
    } finally {
      setSaving(false)
    }
  }

  async function deleteTemplate(templateId) {
    if (!window.confirm('Are you sure you want to delete this template?')) {
      return
    }

    setError('')

    try {
      const response = await fetch(
        `${API_BASE}/recruiter/templates/${templateId}`,
        {
          method: 'DELETE',
          headers: getAuthHeaders(),
        }
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Unable to delete template')
      }

      await fetchTemplates()
    } catch (err) {
      setError(err.message || 'Unable to delete template')
    }
  }

  const filteredTemplates = templates.filter((template) => {
    const matchesSearch =
      template.title.toLowerCase().includes(search.toLowerCase()) ||
      (template.description || '').toLowerCase().includes(search.toLowerCase())

    const matchesCategory =
      categoryFilter === 'All' || template.category === categoryFilter

    return matchesSearch && matchesCategory
  })

  return (
    <section className="content-card recruiter-templates-page">
      <PageHeading
        title="Interview Templates"
        description="Create, organize and manage reusable interview templates."
      >
        <button className="primary-btn" onClick={openCreateForm}>
          + New Template
        </button>
      </PageHeading>

      {error && (
        <div className="resume-message error-message">
          {error}
        </div>
      )}

      <div className="template-toolbar">
        <input
          type="search"
          placeholder="Search interview templates..."
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />

        <select
          value={categoryFilter}
          onChange={(event) => setCategoryFilter(event.target.value)}
        >
          <option value="All">All Categories</option>
          <option value="Technical">Technical</option>
          <option value="HR">HR</option>
          <option value="Behavioral">Behavioral</option>
          <option value="Aptitude">Aptitude</option>
        </select>

        <button
          className="secondary-btn"
          onClick={fetchTemplates}
          disabled={loading}
        >
          {loading ? 'Loading...' : 'Refresh'}
        </button>
      </div>

      <div className="template-results-heading">
        <div>
          <h3>Your Interview Templates</h3>
          <p>Manage your reusable interview question sets.</p>
        </div>

        <span>{templates.length} Templates</span>
      </div>

      {loading ? (
        <div className="template-empty-state">
          Loading interview templates...
        </div>
      ) : filteredTemplates.length === 0 ? (
        <div className="template-empty-state">
          <div className="template-empty-icon">▤</div>
          <h3>
            {templates.length === 0
              ? 'No interview templates yet'
              : 'No matching templates'}
          </h3>
          <p>
            Create a Technical, HR, Behavioral or Aptitude interview template.
          </p>
          {templates.length === 0 && (
            <button className="primary-btn" onClick={openCreateForm}>
              Create First Template
            </button>
          )}
        </div>
      ) : (
        <div className="template-grid">
          {filteredTemplates.map((template) => (
            <article className="template-card" key={template.id}>
              <div className="template-card-header">
                <span className="template-category">
                  {template.category}
                </span>
                <span className={`template-difficulty ${template.difficulty.toLowerCase()}`}>
                  {template.difficulty}
                </span>
              </div>

              <h3>{template.title}</h3>

              <p className="template-description">
                {template.description || 'No description provided.'}
              </p>

              <div className="template-meta">
                <span>◷ {template.duration_minutes} minutes</span>
                <span>
                  {template.questions?.length || 0} Questions
                </span>
              </div>

              <div className="template-card-actions">
                <button
                  className="secondary-btn"
                  onClick={() => openEditForm(template)}
                >
                  Edit
                </button>

                <button
                  className="template-delete-btn"
                  onClick={() => deleteTemplate(template.id)}
                >
                  Delete
                </button>
              </div>
            </article>
          ))}
        </div>
      )}

      {showForm && (
        <div className="template-modal-overlay">
          <div className="template-modal">
            <div className="template-modal-header">
              <div>
                <h2>
                  {editingId ? 'Edit Interview Template' : 'Create Interview Template'}
                </h2>
                <p>Configure your interview and add questions.</p>
              </div>

              <button
                type="button"
                className="candidate-close-btn"
                onClick={closeForm}
              >
                x
              </button>
            </div>

            <form onSubmit={saveTemplate}>
              <div className="template-form-grid">
                <label>
                  Template Title *
                  <input
                    type="text"
                    required
                    minLength={3}
                    maxLength={200}
                    placeholder="Example: Python Developer Interview"
                    value={formData.title}
                    onChange={(event) =>
                      updateField('title', event.target.value)
                    }
                  />
                </label>

                <label>
                  Category *
                  <select
                    value={formData.category}
                    onChange={(event) =>
                      updateField('category', event.target.value)
                    }
                  >
                    <option value="Technical">Technical</option>
                    <option value="HR">HR</option>
                    <option value="Behavioral">Behavioral</option>
                    <option value="Aptitude">Aptitude</option>
                  </select>
                </label>

                <label>
                  Difficulty *
                  <select
                    value={formData.difficulty}
                    onChange={(event) =>
                      updateField('difficulty', event.target.value)
                    }
                  >
                    <option value="Easy">Easy</option>
                    <option value="Medium">Medium</option>
                    <option value="Hard">Hard</option>
                  </select>
                </label>

                <label>
                  Duration (minutes) *
                  <input
                    type="number"
                    required
                    min="5"
                    max="180"
                    value={formData.duration_minutes}
                    onChange={(event) =>
                      updateField('duration_minutes', event.target.value)
                    }
                  />
                </label>
              </div>

              <label className="template-description-field">
                Description
                <textarea
                  rows="3"
                  maxLength={2000}
                  placeholder="Describe the purpose of this interview..."
                  value={formData.description}
                  onChange={(event) =>
                    updateField('description', event.target.value)
                  }
                />
              </label>

<div className="template-ai-generator">
  <div className="template-ai-header">
    <div>
      <h3>* AI Question Generator</h3>
      <p>Generate interview questions using Gemini AI.</p>
    </div>
    <span className="template-ai-badge">GEMINI AI</span>
  </div>

  <div className="template-ai-fields">
    <label>
      Job Role *
      <input
        type="text"
        placeholder="e.g. Python Developer"
        value={jobRole}
        onChange={(event) => setJobRole(event.target.value)}
      />
    </label>

    <label>
      Required Skills
      <input
        type="text"
        placeholder="Python, FastAPI, SQL, React"
        value={requiredSkills}
        onChange={(event) => setRequiredSkills(event.target.value)}
      />
    </label>

    <label>
      Number of Questions
      <select
        value={questionCount}
        onChange={(event) => setQuestionCount(Number(event.target.value))}
      >
        {[5, 10, 15, 20].map((count) => (
          <option key={count} value={count}>
            {count} Questions
          </option>
        ))}
      </select>
    </label>
  </div>

  <button
    type="button"
    className="primary-btn template-ai-generate-btn"
    onClick={generateQuestions}
    disabled={generatingQuestions}
  >
    {generatingQuestions ? '* Generating Questions...' : '* Generate with AI'}
  </button>
</div>


              <div className="template-questions-section">
                <div className="template-questions-heading">
                  <div>
                    <h3>Interview Questions</h3>
                    <p>Add the questions candidates will answer.</p>
                  </div>

                  <button
                    type="button"
                    className="secondary-btn"
                    onClick={addQuestion}
                  >
                    + Add Question
                  </button>
                </div>

                {formData.questions.map((item, index) => (
                  <div className="template-question-row" key={index}>
                    <span>{index + 1}.</span>

                    <textarea
                      required
                      minLength={3}
                      maxLength={1000}
                      rows="2"
                      placeholder={`Enter interview question ${index + 1}`}
                      value={item.question}
                      onChange={(event) =>
                        updateQuestion(index, event.target.value)
                      }
                    />

                    <button
                      type="button"
                      className="template-remove-question"
                      onClick={() => removeQuestion(index)}
                      disabled={formData.questions.length === 1}
                      title="Remove question"
                    >
                      x
                    </button>
                  </div>
                ))}
              </div>

              <div className="template-form-actions">
                <button
                  type="button"
                  className="secondary-btn"
                  onClick={closeForm}
                  disabled={saving}
                >
                  Cancel
                </button>

                <button
                  type="submit"
                  className="primary-btn"
                  disabled={saving}
                >
                  {saving
                    ? 'Saving...'
                    : editingId
                      ? 'Update Template'
                      : 'Save Template'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </section>
  )
}



function RecruiterSessionsPage() {
  function getLocalDateTime(date) {
    const offset = date.getTimezoneOffset() * 60000
    return new Date(date.getTime() - offset)
      .toISOString()
      .slice(0, 16)
  }

  function getDefaultSchedule() {
    return getLocalDateTime(new Date(Date.now() + 60 * 60 * 1000))
  }

  const emptyForm = {
    template_id: '',
    title: '',
    scheduled_at: getDefaultSchedule(),
    duration_minutes: 30,
    notes: '',
    is_published: true,
  }

  const [sessions, setSessions] = useState([])
  const [templates, setTemplates] = useState([])
  const [formData, setFormData] = useState(emptyForm)
  const [filter, setFilter] = useState('all')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [refreshKey, setRefreshKey] = useState(0)
  const [updatingId, setUpdatingId] = useState(null)
  const [rescheduleValues, setRescheduleValues] = useState({})

  useEffect(() => {
    let cancelled = false

    async function loadData() {
      setLoading(true)
      setError('')

      try {
        const [postingResponse, templateResponse] = await Promise.all([
          fetch(`${API_BASE}/recruiter/postings`, {
            headers: getAuthHeaders(),
          }),
          fetch(`${API_BASE}/recruiter/templates`, {
            headers: getAuthHeaders(),
          }),
        ])

        const [postingData, templateData] = await Promise.all([
          postingResponse.json(),
          templateResponse.json(),
        ])

        if (!postingResponse.ok) {
          throw new Error(
            postingData.detail || 'Unable to load interview postings'
          )
        }

        if (!templateResponse.ok) {
          throw new Error(
            templateData.detail || 'Unable to load templates'
          )
        }

        if (!cancelled) {
          setSessions(postingData)
          setTemplates(templateData)
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || 'Unable to load posting data')
        }
      } finally {
        if (!cancelled) {
          setLoading(false)
        }
      }
    }

    loadData()

    return () => {
      cancelled = true
    }
  }, [refreshKey])

  function updateField(field, value) {
    setFormData((previous) => ({
      ...previous,
      [field]: value,
    }))
  }

  function handleTemplateChange(templateId) {
    const selectedTemplate = templates.find(
      (template) => String(template.id) === String(templateId)
    )

    setFormData((previous) => ({
      ...previous,
      template_id: templateId,
      title: selectedTemplate
        ? selectedTemplate.title
        : previous.title,
      duration_minutes: selectedTemplate
        ? selectedTemplate.duration_minutes
        : previous.duration_minutes,
    }))
  }

  async function createSession(event) {
    event.preventDefault()
    setSaving(true)
    setError('')
    setSuccess('')

    try {
      const payload = {
        template_id: Number(formData.template_id),
        title: formData.title.trim(),
        scheduled_at: new Date(formData.scheduled_at).toISOString(),
        duration_minutes: Number(formData.duration_minutes),
        notes: formData.notes,
        is_published: formData.is_published,
      }

      const response = await fetch(`${API_BASE}/recruiter/postings`, {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify(payload),
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Unable to create interview posting')
      }

      setSuccess(
        data.is_published
          ? 'Interview published successfully for all candidates!'
          : 'Interview saved as a draft.'
      )

      setFormData(emptyForm)
      setShowForm(false)
      setRefreshKey((value) => value + 1)
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  async function updatePosting(postingId, updates, message) {
    setUpdatingId(postingId)
    setError('')
    setSuccess('')

    try {
      const response = await fetch(
        `${API_BASE}/recruiter/postings/${postingId}`,
        {
          method: 'PUT',
          headers: getAuthHeaders(),
          body: JSON.stringify(updates),
        }
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Unable to update posting')
      }

      setSuccess(message)
      setRefreshKey((value) => value + 1)
    } catch (err) {
      setError(err.message)
    } finally {
      setUpdatingId(null)
    }
  }

  async function archivePosting(postingId) {
    if (
      !window.confirm(
        'Archive this interview posting? Existing candidate attempts will be preserved.'
      )
    ) {
      return
    }

    setUpdatingId(postingId)
    setError('')
    setSuccess('')

    try {
      const response = await fetch(
        `${API_BASE}/recruiter/postings/${postingId}`,
        {
          method: 'DELETE',
          headers: getAuthHeaders(),
        }
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Unable to archive posting')
      }

      setSuccess('Interview posting archived. Existing attempts are preserved.')
      setRefreshKey((value) => value + 1)
    } catch (err) {
      setError(err.message)
    } finally {
      setUpdatingId(null)
    }
  }


  async function deleteSession(sessionId) {
    const confirmed = window.confirm(
      'Permanently delete this interview session and all its answers? This action cannot be undone.'
    )

    if (!confirmed) return

    setUpdatingId(sessionId)
    setError('')
    setSuccess('')

    try {
      const response = await fetch(
        `${API_BASE}/recruiter/sessions/${sessionId}/permanent`,
        {
          method: 'DELETE',
          headers: getAuthHeaders(),
        }
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Unable to delete interview session')
      }

      setSuccess('Interview session permanently deleted.')
      setRefreshKey((value) => value + 1)
    } catch (err) {
      setError(err.message)
    } finally {
      setUpdatingId(null)
    }
  }

  function formatDate(value) {
    return new Date(value).toLocaleString([], {
      dateStyle: 'medium',
      timeStyle: 'short',
    })
  }

  function getTemplateName(templateId) {
    if (!templateId) return 'Template unavailable'

    return (
      templates.find((item) => item.id === templateId)?.title ||
      'Template unavailable'
    )
  }

  const filteredSessions =
    filter === 'all'
      ? sessions
      : sessions.filter((session) => session.status === filter)

  const counts = {
    all: sessions.length,
    published: sessions.filter((s) => s.status === 'published').length,
    draft: sessions.filter((s) => s.status === 'draft').length,
    archived: sessions.filter((s) => s.status === 'archived').length,
  }

  return (
    <section className="content-card session-page">
      <PageHeading
        title="Interview Opportunities"
        description="Publish interview opportunities for all registered candidates and track their independent attempts."
      >
        <button
          className="primary-btn"
          onClick={() => {
            setShowForm((value) => !value)
            setError('')
            setSuccess('')
          }}
        >
          {showForm ? 'Close form' : '+ Create Interview'}
        </button>
      </PageHeading>

      {error && <div className="session-alert session-error">{error}</div>}

      {success && (
        <div className="session-alert session-success">{success}</div>
      )}

      {showForm && (
        <form className="session-form" onSubmit={createSession}>
          <h3>Create a Public Interview Opportunity</h3>

          <p>
            Published interviews are visible to all eligible registered
            candidates. No individual candidate assignment is required.
          </p>

          <div className="session-form-grid">
            <label>
              Interview Template *
              <select
                required
                value={formData.template_id}
                onChange={(e) => handleTemplateChange(e.target.value)}
              >
                <option value="">Select interview template</option>
                {templates.map((template) => (
                  <option key={template.id} value={template.id}>
                    {template.title}
                  </option>
                ))}
              </select>
            </label>

            <label>
              Duration (minutes) *
              <select
                required
                value={formData.duration_minutes}
                onChange={(e) =>
                  updateField('duration_minutes', e.target.value)
                }
              >
                {[5, 15, 30, 45, 60, 90, 120, 180].map((minutes) => (
                  <option key={minutes} value={minutes}>
                    {minutes} minutes
                  </option>
                ))}
              </select>
            </label>

            <label className="session-full-width">
              Interview Title *
              <input
                required
                minLength={3}
                maxLength={200}
                value={formData.title}
                onChange={(e) => updateField('title', e.target.value)}
                placeholder="e.g. Python Developer Interview"
              />
            </label>

            <label>
              Date and Time *
              <input
                type="datetime-local"
                required
                value={formData.scheduled_at}
                onChange={(e) =>
                  updateField('scheduled_at', e.target.value)
                }
              />
            </label>

            <label className="session-full-width">
              Notes
              <textarea
                rows={3}
                maxLength={2000}
                value={formData.notes}
                onChange={(e) => updateField('notes', e.target.value)}
                placeholder="Add interview instructions or notes..."
              />
            </label>

            <label className="session-full-width">
              <input
                type="checkbox"
                checked={formData.is_published}
                onChange={(e) =>
                  updateField('is_published', e.target.checked)
                }
              />
              Publish immediately for all candidates
            </label>
          </div>

          <div className="session-form-actions">
            <button
              type="button"
              className="secondary-btn"
              onClick={() => setShowForm(false)}
            >
              Cancel
            </button>

            <button
              type="submit"
              className="primary-btn"
              disabled={saving || templates.length === 0}
            >
              {saving
                ? 'Saving...'
                : formData.is_published
                  ? 'Publish Interview'
                  : 'Save Draft'}
            </button>
          </div>
        </form>
      )}

      <div className="session-stats">
        {[
          ['all', 'Total'],
          ['published', 'Published'],
          ['draft', 'Drafts'],
          ['archived', 'Archived'],
        ].map(([value, label]) => (
          <button
            type="button"
            key={value}
            className={`session-stat ${filter === value ? 'active' : ''}`}
            onClick={() => setFilter(value)}
          >
            <strong>{counts[value]}</strong>
            <span>{label}</span>
          </button>
        ))}
      </div>

      <div className="session-list-heading">
        <div>
          <h3>Interview Postings</h3>
          <p>Monitor candidate participation and interview progress.</p>
        </div>

        <button
          className="secondary-btn"
          onClick={() => setRefreshKey((value) => value + 1)}
        >
          Refresh
        </button>
      </div>

      {loading ? (
        <p className="session-muted">Loading interview postings...</p>
      ) : filteredSessions.length === 0 ? (
        <EmptyState
          icon="◉"
          title="No interview postings found"
          description={
            filter === 'all'
              ? 'Create your first public interview opportunity.'
              : `There are no ${filter} postings.`
          }
        />
      ) : (
        <div className="session-list">
          {filteredSessions.map((session) => (
            <article className="session-card" key={session.id}>
              <div className="session-card-top">
                <div>
                  <span className={`session-status ${session.status}`}>
                    {session.status}
                  </span>
                  <h3>{session.title}</h3>
                  <p>
                    Open to all eligible candidates
                  </p>
                </div>

                <span className="session-id">#{session.id}</span>
              </div>

              <div className="session-details">
                <div>
                  <span>Scheduled</span>
                  <strong>{formatDate(session.scheduled_at)}</strong>
                </div>

                <div>
                  <span>Duration</span>
                  <strong>{session.duration_minutes} minutes</strong>
                </div>

                <div>
                  <span>Template</span>
                  <strong>{getTemplateName(session.template_id)}</strong>
                </div>

                <div>
                  <span>Total Attempts</span>
                  <strong>{session.total_attempts ?? 0}</strong>
                </div>

                <div>
                  <span>Completed Attempts</span>
                  <strong>{session.completed_attempts ?? 0}</strong>
                </div>
              </div>

              {session.notes && (
                <p className="session-notes">{session.notes}</p>
              )}

              {session.status !== 'archived' && (
                <div className="session-actions">
                  <label>
                    Reschedule
                    <input
                      type="datetime-local"
                      value={
                        rescheduleValues[session.id] ??
                        getLocalDateTime(new Date(session.scheduled_at))
                      }
                      onChange={(e) =>
                        setRescheduleValues((previous) => ({
                          ...previous,
                          [session.id]: e.target.value,
                        }))
                      }
                    />
                  </label>

                  <button
                    className="secondary-btn"
                    disabled={updatingId === session.id}
                    onClick={() =>
                      updatePosting(
                        session.id,
                        {
                          scheduled_at: new Date(
                            rescheduleValues[session.id] ??
                              getLocalDateTime(
                                new Date(session.scheduled_at)
                              )
                          ).toISOString(),
                        },
                        'Interview posting rescheduled successfully.'
                      )
                    }
                  >
                    Reschedule
                  </button>

                  <button
                    className="secondary-btn"
                    disabled={updatingId === session.id}
                    onClick={() =>
                      updatePosting(
                        session.id,
                        { is_published: session.status !== 'published' },
                        session.status === 'published'
                          ? 'Interview unpublished successfully.'
                          : 'Interview published for all candidates!'
                      )
                    }
                  >
                    {session.status === 'published'
                      ? 'Unpublish'
                      : 'Publish'}
                  </button>

                  <button
                    className="session-cancel-btn"
                    disabled={updatingId === session.id}
                    onClick={() => archivePosting(session.id)}
                  >
                    Archive Posting
                  </button>
                </div>
              )}
            </article>
          ))}
        </div>
      )}
    </section>
  )
}



function RecruiterReportsPage() {
  const [postings, setPostings] = useState([])
  const [selectedPostingId, setSelectedPostingId] = useState('')
  const [reportData, setReportData] = useState(null)
  const [selectedAttempt, setSelectedAttempt] = useState(null)

  const [loading, setLoading] = useState(true)
  const [reportLoading, setReportLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false

    async function loadPostings() {
      setLoading(true)
      setError('')

      try {
        const response = await fetch(
          `${API_BASE}/recruiter/postings`,
          { headers: getAuthHeaders() }
        )

        const data = await response.json().catch(() => [])

        if (!response.ok) {
          throw new Error(data.detail || 'Unable to load postings.')
        }

        if (!cancelled) {
          const items = Array.isArray(data) ? data : []
          setPostings(items)

          if (items.length > 0) {
            setSelectedPostingId(String(items[0].id))
          }
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || 'Unable to load postings.')
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    loadPostings()

    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    if (!selectedPostingId) {
      setReportData(null)
      return
    }

    let cancelled = false

    async function loadReports() {
      setReportLoading(true)
      setError('')
      setReportData(null)
      setSelectedAttempt(null)

      try {
        const response = await fetch(
          `${API_BASE}/recruiter/postings/${selectedPostingId}/reports`,
          { headers: getAuthHeaders() }
        )

        const data = await response.json().catch(() => ({}))

        if (!response.ok) {
          throw new Error(data.detail || 'Unable to load assessment reports.')
        }

        if (!cancelled) setReportData(data)
      } catch (err) {
        if (!cancelled) {
          setError(err.message || 'Unable to load reports.')
        }
      } finally {
        if (!cancelled) setReportLoading(false)
      }
    }

    loadReports()

    return () => {
      cancelled = true
    }
  }, [selectedPostingId])

  const reports = reportData?.reports || []

  const averageScore = reports.length > 0
    ? Math.round(
        reports.reduce(
          (sum, item) => sum + (Number(item.percentage) || 0), 0
        ) / reports.length
      )
    : 0

  const selectedPosting = postings.find(
    (item) => String(item.id) === selectedPostingId
  )

  return (
    <section className="content-card">
      <PageHeading
        title="Reports & Analytics"
        description="Review candidate assessment results and AI-generated interview feedback."
      />

      {loading ? (
        <p>Loading interview postings...</p>
      ) : error && !reportLoading ? (
        <div className="empty-state">
          <p>{error}</p>
          <button
            className="primary-btn"
            onClick={() => setSelectedPostingId((id) => id)}
          >
            Retry
          </button>
        </div>
      ) : postings.length === 0 ? (
        <EmptyState
          icon="▥"
          title="No interview postings found"
          description="Create an interview posting before reviewing candidate reports."
        />
      ) : (
        <>
          <div style={{ marginTop: '24px', maxWidth: '500px' }}>
            <label style={{ display: 'block', marginBottom: '8px' }}>
              Select Interview Posting
            </label>

            <select
              value={selectedPostingId}
              onChange={(event) => setSelectedPostingId(event.target.value)}
              style={{
  width: '100%',
  padding: '12px',
  borderRadius: '8px',
  border: '1px solid var(--border-color)',
  background: 'var(--card-bg)',
  color: 'inherit',
  colorScheme: 'inherit',
}}
            >
              {postings.map((posting) => (
                <option key={posting.id} value={String(posting.id)}>
                  {posting.title}
                </option>
              ))}
            </select>
          </div>

          {reportLoading ? (
            <p style={{ marginTop: '24px' }}>
              Loading candidate assessment reports...
            </p>
          ) : error ? (
            <p style={{ color: '#dc2626', marginTop: '20px' }}>
              {error}
            </p>
          ) : reportData ? (
            <>
              <div style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))',
                gap: '16px',
                marginTop: '24px',
              }}>
                <div className="interview-card" style={{ padding: '20px' }}>
                  <p>Completed Assessments</p>
                  <h2>{reportData.total_completed ?? reports.length}</h2>
                </div>

                <div className="interview-card" style={{ padding: '20px' }}>
                  <p>Average Candidate Score</p>
                  <h2>{averageScore}%</h2>
                </div>

                <div className="interview-card" style={{ padding: '20px' }}>
                  <p>Interview Posting</p>
                  <h3>{selectedPosting?.title || reportData.posting_title}</h3>
                </div>
              </div>

              <h3 style={{ marginTop: '30px' }}>
                Candidate Assessment Results
              </h3>

              {reports.length === 0 ? (
                <EmptyState
                  icon="▥"
                  title="No completed assessments"
                  description="Candidate reports will appear here after candidates submit their interviews."
                />
              ) : (
                <div style={{
                  display: 'grid',
                  gap: '16px',
                  marginTop: '16px',
                }}>
                  {reports.map((item) => (
                    <article
                      className="interview-card"
                      key={item.attempt_id}
                      style={{ padding: '20px' }}
                    >
                      <div style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        flexWrap: 'wrap',
                        gap: '12px',
                      }}>
                        <div>
                          <h3>Candidate #{item.candidate_id}</h3>
                          <p>Attempt ID: {item.attempt_id}</p>
                        </div>

                        <div style={{ textAlign: 'right' }}>
                          <h2 style={{ margin: 0 }}>
                            {item.percentage}%
                          </h2>
                          <p>
                            {item.score}/{item.max_score} marks
                          </p>
                        </div>
                      </div>

                      <button
                        className="primary-btn"
                        style={{ marginTop: '12px' }}
                        onClick={() =>
                          setSelectedAttempt(
                            selectedAttempt?.attempt_id === item.attempt_id
                              ? null
                              : item
                          )
                        }
                      >
                        {selectedAttempt?.attempt_id === item.attempt_id
                          ? 'Hide Detailed Report'
                          : 'View Detailed Report'}
                      </button>

                      <button
                        className="secondary-btn"
                        style={{ marginTop: '12px', marginLeft: '8px' }}
                        onClick={async () => {
                          try {
                            const response = await fetch(
                              `${API_BASE}/recruiter/postings/${selectedPostingId}/reports/${item.attempt_id}/download`,
                              { headers: getAuthHeaders() }
                            )

                            if (!response.ok) {
                              const data = await response.json().catch(() => ({}))
                              throw new Error(data.detail || 'Unable to download PDF.')
                            }

                            const blob = await response.blob()
                            const url = window.URL.createObjectURL(blob)
                            const link = document.createElement('a')
                            link.href = url
                            link.download = `smarthire_candidate_${item.candidate_id}_attempt_${item.attempt_id}.pdf`
                            document.body.appendChild(link)
                            link.click()
                            link.remove()
                            window.URL.revokeObjectURL(url)
                          } catch (err) {
                            setError(err.message || 'PDF download failed.')
                          }
                        }}
                      >
                        Download Candidate PDF
                      </button>

                      {selectedAttempt?.attempt_id === item.attempt_id && (
                        <div style={{
                          marginTop: '20px',
                          paddingTop: '16px',
                          borderTop: '1px solid var(--border-color, #ddd)',
                        }}>
                          <h4>Assessment Summary</h4>
                          <p>{item.summary || 'No summary available.'}</p>

                          <h4>Question-wise Evaluation</h4>

                          {(item.question_results || []).map(
                            (result, index) => (
                              <div
                                key={index}
                                style={{
                                  padding: '14px 0',
                                  borderTop: '1px solid var(--border-color, #ddd)',
                                }}
                              >
                                <strong>
                                  Question {index + 1}: {result.question}
                                </strong>

                                <p>
                                  Candidate Answer:{' '}
                                  {result.candidate_answer || 'Not answered'}
                                </p>

                                <p>Score: {result.score}/10</p>

                                <p>
                                  Feedback: {result.feedback}
                                </p>

                                {result.improvement_suggestion && (
                                  <p>
                                    Improvement: {result.improvement_suggestion}
                                  </p>
                                )}
                              </div>
                            )
                          )}

                          <h4>Strengths</h4>
                          {(item.strengths || []).length > 0 ? (
                            <ul>
                              {item.strengths.map((value, index) => (
                                <li key={index}>{value}</li>
                              ))}
                            </ul>
                          ) : (
                            <p>No strengths identified.</p>
                          )}

                          <h4>Areas for Improvement</h4>
                          {(item.improvement_areas || []).length > 0 ? (
                            <ul>
                              {item.improvement_areas.map((value, index) => (
                                <li key={index}>{value}</li>
                              ))}
                            </ul>
                          ) : (
                            <p>No improvement areas listed.</p>
                          )}
                        </div>
                      )}
                    </article>
                  ))}
                </div>
              )}
            </>
          ) : null}
        </>
      )}
    </section>
  )
}

function AdminDashboard({ user, setActivePage }) {
  const firstName =
    user?.full_name?.trim().split(/\s+/)[0] || 'Admin'

  const [users, setUsers] = useState([])
  const [pendingRecruiters, setPendingRecruiters] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false

    async function loadDashboard() {
      try {
        setLoading(true)
        setError('')

        const [usersResponse, pendingResponse] = await Promise.all([
          fetch(`${API_BASE}/admin/users`, {
            headers: getAuthHeaders(),
          }),
          fetch(`${API_BASE}/admin/recruiters/pending`, {
            headers: getAuthHeaders(),
          }),
        ])

        const [usersData, pendingData] = await Promise.all([
          usersResponse.json().catch(() => []),
          pendingResponse.json().catch(() => []),
        ])

        if (!usersResponse.ok) {
          throw new Error(
            usersData.detail || 'Unable to load users.'
          )
        }

        if (!pendingResponse.ok) {
          throw new Error(
            pendingData.detail || 'Unable to load pending applications.'
          )
        }

        if (!cancelled) {
          setUsers(Array.isArray(usersData) ? usersData : [])
          setPendingRecruiters(
            Array.isArray(pendingData) ? pendingData : []
          )
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || 'Unable to load admin dashboard.')
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    loadDashboard()

    return () => {
      cancelled = true
    }
  }, [])

  const candidates = users.filter(
    (item) => item.role === 'candidate'
  )

  const recruiters = users.filter(
    (item) => item.role === 'recruiter'
  )

  const admins = users.filter(
    (item) => item.role === 'admin'
  )

  const activeUsers = users.filter(
    (item) => item.is_active
  ).length

  const recentUsers = [...users]
    .sort(
      (a, b) =>
        new Date(b.created_at || 0) - new Date(a.created_at || 0)
    )
    .slice(0, 6)

  function formatDate(value) {
    if (!value) return 'Date unavailable'

    const date = new Date(value)

    return Number.isNaN(date.getTime())
      ? 'Date unavailable'
      : date.toLocaleDateString()
  }

  return (
    <>
      <section className="welcome-row">
        <div>
          <div className="eyebrow">
            <span /> PLATFORM ADMINISTRATION
          </div>

          <h1>
            Welcome back, <span>{firstName}</span>!
          </h1>

          <p>
            Monitor users, recruiter applications and platform activity.
          </p>
        </div>

        <button
          className="primary-btn"
          onClick={() => setActivePage('users')}
        >
          Manage Users
        </button>
      </section>

      {error && (
        <div className="sample-note">
          {error}
        </div>
      )}

      <section className="stats-grid">
        <StatCard
          icon="♙"
          label="Total users"
          value={loading ? '...' : String(users.length)}
          change="All registered accounts"
          tone="purple"
        />

        <StatCard
          icon="◉"
          label="Candidates"
          value={loading ? '...' : String(candidates.length)}
          change="Candidate accounts"
          tone="blue"
        />

        <StatCard
          icon="▤"
          label="Recruiters"
          value={loading ? '...' : String(recruiters.length)}
          change="Recruiter accounts"
          tone="orange"
        />

        <StatCard
          icon="!"
          label="Pending approvals"
          value={loading ? '...' : String(pendingRecruiters.length)}
          change="Recruiter applications awaiting review"
          tone="green"
        />
      </section>

      <section className="dashboard-grid">
        <div className="content-card">
          <PageHeading
            title="Recent registrations"
            description="Latest accounts registered on the platform"
          >
            <button
              className="text-button"
              onClick={() => setActivePage('users')}
            >
              View all
            </button>
          </PageHeading>

          {loading ? (
            <EmptyState
              icon="◷"
              title="Loading registrations..."
              description="Retrieving platform users."
            />
          ) : recentUsers.length === 0 ? (
            <EmptyState
              icon="♙"
              title="No registered users"
              description="New user registrations will appear here."
            />
          ) : (
            <div className="activity-list">
              {recentUsers.map((item) => (
                <div className="activity-item" key={item.id}>
                  <span>
                    {item.full_name?.charAt(0).toUpperCase() || 'U'}
                  </span>

                  <div>
                    <strong>{item.full_name}</strong>
                    <p>{item.email}</p>
                    <small>
                      {item.role} · {formatDate(item.created_at)}
                      {' · '}
                      {item.is_active ? 'Active' : 'Inactive'}
                    </small>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="content-card activity-card">
          <PageHeading
            title="Platform overview"
            description="Current account distribution"
          />

          {loading ? (
            <EmptyState
              icon="◷"
              title="Loading statistics..."
              description="Calculating account totals."
            />
          ) : (
            <div className="activity-list">
              <div className="activity-item">
                <span>♙</span>
                <div>
                  <strong>{candidates.length} Candidates</strong>
                  <p>Registered candidate accounts</p>
                </div>
              </div>

              <div className="activity-item">
                <span>▤</span>
                <div>
                  <strong>{recruiters.length} Recruiters</strong>
                  <p>Registered recruiter accounts</p>
                </div>
              </div>

              <div className="activity-item">
                <span>★</span>
                <div>
                  <strong>{admins.length} Administrators</strong>
                  <p>Platform administrator accounts</p>
                </div>
              </div>

              <div className="activity-item">
                <span>✓</span>
                <div>
                  <strong>{activeUsers} Active users</strong>
                  <p>
                    {users.length - activeUsers} inactive accounts
                  </p>
                </div>
              </div>
            </div>
          )}

          <button
            className="primary-btn"
            onClick={() => setActivePage('approvals')}
          >
            Review recruiter applications
          </button>
        </div>
      </section>

      <section className="content-card quick-card">
        <PageHeading
          title="Administration"
          description="Manage your SmartHire AI platform"
        />

        <div className="quick-grid">
          <QuickAction
            icon="♙"
            title="Manage users"
            description="View and manage registered accounts"
            onClick={() => setActivePage('users')}
          />

          <QuickAction
            icon="✓"
            title="Recruiter approvals"
            description="Review pending recruiter applications"
            onClick={() => setActivePage('approvals')}
          />

          <QuickAction
            icon="◷"
            title="Platform activity"
            description="View platform activity"
            onClick={() => setActivePage('activity')}
          />
        </div>
      </section>
    </>
  )
}

// ==========================================
// ADMIN USER MANAGEMENT
// ==========================================

function AdminUsersPage() {
  const [users, setUsers] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [refresh, setRefresh] = useState(0)

  useEffect(() => {
    let cancelled = false

    async function loadUsers() {
      setLoading(true)
      setError('')

      try {
        const response = await fetch(`${API_BASE}/admin/users`, {
          headers: getAuthHeaders(),
        })

        if (!response.ok) {
          throw new Error(`Unable to load users (${response.status})`)
        }

        const data = await response.json()

        if (!cancelled) {
          setUsers(data)
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message)
        }
      } finally {
        if (!cancelled) {
          setLoading(false)
        }
      }
    }

    loadUsers()

    return () => {
      cancelled = true
    }
  }, [refresh])

  async function changeUserStatus(userId, isActive) {
    try {
      const response = await fetch(
        `${API_BASE}/admin/users/${userId}/status?is_active=${isActive}`,
        {
          method: 'PATCH',
          headers: getAuthHeaders(),
        }
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Unable to update account status')
      }

      setRefresh((value) => value + 1)
    } catch (err) {
      alert(err.message)
    }
  }

  return (
    <section className="content-card">
      <PageHeading
        title="User Management"
        description="View and manage registered SmartHire AI accounts."
      >
        <button
          className="secondary-btn"
          onClick={() => setRefresh((value) => value + 1)}
        >
          ? Refresh
        </button>
      </PageHeading>

      {loading && <p>Loading users...</p>}

      {error && (
        <div className="empty-state">
          <h3>Unable to load users</h3>
          <p>{error}</p>
          <button
            className="secondary-btn"
            onClick={() => setRefresh((value) => value + 1)}
          >
            Try again
          </button>
        </div>
      )}

      {!loading && !error && (
        <>
          <div className="stats-grid">
            <StatCard
              icon="♙"
              label="Total users"
              value={users.length}
              change="Registered accounts"
              tone="purple"
            />
            <StatCard
              icon="OK"
              label="Active users"
              value={users.filter((item) => item.is_active).length}
              change="Active accounts"
              tone="green"
            />
            <StatCard
              icon="♙"
              label="Candidates"
              value={users.filter((item) => item.role === 'candidate').length}
              change="Candidate accounts"
              tone="blue"
            />
            <StatCard
              icon="♙"
              label="Recruiters"
              value={users.filter((item) => item.role === 'recruiter').length}
              change="Recruiter accounts"
              tone="orange"
            />
          </div>

          {users.length === 0 ? (
            <EmptyState
              title="No users found"
              description="Registered accounts will appear here."
            />
          ) : (
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Name</th>
                    <th>Email</th>
                    <th>Role</th>
                    <th>Status</th>
                    <th>Action</th>
                  </tr>
                </thead>

                <tbody>
                  {users.map((item) => (
                    <tr key={item.id}>
                      <td>{item.id}</td>
                      <td>{item.full_name}</td>
                      <td>{item.email}</td>
                      <td>{item.role}</td>
                      <td>
                        <span className="status-pill">
                          {item.is_active ? 'Active' : 'Inactive'}
                        </span>
                      </td>
                      <td>
                        {item.role === 'admin' ? (
                          <span>Protected</span>
                        ) : (
                          <button
                            className="secondary-btn"
                            onClick={() =>
                              changeUserStatus(item.id, !item.is_active)
                            }
                          >
                            {item.is_active ? 'Deactivate' : 'Activate'}
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </section>
  )
}

// ==========================================
// ADMIN RECRUITER APPROVALS
// ==========================================

function RecruiterApprovalsPage() {
  const [applications, setApplications] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [refresh, setRefresh] = useState(0)

  useEffect(() => {
    let cancelled = false

    async function loadApplications() {
      setLoading(true)
      setError('')

      try {
        const response = await fetch(
          `${API_BASE}/admin/recruiters/pending`,
          {
            headers: getAuthHeaders(),
          }
        )

        if (!response.ok) {
          throw new Error(
            `Unable to load recruiter applications (${response.status})`
          )
        }

        const data = await response.json()

        if (!cancelled) {
          setApplications(data)
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message)
        }
      } finally {
        if (!cancelled) {
          setLoading(false)
        }
      }
    }

    loadApplications()

    return () => {
      cancelled = true
    }
  }, [refresh])

  async function reviewApplication(userId, action) {
    const confirmed = window.confirm(
      `Are you sure you want to ${action} this recruiter application?`
    )

    if (!confirmed) return

    try {
      const response = await fetch(
        `${API_BASE}/admin/recruiters/${userId}/${action}`,
        {
          method: 'PUT',
          headers: getAuthHeaders(),
        }
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Unable to review application')
      }

      alert(data.message || `Recruiter ${action} successful.`)
      setRefresh((value) => value + 1)
    } catch (err) {
      alert(err.message)
    }
  }

  return (
    <section className="content-card">
      <PageHeading
        title="Recruiter Approvals"
        description="Review and approve or reject recruiter registration applications."
      >
        <button
          className="secondary-btn"
          onClick={() => setRefresh((value) => value + 1)}
        >
          ? Refresh
        </button>
      </PageHeading>

      {loading && <p>Loading recruiter applications...</p>}

      {error && (
        <div className="empty-state">
          <h3>Unable to load applications</h3>
          <p>{error}</p>
        </div>
      )}

      {!loading && !error && applications.length === 0 && (
        <EmptyState
          icon="OK"
          title="No pending applications"
          description="New recruiter registrations requiring approval will appear here."
        />
      )}

      {!loading && !error && applications.length > 0 && (
        <div className="table-responsive">
          <table className="data-table">
            <thead>
              <tr>
                <th>User ID</th>
                <th>Name</th>
                <th>Email</th>
                <th>Company</th>
                <th>Designation</th>
                <th>Action</th>
              </tr>
            </thead>

            <tbody>
              {applications.map((application) => (
                <tr key={application.user_id}>
                  <td>{application.user_id}</td>
                  <td>{application.full_name}</td>
                  <td>{application.email}</td>
                  <td>{application.company_name || '-'}</td>
                  <td>{application.designation || '-'}</td>
                  <td>
                    <div className="table-actions">
                      <button
                        className="secondary-btn"
                        onClick={() =>
                          reviewApplication(application.user_id, 'approve')
                        }
                      >
                        Approve
                      </button>

                      <button
                        className="secondary-btn"
                        onClick={() =>
                          reviewApplication(application.user_id, 'reject')
                        }
                      >
                        Reject
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

// ==========================================
// ADMIN SYSTEM PAGES
// ==========================================

function AdminActivityPage() {
  return (
    <section className="content-card">
      <PageHeading
        title="System Activity"
        description="Monitor important platform operations and administrative activity."
      />

      <EmptyState
        icon="◷"
        title="Activity monitoring is not connected"
        description="An audit log API is needed to display user logins, approvals, and administrative actions."
      />
    </section>
  )
}

function AdminAISettingsPage() {
  return (
    <section className="content-card">
      <PageHeading
        title="AI Settings"
        description="Manage AI-related platform configuration."
      />

      <div className="content-card">
        <h3>AI Configuration</h3>
        <p>AI provider: Not configured</p>
        <p>Question generation: Planned for Milestone 2</p>
        <p>Resume analysis: Planned for Milestone 2</p>
        <p>Speech analysis: Planned for Milestone 3</p>
      </div>

      <EmptyState
        icon="⚙"
        title="AI configuration is not connected"
        description="AI settings will become editable after the AI service integration is implemented."
      />
    </section>
  )
}

export default App











