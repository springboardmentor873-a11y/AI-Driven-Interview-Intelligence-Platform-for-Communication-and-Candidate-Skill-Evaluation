import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import Navbar from "../components/layout/Navbar";
import Button from "../components/ui/Button";
import client from "../api/client";

/** The page behind the "Stop all emails" link in every email. It works without signing in because the link is signed. */
export default function Unsubscribe() {
  const [params] = useSearchParams();
  const token = params.get("token") || "";
  const [state, setState] = useState("ready"); // ready | working | done | invalid | error

  const stop = async () => {
    setState("working");
    try {
      await client.post("/api/notifications/unsubscribe/", { token });
      setState("done");
    } catch (error) {
      setState(error.response?.status === 400 ? "invalid" : "error");
    }
  };

  return (
    <div className="relative min-h-screen overflow-hidden bg-ink">
      <Navbar />
      <main className="relative mx-auto max-w-lg px-6 py-16 text-center">
        <h1 className="text-3xl font-extrabold">Stop all SmartHire emails?</h1>
        {!token && <p className="mt-4 text-white/60">This link is missing its code. Open the link from the email again.</p>}
        {token && state === "ready" && (
          <>
            <p className="mt-4 text-white/60">You will not get any more emails from SmartHire. You will still see notifications in the app.</p>
            <Button variant="solid" className="mt-8 !px-8 !py-3" onClick={stop}>Stop all emails</Button>
          </>
        )}
        {state === "working" && <p className="mt-4 text-white/60">One moment…</p>}
        {state === "done" && (
          <div role="status">
            <p className="mt-4 text-emerald-300">Done. You will not get any more emails from SmartHire.</p>
            <p className="mt-2 text-sm text-white/50">You can turn them back on any time in <Link to="/notifications/settings" className="font-semibold text-brand-400">Email settings</Link> after signing in.</p>
          </div>
        )}
        {state === "invalid" && <p role="alert" className="mt-4 text-red-300">This link is not valid or has expired. Sign in and use Email settings instead.</p>}
        {state === "error" && (
          <div role="alert">
            <p className="mt-4 text-red-300">Could not reach the server. Try again in a moment.</p>
            <Button variant="solid" className="mt-6 !px-6 !py-2.5" onClick={stop}>Try again</Button>
          </div>
        )}
      </main>
    </div>
  );
}
