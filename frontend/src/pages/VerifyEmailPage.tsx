import React, { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { CheckCircle2, Loader2, XCircle } from "lucide-react";
import BrandLogo from "../components/BrandLogo";
import { api, ApiError } from "../lib/api";

export default function VerifyEmailPage() {
  const [params] = useSearchParams();
  const token = params.get("token") || "";
  const [status, setStatus] = useState<"loading" | "success" | "error">(token ? "loading" : "error");
  const [message, setMessage] = useState<string>(
    token ? "Verifying your email..." : "Missing verification token in URL."
  );

  useEffect(() => {
    if (!token) return;
    api<{ message: string }>("/api/auth/verify-email", {
      method: "POST",
      body: JSON.stringify({ token }),
    })
      .then((res) => {
        setStatus("success");
        setMessage(res.message);
      })
      .catch((err) => {
        setStatus("error");
        setMessage(err instanceof ApiError ? err.message : "Verification failed.");
      });
  }, [token]);

  return (
    <div className="min-h-screen bg-[#FFFDF5] text-[#172033] flex items-center justify-center px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center space-y-2.5">
          <div className="flex justify-center">
            <BrandLogo variant="full" theme="light" size="md" />
          </div>
          <h1 className="text-2xl font-bold text-[#172033] tracking-tight">Email Verification</h1>
        </div>

        <div className="rounded-3xl border border-[#172033]/12 bg-white p-6 shadow-xl shadow-[#172033]/5 text-center space-y-4">
          {status === "loading" && <Loader2 className="w-10 h-10 text-[#3454D1] mx-auto animate-spin" />}
          {status === "success" && <CheckCircle2 className="w-10 h-10 text-emerald-600 mx-auto" />}
          {status === "error" && <XCircle className="w-10 h-10 text-rose-600 mx-auto" />}
          <p className="text-sm text-[#172033]/80">{message}</p>
          <Link
            to="/login"
            className="inline-block px-5 py-2.5 rounded-xl bg-[#3454D1] hover:bg-[#2742B0] text-white text-sm font-semibold"
          >
            Continue to SmartHire AI
          </Link>
        </div>
      </div>
    </div>
  );
}
