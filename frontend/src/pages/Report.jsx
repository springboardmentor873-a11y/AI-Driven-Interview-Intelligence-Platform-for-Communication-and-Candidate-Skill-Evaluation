import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  Download,
  CheckCircle2,
  Clock,
  BookOpen,
  ArrowRight,
  ArrowLeft,
  FileText,
  Award,
  AlertCircle,
  HelpCircle,
  Printer,
  Sparkles,
  ChevronDown,
  ChevronUp,
  RotateCw,
  Target,
  TrendingUp,
  Brain,
  MessageSquare,
  PlayCircle,
} from "lucide-react";
import { PageHeading, Badge, SectionTitle, ProgressBar, EmptyState } from "../components/UI";
import { candidateApi } from "../lib/api";
import { formatStatus } from "../lib/status";

export default function Report() {
  const [searchParams] = useSearchParams();
  const sessionId = searchParams.get("id") || searchParams.get("session_id");

  const [session, setSession] = useState(null);
  const [loading, setLoading] = useState(true);
  const [evaluating, setEvaluating] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [expandedQuestions, setExpandedQuestions] = useState({});

  useEffect(() => {
    if (sessionId) {
      if (sessionId.startsWith("local-")) {
        const raw = localStorage.getItem(`smarthire_session_${sessionId}`);
        if (raw) {
          try {
            setSession(JSON.parse(raw));
          } catch {
            setSession(null);
          }
        }
        setLoading(false);
      } else {
        candidateApi
          .getInterview(sessionId)
          .then((res) => {
            setSession(res.data);
          })
          .catch(() => {
            setSession(null);
          })
          .finally(() => {
            setLoading(false);
          });
      }
    } else {
      // Load latest interview if no specific id provided
      candidateApi
        .getInterviews(1, 0)
        .then((res) => {
          if (res.data?.[0]) {
            setSession(res.data[0]);
          }
        })
        .finally(() => {
          setLoading(false);
        });
    }
  }, [sessionId]);

  const handleRetryEvaluation = async () => {
    if (!session?.id) return;
    setEvaluating(true);
    setErrorMsg("");
    try {
      const res = await candidateApi.evaluateInterview(session.id);
      setSession(res.data);
    } catch (err) {
      setErrorMsg(err.message || "Feedback could not be generated. Please try again.");
    } finally {
      setEvaluating(false);
    }
  };

  const toggleQuestion = (idx) => {
    setExpandedQuestions((prev) => ({
      ...prev,
      [idx]: !prev[idx],
    }));
  };

  const handleExportText = () => {
    if (!session) return;
    const ev = session.evaluation || {};
    const answeredCount = (session.responses || []).filter(
      (r) => r.answer && r.answer.trim().length > 0
    ).length;
    const isZeroAnswer = answeredCount === 0;

    const body = `SmartHire AI — Candidate Interview Assessment Summary
========================================================================
Target Role: ${session.job_role || "Software Engineer"}
Track: ${session.category} Track (${session.difficulty})
Status: ${isZeroAnswer ? "Not assessed (No answers submitted)" : (session.score !== null ? `Score: ${session.score}/100` : formatStatus(session.status))}
Date: ${new Date(session.created_at).toLocaleDateString()}
Duration: ${Math.floor(session.duration_seconds / 60)}m ${session.duration_seconds % 60}s
Questions Answered: ${answeredCount} of ${session.question_count}

EXECUTIVE ASSESSMENT SUMMARY:
${isZeroAnswer ? "Your interview was submitted without any answers. We couldn't assess your performance this time. Try another practice interview and answer the questions to receive personalized feedback." : (ev.summary || "No executive summary available.")}

${!isZeroAnswer && ev ? `COMPETENCY RATINGS:
- Technical Knowledge: ${ev.technical_proficiency ?? "N/A"}/100
- Communication: ${ev.communication_and_clarity ?? "N/A"}/100
- Problem-Solving: ${ev.problem_solving ?? "N/A"}/100
- Role Relevance: ${ev.relevance_and_depth ?? "N/A"}/100

KEY STRENGTHS:
${(ev.key_strengths || []).map((s) => `• ${s}`).join("\n")}

OPPORTUNITIES FOR IMPROVEMENT:
${(ev.key_gaps || []).map((g) => `• ${g}`).join("\n")}

RECOMMENDED TOPICS:
${(ev.recommended_topics || []).map((t) => `• ${t}`).join("\n")}
` : ""}
QUESTION-BY-QUESTION ASSESSMENT:
${(ev?.question_evaluations?.length > 0 ? ev.question_evaluations : (responsesList.length > 0 ? responsesList : questionsList))
  .map((q, i) => {
    const qText = q.question || q.question_text || `Question ${i + 1}`;
    const ans = q.submitted_answer || q.answer || "(No response recorded)";
    const sampleAns =
      q.sample_strong_answer ||
      questionsList[i]?.sample_strong_answer ||
      (questionsList[i]?.evaluation_guidance
        ? `A structured response addresses: ${questionsList[i].evaluation_guidance}`
        : "A structured response covers core fundamentals, system architecture, and trade-offs.");
    return `
[Question ${i + 1}]: ${qText}
[Status]: ${q.status === "answered" || (q.answer && q.answer.trim()) ? "Answered" : "Not answered"} | [Score]: ${isZeroAnswer ? "Not assessed" : (q.score !== undefined ? `${q.score}/10` : "N/A")}
[Candidate Response]:
${ans}
${q.what_went_well ? `[Feedback]:
- What went well: ${q.what_went_well}
- Improvement suggestions: ${q.areas_for_improvement || "N/A"}` : ""}
[Benchmark Strong Answer]:
${sampleAns}
------------------------------------------------------------------------`;
  })
  .join("\n")}
========================================================================
Assessment compiled by SmartHire AI Platform.`;

    const blob = new Blob([body], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    const roleSlug = (session.job_role || "interview").toLowerCase().replace(/[^a-z0-9]+/g, "-");
    const dateSlug = new Date().toISOString().slice(0, 10);
    a.href = url;
    a.download = `smarthire-${roleSlug}-assessment-${dateSlug}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handlePrint = () => {
    window.print();
  };

  if (loading) {
    return (
      <div className="py-20 text-center text-xs text-slate-500">
        Loading interview assessment...
      </div>
    );
  }

  if (!session) {
    return (
      <div className="max-w-xl mx-auto py-12">
        <EmptyState
          icon={BookOpen}
          title="No assessment report found"
          description="You haven't completed an interview session yet, or the specified assessment could not be retrieved."
          action={
            <Link to="/app/interview" className="btn-primary text-xs">
              <span>Start an Interview</span>
              <ArrowRight size={14} />
            </Link>
          }
        />
      </div>
    );
  }

  const evaluation = session.evaluation;
  const questionsList = session.questions || [];
  const responsesList = session.responses || [];
  const evalQuestions = evaluation?.question_evaluations || [];

  const answeredCount = responsesList.filter(
    (r) => r.answer && r.answer.trim().length > 0
  ).length;

  const isZeroAnswer = answeredCount === 0;

  const totalWords = responsesList.reduce((acc, r) => {
    return acc + (r.answer ? r.answer.trim().split(/\s+/).filter(Boolean).length : 0);
  }, 0);

  const overallScore = session.score ?? evaluation?.overall_score ?? null;

  return (
    <div className="max-w-4xl mx-auto">
      <PageHeading
        eyebrow="YOUR INTERVIEW ASSESSMENT"
        title="Your Interview Assessment"
        description="Here's a detailed review of your performance, strengths and opportunities for improvement."
        action={
          <div className="flex items-center gap-2 no-print">
            <button onClick={handlePrint} className="btn-secondary text-xs">
              <Printer size={14} />
              <span>Print</span>
            </button>
            <button onClick={handleExportText} className="btn-primary text-xs">
              <Download size={14} />
              <span>Export Summary</span>
            </button>
          </div>
        }
      />

      {errorMsg && (
        <div className="mb-6 p-3 bg-red-50 text-red-700 text-xs rounded-lg flex items-center justify-between border border-red-200 no-print">
          <div className="flex items-center gap-2">
            <AlertCircle size={16} />
            <span>{errorMsg}</span>
          </div>
          <button onClick={() => setErrorMsg("")} className="text-red-700 font-bold hover:underline">
            Dismiss
          </button>
        </div>
      )}

      {/* Evaluation Pending / Retry Alert */}
      {(!evaluation || session.evaluation_status === "failed") && (
        <div className="mb-6 p-4 bg-amber-50 border border-amber-200 rounded-xl flex items-center justify-between gap-4 no-print">
          <div className="flex items-center gap-3">
            <AlertCircle size={20} className="text-amber-600 flex-shrink-0" />
            <div className="text-xs text-amber-800">
              <strong className="block font-semibold">Feedback is being prepared</strong>
              <span>Your assessment feedback is currently being compiled. Click below to refresh your scorecard.</span>
            </div>
          </div>
          <button
            onClick={handleRetryEvaluation}
            disabled={evaluating}
            className="btn-brand text-xs flex items-center gap-2 whitespace-nowrap"
          >
            <RotateCw size={14} className={evaluating ? "animate-spin" : ""} />
            <span>{evaluating ? "Preparing feedback..." : "Refresh Assessment"}</span>
          </button>
        </div>
      )}

      {/* Master Overview Card */}
      <div className="panel mb-7 p-6 border-slate-200 bg-white">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-5 pb-6 border-b border-slate-100">
          <div>
            <div className="flex items-center gap-2 mb-2 flex-wrap">
              <Badge variant="blue">{session.job_role || "Software Engineer"}</Badge>
              <Badge variant="slate">{session.category} Track</Badge>
              <Badge variant="slate">{session.difficulty}</Badge>
              <Badge variant="green" icon={CheckCircle2}>
                {formatStatus(session.status)}
              </Badge>
            </div>
            <h2 className="text-xl font-bold text-slate-900 tracking-tight">
              {session.job_role || "Software Engineer"} – Interview Assessment
            </h2>
            <p className="text-xs text-slate-500 mt-1 flex items-center gap-2">
              <Clock size={13} />
              <span>Completed on {new Date(session.created_at).toLocaleDateString()}</span>
              <span>•</span>
              <span className="text-emerald-700 font-medium flex items-center gap-1">
                <CheckCircle2 size={12} />
                <span>Assessment saved successfully.</span>
              </span>
            </p>
          </div>

          {/* Overall Score Badge */}
          <div className="flex items-center gap-4 bg-slate-50 p-4 rounded-xl border border-slate-200 flex-shrink-0">
            <div className="text-right">
              <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider block">
                {isZeroAnswer ? "Assessment Status" : "Overall Performance"}
              </span>
              <span className="text-xs text-slate-600 font-medium">
                {isZeroAnswer
                  ? "Not assessed"
                  : overallScore !== null && overallScore >= 75
                  ? "Strong Fit"
                  : overallScore !== null && overallScore >= 50
                  ? "Competent"
                  : overallScore !== null
                  ? "Developing"
                  : "Feedback pending"}
              </span>
            </div>
            <div
              className={`w-16 h-16 rounded-xl flex flex-col items-center justify-center font-bold shadow-sm ${
                isZeroAnswer
                  ? "bg-slate-100 text-slate-500 border border-slate-200"
                  : overallScore !== null && overallScore >= 75
                  ? "bg-emerald-600 text-white"
                  : overallScore !== null && overallScore >= 50
                  ? "bg-indigo-600 text-white"
                  : overallScore !== null
                  ? "bg-amber-600 text-white"
                  : "bg-slate-300 text-slate-700"
              }`}
            >
              <span className="text-xl leading-none">
                {isZeroAnswer ? "—" : overallScore !== null ? overallScore : "—"}
              </span>
              <span className="text-[10px] opacity-80">
                {isZeroAnswer ? "no score" : "/ 100"}
              </span>
            </div>
          </div>
        </div>

        {/* Executive Summary or Zero-Answer Explanatory Box */}
        {isZeroAnswer ? (
          <div className="mt-5 p-4 bg-slate-50 border border-slate-200 rounded-xl">
            <div className="flex items-center gap-2 text-slate-800 text-xs font-bold uppercase tracking-wider mb-1.5">
              <AlertCircle size={15} className="text-slate-500" />
              <span>Assessment Notice</span>
            </div>
            <p className="text-xs text-slate-700 leading-relaxed font-normal">
              Your interview was submitted without any answers. We couldn't assess your performance this time. Try another practice interview and answer the questions to receive personalized feedback.
            </p>
            <div className="mt-3 no-print">
              <Link to="/app/interview" className="btn-primary text-xs inline-flex items-center gap-1.5">
                <PlayCircle size={13} />
                <span>Start Another Interview</span>
              </Link>
            </div>
          </div>
        ) : evaluation?.summary ? (
          <div className="mt-5 p-4 bg-indigo-50/50 border border-indigo-100 rounded-xl">
            <div className="flex items-center gap-2 text-indigo-900 text-xs font-bold uppercase tracking-wider mb-1.5">
              <Brain size={15} />
              <span>Assessment Summary</span>
            </div>
            <p className="text-xs text-slate-700 leading-relaxed font-normal">
              {evaluation.summary}
            </p>
          </div>
        ) : null}

        {/* Competency Ratings Progress Bars */}
        {isZeroAnswer ? (
          <div className="mt-6 pt-5 border-t border-slate-100">
            <div className="p-3.5 bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-600 flex items-center gap-2">
              <HelpCircle size={15} className="text-slate-400 flex-shrink-0" />
              <span>Competency ratings are unavailable because no answers were submitted for evaluation.</span>
            </div>
          </div>
        ) : evaluation ? (
          <div className="mt-6 pt-5 border-t border-slate-100">
            <div className="flex items-center justify-between mb-3">
              <span className="text-xs font-bold text-slate-800 uppercase tracking-wider">
                Competency Breakdown
              </span>
              <span className="text-[11px] text-slate-500">
                Performance across core technical and communication competencies
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="p-3 bg-slate-50 rounded-lg border border-slate-100">
                <div className="flex justify-between text-xs mb-1.5">
                  <span className="font-semibold text-slate-700 flex items-center gap-1.5">
                    <Target size={13} className="text-indigo-600" />
                    <span>Technical Knowledge</span>
                  </span>
                  <span className="font-bold text-slate-900">
                    {evaluation.technical_proficiency ?? 0}%
                  </span>
                </div>
                <ProgressBar
                  value={evaluation.technical_proficiency ?? 0}
                  color="bg-indigo-600"
                />
              </div>

              <div className="p-3 bg-slate-50 rounded-lg border border-slate-100">
                <div className="flex justify-between text-xs mb-1.5">
                  <span className="font-semibold text-slate-700 flex items-center gap-1.5">
                    <MessageSquare size={13} className="text-blue-600" />
                    <span>Communication</span>
                  </span>
                  <span className="font-bold text-slate-900">
                    {evaluation.communication_and_clarity ?? 0}%
                  </span>
                </div>
                <ProgressBar
                  value={evaluation.communication_and_clarity ?? 0}
                  color="bg-blue-600"
                />
              </div>

              <div className="p-3 bg-slate-50 rounded-lg border border-slate-100">
                <div className="flex justify-between text-xs mb-1.5">
                  <span className="font-semibold text-slate-700 flex items-center gap-1.5">
                    <Brain size={13} className="text-emerald-600" />
                    <span>Problem-Solving</span>
                  </span>
                  <span className="font-bold text-slate-900">
                    {evaluation.problem_solving ?? 0}%
                  </span>
                </div>
                <ProgressBar
                  value={evaluation.problem_solving ?? 0}
                  color="bg-emerald-600"
                />
              </div>

              <div className="p-3 bg-slate-50 rounded-lg border border-slate-100">
                <div className="flex justify-between text-xs mb-1.5">
                  <span className="font-semibold text-slate-700 flex items-center gap-1.5">
                    <TrendingUp size={13} className="text-amber-600" />
                    <span>Role Relevance</span>
                  </span>
                  <span className="font-bold text-slate-900">
                    {evaluation.relevance_and_depth ?? 0}%
                  </span>
                </div>
                <ProgressBar
                  value={evaluation.relevance_and_depth ?? 0}
                  color="bg-amber-600"
                />
              </div>
            </div>
          </div>
        ) : null}

        {/* Real Performance Delivery Stats */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-5 mt-5 border-t border-slate-100 text-center">
          <div className="p-2.5 bg-slate-50 rounded-lg">
            <span className="text-[10px] text-slate-500 font-bold uppercase block mb-0.5">
              Questions Answered
            </span>
            <span className="text-base font-bold text-slate-900">
              {answeredCount} of {session.question_count}
            </span>
            <span className="text-[10px] text-slate-500 block">
              {answeredCount === session.question_count ? "Complete" : "Incomplete"}
            </span>
          </div>

          <div className="p-2.5 bg-slate-50 rounded-lg">
            <span className="text-[10px] text-slate-500 font-bold uppercase block mb-0.5">
              Time Taken
            </span>
            <span className="text-base font-bold text-slate-900">
              {session.duration_seconds > 0
                ? `${Math.floor(session.duration_seconds / 60)}m ${session.duration_seconds % 60}s`
                : "—"}
            </span>
            <span className="text-[10px] text-slate-500 block">Total Duration</span>
          </div>

          <div className="p-2.5 bg-slate-50 rounded-lg">
            <span className="text-[10px] text-slate-500 font-bold uppercase block mb-0.5">
              Words Written
            </span>
            <span className="text-base font-bold text-slate-900">{totalWords}</span>
            <span className="text-[10px] text-slate-500 block">Recorded Words</span>
          </div>

          <div className="p-2.5 bg-slate-50 rounded-lg">
            <span className="text-[10px] text-slate-500 font-bold uppercase block mb-0.5">
              Average Time Per Question
            </span>
            <span className="text-base font-bold text-slate-900">
              {session.question_count > 0 && session.duration_seconds > 0
                ? `${Math.round(session.duration_seconds / session.question_count)}s`
                : "—"}
            </span>
            <span className="text-[10px] text-slate-500 block">Pacing</span>
          </div>
        </div>
      </div>

      {/* Two Column Grid: Strengths vs Gaps (Only shown if answers were evaluated) */}
      {!isZeroAnswer && evaluation && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-7">
          {/* Key Strengths */}
          <div className="panel p-5 bg-white border border-slate-200">
            <div className="flex items-center gap-2 text-emerald-800 text-xs font-bold uppercase tracking-wider mb-3">
              <CheckCircle2 size={16} className="text-emerald-600" />
              <span>Key Strengths</span>
            </div>
            <ul className="space-y-2.5 text-xs text-slate-700">
              {(evaluation.key_strengths || []).map((strength, sIdx) => (
                <li key={sIdx} className="flex items-start gap-2 leading-relaxed">
                  <span className="text-emerald-600 font-bold mt-0.5">•</span>
                  <span>{strength}</span>
                </li>
              ))}
            </ul>
          </div>

          {/* Key Opportunities */}
          <div className="panel p-5 bg-white border border-slate-200">
            <div className="flex items-center gap-2 text-amber-800 text-xs font-bold uppercase tracking-wider mb-3">
              <AlertCircle size={16} className="text-amber-600" />
              <span>Opportunities for Improvement</span>
            </div>
            <ul className="space-y-2.5 text-xs text-slate-700">
              {(evaluation.key_gaps || []).map((gap, gIdx) => (
                <li key={gIdx} className="flex items-start gap-2 leading-relaxed">
                  <span className="text-amber-600 font-bold mt-0.5">•</span>
                  <span>{gap}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {/* Zero Answers Practice Tips Card */}
      {isZeroAnswer && (
        <div className="panel p-5 bg-white border border-slate-200 mb-7">
          <div className="flex items-center gap-2 text-slate-800 text-xs font-bold uppercase tracking-wider mb-2">
            <Sparkles size={15} className="text-indigo-600" />
            <span>Interview Practice Advice</span>
          </div>
          <p className="text-xs text-slate-600 leading-relaxed">
            Take your time on each question to articulate your problem-solving process, architectural trade-offs, or hands-on experience. Even partial answers allow our assessment engine to highlight what you did well and provide targeted recommendations for improvement. Review the benchmark model answers below to prepare for your next mock interview.
          </p>
        </div>
      )}

      {/* Detailed Question-by-Question Evaluation Review */}
      <div className="panel mb-7">
        <SectionTitle
          title="Question-by-Question Assessment"
          subtitle="Detailed analysis of each prompt with constructive feedback and benchmark answers"
        />

        <div className="space-y-5 mt-4">
          {(evalQuestions.length > 0
            ? evalQuestions
            : responsesList.length > 0
            ? responsesList
            : questionsList
          ).map((item, idx) => {
            const qNumber = idx + 1;
            const qText = item.question || questionsList[idx]?.question_text || questionsList[idx]?.question || `Question ${qNumber}`;
            const categoryLabel = item.category || session.category;
            const topicLabel = item.related_skill_or_topic || questionsList[idx]?.related_skill_or_topic;
            const candidateAnswer = item.submitted_answer ?? item.answer ?? "";
            const isAnswered = Boolean(candidateAnswer && candidateAnswer.trim());
            const scoreVal = item.score !== undefined ? item.score : null;
            const isExpanded = expandedQuestions[idx] ?? true;
            const benchmarkAnswer =
              item.sample_strong_answer ||
              questionsList[idx]?.sample_strong_answer ||
              (questionsList[idx]?.evaluation_guidance
                ? `A strong response addresses core principles of ${topicLabel || "this topic"}, details system architecture, and explains concrete trade-offs: ${questionsList[idx].evaluation_guidance}`
                : `A structured response begins with core definitions of ${topicLabel || "the relevant concept"}, details underlying mechanisms, and provides practical application examples.`);

            return (
              <div
                key={idx}
                className="border border-slate-200 rounded-xl overflow-hidden bg-white shadow-xs"
              >
                {/* Question Header Accordion Bar */}
                <div
                  onClick={() => toggleQuestion(idx)}
                  className="p-4 bg-slate-50/70 hover:bg-slate-50 cursor-pointer flex items-center justify-between gap-3 border-b border-slate-200/60 transition-colors"
                >
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="w-6 h-6 rounded-full bg-slate-200 text-slate-800 font-bold text-xs flex items-center justify-center">
                      {qNumber}
                    </span>
                    <Badge variant="slate">{categoryLabel}</Badge>
                    {topicLabel && (
                      <span className="text-[11px] text-slate-500 font-medium">
                        • {topicLabel}
                      </span>
                    )}
                    <Badge variant={isAnswered ? "green" : "slate"}>
                      {isAnswered ? "Answered" : "Not answered"}
                    </Badge>
                  </div>

                  <div className="flex items-center gap-3">
                    {!isZeroAnswer && scoreVal !== null && (
                      <span
                        className={`px-2.5 py-1 rounded-full text-xs font-bold ${
                          scoreVal >= 8
                            ? "bg-emerald-100 text-emerald-800"
                            : scoreVal >= 5
                            ? "bg-indigo-100 text-indigo-800"
                            : scoreVal > 0
                            ? "bg-amber-100 text-amber-800"
                            : "bg-slate-100 text-slate-600"
                        }`}
                      >
                        Score: {scoreVal} / 10
                      </span>
                    )}
                    {isZeroAnswer && (
                      <span className="px-2.5 py-1 rounded-full text-xs font-medium bg-slate-100 text-slate-500">
                        Not scored
                      </span>
                    )}
                    {isExpanded ? (
                      <ChevronUp size={16} className="text-slate-400" />
                    ) : (
                      <ChevronDown size={16} className="text-slate-400" />
                    )}
                  </div>
                </div>

                {/* Collapsible Content Body */}
                {isExpanded && (
                  <div className="p-5 space-y-4 text-xs">
                    {/* Prompt Text */}
                    <div>
                      <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block mb-1">
                        Question Prompt
                      </span>
                      <p className="font-semibold text-slate-900 text-sm leading-snug">
                        {qText}
                      </p>
                    </div>

                    {/* Candidate's Response */}
                    <div>
                      <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block mb-1">
                        Your Answer
                      </span>
                      {isAnswered ? (
                        <div className="p-3.5 bg-slate-50 rounded-lg border border-slate-200 text-slate-800 leading-relaxed whitespace-pre-wrap font-sans">
                          {candidateAnswer}
                        </div>
                      ) : (
                        <div className="p-3 bg-slate-50 rounded-lg border border-slate-200 text-slate-600 italic flex items-center gap-2">
                          <AlertCircle size={14} className="text-slate-400 flex-shrink-0" />
                          <span>No response was submitted for this question.</span>
                        </div>
                      )}
                    </div>

                    {/* Feedback Triad (if answer was provided) */}
                    {isAnswered && item.what_went_well && (
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2">
                        {/* What Went Well */}
                        <div className="p-3.5 bg-emerald-50/50 border border-emerald-100 rounded-lg">
                          <div className="flex items-center gap-1.5 text-emerald-800 font-bold uppercase text-[10px] tracking-wider mb-1">
                            <CheckCircle2 size={13} className="text-emerald-600" />
                            <span>What Went Well</span>
                          </div>
                          <p className="text-slate-700 leading-relaxed">
                            {item.what_went_well}
                          </p>
                        </div>

                        {/* Areas for Improvement */}
                        <div className="p-3.5 bg-amber-50/50 border border-amber-100 rounded-lg">
                          <div className="flex items-center gap-1.5 text-amber-800 font-bold uppercase text-[10px] tracking-wider mb-1">
                            <AlertCircle size={13} className="text-amber-600" />
                            <span>Improvement Suggestions</span>
                          </div>
                          <p className="text-slate-700 leading-relaxed mb-1.5">
                            {item.areas_for_improvement}
                          </p>
                          {item.suggestions && (
                            <p className="text-indigo-800 font-medium leading-relaxed bg-indigo-50/60 p-2 rounded border border-indigo-100 text-[11px]">
                              <strong>Action:</strong> {item.suggestions}
                            </p>
                          )}
                        </div>
                      </div>
                    )}

                    {/* Benchmark Strong Answer (Always displayed to assist candidate preparation) */}
                    {benchmarkAnswer && (
                      <div className="p-3.5 bg-indigo-50/40 border border-indigo-100 rounded-lg">
                        <div className="flex items-center gap-1.5 text-indigo-900 font-bold uppercase text-[10px] tracking-wider mb-1.5">
                          <Sparkles size={13} className="text-indigo-600" />
                          <span>Benchmark Strong Answer</span>
                        </div>
                        <p className="text-slate-700 leading-relaxed whitespace-pre-wrap text-[11px]">
                          {benchmarkAnswer}
                        </p>
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Recommended Preparation Roadmap */}
      {!isZeroAnswer && evaluation && (
        <div className="panel mb-7 p-5 bg-white border border-slate-200">
          <SectionTitle
            title="Personalized Preparation Roadmap"
            subtitle="Targeted areas to review before your upcoming technical rounds"
          />

          <div className="grid grid-cols-1 md:grid-cols-2 gap-5 mt-4">
            <div>
              <span className="text-xs font-bold uppercase tracking-wider text-slate-700 block mb-2.5">
                Recommended Study Topics
              </span>
              <div className="flex flex-wrap gap-2">
                {(evaluation.recommended_topics || []).map((topic, tIdx) => (
                  <span
                    key={tIdx}
                    className="px-3 py-1.5 rounded-lg bg-indigo-50 text-indigo-800 border border-indigo-100 text-xs font-semibold"
                  >
                    {topic}
                  </span>
                ))}
              </div>
            </div>

            <div>
              <span className="text-xs font-bold uppercase tracking-wider text-slate-700 block mb-2.5">
                Actionable Next Steps
              </span>
              <ul className="space-y-2 text-xs text-slate-700">
                {(evaluation.next_steps || []).map((step, sIdx) => (
                  <li key={sIdx} className="flex items-start gap-2">
                    <CheckCircle2 size={14} className="text-indigo-600 mt-0.5 flex-shrink-0" />
                    <span>{step}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}

      {/* Footer Navigation */}
      <div className="flex items-center justify-between pt-2 pb-12 no-print">
        <Link to="/app/history" className="btn-secondary text-xs">
          <ArrowLeft size={14} />
          <span>Interview History</span>
        </Link>
        <div className="flex items-center gap-2">
          <Link to="/app" className="btn-secondary text-xs">
            <span>Dashboard</span>
          </Link>
          <Link to="/app/interview" className="btn-brand text-xs">
            <span>Start Another Practice</span>
            <ArrowRight size={14} />
          </Link>
        </div>
      </div>
    </div>
  );
}
