import React, { useEffect, useState } from "react";
import {
  Award,
  Briefcase,
  CheckCircle2,
  Code2,
  Compass,
  ExternalLink,
  FileText,
  FolderGit2,
  GraduationCap,
  Loader2,
  ShieldCheck,
  Sparkles,
  Trash2,
  Trophy,
  Upload,
} from "lucide-react";
import { api, ApiError, Resume } from "../lib/api";
import HiroMascot from "../components/HiroMascot";

const NOT_MENTIONED = "Not mentioned in resume.";

const SKILL_CATEGORIES: Array<{
  key: keyof NonNullable<Resume["parsed"]["technical_skills"]>;
  label: string;
}> = [
  { key: "programming_languages", label: "Programming Languages" },
  { key: "frameworks", label: "Frameworks" },
  { key: "databases", label: "Databases" },
  { key: "ai_ml_technologies", label: "AI / ML Technologies" },
  { key: "development_tools", label: "Development Tools" },
  { key: "cloud_technologies", label: "Cloud Technologies" },
];

export default function ResumesPage() {
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  async function load() {
    try {
      const data = await api<Resume[]>("/api/resumes");
      setResumes(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load resumes");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function handleUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    setSuccess(null);
    setUploading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      const created = await api<Resume>("/api/resumes", {
        method: "POST",
        body: form,
      });
      setResumes((prev) => [created, ...prev]);
      setSuccess(`Successfully analyzed "${created.filename}".`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Upload failed");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  }

  async function handleDelete(id: number) {
    if (!window.confirm("Delete this resume?")) return;
    setError(null);
    setSuccess(null);
    try {
      await api(`/api/resumes/${id}`, { method: "DELETE" });
      setResumes((prev) => prev.filter((r) => r.id !== id));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete resume");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[#172033] tracking-tight">Candidate Intelligence & Resumes</h1>
          <p className="text-sm text-[#172033]/65">
            Layout-aware PDF extraction with grounded fact-checking and AI-synthesized interview insights.
          </p>
        </div>

        <label className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-[#3454D1] hover:bg-[#2742B0] text-white text-sm font-medium cursor-pointer transition-colors shrink-0">
          {uploading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Upload className="w-4 h-4" />}
          {uploading ? "Extracting & Analyzing..." : "Upload PDF Resume"}
          <input
            type="file"
            accept=".pdf,application/pdf"
            onChange={handleUpload}
            disabled={uploading}
            className="hidden"
          />
        </label>
      </div>

      <div className="rounded-2xl border border-[#172033]/10 bg-[#C4B5FD]/20 px-4 py-3 flex items-center gap-3 text-xs text-[#172033]">
        <HiroMascot expression="curious" size="xs" />
        <span>
          <strong>Hiro Tip:</strong> Upload a single or two-column PDF. Extracted resume facts are strictly separated from AI-synthesized interview focus areas.
        </span>
      </div>

      {error && (
        <div className="rounded-lg border border-[#FF9275] bg-[#FF9275]/20 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {success && (
        <div className="rounded-lg border border-emerald-300 bg-emerald-50 px-4 py-3 text-sm text-[#3454D1] flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{success}</span>
        </div>
      )}

      {loading ? (
        <div className="flex items-center gap-2 text-sm text-[#172033]/65 py-8">
          <Loader2 className="w-4 h-4 animate-spin" />
          Loading resumes...
        </div>
      ) : resumes.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-[#172033]/12 bg-white p-12 text-center space-y-2">
          <FileText className="w-10 h-10 text-[#172033]/55 mx-auto" />
          <div className="text-sm font-medium text-[#172033]/80">No resumes uploaded yet</div>
          <p className="text-xs text-[#172033]/55">
            Upload a text-based PDF (single or multi-column, up to 10 MB) to generate a candidate intelligence profile.
          </p>
        </div>
      ) : (
        <div className="space-y-8">
          {resumes.map((r) => {
            const p = r.parsed || {};
            const summaryText = p.professional_summary || p.summary || NOT_MENTIONED;
            const yrs = p.experience?.stated_years ?? p.experience?.date_range_years ?? p.experience_years;
            const techSkills = p.technical_skills || {};
            const populatedSkillCats = SKILL_CATEGORIES.filter(({ key }) => (techSkills[key] || []).length > 0);
            const domainSkills = p.domain_skills || [];
            const eduList = p.education_details || [];
            const workList = p.work_experience || [];
            const projects = p.projects || [];
            const certs = p.certifications || [];
            const achievements = p.achievements || [];
            const strengths = (p.core_strengths || []).filter((s) => s !== NOT_MENTIONED);
            const focusAreas = (p.interview_focus_areas || []).filter((f) => f !== NOT_MENTIONED);
            const links = p.links || [];
            const factsSrc = p.facts_source || p.summary_source || "rule-based";
            const insightsSrc = p.insights_source || p.summary_source || "rule-based";

            return (
              <div
                key={r.id}
                className="rounded-2xl border border-[#172033]/12 bg-white/75 p-6 space-y-6 shadow-xl"
              >
                {/* Header & Provenance */}
                <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4 border-b border-[#172033]/12 pb-4">
                  <div className="flex items-start gap-3.5">
                    <div className="w-11 h-11 rounded-xl bg-indigo-500/15 border border-[#3454D1]/25 flex items-center justify-center shrink-0">
                      <FileText className="w-5 h-5 text-[#3454D1]" />
                    </div>
                    <div className="space-y-1.5">
                      <h2 className="text-lg font-semibold text-[#172033]">{r.filename}</h2>
                      <div className="flex flex-wrap items-center gap-2 text-xs text-[#172033]/65">
                        <span>{new Date(r.created_at).toLocaleDateString()}</span>
                        {yrs != null && (
                          <span className="px-2 py-0.5 rounded-full bg-[#FBE477]/35 text-[#172033] border border-[#172033]/15">
                            ~{yrs} yr(s) experience
                          </span>
                        )}
                        {p.layout && (
                          <span className="px-2 py-0.5 rounded-full bg-[#FBE477]/35 text-[#172033]/80 border border-[#172033]/15 capitalize">
                            {p.layout}
                          </span>
                        )}
                        <span className="px-2 py-0.5 rounded-full bg-[#FBE477]/10 text-[#3454D1] border border-teal-500/30">
                          Facts: {factsSrc}
                        </span>
                        <span className="px-2 py-0.5 rounded-full bg-indigo-500/10 text-[#3454D1] border border-[#3454D1]/25">
                          Insights: {insightsSrc}
                        </span>
                      </div>
                    </div>
                  </div>
                  <button
                    onClick={() => handleDelete(r.id)}
                    className="p-2 rounded-lg text-[#172033]/65 hover:text-rose-700 hover:bg-[#FBE477]/25 transition-colors self-end sm:self-start"
                    title="Delete resume"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>

                {/* Embedded Links (only when present) */}
                {links.length > 0 && (
                  <div className="flex flex-wrap gap-2">
                    {links.map((url) => (
                      <a
                        key={url}
                        href={url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-[#FFFDF5] border border-[#172033]/12 hover:border-[#3454D1]/35 text-xs text-[#3454D1] transition-colors"
                      >
                        <ExternalLink className="w-3 h-3" />
                        <span className="truncate max-w-[240px]">{url.replace(/^https?:\/\//, "")}</span>
                      </a>
                    ))}
                  </div>
                )}

                {/* AI-Synthesized Professional Summary */}
                <section className="rounded-xl bg-[#FFF8D6] border border-[#172033]/12 p-5 space-y-2">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#3454D1]">
                      <Sparkles className="w-4 h-4" />
                      Professional Summary
                    </div>
                    <span className="text-[11px] text-[#172033]/55">
                      {insightsSrc === "llm" ? "AI-synthesized from verified facts" : "Extractive summary"}
                    </span>
                  </div>
                  <p className="text-sm text-[#172033] leading-relaxed">{summaryText}</p>
                </section>

                {/* Technical & Domain Skills */}
                {(populatedSkillCats.length > 0 || domainSkills.length > 0) && (
                  <section className="space-y-3">
                    <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#3454D1]">
                      <Code2 className="w-4 h-4" />
                      Technical & Domain Skills
                    </div>
                    <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3 items-start">
                      {populatedSkillCats.map(({ key, label }) => (
                        <div
                          key={key}
                          className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-3.5 space-y-2"
                        >
                          <div className="text-xs font-medium text-[#172033]/65">{label}</div>
                          <div className="flex flex-wrap gap-1.5">
                            {(techSkills[key] || []).map((item) => (
                              <span
                                key={item}
                                className="px-2 py-0.5 rounded-md bg-indigo-500/15 text-[#172033] text-xs font-medium border border-[#3454D1]/25"
                              >
                                {item}
                              </span>
                            ))}
                          </div>
                        </div>
                      ))}
                      {domainSkills.length > 0 && (
                        <div className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-3.5 space-y-2">
                          <div className="text-xs font-medium text-[#172033]/65">Domain & Additional Skills</div>
                          <div className="flex flex-wrap gap-1.5">
                            {domainSkills.map((item) => (
                              <span
                                key={item}
                                className="px-2 py-0.5 rounded-md bg-[#FBE477]/10 text-[#172033] text-xs font-medium border border-teal-500/30"
                              >
                                {item}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  </section>
                )}

                {/* Work Experience & Education Timelines */}
                <div className="grid lg:grid-cols-2 gap-5 items-start">
                  <section className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-5 space-y-4">
                    <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#3454D1]">
                      <Briefcase className="w-4 h-4" />
                      Work Experience
                    </div>
                    {workList.length > 0 ? (
                      <ol className="relative border-l border-[#172033]/12 ml-2 space-y-5">
                        {workList.map((w, i) => (
                          <li key={i} className="pl-5 relative">
                            <span className="absolute -left-[5px] top-1.5 w-2.5 h-2.5 rounded-full bg-indigo-500 ring-4 ring-slate-950" />
                            <div className="text-sm font-semibold text-[#172033]">
                              {w.designation !== NOT_MENTIONED ? w.designation : "Role"}
                              {w.company !== NOT_MENTIONED && (
                                <span className="text-[#3454D1] font-normal"> • {w.company}</span>
                              )}
                            </div>
                            {w.duration !== NOT_MENTIONED && (
                              <div className="text-xs text-[#172033]/65 mt-0.5">{w.duration}</div>
                            )}
                            {w.contributions?.length > 0 && (
                              <ul className="list-disc list-inside text-xs text-[#3454D1]/90 space-y-1 mt-2">
                                {w.contributions.map((c, j) => (
                                  <li key={j}>{c}</li>
                                ))}
                              </ul>
                            )}
                            {w.responsibilities?.length > 0 && (
                              <ul className="list-disc list-inside text-xs text-[#172033]/80 space-y-1 mt-1.5">
                                {w.responsibilities.map((resp, j) => (
                                  <li key={j}>{resp}</li>
                                ))}
                              </ul>
                            )}
                          </li>
                        ))}
                      </ol>
                    ) : (
                      <p className="text-xs text-[#172033]/55 italic">No work experience listed in resume.</p>
                    )}
                  </section>

                  <section className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-5 space-y-4">
                    <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#3454D1]">
                      <GraduationCap className="w-4 h-4" />
                      Education
                    </div>
                    {eduList.length > 0 ? (
                      <ol className="relative border-l border-[#172033]/12 ml-2 space-y-5">
                        {eduList.map((ed, i) => (
                          <li key={i} className="pl-5 relative text-xs space-y-1">
                            <span className="absolute -left-[5px] top-1.5 w-2.5 h-2.5 rounded-full bg-teal-400 ring-4 ring-slate-950" />
                            <div className="text-sm font-semibold text-[#172033]">
                              {ed.degree !== NOT_MENTIONED ? ed.degree : "Qualification"}
                              {ed.specialization !== NOT_MENTIONED && (
                                <span className="text-[#172033]/80 font-normal"> — {ed.specialization}</span>
                              )}
                            </div>
                            {ed.institution !== NOT_MENTIONED && (
                              <div className="text-[#172033]/80">{ed.institution}</div>
                            )}
                            <div className="flex flex-wrap gap-2 text-[11px] text-[#172033]/65 pt-0.5">
                              {ed.graduation_year !== NOT_MENTIONED && (
                                <span className="px-2 py-0.5 rounded bg-white border border-[#172033]/12">
                                  Class of {ed.graduation_year}
                                </span>
                              )}
                              {ed.academic_performance !== NOT_MENTIONED && (
                                <span className="px-2 py-0.5 rounded bg-white border border-[#172033]/12 text-[#3454D1]">
                                  Score: {ed.academic_performance}
                                </span>
                              )}
                            </div>
                          </li>
                        ))}
                      </ol>
                    ) : (
                      <p className="text-xs text-[#172033]/55 italic">No education entries listed in resume.</p>
                    )}
                  </section>
                </div>

                {/* Projects (hidden if empty) */}
                {projects.length > 0 && (
                  <section className="space-y-3">
                    <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#3454D1]">
                      <FolderGit2 className="w-4 h-4" />
                      Projects
                    </div>
                    <div className="grid md:grid-cols-2 gap-4 items-start">
                      {projects.map((proj, i) => (
                        <div
                          key={i}
                          className="rounded-xl border border-[#172033]/12 bg-[#FFFDF5] p-4 space-y-2.5"
                        >
                          <div className="text-sm font-semibold text-[#172033]">{proj.name}</div>
                          {proj.objective !== NOT_MENTIONED && (
                            <p className="text-xs text-[#172033]/80 leading-relaxed">{proj.objective}</p>
                          )}
                          {proj.implementation_details !== NOT_MENTIONED && (
                            <p className="text-xs text-[#172033]/65 leading-relaxed">
                              <strong className="text-[#172033]/80">Implementation:</strong> {proj.implementation_details}
                            </p>
                          )}
                          {proj.outcomes !== NOT_MENTIONED && (
                            <p className="text-xs text-[#3454D1] leading-relaxed">
                              <strong>Outcomes:</strong> {proj.outcomes}
                            </p>
                          )}
                          {proj.technologies?.length > 0 && (
                            <div className="flex flex-wrap gap-1 pt-1">
                              {proj.technologies.map((t) => (
                                <span
                                  key={t}
                                  className="px-2 py-0.5 rounded bg-[#FBE477]/35 text-[#172033] text-[11px] border border-[#172033]/15"
                                >
                                  {t}
                                </span>
                              ))}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  </section>
                )}

                {/* Certifications & Achievements (only render populated sections) */}
                {(certs.length > 0 || achievements.length > 0) && (
                  <div className="grid lg:grid-cols-2 gap-5 items-start">
                    {certs.length > 0 && (
                      <section className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-4 space-y-2.5">
                        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#B45309]">
                          <Award className="w-4 h-4" />
                          Certifications
                        </div>
                        <ul className="space-y-1.5 text-xs text-[#172033]/80">
                          {certs.map((c, i) => (
                            <li key={i} className="flex justify-between gap-2 border-b border-[#172033]/10 pb-1 last:border-0">
                              <span className="font-medium text-[#172033]">{c.name}</span>
                              {c.issuer !== NOT_MENTIONED && <span className="text-[#172033]/65">{c.issuer}</span>}
                            </li>
                          ))}
                        </ul>
                      </section>
                    )}

                    {achievements.length > 0 && (
                      <section className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-4 space-y-2.5">
                        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#B45309]">
                          <Trophy className="w-4 h-4" />
                          Achievements
                        </div>
                        <ul className="list-disc list-inside space-y-1 text-xs text-[#172033]/80">
                          {achievements.map((a, i) => (
                            <li key={i}>{a}</li>
                          ))}
                        </ul>
                      </section>
                    )}
                  </div>
                )}

                {/* AI Insights: Core Strengths & Interview Focus Areas */}
                {(strengths.length > 0 || focusAreas.length > 0) && (
                  <div className="grid lg:grid-cols-2 gap-5 items-start">
                    {strengths.length > 0 && (
                      <section className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-4 space-y-2">
                        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#3454D1]">
                          <ShieldCheck className="w-4 h-4" />
                          Core Strengths
                        </div>
                        <ul className="list-disc list-inside space-y-1 text-xs text-[#172033]/80">
                          {strengths.map((s, i) => (
                            <li key={i}>{s}</li>
                          ))}
                        </ul>
                      </section>
                    )}

                    {focusAreas.length > 0 && (
                      <section className="rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-4 space-y-2">
                        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#3454D1]">
                          <Compass className="w-4 h-4" />
                          Interview Focus Areas
                        </div>
                        <ul className="list-disc list-inside space-y-1 text-xs text-[#172033]/80">
                          {focusAreas.map((f, i) => (
                            <li key={i}>{f}</li>
                          ))}
                        </ul>
                      </section>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
