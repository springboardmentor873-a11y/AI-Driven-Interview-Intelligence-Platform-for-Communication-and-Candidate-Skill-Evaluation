import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import api, { errorMessage } from "../api";
import { inputCls, btnCls } from "./AuthLayout";
import { cap } from "../components/ui";

export default function NewInterview() {
  const nav = useNavigate();
  const [opts, setOpts] = useState({ types: [], difficulties: [], domains: [] });
  const [templates, setTemplates] = useState([]);
  const [resumes, setResumes] = useState([]);
  const [form, setForm] = useState({ template_id: "", interview_type: "technical", difficulty: "medium",
    domain: "general", num_questions: 5, resume_id: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    Promise.all([api.get("/api/interviews/options"), api.get("/api/templates"), api.get("/api/resumes")])
      .then(([o, t, r]) => {
        setOpts(o.data); setTemplates(t.data); setResumes(r.data);
        const primary = r.data.find((x) => x.is_active);
        const suggested = primary?.parsed_data?.suggested_domain;
        if (suggested) setForm((f) => ({ ...f, domain: suggested }));
      })
      .catch((e) => setError(errorMessage(e)));
  }, []);

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  const usingTemplate = form.template_id !== "";
  const primary = resumes.find((r) => r.is_active);

  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setError("");
    const body = usingTemplate
      ? { template_id: +form.template_id }
      : { interview_type: form.interview_type, difficulty: form.difficulty, domain: form.domain,
          num_questions: +form.num_questions };
    if (form.resume_id) body.resume_id = +form.resume_id;
    try { nav(`/interviews/${(await api.post("/api/interviews", body)).data.id}`); }
    catch (err) { setError(errorMessage(err)); setBusy(false); }
  };

  return (
    <div className="max-w-lg">
      <h1 className="text-2xl font-semibold">New mock interview</h1>
      <p className="text-slate-500 mb-6">Questions are generated from your resume skills, the interview type and the difficulty.</p>
      <form onSubmit={submit} className="space-y-4">
        {templates.length > 0 && (
          <label className="block text-sm font-medium">Template
            <select className={`${inputCls} mt-1 font-normal`} value={form.template_id} onChange={set("template_id")}>
              <option value="">Custom (choose below)</option>
              {templates.map((t) => <option key={t.id} value={t.id}>{t.title} ({t.interview_type}, {t.difficulty})</option>)}
            </select>
          </label>
        )}
        {!usingTemplate && (
          <>
            <label className="block text-sm font-medium">Interview type
              <select className={`${inputCls} mt-1 font-normal`} value={form.interview_type} onChange={set("interview_type")}>
                {opts.types.map((t) => <option key={t} value={t}>{t === "hr" ? "HR" : cap(t)}</option>)}
              </select>
            </label>
            <div className="grid grid-cols-2 gap-3">
              <label className="block text-sm font-medium">Difficulty
                <select className={`${inputCls} mt-1 font-normal`} value={form.difficulty} onChange={set("difficulty")}>
                  {opts.difficulties.map((d) => <option key={d} value={d}>{cap(d)}</option>)}
                </select>
              </label>
              <label className="block text-sm font-medium">Questions
                <input className={`${inputCls} mt-1 font-normal`} type="number" min={3} max={15}
                  value={form.num_questions} onChange={set("num_questions")} />
              </label>
            </div>
            <label className="block text-sm font-medium">Domain
              <select className={`${inputCls} mt-1 font-normal`} value={form.domain} onChange={set("domain")}>
                {opts.domains.map((d) => <option key={d} value={d}>{cap(d)}</option>)}
              </select>
            </label>
          </>
        )}
        <label className="block text-sm font-medium">Resume
          <select className={`${inputCls} mt-1 font-normal`} value={form.resume_id} onChange={set("resume_id")}>
            <option value="">{primary ? `Primary: ${primary.filename}` : "None uploaded"}</option>
            {resumes.filter((r) => !r.is_active).map((r) => <option key={r.id} value={r.id}>{r.filename}</option>)}
          </select>
        </label>
        {resumes.length === 0 && (
          <p className="text-sm text-slate-500">
            No resume yet, so questions will be general. <Link to="/resumes" className="text-accent font-medium">Upload one</Link> for personalised questions.
          </p>
        )}
        {error && <p className="text-sm text-red-600">{error}</p>}
        <button className={btnCls} disabled={busy}>{busy ? "Generating questions…" : "Generate interview"}</button>
      </form>
    </div>
  );
}
