import { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { User, Mail, Lock, Briefcase, Sparkles, CheckCircle2, ArrowRight } from 'lucide-react';
import api from '../api';
import { BrandMark, LuminousButton, AIBadge } from '../components/LuminousUI';

export default function Register() {
  const [f, setF] = useState({
    username: '',
    email: '',
    password: '',
    role: 'candidate',
  });
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const nav = useNavigate();

  const submit = async (e) => {
    if (e) e.preventDefault();
    setError('');
    setLoading(true);
    try {
      await api.post('/auth/register/', f);
      const { data } = await api.post('/auth/login/', {
        username: f.username,
        password: f.password,
      });
      localStorage.setItem('access', data.access);
      if (data.refresh) {
        localStorage.setItem('refresh', data.refresh);
      }
      nav('/dashboard');
    } catch (err) {
      const resp = err.response?.data;
      if (!err.response) {
        setError('Cannot reach backend server (http://localhost:8000). Ensure Django is running.');
      } else if (typeof resp === 'object') {
        const firstKey = Object.keys(resp)[0];
        const val = resp[firstKey];
        setError(Array.isArray(val) ? `${firstKey}: ${val[0]}` : String(val));
      } else {
        setError('Registration failed. Please check your details.');
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F7F8FC] grid grid-cols-1 lg:grid-cols-12">
      {/* Left Brand Showcase */}
      <div className="hidden lg:flex lg:col-span-5 bg-dark-gradient relative overflow-hidden p-12 flex-col justify-between text-white">
        <div className="absolute inset-0 bg-fine-grid-dark opacity-70 pointer-events-none" />
        <div
          className="absolute -bottom-24 -left-16 w-80 h-80 rounded-full blur-3xl opacity-35 pointer-events-none"
          style={{ background: 'radial-gradient(circle, #7957E8 0%, transparent 70%)' }}
        />

        <div className="relative z-10 flex items-center justify-between">
          <BrandMark dark />
          <AIBadge tone="dark">AI Onboarding</AIBadge>
        </div>

        <div className="relative z-10 space-y-5">
          <h1 className="font-display text-3xl font-extrabold tracking-tight leading-snug">
            Launch Your AI Interview Workspace in Seconds.
          </h1>
          <p className="text-sm text-[#9AA2B2] leading-relaxed">
            Choose <strong className="text-white">Candidate</strong> to practice tailored technical &amp; behavioral interviews, or <strong className="text-white">Recruiter</strong> to evaluate talent pipelines side-by-side.
          </p>

          <div className="luminous-glass-dark rounded-2xl p-5 space-y-3 text-xs">
            <div className="flex items-center gap-2.5 text-white font-semibold">
              <Sparkles className="w-4 h-4 text-[#38BDF8]" />
              Included Across Every Session
            </div>
            <ul className="space-y-2 text-[#9AA2B2]">
              <li className="flex items-center gap-2">
                <CheckCircle2 className="w-3.5 h-3.5 text-[#20BFA5]" /> AI Resume Skill &amp; Role Extraction
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="w-3.5 h-3.5 text-[#20BFA5]" /> Real-Time Eye Contact &amp; Emotion Telemetry
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="w-3.5 h-3.5 text-[#20BFA5]" /> Whisper Speech Pace &amp; Filler Diagnostics
              </li>
            </ul>
          </div>
        </div>

        <p className="relative z-10 text-xs text-[#9AA2B2]">
          SmartHire AI • Luminous Assessment Platform
        </p>
      </div>

      {/* Right Register Card */}
      <div className="lg:col-span-7 flex flex-col justify-center px-6 py-12 sm:px-12 bg-fine-grid">
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3 }}
          className="mx-auto w-full max-w-md space-y-6"
        >
          <div className="lg:hidden flex justify-center">
            <BrandMark />
          </div>

          <div className="luminous-card p-8 sm:p-9 bg-white space-y-6">
            <div className="space-y-1.5">
              <h2 className="font-display text-2xl font-bold text-[#20243A] tracking-tight">
                Create an account
              </h2>
              <p className="text-sm text-[#737B91]">
                Join InterviewAI as a Candidate or Recruiter.
              </p>
            </div>

            {error && (
              <div className="p-3.5 rounded-xl bg-[#FFF1F3] border border-[#FBC5CC] text-[#C24554] text-xs font-medium">
                {error}
              </div>
            )}

            <form onSubmit={submit} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-[#20243A] mb-1.5">
                  Username
                </label>
                <div className="relative">
                  <User className="w-4 h-4 text-[#9AA2B2] absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    className="w-full pl-10 pr-3.5 py-2.5 bg-[#F7F8FC] border border-[#E8EAF2] rounded-xl text-sm text-[#20243A] placeholder-[#9AA2B2] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#635BEB]/25 focus:border-[#635BEB] transition"
                    placeholder="Choose a username"
                    value={f.username}
                    onChange={(e) => setF({ ...f, username: e.target.value })}
                    required
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#20243A] mb-1.5">
                  Email Address
                </label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-[#9AA2B2] absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    type="email"
                    className="w-full pl-10 pr-3.5 py-2.5 bg-[#F7F8FC] border border-[#E8EAF2] rounded-xl text-sm text-[#20243A] placeholder-[#9AA2B2] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#635BEB]/25 focus:border-[#635BEB] transition"
                    placeholder="you@example.com"
                    value={f.email}
                    onChange={(e) => setF({ ...f, email: e.target.value })}
                    required
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#20243A] mb-1.5">
                  Password
                </label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-[#9AA2B2] absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    type="password"
                    minLength={6}
                    className="w-full pl-10 pr-3.5 py-2.5 bg-[#F7F8FC] border border-[#E8EAF2] rounded-xl text-sm text-[#20243A] placeholder-[#9AA2B2] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#635BEB]/25 focus:border-[#635BEB] transition"
                    placeholder="Minimum 6 characters"
                    value={f.password}
                    onChange={(e) => setF({ ...f, password: e.target.value })}
                    required
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#20243A] mb-1.5">
                  Workspace Role
                </label>
                <div className="relative">
                  <Briefcase className="w-4 h-4 text-[#9AA2B2] absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <select
                    className="w-full pl-10 pr-3.5 py-2.5 bg-[#F7F8FC] border border-[#E8EAF2] rounded-xl text-sm text-[#20243A] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#635BEB]/25 focus:border-[#635BEB] transition"
                    value={f.role}
                    onChange={(e) => setF({ ...f, role: e.target.value })}
                  >
                    <option value="candidate">Candidate (Job Seeker / Student)</option>
                    <option value="recruiter">Recruiter (Hiring Team / HR)</option>
                  </select>
                </div>
              </div>

              <LuminousButton
                type="submit"
                loading={loading}
                icon={ArrowRight}
                className="w-full py-2.5"
              >
                {loading ? 'Creating account...' : 'Create Account'}
              </LuminousButton>
            </form>

            <div className="pt-1 text-center text-xs text-[#737B91]">
              Already have an account?{' '}
              <Link to="/login" className="font-semibold text-[#635BEB] hover:text-[#7957E8] transition">
                Sign in
              </Link>
            </div>
          </div>
        </motion.div>
      </div>
    </div>
  );
}
