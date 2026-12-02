import { useState, useEffect, useRef } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import api from '../api';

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
      setError(err.response?.data?.detail || 'Invalid username or password');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col justify-center py-12 sm:px-6 lg:px-8">
      <div className="sm:mx-auto sm:w-full sm:max-w-md">
        <div className="flex justify-center">
          <div className="h-12 w-12 rounded-xl bg-blue-600 flex items-center justify-center text-white font-bold text-2xl shadow-lg shadow-blue-500/30">
            S
          </div>
        </div>
        <h2 className="mt-4 text-center text-3xl font-extrabold text-slate-900 tracking-tight">
          SmartHire AI
        </h2>
        <p className="mt-2 text-center text-sm text-slate-600">
          Sign in to your account
        </p>
      </div>

      <div className="mt-8 sm:mx-auto sm:w-full sm:max-w-md">
        <div className="bg-white py-8 px-6 shadow-xl shadow-slate-200/50 sm:rounded-2xl sm:px-10 border border-slate-100">
          {error && (
            <div className="mb-4 p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-sm">
              {error}
            </div>
          )}

          <form onSubmit={submit} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">
                Username
              </label>
              <input
                className="w-full px-3 py-2 border border-slate-300 rounded-lg shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500 text-sm"
                placeholder="Enter your username"
                value={f.username}
                onChange={(e) => setF({ ...f, username: e.target.value })}
                required
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">
                Password
              </label>
              <input
                className="w-full px-3 py-2 border border-slate-300 rounded-lg shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500 text-sm"
                type="password"
                placeholder="Enter your password"
                value={f.password}
                onChange={(e) => setF({ ...f, password: e.target.value })}
                required
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full flex justify-center py-2.5 px-4 border border-transparent rounded-lg shadow-sm text-sm font-semibold text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50 transition"
            >
              {loading ? 'Signing in...' : 'Sign In'}
            </button>
          </form>

          <div className="mt-5">
            <div className="relative flex py-2 items-center">
              <div className="flex-grow border-t border-slate-200"></div>
              <span className="flex-shrink mx-3 text-xs text-slate-400 uppercase font-medium">Or OAuth2</span>
              <div className="flex-grow border-t border-slate-200"></div>
            </div>
            {googleClientId ? (
              <div ref={googleBtnRef} className="mt-2 flex justify-center" />
            ) : (
              <button
                type="button"
                onClick={() =>
                  setError(
                    'Google OAuth2 endpoint (/api/auth/oauth/google/) is active. Configure GOOGLE_OAUTH_CLIENT_ID in backend/.env to enable live Google Sign-In.'
                  )
                }
                className="mt-2 w-full flex items-center justify-center gap-2 py-2.5 px-4 border border-slate-300 rounded-lg text-xs font-semibold text-slate-700 bg-white hover:bg-slate-50 transition cursor-pointer"
              >
                <span className="font-bold text-blue-600">G</span>
                Continue with Google (OAuth2)
              </button>
            )}
          </div>

          <div className="mt-6 text-center text-sm text-slate-600">
            Don't have an account?{' '}
            <Link to="/register" className="font-semibold text-blue-600 hover:text-blue-500">
              Create an account
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
