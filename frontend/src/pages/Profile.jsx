import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { UserCog, ShieldCheck, Save, KeyRound, CheckCircle2, AlertCircle } from 'lucide-react';
import api from '../api';
import AppShell from '../components/AppShell';
import { AIBadge, LuminousButton, PageMotion } from '../components/LuminousUI';

export default function Profile() {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [savingProfile, setSavingProfile] = useState(false);
  const [savingPassword, setSavingPassword] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  const [form, setForm] = useState({
    email: '',
    first_name: '',
    last_name: '',
    phone: '',
    bio: '',
    target_role: '',
    company_name: '',
    designation: '',
  });

  const [pwdForm, setPwdForm] = useState({
    old_password: '',
    new_password: '',
    confirm_password: '',
  });

  const nav = useNavigate();

  useEffect(() => {
    const loadProfile = async () => {
      try {
        const { data } = await api.get('/auth/me/');
        setUser(data);
        setForm({
          email: data.email || '',
          first_name: data.first_name || '',
          last_name: data.last_name || '',
          phone: data.candidate_profile?.phone || '',
          bio: data.candidate_profile?.bio || '',
          target_role: data.candidate_profile?.target_role || '',
          company_name: data.recruiter_profile?.company_name || '',
          designation: data.recruiter_profile?.designation || '',
        });
      } catch {
        nav('/login');
      } finally {
        setLoading(false);
      }
    };
    loadProfile();
  }, [nav]);

  const handleProfileSave = async (e) => {
    e.preventDefault();
    setMessage('');
    setError('');
    setSavingProfile(true);
    try {
      const payload = {
        email: form.email,
        first_name: form.first_name,
        last_name: form.last_name,
      };
      if (user.role === 'candidate') {
        payload.candidate_profile = {
          phone: form.phone,
          bio: form.bio,
          target_role: form.target_role,
        };
      } else if (user.role === 'recruiter') {
        payload.recruiter_profile = {
          company_name: form.company_name,
          designation: form.designation,
        };
      }
      const { data } = await api.patch('/auth/me/', payload);
      setUser(data);
      setMessage('Account profile updated successfully.');
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to update profile.');
    } finally {
      setSavingProfile(false);
    }
  };

  const handlePasswordChange = async (e) => {
    e.preventDefault();
    setMessage('');
    setError('');
    if (pwdForm.new_password !== pwdForm.confirm_password) {
      setError('New password and confirmation do not match.');
      return;
    }
    setSavingPassword(true);
    try {
      await api.post('/auth/change-password/', {
        old_password: pwdForm.old_password,
        new_password: pwdForm.new_password,
      });
      setPwdForm({ old_password: '', new_password: '', confirm_password: '' });
      setMessage('Password changed successfully.');
    } catch (err) {
      setError(err.response?.data?.error || err.response?.data?.new_password?.[0] || 'Password update failed.');
    } finally {
      setSavingPassword(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-[#F7F8FC] flex items-center justify-center">
        <div className="text-sm font-medium text-[#737B91]">Loading account settings...</div>
      </div>
    );
  }

  const inputClass =
    'w-full px-3.5 py-2.5 bg-[#F7F8FC] border border-[#E8EAF2] rounded-xl text-sm text-[#20243A] placeholder-[#9AA2B2] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#635BEB]/25 focus:border-[#635BEB] transition';

  return (
    <AppShell user={user} pageTitle="Profile & Security">
      <PageMotion className="max-w-4xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <AIBadge tone="violet">{user?.role} account</AIBadge>
            <h1 className="font-display text-2xl sm:text-3xl font-bold text-[#20243A] tracking-tight">
              Account &amp; Profile Settings
            </h1>
            <p className="text-sm text-[#737B91]">
              Manage your personal identity, career focus, and authentication security.
            </p>
          </div>
        </div>

        {message && (
          <div className="flex items-center gap-2.5 p-3.5 rounded-xl bg-[#E6FAF6] border border-[#A7EDE0] text-[#128A76] text-xs font-semibold">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{message}</span>
          </div>
        )}
        {error && (
          <div className="flex items-center gap-2.5 p-3.5 rounded-xl bg-[#FFF1F3] border border-[#FBC5CC] text-[#C24554] text-xs font-semibold">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleProfileSave} className="luminous-card p-6 sm:p-7 space-y-5">
          <div className="flex items-center gap-3 border-b border-[#E8EAF2] pb-4">
            <div className="w-9 h-9 rounded-xl bg-[#F0EEFF] text-[#635BEB] flex items-center justify-center">
              <UserCog className="w-5 h-5" />
            </div>
            <div>
              <h2 className="font-display text-base font-bold text-[#20243A]">Profile Information</h2>
              <p className="text-xs text-[#737B91]">Used to personalize AI evaluation summaries and reports</p>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-[#20243A] mb-1.5">Username</label>
              <input
                value={user?.username || ''}
                disabled
                className="w-full px-3.5 py-2.5 border border-[#E8EAF2] bg-[#F7F8FC] rounded-xl text-sm text-[#9AA2B2] cursor-not-allowed"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#20243A] mb-1.5">Email Address</label>
              <input
                type="email"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                className={inputClass}
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#20243A] mb-1.5">First Name</label>
              <input
                value={form.first_name}
                onChange={(e) => setForm({ ...form, first_name: e.target.value })}
                className={inputClass}
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#20243A] mb-1.5">Last Name</label>
              <input
                value={form.last_name}
                onChange={(e) => setForm({ ...form, last_name: e.target.value })}
                className={inputClass}
              />
            </div>
          </div>

          {user?.role === 'candidate' && (
            <div className="space-y-4 pt-3 border-t border-[#E8EAF2]">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-[#20243A] mb-1.5">Target Role</label>
                  <input
                    value={form.target_role}
                    onChange={(e) => setForm({ ...form, target_role: e.target.value })}
                    placeholder="e.g. Full Stack Developer"
                    className={inputClass}
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-[#20243A] mb-1.5">Phone</label>
                  <input
                    value={form.phone}
                    onChange={(e) => setForm({ ...form, phone: e.target.value })}
                    placeholder="+1 555 0100"
                    className={inputClass}
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-[#20243A] mb-1.5">Bio / Career Objective</label>
                <textarea
                  rows={3}
                  value={form.bio}
                  onChange={(e) => setForm({ ...form, bio: e.target.value })}
                  className={inputClass}
                />
              </div>
            </div>
          )}

          {user?.role === 'recruiter' && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-3 border-t border-[#E8EAF2]">
              <div>
                <label className="block text-xs font-semibold text-[#20243A] mb-1.5">Company Name</label>
                <input
                  value={form.company_name}
                  onChange={(e) => setForm({ ...form, company_name: e.target.value })}
                  className={inputClass}
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-[#20243A] mb-1.5">Designation</label>
                <input
                  value={form.designation}
                  onChange={(e) => setForm({ ...form, designation: e.target.value })}
                  className={inputClass}
                />
              </div>
            </div>
          )}

          <div className="pt-1">
            <LuminousButton type="submit" loading={savingProfile} icon={Save}>
              {savingProfile ? 'Saving...' : 'Save Profile Changes'}
            </LuminousButton>
          </div>
        </form>

        <form onSubmit={handlePasswordChange} className="luminous-card p-6 sm:p-7 space-y-5">
          <div className="flex items-center gap-3 border-b border-[#E8EAF2] pb-4">
            <div className="w-9 h-9 rounded-xl bg-[#E6FAF6] text-[#20BFA5] flex items-center justify-center">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <div>
              <h2 className="font-display text-base font-bold text-[#20243A]">Security &amp; Password</h2>
              <p className="text-xs text-[#737B91]">Update your account password securely</p>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold text-[#20243A] mb-1.5">Current Password</label>
              <input
                type="password"
                value={pwdForm.old_password}
                onChange={(e) => setPwdForm({ ...pwdForm, old_password: e.target.value })}
                className={inputClass}
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#20243A] mb-1.5">New Password</label>
              <input
                type="password"
                minLength={6}
                value={pwdForm.new_password}
                onChange={(e) => setPwdForm({ ...pwdForm, new_password: e.target.value })}
                className={inputClass}
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#20243A] mb-1.5">Confirm New Password</label>
              <input
                type="password"
                minLength={6}
                value={pwdForm.confirm_password}
                onChange={(e) => setPwdForm({ ...pwdForm, confirm_password: e.target.value })}
                className={inputClass}
                required
              />
            </div>
          </div>

          <LuminousButton type="submit" variant="dark" loading={savingPassword} icon={KeyRound}>
            {savingPassword ? 'Updating...' : 'Update Password'}
          </LuminousButton>
        </form>
      </PageMotion>
    </AppShell>
  );
}
