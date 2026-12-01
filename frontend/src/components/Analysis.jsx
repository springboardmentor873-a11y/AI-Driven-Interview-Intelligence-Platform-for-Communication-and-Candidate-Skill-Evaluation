import { Chip, label } from "./ui";

const CAT = { ai_ml: "AI / ML", cloud_devops: "Cloud & DevOps" };

export default function Analysis({ data }) {
  const skills = data.skills || {};
  return (
    <div className="mt-4 border-t border-slate-100 pt-4 space-y-4 text-sm">
      <p className="text-slate-700">{data.summary}</p>

      <div>
        <p className="font-medium mb-2">Skills detected</p>
        {Object.keys(skills).length === 0 && <p className="text-slate-500">No known skills found in the text.</p>}
        {Object.entries(skills).map(([cat, list]) => (
          <div key={cat} className="flex flex-wrap items-center gap-1.5 mb-1.5">
            <span className="w-28 text-xs text-slate-500">{CAT[cat] || label(cat)}</span>
            {list.map((s) => <Chip key={s}>{s}</Chip>)}
          </div>
        ))}
      </div>

      <div className="grid sm:grid-cols-2 gap-4">
        <div>
          <p className="font-medium mb-1">Experience</p>
          <p className="text-slate-600">{label(data.experience.level)} · {data.experience.total_years} yrs</p>
          <ul className="mt-1 text-slate-600 space-y-0.5">
            {data.experience.entries.map((e, i) => <li key={i}>{e.title}{e.period && ` (${e.period})`}</li>)}
          </ul>
        </div>
        <div>
          <p className="font-medium mb-1">Education</p>
          {data.education.length === 0 && <p className="text-slate-500">Not detected.</p>}
          <ul className="text-slate-600 space-y-1">
            {data.education.map((e, i) => (
              <li key={i}>{e.degree}{e.institution && `, ${e.institution}`}{e.period && ` (${e.period})`}{e.score && ` · ${e.score}`}</li>
            ))}
          </ul>
        </div>
      </div>

      {data.projects.length > 0 && (
        <div>
          <p className="font-medium mb-1">Projects</p>
          <ul className="list-disc ml-5 text-slate-600">{data.projects.map((p) => <li key={p}>{p}</li>)}</ul>
        </div>
      )}
      <p className="text-xs text-slate-400">
        Suggested interview domain: {data.suggested_domain} · Analysed by {data.source === "openai" ? "OpenAI" : "the built-in rule-based engine"}
      </p>
    </div>
  );
}
