import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Layers,
  Plus,
  Trash2,
  Activity,
  CheckCircle2,
  ExternalLink,
  ToggleLeft,
  ToggleRight,
} from 'lucide-react';
import api from '../api';
import AppShell from '../components/AppShell';
import { AIBadge, LuminousButton, PageMotion } from '../components/LuminousUI';
import { useConfirm } from '../components/ConfirmProvider';
import { useToast } from '../components/ToastProvider';
import { RATING_STYLES } from '../theme/tokens';

export default function RecruiterTemplates() {
  const [user, setUser] = useState(null);
  const [templates, setTemplates] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [message, setMessage] = useState('');
  const confirm = useConfirm();
  const toast = useToast();

  const [form, setForm] = useState({
    title: '',
    target_role: 'Full Stack Developer',
    interview_type: 'technical',
    difficulty: 'medium',
    total_questions: 5,
    time_limit_per_question: 120,
    focus_skills_text: 'Python, Django, React, PostgreSQL',
    description: '',
  });

  const nav = useNavigate();

  useEffect(() => {
    const loadData = async () => {
      try {
        const meRes = await api.get('/auth/me/');
        if (meRes.data.role !== 'recruiter' && meRes.data.role !== 'admin') {
          nav('/dashboard');
          return;
        }
        setUser(meRes.data);
        const [tplRes, monRes] = await Promise.all([
          api.get('/interviews/templates/'),
          api.get('/interviews/monitor/'),
        ]);
        setTemplates(tplRes.data || []);
        setSessions(monRes.data || []);
      } catch {
        nav('/login');
      } finally {
        setLoading(false);
      }
    };
    loadData();
  }, [nav]);

  const handleCreateTemplate = async (e) => {
    e.preventDefault();
    setCreating(true);
    setMessage('');
    try {
      const focusSkills = form.focus_skills_text
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean);
      const { data } = await api.post('/interviews/templates/', {
        title: form.title,
        target_role: form.target_role,
        interview_type: form.interview_type,
        difficulty: form.difficulty,
        total_questions: Number(form.total_questions),
        time_limit_per_question: Number(form.time_limit_per_question),
        focus_skills: focusSkills,
        description: form.description,
      });
      setTemplates((prev) => [data, ...prev]);
      setForm({
        ...form,
        title: '',
        description: '',
      });
      setMessage('Interview template published for candidates.');
    } catch {
      setMessage('Failed to create template. Check fields and try again.');
    } finally {
      setCreating(false);
    }
  };

  const handleToggleActive = async (tpl) => {
    try {
      const { data } = await api.patch(`/interviews/templates/${tpl.id}/`, {
        is_active: !tpl.is_active,
      });
      setTemplates((prev) => prev.map((t) => (t.id === data.id ? data : t)));
    } catch {
      // Ignore toggle error
    }
  };

  const handleDeleteTemplate = async (id) => {
    const ok = await confirm({
      title: 'Delete Interview Template?',
      message: 'Candidates will no longer see this template during setup. Past sessions remain safe.',
      confirmLabel: 'Delete Template',
      variant: 'danger',
    });
    if (!ok) return;
    try {
      await api.delete(`/interviews/templates/${id}/`);
      setTemplates((prev) => prev.filter((t) => t.id !== id));
      toast.success('Template Removed', 'Screening template deleted successfully.');
    } catch {
      toast.error('Delete Failed', 'Could not delete this template.');
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-[#F7F8FC] flex items-center justify-center">
        <div className="text-sm font-medium text-[#737B91]">Loading recruiter studio...</div>
      </div>
    );
  }

  return (
    <AppShell user={user} pageTitle="Interview Templates & Session Monitor" tourKey="recruiter_templates" autoStartTour>
      <PageMotion className="space-y-7">
        <div className="space-y-1">
          <AIBadge tone="cyan">Enterprise Screening Suite</AIBadge>
          <h1 className="font-display text-2xl sm:text-3xl font-extrabold text-[#20243A] tracking-tight">
            Interview Templates &amp; Live Monitor
          </h1>
          <p className="text-sm text-[#737B91]">
            Standardize technical/behavioral evaluations across candidates and monitor interview completions in real time.
          </p>
        </div>

        {message && (
          <div className="flex items-center gap-2 p-3.5 rounded-xl bg-[#E6FAF6] border border-[#A7EDE0] text-[#128A76] text-xs font-semibold">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{message}</span>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Create Template Form */}
          <form data-tour="template-form" onSubmit={handleCreateTemplate} className="lg:col-span-5 luminous-card p-6 space-y-4">
            <div className="flex items-center gap-2.5 border-b border-[#E8EAF2] pb-3">
              <div className="w-9 h-9 rounded-xl bg-[#F0EEFF] text-[#635BEB] flex items-center justify-center">
                <Layers className="w-4 h-4" />
              </div>
              <div>
                <h2 className="font-display text-base font-bold text-[#20243A]">Create Role Template</h2>
                <p className="text-xs text-[#737B91]">Candidates can launch directly from active templates</p>
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-[#20243A] mb-1">Template Title</label>
              <input
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                placeholder="e.g. L2 Python Microservices Screening"
                className="w-full px-3 py-2 bg-[#F7F8FC] border border-[#E8EAF2] rounded-xl text-xs text-[#20243A]"
                required
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-[#20243A] mb-1">Target Role</label>
                <input
                  value={form.target_role}
                  onChange={(e) => setForm({ ...form, target_role: e.target.value })}
                  className="w-full px-3 py-2 bg-[#F7F8FC] border border-[#E8EAF2] rounded-xl text-xs text-[#20243A]"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-[#20243A] mb-1">Round Type</label>
                <select
                  value={form.interview_type}
                  onChange={(e) => setForm({ ...form, interview_type: e.target.value })}
                  className="w-full px-3 py-2 bg-[#F7F8FC] border border-[#E8EAF2] rounded-xl text-xs text-[#20243A]"
                >
                  <option value="technical">Technical</option>
                  <option value="hr">HR</option>
                  <option value="behavioral">Behavioral</option>
                  <option value="aptitude">Aptitude</option>
                  <option value="mixed">Mixed</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-3 gap-2.5">
              <div>
                <label className="block text-xs font-semibold text-[#20243A] mb-1">Difficulty</label>
                <select
                  value={form.difficulty}
                  onChange={(e) => setForm({ ...form, difficulty: e.target.value })}
                  className="w-full px-2.5 py-2 bg-[#F7F8FC] border border-[#E8EAF2] rounded-xl text-xs text-[#20243A]"
                >
                  <option value="easy">Easy</option>
                  <option value="medium">Medium</option>
                  <option value="hard">Hard</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-[#20243A] mb-1">Questions</label>
                <input
                  type="number"
                  min={1}
                  max={15}
                  value={form.total_questions}
                  onChange={(e) => setForm({ ...form, total_questions: e.target.value })}
                  className="w-full px-2.5 py-2 bg-[#F7F8FC] border border-[#E8EAF2] rounded-xl text-xs text-[#20243A]"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-[#20243A] mb-1">Sec / Q</label>
                <input
                  type="number"
                  min={30}
                  max={600}
                  value={form.time_limit_per_question}
                  onChange={(e) => setForm({ ...form, time_limit_per_question: e.target.value })}
                  className="w-full px-2.5 py-2 bg-[#F7F8FC] border border-[#E8EAF2] rounded-xl text-xs text-[#20243A]"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-[#20243A] mb-1">
                Focus Skills (comma-separated)
              </label>
              <input
                value={form.focus_skills_text}
                onChange={(e) => setForm({ ...form, focus_skills_text: e.target.value })}
                className="w-full px-3 py-2 bg-[#F7F8FC] border border-[#E8EAF2] rounded-xl text-xs text-[#20243A]"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-[#20243A] mb-1">Description</label>
              <textarea
                rows={2}
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                placeholder="Guidelines for candidates taking this screening..."
                className="w-full px-3 py-2 bg-[#F7F8FC] border border-[#E8EAF2] rounded-xl text-xs text-[#20243A]"
              />
            </div>

            <LuminousButton type="submit" loading={creating} icon={Plus} className="w-full">
              Publish Interview Template
            </LuminousButton>
          </form>

          {/* Existing Templates List */}
          <div className="lg:col-span-7 luminous-card p-6 space-y-4">
            <h2 className="font-display text-base font-bold text-[#20243A] tabular-nums">
              Published Templates ({templates.length})
            </h2>

            {templates.length === 0 ? (
              <div className="p-8 rounded-xl bg-[#F7F8FC] border border-dashed border-[#E8EAF2] text-xs text-[#9AA2B2] text-center">
                No templates created yet. Publish your first standardized role template on the left.
              </div>
            ) : (
              <div className="space-y-3 max-h-[460px] overflow-y-auto pr-1">
                {templates.map((tpl) => (
                  <div key={tpl.id} className="p-4 rounded-xl bg-[#F7F8FC] border border-[#E8EAF2] space-y-2">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-bold text-sm text-[#20243A]">{tpl.title}</span>
                          <span className="text-[11px] px-2 py-0.5 rounded-full bg-[#F0EEFF] text-[#635BEB] font-semibold capitalize">
                            {tpl.interview_type} • {tpl.difficulty}
                          </span>
                          <span
                            className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                              tpl.is_active ? 'bg-[#E6FAF6] text-[#128A76]' : 'bg-[#FFF1F3] text-[#C24554]'
                            }`}
                          >
                            {tpl.is_active ? 'Active' : 'Paused'}
                          </span>
                        </div>
                        <div className="text-xs text-[#737B91] mt-0.5 tabular-nums">
                          Role: {tpl.target_role} • {tpl.total_questions} Qs • {tpl.time_limit_per_question}s/Q
                        </div>
                      </div>

                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => handleToggleActive(tpl)}
                          className="p-1.5 rounded-lg border border-[#E8EAF2] bg-white text-[#635BEB] hover:bg-[#F0EEFF] transition cursor-pointer"
                          title={tpl.is_active ? 'Pause template' : 'Activate template'}
                        >
                          {tpl.is_active ? <ToggleRight className="w-4 h-4" /> : <ToggleLeft className="w-4 h-4 text-[#9AA2B2]" />}
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteTemplate(tpl.id)}
                          className="p-1.5 rounded-lg border border-[#FBC5CC] bg-[#FFF1F3] text-[#C24554] hover:bg-[#FFE4E8] transition cursor-pointer"
                          title="Delete template"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </div>

                    {Array.isArray(tpl.focus_skills) && tpl.focus_skills.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {tpl.focus_skills.map((sk, idx) => (
                          <span key={idx} className="px-2 py-0.5 bg-white border border-[#E8EAF2] rounded text-[11px] text-[#20243A]">
                            {sk}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Live Candidate Session Monitor */}
        <div data-tour="session-monitor" className="luminous-card overflow-hidden">
          <div className="px-6 py-4 border-b border-[#E8EAF2] flex items-center justify-between">
            <div>
              <h2 className="font-display text-base font-bold text-[#20243A] flex items-center gap-2">
                <Activity className="w-4 h-4 text-[#20BFA5]" />
                Candidate Interview Session Monitor ({sessions.length})
              </h2>
              <p className="text-xs text-[#737B91]">Track active and evaluated mock/screening sessions</p>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-[#E8EAF2] text-sm">
              <thead className="bg-[#F7F8FC] text-[11px] font-semibold text-[#737B91] uppercase tracking-wider">
                <tr>
                  <th className="px-6 py-3 text-left">Candidate</th>
                  <th className="px-6 py-3 text-left">Role &amp; Round</th>
                  <th className="px-6 py-3 text-left">Status</th>
                  <th className="px-6 py-3 text-left">Score</th>
                  <th className="px-6 py-3 text-right">Report</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E8EAF2] bg-white">
                {sessions.map((s) => {
                  const rStyle = RATING_STYLES[s.performance_rating] || RATING_STYLES.Good;
                  return (
                    <tr key={s.id} className="hover:bg-[#F7F8FC]/80">
                      <td className="px-6 py-3">
                        <div className="font-semibold text-[#20243A]">{s.candidate_username}</div>
                        <div className="text-xs text-[#737B91]">{s.candidate_email}</div>
                      </td>
                      <td className="px-6 py-3">
                        <div className="font-medium text-[#20243A]">{s.target_role}</div>
                        <div className="text-xs text-[#737B91] capitalize">
                          {s.interview_type} • {s.difficulty}
                          {s.template_title ? ` • ${s.template_title}` : ''}
                        </div>
                      </td>
                      <td className="px-6 py-3">
                        <span
                          className={`px-2.5 py-0.5 rounded-full text-xs font-semibold capitalize ${
                            s.status === 'completed'
                              ? 'bg-[#E6FAF6] text-[#128A76]'
                              : 'bg-[#FFF7E6] text-[#B57B12]'
                          }`}
                        >
                          {s.status.replace('_', ' ')}
                        </span>
                      </td>
                      <td className="px-6 py-3">
                        {s.overall_score !== null ? (
                          <span
                            className={`px-2.5 py-1 rounded-full text-xs font-bold border tabular-nums ${rStyle.bg} ${rStyle.text} ${rStyle.border}`}
                          >
                            {s.overall_score}% • {s.performance_rating}
                          </span>
                        ) : (
                          <span className="text-xs text-[#9AA2B2]">In Progress</span>
                        )}
                      </td>
                      <td className="px-6 py-3 text-right">
                        {s.status === 'completed' ? (
                          <Link
                            to={`/interview/report/${s.id}`}
                            className="inline-flex items-center gap-1 text-xs font-semibold text-[#635BEB] hover:underline"
                          >
                            View Report <ExternalLink className="w-3.5 h-3.5" />
                          </Link>
                        ) : (
                          <span className="text-xs text-[#9AA2B2]">Pending</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      </PageMotion>
    </AppShell>
  );
}
