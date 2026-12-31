import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { BrainCircuit, LockKeyhole, Mail, ArrowLeft, ShieldCheck } from "lucide-react";
import { loginAdmin } from "../services/authService";
import { useAuth } from "../context/AuthContext";

export default function AdminLogin() {
  const navigate = useNavigate();
  const { refreshUser } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError("");
    setLoading(true);

    try {
      const result = await loginAdmin({ email, password });

      sessionStorage.setItem("access_token", result.access_token);

      const currentUser = await refreshUser();

      if (!currentUser || currentUser.role !== "admin") {
        sessionStorage.removeItem("access_token");
        setError("Admin authentication failed.");
        return;
      }

      navigate("/admin", { replace: true });
    } catch (err: unknown) {
      sessionStorage.removeItem("access_token");

      const message =
        (err as { response?: { data?: { detail?: string } } })
          ?.response?.data?.detail;

      setError(message || "Unable to sign in. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#eef2f6] text-slate-800 flex flex-col">
      {/* Top JKBOSE-style Latest Update Ticker */}
      <div className="flex items-center border-b border-amber-500 bg-[#f4b400] text-slate-900">
        <div className="shrink-0 bg-[#083b68] px-4 py-2 text-[11px] font-bold uppercase tracking-wider text-white">
          Latest Update
        </div>
        <div className="flex items-center gap-2 overflow-x-auto whitespace-nowrap px-4 py-1.5 text-xs font-semibold">
          <span className="rounded-full bg-red-600 px-2 py-0.5 text-[10px] font-bold uppercase text-white">
            Notice
          </span>
          <span>
            SmartHire AI Administrator Portal — Authorized administrative login only.
          </span>
        </div>
      </div>

      {/* Top Portal Header */}
      <header className="border-b border-slate-200 bg-[#0b4f8a] text-white shadow-sm">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded bg-[#f4b400] text-slate-950 shadow-sm">
              <BrainCircuit size={22} />
            </div>
            <div>
              <p className="text-base font-bold leading-tight">SmartHire AI</p>
              <p className="text-[11px] font-semibold tracking-wider text-amber-300">
                ADMINISTRATOR PORTAL
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => navigate("/")}
            className="inline-flex items-center gap-1.5 rounded bg-white/10 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-white/20"
          >
            <ArrowLeft size={14} />
            Back to Home
          </button>
        </div>
      </header>

      {/* Main Login Card Area */}
      <main className="flex flex-1 items-center justify-center px-4 py-10">
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          className="w-full max-w-md overflow-hidden rounded border border-slate-200 bg-white shadow-sm"
        >
          {/* Card Header Bar */}
          <div className="flex items-center justify-between bg-[#0b4f8a] px-5 py-3 text-white">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider">
              <ShieldCheck size={15} className="text-[#f4b400]" />
              <span>Administrator Access</span>
            </div>
            <span className="rounded bg-[#f4b400] px-2 py-0.5 text-[10px] font-bold text-slate-950">
              SECURE
            </span>
          </div>

          <div className="border-l-4 border-l-[#f4b400] p-6 sm:p-7">
            <div className="mb-6 text-center">
              <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-full border border-blue-200 bg-blue-50 text-[#0b4f8a]">
                <BrainCircuit size={28} />
              </div>

              <h1 className="text-xl font-bold text-[#0b4f8a]">
                SmartHire <span className="text-amber-600">AI</span> Admin Sign In
              </h1>

              <p className="mt-1.5 text-xs sm:text-sm text-slate-600">
                Sign in using your existing administrator credentials.
              </p>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="mb-1.5 block text-xs font-bold uppercase tracking-wide text-slate-700">
                  Admin Email
                </label>
                <div className="flex items-center rounded border border-slate-300 bg-slate-50 px-3 focus-within:border-[#0b4f8a] focus-within:bg-white">
                  <Mail size={16} className="text-slate-400 shrink-0" />
                  <input
                    type="email"
                    required
                    autoComplete="username"
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                    placeholder="Enter admin email"
                    className="w-full bg-transparent px-2.5 py-2.5 text-sm text-slate-800 outline-none placeholder:text-slate-400"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-bold uppercase tracking-wide text-slate-700">
                  Password
                </label>
                <div className="flex items-center rounded border border-slate-300 bg-slate-50 px-3 focus-within:border-[#0b4f8a] focus-within:bg-white">
                  <LockKeyhole size={16} className="text-slate-400 shrink-0" />
                  <input
                    type="password"
                    required
                    autoComplete="current-password"
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    placeholder="Enter admin password"
                    className="w-full bg-transparent px-2.5 py-2.5 text-sm text-slate-800 outline-none placeholder:text-slate-400"
                  />
                </div>
              </div>

              {error && (
                <div className="rounded border-l-4 border-red-600 bg-red-50 p-3 text-xs font-medium text-red-800">
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={loading}
                className="w-full rounded bg-[#0b4f8a] py-2.5 text-sm font-bold uppercase tracking-wide text-white shadow-sm transition hover:bg-[#083b68] disabled:cursor-not-allowed disabled:opacity-60"
              >
                {loading ? "Signing in..." : "Sign In as Admin"}
              </button>
            </form>

            <p className="mt-5 border-t border-slate-100 pt-4 text-center text-xs text-slate-500">
              Administrator accounts cannot be created from this page.
            </p>
          </div>
        </motion.div>
      </main>
    </div>
  );
}
