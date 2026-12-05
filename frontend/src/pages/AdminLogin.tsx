
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { BrainCircuit, LockKeyhole, Mail, ArrowLeft } from "lucide-react";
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
    <main className="min-h-screen bg-[#080d1a] text-white flex items-center justify-center px-6 py-12">
      <div className="fixed top-0 left-0 w-96 h-96 bg-blue-600/10 blur-[130px] rounded-full pointer-events-none" />
      <div className="fixed bottom-0 right-0 w-96 h-96 bg-purple-600/10 blur-[130px] rounded-full pointer-events-none" />

      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="relative w-full max-w-md"
      >
        <button
          type="button"
          onClick={() => navigate("/")}
          className="mb-8 flex items-center gap-2 text-sm text-gray-400 hover:text-white transition"
        >
          <ArrowLeft size={16} />
          Back to Home
        </button>

        <div className="rounded-2xl border border-white/10 bg-white/[0.04] p-8 shadow-2xl">
          <div className="mb-7 flex flex-col items-center text-center">
            <div className="mb-4 rounded-2xl bg-blue-500/15 p-4 text-blue-400">
              <BrainCircuit size={34} />
            </div>

            <h1 className="text-2xl font-bold">
              SmartHire <span className="text-blue-400">AI</span>
            </h1>

            <div className="mt-4 flex items-center gap-2 text-blue-400">
              <LockKeyhole size={17} />
              <span className="text-sm font-semibold">Administrator Access</span>
            </div>

            <p className="mt-3 text-sm text-gray-400">
              Sign in using your existing administrator account.
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <label className="mb-2 block text-sm text-gray-300">
                Admin Email
              </label>
              <div className="flex items-center rounded-xl border border-white/10 bg-black/20 px-4">
                <Mail size={17} className="text-gray-500" />
                <input
                  type="email"
                  required
                  autoComplete="username"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  placeholder="Enter admin email"
                  className="w-full bg-transparent px-3 py-3 text-white outline-none placeholder:text-gray-600"
                />
              </div>
            </div>

            <div>
              <label className="mb-2 block text-sm text-gray-300">
                Password
              </label>
              <div className="flex items-center rounded-xl border border-white/10 bg-black/20 px-4">
                <LockKeyhole size={17} className="text-gray-500" />
                <input
                  type="password"
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  placeholder="Enter admin password"
                  className="w-full bg-transparent px-3 py-3 text-white outline-none placeholder:text-gray-600"
                />
              </div>
            </div>

            {error && (
              <p className="rounded-lg border border-red-500/20 bg-red-500/10 p-3 text-sm text-red-400">
                {error}
              </p>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-xl bg-blue-600 py-3 font-semibold text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {loading ? "Signing in..." : "Sign In as Admin"}
            </button>
          </form>

          <p className="mt-6 text-center text-xs text-gray-500">
            Administrator accounts cannot be created from this page.
          </p>
        </div>
      </motion.div>
    </main>
  );
}
