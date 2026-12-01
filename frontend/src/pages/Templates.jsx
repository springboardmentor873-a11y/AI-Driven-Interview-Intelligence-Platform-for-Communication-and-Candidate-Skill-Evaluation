import { useEffect, useState } from "react";
import api, { errorMessage } from "../api";
import { useAuth } from "../AuthContext";
import { inputCls, btnCls } from "./AuthLayout";
import { Chip, cap } from "../components/ui";

export default function Templates() {
  const { user } = useAuth();
  const [opts, setOpts] = useState({ types: [], difficulties: [], domains: [] });
  const [list, setList] = useState([]);
  const [error, setError] = useState("");
  const [form, setForm] = useState({ title: "", interview_type: "technical", difficulty: "medium",
    domain: "general", num_questions: 5, duration_minutes: 20 });

  const load = () => api.get("/api/templates").then((r) => setList(r.data)).catch((e) => setError(errorMessage(e)));
  useEffect(() => { api.get("/api/interviews/options").then((r) => setOpts(r.data)); load(); }, []);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const create = async (e) => {
    e.preventDefault(); setError("");
    try {
      await api.post("/api/templates", { ...form, num_questions: +form.num_questions, duration_minutes: +form.duration_minutes });
      setForm({ ...form, title: "" }); load();
    } catch (err) { setError(errorMessage(err)); }
  };
  const remove = async (id) => {
    if (!window.confirm("Delete this template?")) return;
    try { await api.delete(`/api/templates/${id}`); load(); } catch (err) { setError(errorMessage(err)); }
  };

  return (
    <>
      <h1 className="text-2xl font-semibold">Interview templates</h1>
      <p className="text-slate-500 mb-6">Candidates can start an interview from any template.</p>

      <form onSubmit={create} className="rounded-xl border border-slate-200 bg-white p-5 grid sm:grid-cols-2 gap-3">
        <input className={`${inputCls} sm:col-span-2`} placeholder="Template title" required minLength={3}
          value={form.title} onChange={set("title")} />
        <select className={inputCls} value={form.interview_type} onChange={set("interview_type")}>
          {opts.types.map((t) => <option key={t} value={t}>{t === "hr" ? "HR" : cap(t)}</option>)}
        </select>
        <select className={inputCls} value={form.difficulty} onChange={set("difficulty")}>
          {opts.difficulties.map((d) => <option key={d} value={d}>{cap(d)}</option>)}
        </select>
        <select className={inputCls} value={form.domain} onChange={set("domain")}>
          {opts.domains.map((d) => <option key={d} value={d}>{cap(d)}</option>)}
        </select>
        <div className="flex gap-3">
          <input className={inputCls} type="number" min={3} max={15} title="Questions" value={form.num_questions} onChange={set("num_questions")} />
          <input className={inputCls} type="number" min={5} max={120} title="Minutes" value={form.duration_minutes} onChange={set("duration_minutes")} />
        </div>
        <button className={`${btnCls} sm:col-span-2`}>Create template</button>
      </form>
      {error && <p className="text-sm text-red-600 mt-3">{error}</p>}

      <ul className="mt-6 space-y-3">
        {list.length === 0 && <p className="text-slate-500">No templates yet.</p>}
        {list.map((t) => (
          <li key={t.id} className="flex items-center justify-between rounded-xl border border-slate-200 bg-white p-4">
            <div>
              <p className="font-medium">{t.title}</p>
              <div className="flex flex-wrap gap-1.5 mt-1.5">
                <Chip>{t.interview_type === "hr" ? "HR" : cap(t.interview_type)}</Chip>
                <Chip>{cap(t.difficulty)}</Chip><Chip>{cap(t.domain)}</Chip>
                <Chip>{t.num_questions} questions</Chip><Chip>~{t.duration_minutes} min</Chip>
              </div>
              <p className="text-xs text-slate-400 mt-1.5">By {t.creator_name}</p>
            </div>
            {(t.created_by === user.id || user.role === "admin") && (
              <button className="text-red-600 text-sm font-medium" onClick={() => remove(t.id)}>Delete</button>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}
