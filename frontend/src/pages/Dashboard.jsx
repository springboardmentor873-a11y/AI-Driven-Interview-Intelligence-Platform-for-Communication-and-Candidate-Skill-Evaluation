import { useEffect, useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import api from '../api';
import Navbar from '../components/Navbar';

export default function Dashboard() {
  const [user, setUser] = useState(null);
  const [sessions, setSessions] = useState([]);
  const [recruiterData, setRecruiterData] = useState(null);
  const [adminData, setAdminData] = useState(null);
  const [loading, setLoading] = useState(true);
  const nav = useNavigate();

  const handleDeleteSession = async (sessionId) => {
    if (!window.confirm('Delete this interview session and its evaluation report?')) return;
    try {
      await api.delete(`/interviews/sessions/${sessionId}/`);
      setSessions((prev) => prev.filter((item) => item.id !== sessionId));
    } catch {
      // Ignore transient errors
    }
  };

  const handleToggleUserActive = async (targetUser) => {
    try {
      const { data } = await api.patch(`/auth/admin/users/${targetUser.id}/`, {
        is_active: !targetUser.is_active,
      });
      setAdminData((prev) => ({
        ...prev,
        users: prev.users.map((u) => (u.id === data.id ? { ...u, is_active: data.is_active } : u)),
      }));
    } catch {
      // Ignore self-deactivation or transient error
    }
  };

  useEffect(() => {
    const fetchUserAndData = async () => {
      try {
        const { data: userData } = await api.get('/auth/me/');
        setUser(userData);
        if (userData.role === 'candidate') {
          try {
            const { data: sessionData } = await api.get('/interviews/sessions/');
            setSessions(sessionData || []);
          } catch (sessionErr) {
            console.warn('Failed to load interview sessions:', sessionErr);
          }
        } else if (userData.role === 'recruiter') {
          try {
            const { data: recRes } = await api.get('/auth/recruiter/analytics/');
            setRecruiterData(recRes);
          } catch (recErr) {
            console.warn('Failed to load recruiter analytics:', recErr);
          }
        } else if (userData.role === 'admin') {
          try {
            const { data: admRes } = await api.get('/auth/admin/overview/');
            setAdminData(admRes);
          } catch (admErr) {
            console.warn('Failed to load admin overview:', admErr);
          }
        }
      } catch {
        localStorage.removeItem('access');
        localStorage.removeItem('refresh');
        nav('/');
      } finally {
        setLoading(false);
      }
    };
    fetchUserAndData();
  }, [nav]);

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center">
        <div className="text-slate-600 font-medium">Loading your profile...</div>
      </div>
    );
  }

  if (!user) return null;

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={user} />

      <main className="max-w-7xl mx-auto py-8 px-4 sm:px-6 lg:px-8 space-y-8">
        {/* Welcome Header */}
        <div className="bg-white rounded-2xl p-6 sm:p-8 shadow-sm border border-slate-200 flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-2xl sm:text-3xl font-bold text-slate-900">
                Welcome back, {user.username}!
              </h1>
              <span className="px-3 py-1 text-xs font-semibold rounded-full bg-blue-100 text-blue-800 capitalize">
                {user.role}
              </span>
            </div>
            <p className="mt-1 text-sm text-slate-500">
              {user.email} • SmartHire AI Assessment & Interview Intelligence
            </p>
          </div>

          {user.role === 'candidate' && (
            <div className="flex flex-wrap gap-3">
              <Link
                to="/interview/setup"
                className="inline-flex items-center px-4 py-2 border border-transparent rounded-lg shadow-sm text-sm font-medium text-white bg-blue-600 hover:bg-blue-700 transition"
              >
                🎙️ Start Mock Interview
              </Link>
              <Link
                to="/resumes"
                className="inline-flex items-center px-4 py-2 border border-slate-300 rounded-lg shadow-sm text-sm font-medium text-slate-700 bg-white hover:bg-slate-50 transition"
              >
                📄 Upload Resume
              </Link>
            </div>
          )}
        </div>

        {/* Candidate Dashboard View */}
        {user.role === 'candidate' && (
          <div className="space-y-6">
            <h2 className="text-xl font-bold text-slate-900">
              Candidate Workspace
            </h2>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              {/* Feature 1 */}
              <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm hover:shadow transition">
                <div className="w-10 h-10 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center font-bold mb-4">
                  📄
                </div>
                <h3 className="text-lg font-semibold text-slate-800">
                  Resume Management
                </h3>
                <p className="text-sm text-slate-600 mt-1 mb-4">
                  Upload your resume in PDF format to automatically extract your skills, technical proficiencies, and experience.
                </p>
                <Link
                  to="/resumes"
                  className="text-sm font-semibold text-blue-600 hover:text-blue-700"
                >
                  Manage Resumes &rarr;
                </Link>
              </div>

              {/* Feature 2 */}
              <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm hover:shadow transition">
                <div className="w-10 h-10 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center font-bold mb-4">
                  🎙️
                </div>
                <h3 className="text-lg font-semibold text-slate-800">
                  AI Mock Interview
                </h3>
                <p className="text-sm text-slate-600 mt-1 mb-4">
                  Practice Technical, HR, and Behavioral rounds powered by speech transcription, eye contact, and confidence tracking.
                </p>
                <Link
                  to="/interview/setup"
                  className="text-sm font-semibold text-emerald-600 hover:text-emerald-700 inline-flex items-center gap-1"
                >
                  Start Practice Session &rarr;
                </Link>
              </div>

              {/* Feature 3 */}
              <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm hover:shadow transition">
                <div className="w-10 h-10 rounded-lg bg-purple-50 text-purple-600 flex items-center justify-center font-bold mb-4">
                  📊
                </div>
                <h3 className="text-lg font-semibold text-slate-800">
                  Performance Rubric
                </h3>
                <p className="text-sm text-slate-600 mt-1 mb-4">
                  Get scored on Communication (30%), Technical Relevance (30%), Confidence (25%), and Professionalism (15%).
                </p>
                <span className="inline-block text-xs font-medium px-2 py-1 bg-slate-100 text-slate-600 rounded">
                  Rubric: 90-100 Excellent
                </span>
              </div>
            </div>

            {/* Recent Mock Interviews Section */}
            <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-6 space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-lg font-semibold text-slate-900">
                    Recent Mock Interviews
                  </h3>
                  <p className="text-xs text-slate-500">
                    Your scheduled, in-progress, and completed interview simulations
                  </p>
                </div>
                <Link
                  to="/interview/setup"
                  className="px-3 py-1.5 rounded-lg bg-blue-50 text-blue-700 hover:bg-blue-100 font-medium text-xs transition"
                >
                  + New Interview
                </Link>
              </div>

              {sessions.length === 0 ? (
                <div className="text-center py-8 bg-slate-50 rounded-lg border border-dashed border-slate-200">
                  <p className="text-slate-500 text-sm">
                    No mock interview sessions yet.
                  </p>
                  <Link
                    to="/interview/setup"
                    className="mt-2 inline-block text-sm font-semibold text-blue-600 hover:text-blue-700"
                  >
                    Start your first interview session &rarr;
                  </Link>
                </div>
              ) : (
                <div className="divide-y divide-slate-100">
                  {sessions.slice(0, 5).map((s) => (
                    <div
                      key={s.id}
                      className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:bg-slate-50 px-2 rounded-lg transition"
                    >
                      <div className="space-y-1">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-semibold text-sm text-slate-800">
                            {s.target_role || 'General Interview'}
                          </span>
                          <span className="text-xs px-2 py-0.5 rounded-full capitalize font-medium bg-slate-100 text-slate-700">
                            {s.interview_type}
                          </span>
                          <span
                            className={`text-xs px-2 py-0.5 rounded-full font-medium capitalize ${
                              s.status === 'completed'
                                ? 'bg-emerald-50 text-emerald-700'
                                : s.status === 'in_progress'
                                ? 'bg-blue-50 text-blue-700'
                                : 'bg-amber-50 text-amber-700'
                            }`}
                          >
                            {s.status.replace('_', ' ')}
                          </span>
                          {s.overall_score !== null && s.overall_score !== undefined && (
                            <span className="text-xs px-2 py-0.5 rounded-full font-bold bg-indigo-50 text-indigo-700 border border-indigo-200">
                              Score: {s.overall_score}% ({s.performance_rating})
                            </span>
                          )}
                        </div>
                        <p className="text-xs text-slate-500">
                          {s.question_count ?? s.total_questions} questions • Difficulty: {s.difficulty} • Created{' '}
                          {new Date(s.created_at).toLocaleDateString()}
                        </p>
                      </div>

                      <div className="flex items-center gap-2">
                        {s.status === 'completed' ? (
                          <Link
                            to={`/interview/report/${s.id}`}
                            className="text-xs font-semibold px-3 py-1.5 rounded-lg bg-indigo-600 text-white hover:bg-indigo-700 transition"
                          >
                            View AI Report →
                          </Link>
                        ) : (
                          <Link
                            to={`/interview/room/${s.id}`}
                            className="text-xs font-semibold px-3 py-1.5 rounded-lg bg-emerald-600 text-white hover:bg-emerald-700 transition"
                          >
                            Enter Room →
                          </Link>
                        )}
                        <button
                          type="button"
                          onClick={() => handleDeleteSession(s.id)}
                          className="text-xs font-medium px-2.5 py-1.5 rounded-lg border border-rose-200 text-rose-600 hover:bg-rose-50 transition cursor-pointer"
                        >
                          Delete
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* Recruiter Dashboard View */}
        {user.role === 'recruiter' && (
          <div className="space-y-6">
            <h2 className="text-xl font-bold text-slate-900">
              Recruiter Dashboard & Candidate Analytics
            </h2>

            <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
              <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
                <div className="text-xs font-semibold text-slate-500">Total Candidates</div>
                <div className="text-2xl font-black text-slate-900 mt-1">
                  {recruiterData?.summary?.total_candidates ?? 0}
                </div>
              </div>
              <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
                <div className="text-xs font-semibold text-slate-500">Total Interviews</div>
                <div className="text-2xl font-black text-blue-600 mt-1">
                  {recruiterData?.summary?.total_sessions ?? 0}
                </div>
              </div>
              <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
                <div className="text-xs font-semibold text-slate-500">Completed Sessions</div>
                <div className="text-2xl font-black text-emerald-600 mt-1">
                  {recruiterData?.summary?.completed_sessions ?? 0}
                </div>
              </div>
              <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
                <div className="text-xs font-semibold text-slate-500">Avg Overall Score</div>
                <div className="text-2xl font-black text-indigo-600 mt-1">
                  {recruiterData?.summary?.avg_overall_score ?? 0}%
                </div>
              </div>
            </div>

            <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
              <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between">
                <div>
                  <h3 className="text-base font-bold text-slate-900">Candidate Pipeline & Comparative Scores</h3>
                  <p className="text-xs text-slate-500">Live skills and AI-evaluated performance across registered candidates</p>
                </div>
              </div>
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-sm">
                  <thead className="bg-slate-50 text-xs font-semibold text-slate-600 uppercase">
                    <tr>
                      <th className="px-6 py-3 text-left">Candidate</th>
                      <th className="px-6 py-3 text-left">Extracted Tech</th>
                      <th className="px-6 py-3 text-left">Sessions</th>
                      <th className="px-6 py-3 text-left">Overall Score</th>
                      <th className="px-6 py-3 text-left">Comm / Conf / Tech / Prof</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 bg-white">
                    {(recruiterData?.candidates || []).map((c) => (
                      <tr key={c.id} className="hover:bg-slate-50">
                        <td className="px-6 py-3">
                          <div className="font-semibold text-slate-900">{c.username}</div>
                          <div className="text-xs text-slate-500">{c.email}</div>
                        </td>
                        <td className="px-6 py-3">
                          <div className="flex flex-wrap gap-1">
                            {c.skills?.length > 0 ? (
                              c.skills.map((sk, i) => (
                                <span key={i} className="px-2 py-0.5 text-[11px] bg-slate-100 text-slate-700 rounded">
                                  {sk}
                                </span>
                              ))
                            ) : (
                              <span className="text-xs text-slate-400">No resume parsed</span>
                            )}
                          </div>
                        </td>
                        <td className="px-6 py-3 text-xs text-slate-700">
                          {c.completed_count} / {c.sessions_count} completed
                        </td>
                        <td className="px-6 py-3">
                          {c.overall_score !== null ? (
                            <span className="px-2.5 py-1 rounded-full text-xs font-bold bg-indigo-50 text-indigo-700 border border-indigo-200">
                              {c.overall_score}% ({c.performance_rating})
                            </span>
                          ) : (
                            <span className="text-xs text-slate-400">Not evaluated</span>
                          )}
                        </td>
                        <td className="px-6 py-3 text-xs text-slate-600 font-mono">
                          {c.overall_score !== null
                            ? `${c.communication_score}% / ${c.confidence_score}% / ${c.technical_relevance_score}% / ${c.professionalism_score}%`
                            : '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {/* Admin Dashboard View */}
        {user.role === 'admin' && (
          <div className="space-y-6">
            <h2 className="text-xl font-bold text-slate-900">
              Platform Administration
            </h2>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
              <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
                <div className="text-xs font-semibold text-slate-500">Total Users</div>
                <div className="text-2xl font-black text-slate-900 mt-1">{adminData?.stats?.total_users ?? 0}</div>
              </div>
              <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
                <div className="text-xs font-semibold text-slate-500">Resumes Uploaded</div>
                <div className="text-2xl font-black text-blue-600 mt-1">{adminData?.stats?.total_resumes ?? 0}</div>
              </div>
              <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
                <div className="text-xs font-semibold text-slate-500">Interview Sessions</div>
                <div className="text-2xl font-black text-emerald-600 mt-1">{adminData?.stats?.total_sessions ?? 0}</div>
              </div>
              <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm">
                <div className="text-xs font-semibold text-slate-500">AI Evaluations</div>
                <div className="text-2xl font-black text-indigo-600 mt-1">{adminData?.stats?.total_evaluations ?? 0}</div>
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
                <div className="px-6 py-4 border-b border-slate-100">
                  <h3 className="text-base font-bold text-slate-900">User Management</h3>
                  <p className="text-xs text-slate-500">Manage candidate, recruiter, and admin accounts</p>
                </div>
                <div className="overflow-x-auto max-h-96 overflow-y-auto">
                  <table className="min-w-full divide-y divide-slate-200 text-sm">
                    <thead className="bg-slate-50 text-xs font-semibold text-slate-600 uppercase">
                      <tr>
                        <th className="px-5 py-3 text-left">User</th>
                        <th className="px-5 py-3 text-left">Role</th>
                        <th className="px-5 py-3 text-left">Status</th>
                        <th className="px-5 py-3 text-right">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 bg-white">
                      {(adminData?.users || []).map((u) => (
                        <tr key={u.id} className="hover:bg-slate-50">
                          <td className="px-5 py-3">
                            <div className="font-semibold text-slate-900">{u.username}</div>
                            <div className="text-xs text-slate-500">{u.email}</div>
                          </td>
                          <td className="px-5 py-3">
                            <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-blue-50 text-blue-700 capitalize">
                              {u.role}
                            </span>
                          </td>
                          <td className="px-5 py-3">
                            <span
                              className={`px-2 py-0.5 rounded-full text-xs font-semibold ${
                                u.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-rose-50 text-rose-700'
                              }`}
                            >
                              {u.is_active ? 'Active' : 'Inactive'}
                            </span>
                          </td>
                          <td className="px-5 py-3 text-right">
                            {u.id !== user.id && (
                              <button
                                type="button"
                                onClick={() => handleToggleUserActive(u)}
                                className="text-xs font-semibold px-2.5 py-1 rounded-lg border border-slate-200 hover:bg-slate-100 transition cursor-pointer"
                              >
                                {u.is_active ? 'Deactivate' : 'Activate'}
                              </button>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm space-y-4">
                <h3 className="text-base font-bold text-slate-900">AI Engine Config</h3>
                <div className="space-y-3 text-xs">
                  <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 flex justify-between items-center">
                    <span className="font-semibold text-slate-700">Groq API</span>
                    <span className={`px-2 py-0.5 rounded font-bold ${adminData?.ai_config?.groq_configured ? 'bg-emerald-100 text-emerald-800' : 'bg-rose-100 text-rose-800'}`}>
                      {adminData?.ai_config?.groq_configured ? 'Connected' : 'Missing Key'}
                    </span>
                  </div>
                  <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                    <div className="text-slate-500">LLM Model</div>
                    <div className="font-bold text-slate-800 mt-0.5">{adminData?.ai_config?.llm_model || 'openai/gpt-oss-120b'}</div>
                  </div>
                  <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                    <div className="text-slate-500">Speech-to-Text</div>
                    <div className="font-bold text-slate-800 mt-0.5">{adminData?.ai_config?.whisper_model || 'whisper-large-v3-turbo'}</div>
                  </div>
                  <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                    <div className="text-slate-500">Vision Engine</div>
                    <div className="font-bold text-slate-800 mt-0.5">{adminData?.ai_config?.vision_engine || 'MediaPipe + OpenCV'}</div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
