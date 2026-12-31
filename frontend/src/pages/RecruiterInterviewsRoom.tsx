import { useEffect, useState } from "react";
import {
  ArrowLeft,
  BriefcaseBusiness,
  ClipboardList,
  BrainCircuit,
  ShieldCheck,
} from "lucide-react";
import { useNavigate } from "react-router-dom";
import {
  getAvailableInterviewTemplates,
  type InterviewTemplate,
} from "../services/interviewService";

const RecruiterInterviewsRoom = () => {
  const navigate = useNavigate();

  const [templates, setTemplates] = useState<InterviewTemplate[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const loadTemplates = async () => {
      try {
        const response = await getAvailableInterviewTemplates();
        setTemplates(response.templates);
      } catch (err: any) {
        setError(
          err.response?.data?.detail ||
            err.message ||
            "Could not load recruiter interview templates."
        );
      } finally {
        setLoading(false);
      }
    };

    void loadTemplates();
  }, []);

  return (
    <main className="min-h-screen bg-[#f4f6f9] text-slate-900">
      {/* Institutional Top Bar */}
      <div className="bg-[#0f2557] text-xs text-blue-100">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-2 sm:px-6 lg:px-8">
          <div className="flex items-center gap-2 font-medium">
            <ShieldCheck size={14} className="text-amber-400" />
            <span>SmartHire AI · Candidate Examination &amp; Assessment Room</span>
          </div>
          <span className="hidden text-blue-200 sm:inline">Active Recruitment Drives</span>
        </div>
      </div>

      {/* Institutional Header */}
      <header className="border-b-4 border-[#8b1e24] bg-white shadow-sm">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-lg bg-[#0f2557] text-white">
              <BrainCircuit size={23} />
            </div>
            <div>
              <h1 className="text-xl font-extrabold text-[#0f2557]">
                Recruiter Interviews Room
              </h1>
              <p className="text-xs text-slate-600">
                Select an official recruiter assessment template to begin
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => navigate("/job-seeker")}
            className="inline-flex items-center gap-2 rounded border border-slate-300 bg-slate-50 px-4 py-2 text-sm font-semibold text-[#0f2557] transition hover:border-[#0f2557] hover:bg-white"
          >
            <ArrowLeft size={16} />
            Back to Candidate Dashboard
          </button>
        </div>
      </header>

      <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <div className="mb-6 rounded-lg border border-slate-300 bg-white p-5 shadow-sm">
          <div className="inline-flex items-center gap-2 rounded bg-red-50 px-2.5 py-1 text-xs font-bold uppercase tracking-wider text-[#8b1e24]">
            <BriefcaseBusiness size={14} />
            Recruiter Assessment Directory
          </div>
          <p className="mt-2 text-sm text-slate-700">
            Review the available interview templates below and click{" "}
            <span className="font-semibold text-[#0f2557]">Apply &amp; Proceed</span>{" "}
            to configure your session.
          </p>
        </div>

        {loading && (
          <div className="rounded-lg border border-slate-300 bg-white p-8 text-center text-sm font-medium text-slate-600">
            Loading recruiter interview templates...
          </div>
        )}

        {!loading && error && (
          <div className="rounded-lg border border-red-300 bg-red-50 p-4 text-sm font-medium text-red-800">
            {error}
          </div>
        )}

        {!loading && !error && templates.length === 0 && (
          <div className="rounded-lg border border-slate-300 bg-white p-10 text-center shadow-sm">
            <ClipboardList className="mx-auto mb-3 text-slate-400" size={32} />
            <h2 className="font-bold text-slate-800">
              No recruiter templates available
            </h2>
            <p className="mt-1 text-sm text-slate-500">
              Recruiter-created interview templates will appear here once published.
            </p>
          </div>
        )}

        {!loading && !error && templates.length > 0 && (
          <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
            {templates.map((template) => (
              <article
                key={template.id}
                className="flex flex-col justify-between rounded-lg border border-slate-300 border-t-4 border-t-[#0f2557] bg-white p-5 shadow-sm transition hover:border-[#0f2557]"
              >
                <div>
                  <div className="mb-3 flex items-center justify-between border-b border-slate-200 pb-3">
                    <span className="inline-flex items-center gap-1.5 rounded bg-blue-50 px-2.5 py-1 text-xs font-bold text-[#0f2557]">
                      <BriefcaseBusiness size={14} />
                      {template.interview_type}
                    </span>
                    <span className="rounded bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700">
                      {template.question_count} Questions
                    </span>
                  </div>

                  <h2 className="text-lg font-bold text-slate-900">
                    {template.title}
                  </h2>

                  <dl className="mt-4 space-y-2 border-t border-slate-100 pt-3 text-sm">
                    <div className="flex justify-between">
                      <dt className="font-medium text-slate-500">Domain:</dt>
                      <dd className="font-semibold text-slate-800">{template.domain}</dd>
                    </div>
                    <div className="flex justify-between">
                      <dt className="font-medium text-slate-500">Difficulty Level:</dt>
                      <dd className="font-semibold text-[#8b1e24]">{template.difficulty}</dd>
                    </div>
                  </dl>
                </div>

               <button
  type="button"
  disabled={template.attempt_status === "completed"}
  onClick={() => {
    if (template.attempt_status === "active" && template.session_id) {
      navigate(`/interviews/room/${template.session_id}`);
      return;
    }

    navigate("/interviews/setup", {
      state: { templateId: template.id },
    });
  }}
  className={`mt-6 w-full rounded px-4 py-2.5 text-sm font-semibold text-white transition ${
    template.attempt_status === "completed"
      ? "cursor-not-allowed bg-green-700"
      : "bg-[#8b1e24] hover:bg-[#70161b]"
  }`}
>
  {template.attempt_status === "completed"
    ? "Completed"
    : template.attempt_status === "active"
      ? "Continue Interview"
      : "Apply & Proceed"}
</button>
              </article>
            ))}
          </div>
        )}
      </div>
    </main>
  );
};

export default RecruiterInterviewsRoom;

