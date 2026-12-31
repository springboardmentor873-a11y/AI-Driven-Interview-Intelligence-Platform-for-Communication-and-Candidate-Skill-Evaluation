import { useState, useEffect, useRef } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { User, Lock, ArrowRight, Sparkles, CheckCircle2, Eye, Mic, BrainCircuit } from 'lucide-react';
import api from '../api';
import { BrandMark, LuminousButton, AIBadge } from '../components/LuminousUI';

export default function Login() {
  const [f, setF] = useState({ username: '', password: '' });
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [googleClientId, setGoogleClientId] = useState('');
  const googleBtnRef = useRef(null);
  const nav = useNavigate();

  useEffect(() => {
    let active = true;
    const initGoogleOAuth = async () => {
      try {
        const { data } = await api.get('/auth/oauth/google/config/');
        const cid = data?.client_id || import.meta.env.VITE_GOOGLE_CLIENT_ID || '';
        if (!active || !cid) return;
        setGoogleClientId(cid);

        const renderBtn = () => {
          if (window.google?.accounts?.id && googleBtnRef.current) {
            window.google.accounts.id.initialize({
              client_id: cid,
              callback: async (response) => {
                setError('');
                setLoading(true);
                try {
                  const res = await api.post('/auth/oauth/google/', {
                    id_token: response.credential,
                    role: 'candidate',
                  });
                  localStorage.setItem('access', res.data.access);
                  if (res.data.refresh) localStorage.setItem('refresh', res.data.refresh);
                  nav('/dashboard');
                } catch (err) {
                  setError(err.response?.data?.error || 'Google OAuth2 sign-in failed.');
                } finally {
                  setLoading(false);
                }
              },
            });
            window.google.accounts.id.renderButton(googleBtnRef.current, {
              theme: 'outline',
              size: 'large',
              width: '100%',
            });
          }
        };

        if (!document.getElementById('google-gsi-script')) {
          const s = document.createElement('script');
          s.id = 'google-gsi-script';
          s.src = 'https://accounts.google.com/gsi/client';
          s.async = true;
          s.defer = true;
          s.onload = renderBtn;
          document.body.appendChild(s);
        } else {
          renderBtn();
        }
      } catch {
        // Optional OAuth config endpoint
      }
    };
    initGoogleOAuth();
    return () => {
      active = false;
    };
  }, [nav]);

  const submit = async (e) => {
    if (e) e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const { data } = await api.post('/auth/login/', f);
      localStorage.setItem('access', data.access);
      if (data.refresh) {
        localStorage.setItem('refresh', data.refresh);
      }
      nav('/dashboard');
    } catch (err) {
      if (!err.response) {
        setError('Cannot reach backend server (http://localhost:8000). Ensure Django is running.');
      } else {
        setError(err.response?.data?.detail || 'Invalid username or password');
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F7F8FC] grid grid-cols-1 lg:grid-cols-12">
      {/* Left Brand & Restrained Glassmorphism Mockup Hero */}
      <div className="hidden lg:flex lg:col-span-6 bg-dark-gradient relative overflow-hidden p-12 flex-col justify-between text-white">
        <div className="absolute inset-0 bg-fine-grid-dark opacity-70 pointer-events-none" />
        <div
          className="absolute -top-24 -left-20 w-96 h-96 rounded-full blur-3xl opacity-35 pointer-events-none"
          style={{ background: 'radial-gradient(circle, #635BEB 0%, transparent 70%)' }}
        />
        <div
          className="absolute -bottom-28 right-0 w-96 h-96 rounded-full blur-3xl opacity-25 pointer-events-none"
          style={{ background: 'radial-gradient(circle, #38BDF8 0%, transparent 70%)' }}
        />

        <div className="relative z-10 flex items-center justify-between">
          <BrandMark dark />
          <AIBadge tone="dark">Luminous AI v3.0</AIBadge>
        </div>

        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45 }}
          className="relative z-10 space-y-6 max-w-lg"
        >
          <h1 className="font-display text-4xl font-extrabold tracking-tight leading-[1.15]">
            Interview Intelligence for{' '}
            <span className="text-ai-gradient">
              Confident Candidates &amp; Hiring Teams.
            </span>
          </h1>
          <p className="text-sm text-[#9AA2B2] leading-relaxed">
            Experience adaptive mock simulations powered by Groq LPU reasoning, Whisper speech diagnostics, and real-time MediaPipe eye-contact &amp; composure analytics.
          </p>

          {/* Glassmorphic Product Preview Card */}
          <div className="luminous-glass-dark rounded-2xl p-5 space-y-4 shadow-2xl">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-xs font-semibold text-white">
                <BrainCircuit className="w-4 h-4 text-[#38BDF8]" />
                <span>Live Assessment Snapshot</span>
              </div>
              <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-[#20BFA5]/20 text-[#20BFA5] border border-[#20BFA5]/30 tabular-nums">
                91.5% • Excellent
              </span>
            </div>

            <div className="grid grid-cols-3 gap-3 text-xs">
              <div className="rounded-xl bg-white/5 border border-white/10 p-3">
                <div className="flex items-center gap-1.5 text-[#9AA2B2] text-[11px]">
                  <Mic className="w-3.5 h-3.5 text-[#38BDF8]" />
                  Clarity
                </div>
                <div className="text-lg font-bold text-white mt-1 tabular-nums">94%</div>
              </div>
              <div className="rounded-xl bg-white/5 border border-white/10 p-3">
                <div className="flex items-center gap-1.5 text-[#9AA2B2] text-[11px]">
                  <Eye className="w-3.5 h-3.5 text-[#20BFA5]" />
                  Eye Contact
                </div>
                <div className="text-lg font-bold text-white mt-1 tabular-nums">89%</div>
              </div>
              <div className="rounded-xl bg-white/5 border border-white/10 p-3">
                <div className="flex items-center gap-1.5 text-[#9AA2B2] text-[11px]">
                  <Sparkles className="w-3.5 h-3.5 text-[#7957E8]" />
                  Relevance
                </div>
                <div className="text-lg font-bold text-white mt-1 tabular-nums">92%</div>
              </div>
            </div>
          </div>
        </motion.div>

        <div className="relative z-10 flex items-center gap-6 text-xs text-[#9AA2B2]">
          <span className="inline-flex items-center gap-1.5">
            <CheckCircle2 className="w-3.5 h-3.5 text-[#20BFA5]" /> Role-Based Access
          </span>
          <span className="inline-flex items-center gap-1.5">
            <CheckCircle2 className="w-3.5 h-3.5 text-[#20BFA5]" /> Groq Whisper STT
          </span>
          <span className="inline-flex items-center gap-1.5">
            <CheckCircle2 className="w-3.5 h-3.5 text-[#20BFA5]" /> Weighted AI Rubric
          </span>
        </div>
      </div>

      {/* Right Sign-In Form */}
      <div className="lg:col-span-6 flex flex-col justify-center px-6 py-12 sm:px-12 relative bg-fine-grid">
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3 }}
          className="mx-auto w-full max-w-md space-y-6"
        >
          <div className="lg:hidden flex justify-center">
            <BrandMark />
          </div>

          <div className="luminous-card p-8 sm:p-9 space-y-6 bg-white">
            <div className="space-y-1.5">
              <h2 className="font-display text-2xl font-bold text-[#20243A] tracking-tight">
                Welcome back
              </h2>
              <p className="text-sm text-[#737B91]">
                Sign in to access your Candidate, Recruiter, or Admin workspace.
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
                    placeholder="Enter your username"
                    value={f.username}
                    onChange={(e) => setF({ ...f, username: e.target.value })}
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
                    className="w-full pl-10 pr-3.5 py-2.5 bg-[#F7F8FC] border border-[#E8EAF2] rounded-xl text-sm text-[#20243A] placeholder-[#9AA2B2] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#635BEB]/25 focus:border-[#635BEB] transition"
                    placeholder="Enter your password"
                    value={f.password}
                    onChange={(e) => setF({ ...f, password: e.target.value })}
                    required
                  />
                </div>
              </div>

              <LuminousButton
                type="submit"
                loading={loading}
                icon={ArrowRight}
                className="w-full py-2.5"
              >
                {loading ? 'Signing in...' : 'Sign In'}
              </LuminousButton>
            </form>

            <div>
              <div className="relative flex py-2 items-center">
                <div className="flex-grow border-t border-[#E8EAF2]"></div>
                <span className="flex-shrink mx-3 text-[11px] text-[#9AA2B2] uppercase font-semibold tracking-wider">
                  Or OAuth2
                </span>
                <div className="flex-grow border-t border-[#E8EAF2]"></div>
              </div>

              {googleClientId ? (
                <div ref={googleBtnRef} className="mt-2 flex justify-center" />
              ) : (
                <LuminousButton
                  type="button"
                  variant="secondary"
                  className="w-full mt-2"
                  onClick={() =>
                    setError(
                      'Google OAuth2 endpoint (/api/auth/oauth/google/) is active. Configure GOOGLE_OAUTH_CLIENT_ID in backend/.env to enable live Google Sign-In.'
                    )
                  }
                >
                  <span className="inline-flex items-center gap-2">
                    <span className="font-extrabold text-[#635BEB]">G</span>
                    <span>Continue with Google (OAuth2)</span>
                  </span>
                </LuminousButton>
              )}
            </div>

            <div className="pt-1 text-center text-xs text-[#737B91]">
              Don&apos;t have an account?{' '}
              <Link to="/register" className="font-semibold text-[#635BEB] hover:text-[#7957E8] transition">
                Create an account
              </Link>
            </div>
          </div>
        </motion.div>
      </div>
    </div>
  );
}
