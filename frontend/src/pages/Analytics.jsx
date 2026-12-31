import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  TrendingUp,
  AlertTriangle,
  Sparkles,
  CalendarClock,
  Mic,
  Eye,
  Award,
  Plus,
  Trash2,
  CheckCircle2,
} from 'lucide-react';
import api from '../api';
import AppShell from '../components/AppShell';
import {
  AIBadge,
  LuminousButton,
  PageMotion,
  ComparisonBarChart,
  TrendLineChart,
} from '../components/LuminousUI';

export default function Analytics() {
  const [user, setUser] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [reminders, setReminders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [savingReminder, setSavingReminder] = useState(false);
  const [reminderMsg, setReminderMsg] = useState('');

  const [remForm, setRemForm] = useState({
    target_role: 'Full Stack Developer',
    interview_type: 'technical',
    scheduled_at: '',
    notes: '',
  });

  const nav = useNavigate();

  useEffect(() => {
    const fetchAll = async () => {
      try {
        const meRes = await api.get('/auth/me/');
        if (meRes.data.role !== 'candidate') {
          nav('/dashboard');
          return;
        }
        setUser(meRes.data);
        const [anRes, remRes] = await Promise.all([
          api.get('/interviews/analytics/candidate/'),
          api.get('/notifications/reminders/'),
        ]);
        setAnalytics(anRes.data);
        setReminders(remRes.data || []);
      } catch {
        nav('/login');
      } finally {
        setLoading(false);
      }
    };
    fetchAll();
  }, [nav]);

  const handleScheduleReminder = async (e) => {
    e.preventDefault();
    if (!remForm.scheduled_at) return;
    setSavingReminder(true);
    setReminderMsg('');
    try {
      const isoDate = new Date(remForm.scheduled_at).toISOString();
      const { data } = await api.post('/notifications/reminders/', {
        ...remForm,
        scheduled_at: isoDate,
      });
      setReminders((prev) => [data, ...prev]);
      setRemForm({ target_role: 'Full Stack Developer', interview_type: 'technical', scheduled_at: '', notes: '' });
      setReminderMsg('Reminder scheduled and notification dispatched!');
    } catch {
      setReminderMsg('Could not schedule reminder. Please verify date/time.');
    } finally {
      setSavingReminder(false);
    }
  };

  const handleDeleteReminder = async (id) => {
    try {
      await api.delete(`/notifications/reminders/${id}/`);
      setReminders((prev) => prev.filter((r) => r.id !== id));
    } catch {
      // Ignore transient delete errors
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-[#F7F8FC] flex items-center justify-center">
        <div className="text-sm font-medium text-[#737B91]">Computing skill analytics &amp; predictions...</div>
      </div>
    );
  }

  const summary = analytics?.summary || {};
  const skills = analytics?.skill_averages || {};
  const trendPoints = (analytics?.trend || []).map((t, i) => ({
    label: `#${i + 1}`,
    value: Math.round(t.overall_score || 0),
    sublabel: t.target_role,
  }));

  const skillBars = [
    { label: 'Communication', value: skills.communication || 0, tone: 'indigo' },
    { label: 'Confidence', value: skills.confidence || 0, tone: 'teal' },
    { label: 'Technical', value: skills.technical || 0, tone: 'violet' },
    { label: 'Professionalism', value: skills.professionalism || 0, tone: 'indigo' },
  ];

  const severityBadge = {
    high: 'bg-[#FFF1F3] text-[#C24554] border-[#FBC5CC]',
    medium: 'bg-[#FFF7E6] text-[#B57B12] border-[#FBE1A8]',
    low: 'bg-[#E6FAF6] text-[#128A76] border-[#A7EDE0]',
  };

  return (
    <AppShell user={user} pageTitle="Skill Analytics & Reminders" tourKey="analytics" autoStartTour>
      <PageMotion className="space-y-7">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <AIBadge tone="violet">Module 8 &amp; 9 • Analytics &amp; Alerts</AIBadge>
            <h1 className="font-display text-2xl sm:text-3xl font-extrabold text-[#20243A] tracking-tight">
              Performance Analytics &amp; Weak-Area Prediction
            </h1>
            <p className="text-sm text-[#737B91]">
              Cross-session skill trends, automated weak-area diagnostics, and interview practice reminders.
            </p>
          </div>
          <Link to="/interview/setup">
            <LuminousButton variant="primary" icon={Plus}>
              New Mock Interview
            </LuminousButton>
          </Link>
        </div>

        {/* Summary KPI Strip */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-5">
          <div className="luminous-card p-5 space-y-1.5">
            <div className="text-xs font-semibold text-[#737B91] flex items-center justify-between">
              <span>Evaluated Sessions</span>
              <Award className="w-4 h-4 text-[#635BEB]" />
            </div>
            <div className="text-3xl font-extrabold text-[#20243A] tabular-nums">
              {summary.evaluated_sessions ?? 0}
            </div>
          </div>

          <div className="luminous-ai-card p-5 space-y-1.5">
            <div className="text-xs font-semibold text-[#635BEB] flex items-center justify-between">
              <span>Avg Overall Score</span>
              <TrendingUp className="w-4 h-4 text-[#635BEB]" />
            </div>
            <div className="text-3xl font-extrabold text-[#635BEB] tabular-nums">
              {summary.avg_overall_score ?? 0}%
            </div>
          </div>

          <div className="luminous-card p-5 space-y-1.5">
            <div className="text-xs font-semibold text-[#737B91] flex items-center justify-between">
              <span>Avg Speaking Pace</span>
              <Mic className="w-4 h-4 text-[#38BDF8]" />
            </div>
            <div className="text-3xl font-extrabold text-[#20243A] tabular-nums">
              {summary.avg_wpm ?? 0} <span className="text-xs font-semibold text-[#737B91]">WPM</span>
            </div>
          </div>

          <div className="luminous-card p-5 space-y-1.5">
            <div className="text-xs font-semibold text-[#737B91] flex items-center justify-between">
              <span>Avg Eye Contact</span>
              <Eye className="w-4 h-4 text-[#20BFA5]" />
            </div>
            <div className="text-3xl font-extrabold text-[#20BFA5] tabular-nums">
              {summary.avg_eye_contact ?? 0}%
            </div>
          </div>
        </div>

        {/* Charts Row */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-6 luminous-card p-6 space-y-4">
            <div>
              <h2 className="font-display text-base font-bold text-[#20243A]">Skill-Wise Averages</h2>
              <p className="text-xs text-[#737B91]">Aggregate scores across all 4 assessment pillars</p>
            </div>
            <ComparisonBarChart items={skillBars} />
          </div>

          <div className="lg:col-span-6 luminous-card p-6 space-y-4">
            <div>
              <h2 className="font-display text-base font-bold text-[#20243A]">Score Trajectory</h2>
              <p className="text-xs text-[#737B91]">Chronological progression across your mock rounds</p>
            </div>
            <TrendLineChart data={trendPoints} />
          </div>
        </div>

        {/* Weak-Area Prediction Engine & Round Breakdown */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div data-tour="analytics-weak-areas" className="lg:col-span-7 luminous-ai-card p-6 space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="w-9 h-9 rounded-xl bg-brand-gradient text-white flex items-center justify-center">
                  <Sparkles className="w-4 h-4" />
                </div>
                <div>
                  <h2 className="font-display text-base font-bold text-[#20243A]">Weak-Area Prediction Engine</h2>
                  <p className="text-xs text-[#737B91]">Automated diagnosis of your lowest-scoring sub-metrics</p>
                </div>
              </div>
            </div>

            {!analytics?.weak_areas || analytics.weak_areas.length === 0 ? (
              <div className="p-6 rounded-xl bg-white border border-[#E8EAF2] text-xs text-[#737B91] text-center">
                Complete at least one evaluated mock interview to generate AI weak-area predictions.
              </div>
            ) : (
              <div className="space-y-3">
                {analytics.weak_areas.map((w, idx) => (
                  <div key={idx} className="p-4 rounded-xl bg-white border border-[#E8EAF2] space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold text-sm text-[#20243A] flex items-center gap-2">
                        <AlertTriangle className="w-4 h-4 text-[#F5B94C]" />
                        {w.metric}
                      </span>
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-extrabold text-[#20243A] tabular-nums">{w.average_score}%</span>
                        <span
                          className={`text-[10px] font-bold uppercase px-2 py-0.5 rounded-full border ${
                            severityBadge[w.severity] || severityBadge.medium
                          }`}
                        >
                          {w.severity} priority
                        </span>
                      </div>
                    </div>
                    <p className="text-xs text-[#737B91] leading-relaxed">{w.recommendation}</p>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="lg:col-span-5 luminous-card p-6 space-y-4">
            <div>
              <h2 className="font-display text-base font-bold text-[#20243A]">Performance by Round Type</h2>
              <p className="text-xs text-[#737B91]">Compare readiness across Technical, HR, Behavioral &amp; Aptitude</p>
            </div>

            {!analytics?.round_breakdown || analytics.round_breakdown.length === 0 ? (
              <div className="p-6 rounded-xl bg-[#F7F8FC] border border-dashed border-[#E8EAF2] text-xs text-[#9AA2B2] text-center">
                No round metrics recorded yet.
              </div>
            ) : (
              <div className="space-y-3">
                {analytics.round_breakdown.map((rb) => (
                  <div key={rb.round_type} className="p-3.5 rounded-xl bg-[#F7F8FC] border border-[#E8EAF2] space-y-2">
                    <div className="flex items-center justify-between text-xs font-semibold">
                      <span className="capitalize text-[#20243A]">{rb.round_type} Round ({rb.sessions})</span>
                      <span className="font-bold text-[#635BEB] tabular-nums">{rb.avg_score}%</span>
                    </div>
                    <div className="w-full h-2 bg-white rounded-full overflow-hidden border border-[#E8EAF2]">
                      <div
                        className="h-full bg-brand-gradient rounded-full"
                        style={{ width: `${Math.min(100, Math.max(0, rb.avg_score))}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Interview Reminders & Scheduling */}
        <div data-tour="analytics-reminders" className="luminous-card p-6 space-y-5">
          <div className="flex items-center gap-2.5 border-b border-[#E8EAF2] pb-4">
            <div className="w-9 h-9 rounded-xl bg-[#F0EEFF] text-[#635BEB] flex items-center justify-center">
              <CalendarClock className="w-5 h-5" />
            </div>
            <div>
              <h2 className="font-display text-base font-bold text-[#20243A]">
                Schedule Interview Reminders
              </h2>
              <p className="text-xs text-[#737B91]">
                Create upcoming practice reminders with in-app alerts &amp; email notifications
              </p>
            </div>
          </div>

          {reminderMsg && (
            <div className="flex items-center gap-2 p-3 rounded-xl bg-[#E6FAF6] border border-[#A7EDE0] text-[#128A76] text-xs font-semibold">
              <CheckCircle2 className="w-4 h-4 shrink-0" />
              <span>{reminderMsg}</span>
            </div>
          )}

          <form onSubmit={handleScheduleReminder} className="grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
            <div>
              <label className="block text-xs font-semibold text-[#20243A] mb-1">Target Role</label>
              <input
                value={remForm.target_role}
                onChange={(e) => setRemForm({ ...remForm, target_role: e.target.value })}
                className="w-full px-3 py-2 bg-[#F7F8FC] border border-[#E8EAF2] rounded-xl text-xs text-[#20243A]"
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#20243A] mb-1">Round Type</label>
              <select
                value={remForm.interview_type}
                onChange={(e) => setRemForm({ ...remForm, interview_type: e.target.value })}
                className="w-full px-3 py-2 bg-[#F7F8FC] border border-[#E8EAF2] rounded-xl text-xs text-[#20243A]"
              >
                <option value="technical">Technical</option>
                <option value="hr">HR</option>
                <option value="behavioral">Behavioral</option>
                <option value="aptitude">Aptitude</option>
                <option value="mixed">Mixed</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#20243A] mb-1">Date &amp; Time</label>
              <input
                type="datetime-local"
                value={remForm.scheduled_at}
                onChange={(e) => setRemForm({ ...remForm, scheduled_at: e.target.value })}
                className="w-full px-3 py-2 bg-[#F7F8FC] border border-[#E8EAF2] rounded-xl text-xs text-[#20243A]"
                required
              />
            </div>
            <LuminousButton type="submit" loading={savingReminder} icon={CalendarClock} className="py-2">
              Schedule Reminder
            </LuminousButton>
          </form>

          {reminders.length > 0 && (
            <div className="divide-y divide-[#E8EAF2]">
              {reminders.map((r) => (
                <div key={r.id} className="py-3 flex flex-wrap items-center justify-between gap-3 text-xs">
                  <div>
                    <span className="font-bold text-[#20243A]">{r.target_role}</span>
                    <span className="ml-2 px-2 py-0.5 rounded-full bg-[#F0EEFF] text-[#635BEB] capitalize font-semibold">
                      {r.interview_type}
                    </span>
                    <div className="text-[#737B91] mt-0.5 tabular-nums">
                      Scheduled: {new Date(r.scheduled_at).toLocaleString()}
                      {r.email_sent && ' • Email alert dispatched'}
                    </div>
                  </div>
                  <LuminousButton
                    type="button"
                    variant="danger"
                    onClick={() => handleDeleteReminder(r.id)}
                    className="py-1 px-2.5 text-xs"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </LuminousButton>
                </div>
              ))}
            </div>
          )}
        </div>
      </PageMotion>
    </AppShell>
  );
}
