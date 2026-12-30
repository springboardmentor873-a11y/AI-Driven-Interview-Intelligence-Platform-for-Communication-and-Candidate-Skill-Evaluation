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
  Mic,
  Eye,
  ShieldAlert,
  Info,
} from "lucide-react";
import { PageHeading, Badge, SectionTitle, ProgressBar, EmptyState } from "../components/UI";
import { candidateApi } from "../lib/api";
import { formatStatus } from "../lib/status";

const PILLAR_META = [
  { key: "communication", label: "Communication", nominalPct: 30, icon: MessageSquare, color: "text-blue-600" },
  { key: "confidence", label: "Confidence", nominalPct: 25, icon: ShieldAlert, color: "text-brand-600" },
  { key: "technical_relevance", label: "Technical Relevance", nominalPct: 30, icon: Target, color: "text-emerald-600" },
  { key: "professionalism", label: "Professionalism", nominalPct: 15, icon: Award, color: "text-amber-600" },
];

function getRubricLabel(score) {
  if (score === null || score === undefined) return "Not assessed";
  const val = Number(score);
  if (val >= 90) return "Excellent";
  if (val >= 75) return "Good";
  if (val >= 60) return "Average";
  if (val >= 40) return "Needs Improvement";
  return "Poor";
}

function formatObservableExpression(expr) {
  if (!expr) return "Unavailable";
  const labels = {
    attentive_neutral: "Attentive neutral",
    smiling_engaged: "Smiling / engaged",
    focused_brow_furrow: "Focused concentration",
    speaking_active: "Active speaking",
    looking_away_or_distracted: "Looking away from camera",
  };
  return labels[expr] || String(expr).replace(/_/g, " ");
}

function formatEvaluationOrigin(ev) {
  if (!ev || ev.status === "failed") return null;
  if (ev.ai_provider === "rule_based_fallback") {
    return "Rule-based baseline evaluation (automated backup)";
  }
  if (ev.ai_provider) {
    return "AI-assisted evaluation";
  }
  return null;
}

function hasQuestionContent(resp) {
  if (!resp) return false;
  return Boolean(
    (resp.answer && resp.answer.trim().length > 0) ||
      (resp.audio_transcript && resp.audio_transcript.trim().length > 0)
  );
}

function countWordsForResponse(resp) {
  if (!resp) return 0;
  const typed = (resp.answer || "").trim();
  const spoken = (resp.audio_transcript || "").trim();
  if (typed && spoken && typed.toLowerCase() !== spoken.toLowerCase()) {
    return (
      typed.split(/\s+/).filter(Boolean).length +
      spoken.split(/\s+/).filter(Boolean).length
    );
  }
  const combined = typed || spoken;
  return combined ? combined.split(/\s+/).filter(Boolean).length : 0;
}

export default function Report() {
  const [searchParams] = useSearchParams();
  const sessionId = searchParams.get("id") || searchParams.get("session_id");

  const [session, setSession] = useState(null);
  const [loading, setLoading] = useState(true);
  const [evaluating, setEvaluating] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);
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
    const qList = session.questions || [];
    const rList = session.responses || [];
    const answeredCount = rList.filter((r) => hasQuestionContent(r)).length;
    const isZeroAnswer = answeredCount === 0;
    const breakdown = ev.scoring_breakdown || {};
    const pillars = ev.pillar_scores || {};
    const speech = session.speech_metrics || null;
    const vision = session.vision_metrics || null;
    const feedback = ev.monitoring_feedback || {};
    const isDegradedVision = vision?.analysis_engine === "opencv_haar_fallback";
    const coveragePct =
      breakdown.available_weight_coverage !== undefined
        ? Math.round(breakdown.available_weight_coverage * 100)
        : isZeroAnswer
        ? 0
        : pillars.confidence === null || pillars.confidence === undefined
        ? 75
        : 100;
    const completenessText = isZeroAnswer
      ? "Not assessed (No answers submitted)"
      : breakdown.is_complete_assessment
      ? `Complete Assessment (${coveragePct}% weight coverage)`
      : `Incomplete Assessment (${coveragePct}% weight coverage — weights renormalized over available pillars)`;

    const formatPillarLine = (meta) => {
      const val = pillars[meta.key];
      const eff = breakdown.effective_weights?.[meta.key];
      const effText = eff !== undefined ? ` | Effective weight: ${Math.round(eff * 100)}%` : "";
      const scoreText = val === null || val === undefined ? "Unavailable" : `${val}/100`;
      return `- ${meta.label} (Nominal ${meta.nominalPct}%${effText}): ${scoreText}`;
    };

    const body = `SmartHire AI — Candidate Interview Assessment Summary
========================================================================
Target Role: ${session.job_role || "Software Engineer"}
Track: ${session.category} Track (${session.difficulty})
Status: ${isZeroAnswer ? "Not assessed (No answers submitted)" : (session.score !== null ? `Score: ${session.score}/100 (${ev.rating_label || getRubricLabel(session.score)})` : formatStatus(session.status))}
Assessment Completeness: ${completenessText}
Date: ${new Date(session.created_at).toLocaleDateString()}
Duration: ${Math.floor(session.duration_seconds / 60)}m ${session.duration_seconds % 60}s
Questions Answered: ${answeredCount} of ${session.question_count}

EXECUTIVE ASSESSMENT SUMMARY:
${isZeroAnswer ? "Your interview was submitted without any answers. We couldn't assess your performance this time. Try another practice interview and answer the questions to receive personalized feedback." : (ev.summary || "No executive summary available.")}

${!isZeroAnswer && ev ? `FOUR-PILLAR SCORE BREAKDOWN:
${PILLAR_META.map(formatPillarLine).join("\n")}
Calculation Method: ${breakdown.calculation_method || "Weighted average across available assessment pillars."}

SPEECH & COMMUNICATION INSIGHTS:
- Speaking Pace: ${speech?.average_wpm ? `${speech.average_wpm} WPM` : "Unavailable"}
- Total Spoken Words: ${speech?.total_spoken_words ?? "Unavailable"}
- Filler Words: ${speech?.status === "completed" ? `${speech.total_fillers ?? 0} (${speech.filler_rate_percent ?? 0}%)` : "Unavailable"}
- Clarity Score: ${speech?.average_clarity_score !== null && speech?.average_clarity_score !== undefined ? `${speech.average_clarity_score}/100` : "Unavailable"}
- Grammar Score: ${speech?.average_grammar_score !== null && speech?.average_grammar_score !== undefined ? `${speech.average_grammar_score}/100` : "Unavailable"}
- Response Completeness: ${speech?.average_completeness_score !== null && speech?.average_completeness_score !== undefined ? `${speech.average_completeness_score}/100` : "Unavailable"}
- Grammar Notes: ${speech?.grammar_observations?.length > 0 ? speech.grammar_observations.join(" ") : "Unavailable"}
- Pronunciation Scoring: Unavailable with current speech service
- Filler Observation: ${feedback.filler_word_observations || "Unavailable"}
- Pace Feedback: ${feedback.speaking_pace_feedback || "Unavailable"}
- Evaluation Method: ${formatEvaluationOrigin(ev) || "Standard assessment"}

VISUAL PRESENTATION & EYE-CONTACT OBSERVATIONS:
- Face Visibility: ${vision && vision.total_frames > 0 ? `${vision.face_visibility_percentage ?? 0}% (${vision.valid_observation_frames ?? 0}/${vision.total_frames} valid frames)` : "Unavailable"}
- Eye-Contact Alignment: ${!isDegradedVision && vision?.status === "completed" && vision.eye_contact_percentage !== null && vision.eye_contact_percentage !== undefined ? `${vision.eye_contact_percentage}%` : "Unavailable"}
- Facial Presentation Engagement: ${!isDegradedVision && vision?.status === "completed" && vision.facial_engagement_score !== null && vision.facial_engagement_score !== undefined ? `${vision.facial_engagement_score}/100` : "Unavailable"}
- Dominant Observable Expression: ${!isDegradedVision && vision?.dominant_observable_expression ? formatObservableExpression(vision.dominant_observable_expression) : "Unavailable"}
- Observation Note: ${vision?.observation_note || "Visual metrics reflect observable framing and gaze alignment signals only, not psychological states, personality, or honesty."}

KEY STRENGTHS:
${(ev.key_strengths || []).map((s) => `• ${s}`).join("\n")}

OPPORTUNITIES FOR IMPROVEMENT:
${(ev.key_gaps || []).map((g) => `• ${g}`).join("\n")}

RECOMMENDED TOPICS:
${(ev.recommended_topics || []).map((t) => `• ${t}`).join("\n")}
` : ""}
QUESTION-BY-QUESTION ASSESSMENT:
${(ev?.question_evaluations?.length > 0 ? ev.question_evaluations : (rList.length > 0 ? rList : qList))
  .map((q, i) => {
    const qText = q.question || qList[i]?.question_text || qList[i]?.question || `Question ${i + 1}`;
    const typed = (q.submitted_answer ?? rList[i]?.answer ?? "").trim();
    const spoken = (q.audio_transcript ?? rList[i]?.audio_transcript ?? "").trim();
    const isAns = Boolean(typed || spoken);
    const sampleAns =
      q.sample_strong_answer ||
      qList[i]?.sample_strong_answer ||
      (qList[i]?.evaluation_guidance
        ? `A structured response addresses: ${qList[i].evaluation_guidance}`
        : "A structured response covers core fundamentals, system architecture, and trade-offs.");
    return `
[Question ${i + 1}]: ${qText}
[Status]: ${isAns ? "Answered" : "Not answered"} | [Score]: ${isZeroAnswer ? "Not assessed" : (q.score !== undefined ? `${q.score}/10` : "N/A")}
[Typed Response]:
${typed || "(No typed response recorded)"}
[Spoken Transcript]:
${spoken || "(No spoken recording transcribed)"}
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

  const handleDownloadPdf = async () => {
    if (!session?.id || String(session.id).startsWith("local-")) return;
    setDownloadingPdf(true);
    setErrorMsg("");
    try {
      const res = await candidateApi.downloadInterviewReportPdf(session.id);
      const blob = res.data instanceof Blob ? res.data : new Blob([res.data], { type: "application/pdf" });
      const disp = res.headers?.["content-disposition"] || "";
      const match = disp.match(/filename="?([^"]+)"?/i);
      const roleSlug = (session.job_role || "interview").toLowerCase().replace(/[^a-z0-9]+/g, "-");
      const dateSlug = new Date().toISOString().slice(0, 10);
      const filename = match?.[1] || `smarthire-${roleSlug}-assessment-${dateSlug}.pdf`;
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setErrorMsg(err?.message || "Could not download the PDF assessment report right now.");
    } finally {
      setDownloadingPdf(false);
    }
  };

  const handlePrint = () => {
    window.print();
  };

  if (loading) {
    return (
      <div className="py-20 text-center text-xs text-ink-secondary">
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
  const speechMetrics = session.speech_metrics || null;
  const visionMetrics = session.vision_metrics || null;
  const scoringBreakdown = evaluation?.scoring_breakdown || null;
  const monitoringFeedback = evaluation?.monitoring_feedback || null;
  const isDegradedVision = visionMetrics?.analysis_engine === "opencv_haar_fallback";

  const answeredCount = responsesList.filter((r) => hasQuestionContent(r)).length;
  const isZeroAnswer = answeredCount === 0;

  const totalWords = responsesList.reduce((acc, r) => acc + countWordsForResponse(r), 0);

  const overallScore = session.score ?? evaluation?.overall_score ?? null;
  const evaluationOrigin = formatEvaluationOrigin(evaluation);
  const ratingLabel = isZeroAnswer
    ? "Not assessed"
    : session.evaluation_status === "failed"
    ? "Feedback pending retry"
    : evaluation?.rating_label || getRubricLabel(overallScore);

  // Derive 4-pillar scores safely (preserve null as unavailable, never 0)
  const rawPillars = evaluation?.pillar_scores || {
    communication: evaluation?.communication_and_clarity ?? null,
    confidence: null,
    technical_relevance: evaluation?.technical_proficiency ?? null,
    professionalism: evaluation?.relevance_and_depth ?? null,
  };

  const nominalWeights = scoringBreakdown?.nominal_weights || {
    communication: 0.3,
    confidence: 0.25,
    technical_relevance: 0.3,
    professionalism: 0.15,
  };

  const availableWeightSum = PILLAR_META.reduce(
    (sum, m) => (rawPillars[m.key] !== null && rawPillars[m.key] !== undefined ? sum + (nominalWeights[m.key] ?? m.nominalPct / 100) : sum),
    0
  );

  const weightCoverage =
    scoringBreakdown?.available_weight_coverage ??
    (isZeroAnswer ? 0 : Number(availableWeightSum.toFixed(4)));

  const effectiveWeights =
    scoringBreakdown?.effective_weights ||
    Object.fromEntries(
      PILLAR_META.map((m) => {
        const hasVal = rawPillars[m.key] !== null && rawPillars[m.key] !== undefined;
        const nom = nominalWeights[m.key] ?? m.nominalPct / 100;
        return [m.key, hasVal && availableWeightSum > 0 ? Number((nom / availableWeightSum).toFixed(4)) : 0];
      })
    );

  const isCompleteAssessment =
    scoringBreakdown?.is_complete_assessment ??
    (!isZeroAnswer && PILLAR_META.every((m) => rawPillars[m.key] !== null && rawPillars[m.key] !== undefined));

  const speechStatus = speechMetrics?.status || "unavailable";
  const hasCompletedSpeech =
    speechStatus === "completed" && (speechMetrics?.transcribed_question_count || 0) > 0;
  const hasCompletedVision =
    !isDegradedVision &&
    visionMetrics?.status === "completed" &&
    visionMetrics?.eye_contact_percentage !== null &&
    visionMetrics?.eye_contact_percentage !== undefined;

  return (
    <div className="max-w-4xl mx-auto">
      <PageHeading
        eyebrow="YOUR INTERVIEW ASSESSMENT"
        title="Your Interview Assessment"
        description="Here's a detailed review of your performance, strengths and opportunities for improvement."
        action={
          <div className="flex items-center gap-2 no-print flex-wrap">
            <button onClick={handlePrint} className="btn-secondary text-xs">
              <Printer size={14} />
              <span>Print</span>
            </button>
            <button onClick={handleExportText} className="btn-secondary text-xs">
              <Download size={14} />
              <span>Export Summary</span>
            </button>
            <button
              onClick={handleDownloadPdf}
              disabled={downloadingPdf || String(session.id).startsWith("local-")}
              className="btn-primary text-xs"
            >
              <FileText size={14} />
              <span>{downloadingPdf ? "Preparing PDF..." : "Download PDF"}</span>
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
      <div className="panel mb-7 p-6 border-line bg-white">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-5 pb-6 border-b border-line">
          <div>
            <div className="flex items-center gap-2 mb-2 flex-wrap">
              <Badge variant="blue">{session.job_role || "Software Engineer"}</Badge>
              <Badge variant="slate">{session.category} Track</Badge>
              <Badge variant="slate">{session.difficulty}</Badge>
              <Badge variant="green" icon={CheckCircle2}>
                {formatStatus(session.status)}
              </Badge>
              {!isZeroAnswer && evaluation && session.evaluation_status !== "failed" && (
                <Badge variant={isCompleteAssessment ? "green" : "amber"}>
                  {isCompleteAssessment
                    ? "Complete Assessment (100%)"
                    : `Incomplete Assessment (${Math.round(weightCoverage * 100)}% coverage)`}
                </Badge>
              )}
              {evaluationOrigin && (
                <Badge variant={evaluation?.ai_provider === "rule_based_fallback" ? "amber" : "blue"}>
                  {evaluationOrigin}
                </Badge>
              )}
            </div>
            <h2 className="text-xl font-bold text-ink-primary tracking-tight">
              {session.job_role || "Software Engineer"} – Interview Assessment
            </h2>
            <p className="text-xs text-ink-secondary mt-1 flex items-center gap-2">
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
          <div className="flex items-center gap-4 bg-surface p-4 rounded-xl border border-line flex-shrink-0">
            <div className="text-right">
              <span className="text-[10px] font-bold text-ink-secondary uppercase tracking-wider block">
                {isZeroAnswer ? "Assessment Status" : "Overall Rating"}
              </span>
              <span className="text-xs text-ink-primary font-semibold">
                {isZeroAnswer
                  ? "Not assessed"
                  : overallScore !== null
                  ? ratingLabel
                  : "Feedback pending"}
              </span>
              {!isZeroAnswer && overallScore !== null && !isCompleteAssessment && (
                <span className="text-[10px] text-amber-700 block">
                  {Math.round(weightCoverage * 100)}% weight coverage
                </span>
              )}
            </div>
            <div
              className={`w-16 h-16 rounded-xl flex flex-col items-center justify-center font-bold shadow-sm ${
                isZeroAnswer
                  ? "bg-ocean-mist text-ink-secondary border border-line"
                  : overallScore !== null && overallScore >= 75
                  ? "bg-emerald-600 text-white"
                  : overallScore !== null && overallScore >= 60
                  ? "bg-brand-600 text-white"
                  : overallScore !== null
                  ? "bg-amber-600 text-white"
                  : "bg-line text-ink-primary"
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
          <div className="mt-5 p-4 bg-surface border border-line rounded-xl">
            <div className="flex items-center gap-2 text-ink-primary text-xs font-bold uppercase tracking-wider mb-1.5">
              <AlertCircle size={15} className="text-ink-secondary" />
              <span>Assessment Notice</span>
            </div>
            <p className="text-xs text-ink-primary leading-relaxed font-normal">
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
          <div className="mt-5 p-4 bg-brand-50/50 border border-brand-100 rounded-xl">
            <div className="flex items-center gap-2 text-brand-900 text-xs font-bold uppercase tracking-wider mb-1.5">
              <Brain size={15} />
              <span>Assessment Summary</span>
            </div>
            <p className="text-xs text-ink-primary leading-relaxed font-normal">
              {evaluation.summary}
            </p>
          </div>
        ) : null}

        {/* Four-Pillar Weighted Assessment Breakdown */}
        {isZeroAnswer ? (
          <div className="mt-6 pt-5 border-t border-line">
            <div className="p-3.5 bg-surface border border-line rounded-lg text-xs text-ink-secondary flex items-center gap-2">
              <HelpCircle size={15} className="text-ink-muted flex-shrink-0" />
              <span>Competency ratings are unavailable because no answers were submitted for evaluation.</span>
            </div>
          </div>
        ) : evaluation ? (
          <div className="mt-6 pt-5 border-t border-line" data-testid="four-pillar-breakdown">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-3">
              <div>
                <span className="text-xs font-bold text-ink-primary uppercase tracking-wider block">
                  Four-Pillar Weighted Assessment
                </span>
                <span className="text-[11px] text-ink-secondary">
                  Nominal weights: Communication 30% • Confidence 25% • Technical Relevance 30% • Professionalism 15%
                </span>
              </div>
              <Badge variant={isCompleteAssessment ? "green" : "amber"}>
                {isCompleteAssessment
                  ? "100% Weight Coverage"
                  : `${Math.round(weightCoverage * 100)}% Coverage (Renormalized)`}
              </Badge>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {PILLAR_META.map((pillar) => {
                const IconComp = pillar.icon;
                const scoreVal = rawPillars[pillar.key];
                const isAvail = scoreVal !== null && scoreVal !== undefined;
                const effPct = Math.round((effectiveWeights[pillar.key] || 0) * 100);

                return (
                  <div
                    key={pillar.key}
                    className={`p-3.5 rounded-lg border ${
                      isAvail
                        ? "bg-surface border-line"
                        : "bg-surface/50 border-dashed border-line"
                    }`}
                  >
                    <div className="flex justify-between items-start text-xs mb-1.5 gap-2">
                      <div>
                        <span className="font-semibold text-ink-primary flex items-center gap-1.5">
                          <IconComp size={13} className={pillar.color} />
                          <span>{pillar.label}</span>
                        </span>
                        <span className="text-[10px] text-ink-secondary block mt-0.5">
                          Nominal {pillar.nominalPct}%
                          {isAvail && effPct !== pillar.nominalPct
                            ? ` • Effective ${effPct}%`
                            : isAvail
                            ? ` • Weight ${effPct}%`
                            : " • Excluded (Unavailable)"}
                        </span>
                      </div>
                      <span
                        className={`font-bold ${
                          isAvail ? "text-ink-primary" : "text-ink-secondary italic font-medium"
                        }`}
                      >
                        {isAvail ? `${scoreVal}%` : "Unavailable"}
                      </span>
                    </div>
                    {isAvail ? (
                      <ProgressBar value={scoreVal} />
                    ) : (
                      <p className="text-[11px] text-ink-secondary mt-1">
                        Not measured (never scored as zero).
                      </p>
                    )}
                  </div>
                );
              })}
            </div>

            {/* Transparent Calculation & Completeness Disclosure */}
            <div
              className={`mt-4 p-3 rounded-lg border text-[11px] leading-relaxed flex items-start gap-2 ${
                isCompleteAssessment
                  ? "bg-surface border-line text-ink-secondary"
                  : "bg-amber-50/70 border-amber-200 text-amber-900"
              }`}
              data-testid="scoring-transparency-note"
            >
              <Info size={14} className="mt-0.5 flex-shrink-0" />
              <div>
                <strong className="font-semibold block">
                  {isCompleteAssessment
                    ? "Complete Assessment Calculation"
                    : "Incomplete Assessment — Weight Renormalization Applied"}
                </strong>
                <span>
                  {scoringBreakdown?.calculation_method ||
                    (isCompleteAssessment
                      ? "Calculated using the four-pillar formula across all available measurements."
                      : "One or more monitoring modalities were unavailable, so weights were proportionally renormalized across available pillars without treating missing measurements as zero.")}
                </span>
              </div>
            </div>
          </div>
        ) : null}

        {/* Real Performance Delivery Stats */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-5 mt-5 border-t border-line text-center">
          <div className="p-2.5 bg-surface rounded-lg">
            <span className="text-[10px] text-ink-secondary font-bold uppercase block mb-0.5">
              Questions Answered
            </span>
            <span className="text-base font-bold text-ink-primary">
              {answeredCount} of {session.question_count}
            </span>
            <span className="text-[10px] text-ink-secondary block">
              {answeredCount === session.question_count ? "Complete" : "Incomplete"}
            </span>
          </div>

          <div className="p-2.5 bg-surface rounded-lg">
            <span className="text-[10px] text-ink-secondary font-bold uppercase block mb-0.5">
              Time Taken
            </span>
            <span className="text-base font-bold text-ink-primary">
              {session.duration_seconds > 0
                ? `${Math.floor(session.duration_seconds / 60)}m ${session.duration_seconds % 60}s`
                : "—"}
            </span>
            <span className="text-[10px] text-ink-secondary block">Total Duration</span>
          </div>

          <div className="p-2.5 bg-surface rounded-lg">
            <span className="text-[10px] text-ink-secondary font-bold uppercase block mb-0.5">
              Words Recorded
            </span>
            <span className="text-base font-bold text-ink-primary">{totalWords}</span>
            <span className="text-[10px] text-ink-secondary block">Typed & Spoken</span>
          </div>

          <div className="p-2.5 bg-surface rounded-lg">
            <span className="text-[10px] text-ink-secondary font-bold uppercase block mb-0.5">
              Average Time Per Question
            </span>
            <span className="text-base font-bold text-ink-primary">
              {session.question_count > 0 && session.duration_seconds > 0
                ? `${Math.round(session.duration_seconds / session.question_count)}s`
                : "—"}
            </span>
            <span className="text-[10px] text-ink-secondary block">Pacing</span>
          </div>
        </div>
      </div>

      {/* Speech & Visual Presentation Multimodal Insights */}
      {!isZeroAnswer && evaluation && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-7">
          {/* Speech & Communication Delivery Panel */}
          <div className="panel p-5 bg-white border border-line space-y-3" data-testid="speech-insights-panel">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-ink-primary text-xs font-bold uppercase tracking-wider">
                <Mic size={15} className="text-brand-600" />
                <span>Speech & Delivery Insights</span>
              </div>
              <Badge variant={hasCompletedSpeech ? "green" : "slate"}>
                {hasCompletedSpeech
                  ? "Audio analyzed"
                  : speechStatus === "failed"
                  ? "Transcription failed"
                  : "Unavailable"}
              </Badge>
            </div>

            <div className="grid grid-cols-3 gap-2 text-center">
              <div className="p-2.5 rounded-lg bg-surface border border-line">
                <span className="text-[10px] text-ink-secondary font-bold uppercase block">Pace</span>
                <span className="text-sm font-bold text-ink-primary">
                  {hasCompletedSpeech && speechMetrics?.average_wpm
                    ? `${speechMetrics.average_wpm} WPM`
                    : "Unavailable"}
                </span>
              </div>
              <div className="p-2.5 rounded-lg bg-surface border border-line">
                <span className="text-[10px] text-ink-secondary font-bold uppercase block">Fillers</span>
                <span className="text-sm font-bold text-ink-primary">
                  {hasCompletedSpeech
                    ? `${speechMetrics.total_fillers ?? 0} (${speechMetrics.filler_rate_percent ?? 0}%)`
                    : "Unavailable"}
                </span>
              </div>
              <div className="p-2.5 rounded-lg bg-surface border border-line">
                <span className="text-[10px] text-ink-secondary font-bold uppercase block">Pronunciation</span>
                <span className="text-xs font-semibold text-ink-secondary">Unavailable</span>
              </div>
            </div>

            {hasCompletedSpeech && (
              <div className="grid grid-cols-3 gap-2 text-center">
                <div className="p-2 rounded-lg bg-surface border border-line">
                  <span className="text-[10px] text-ink-secondary font-bold uppercase block">Clarity</span>
                  <span className="text-xs font-bold text-ink-primary">
                    {speechMetrics?.average_clarity_score !== null &&
                    speechMetrics?.average_clarity_score !== undefined
                      ? `${speechMetrics.average_clarity_score}/100`
                      : "Unavailable"}
                  </span>
                </div>
                <div className="p-2 rounded-lg bg-surface border border-line">
                  <span className="text-[10px] text-ink-secondary font-bold uppercase block">Grammar</span>
                  <span className="text-xs font-bold text-ink-primary">
                    {speechMetrics?.average_grammar_score !== null &&
                    speechMetrics?.average_grammar_score !== undefined
                      ? `${speechMetrics.average_grammar_score}/100`
                      : "Unavailable"}
                  </span>
                </div>
                <div className="p-2 rounded-lg bg-surface border border-line">
                  <span className="text-[10px] text-ink-secondary font-bold uppercase block">Completeness</span>
                  <span className="text-xs font-bold text-ink-primary">
                    {speechMetrics?.average_completeness_score !== null &&
                    speechMetrics?.average_completeness_score !== undefined
                      ? `${speechMetrics.average_completeness_score}/100`
                      : "Unavailable"}
                  </span>
                </div>
              </div>
            )}

            {hasCompletedSpeech &&
              Object.keys(speechMetrics?.per_filler_counts || {}).length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {Object.entries(speechMetrics.per_filler_counts).map(([word, cnt]) => (
                    <span
                      key={word}
                      className="px-2 py-0.5 rounded bg-amber-50 text-amber-800 border border-amber-200 text-[11px] font-medium"
                    >
                      "{word}" × {cnt}
                    </span>
                  ))}
                </div>
              )}

            <div className="text-xs text-ink-secondary space-y-1.5 leading-relaxed">
              <p>
                <strong className="text-ink-primary">Filler Analysis:</strong>{" "}
                {monitoringFeedback?.filler_word_observations ||
                  "Unavailable — no spoken audio responses were recorded."}
              </p>
              <p>
                <strong className="text-ink-primary">Speaking Pace:</strong>{" "}
                {monitoringFeedback?.speaking_pace_feedback ||
                  "Unavailable — speaking pace requires recorded audio responses."}
              </p>
              {hasCompletedSpeech && speechMetrics?.grammar_observations?.length > 0 && (
                <p>
                  <strong className="text-ink-primary">Grammar & Phrasing:</strong>{" "}
                  {speechMetrics.grammar_observations.join(" ")}
                </p>
              )}
              {monitoringFeedback?.communication_strengths?.length > 0 && (
                <p>
                  <strong className="text-ink-primary">Communication Notes:</strong>{" "}
                  {monitoringFeedback.communication_strengths.join(" ")}
                </p>
              )}
              <p className="text-[10px] text-ink-muted">
                {monitoringFeedback?.pronunciation_note ||
                  "Phoneme-level pronunciation scoring is unavailable with the configured speech service."}
              </p>
            </div>
          </div>

          {/* Visual Engagement & Eye-Contact Panel */}
          <div className="panel p-5 bg-white border border-line space-y-3" data-testid="vision-insights-panel">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-ink-primary text-xs font-bold uppercase tracking-wider">
                <Eye size={15} className="text-brand-600" />
                <span>Visual Presentation Observations</span>
              </div>
              <Badge variant={hasCompletedVision ? "green" : "slate"}>
                {hasCompletedVision
                  ? "Observations recorded"
                  : visionMetrics?.total_frames > 0
                  ? "Insufficient frames"
                  : "Unavailable"}
              </Badge>
            </div>

            <div className="grid grid-cols-3 gap-2 text-center">
              <div className="p-2.5 rounded-lg bg-surface border border-line">
                <span className="text-[10px] text-ink-secondary font-bold uppercase block">Face Visibility</span>
                <span className="text-sm font-bold text-ink-primary">
                  {visionMetrics && visionMetrics.total_frames > 0
                    ? `${visionMetrics.face_visibility_percentage ?? 0}%`
                    : "Unavailable"}
                </span>
              </div>
              <div className="p-2.5 rounded-lg bg-surface border border-line">
                <span className="text-[10px] text-ink-secondary font-bold uppercase block">Eye Contact</span>
                <span className="text-sm font-bold text-ink-primary">
                  {hasCompletedVision ? `${visionMetrics.eye_contact_percentage}%` : "Unavailable"}
                </span>
              </div>
              <div className="p-2.5 rounded-lg bg-surface border border-line">
                <span className="text-[10px] text-ink-secondary font-bold uppercase block">Valid Frames</span>
                <span className="text-sm font-bold text-ink-primary">
                  {visionMetrics
                    ? `${visionMetrics.valid_observation_frames ?? 0} / ${visionMetrics.total_frames ?? 0}`
                    : "0 / 0"}
                </span>
              </div>
            </div>

            {!isDegradedVision &&
              visionMetrics?.expression_counts &&
              Object.keys(visionMetrics.expression_counts).length > 0 && (
                <div>
                  <span className="text-[10px] font-bold uppercase tracking-wider text-ink-secondary block mb-1.5">
                    Observable Facial Presentation Categories
                  </span>
                  <div className="flex flex-wrap gap-1.5">
                    {Object.entries(visionMetrics.expression_counts).map(([expr, cnt]) => (
                      <span
                        key={expr}
                        className="px-2 py-0.5 rounded bg-brand-50 text-brand-800 border border-brand-100 text-[11px] font-medium"
                      >
                        {formatObservableExpression(expr)} ({cnt})
                      </span>
                    ))}
                  </div>
                </div>
              )}

            {isDegradedVision && (
              <p className="text-[11px] text-amber-800 bg-amber-50 border border-amber-200 p-2 rounded">
                Basic camera framing checks were recorded, so eye-contact and expression metrics are marked unavailable.
              </p>
            )}

            <div className="text-xs text-ink-secondary space-y-1.5 leading-relaxed">
              <p>
                <strong className="text-ink-primary">Eye Contact:</strong>{" "}
                {isDegradedVision
                  ? "Unavailable in basic camera detection mode."
                  : monitoringFeedback?.eye_contact_observations ||
                    "Unavailable — camera monitoring was not active."}
              </p>
              <p>
                <strong className="text-ink-primary">Frame Quality & Engagement:</strong>{" "}
                {isDegradedVision
                  ? `${visionMetrics?.face_detected_frames ?? 0} frame(s) detected face presence; lighting issues: ${visionMetrics?.poor_lighting_frames ?? 0}.`
                  : monitoringFeedback?.facial_engagement_observations ||
                    "Unavailable — no facial engagement observations recorded."}
              </p>
              <p className="text-[10px] text-ink-secondary bg-surface p-2 rounded border border-line">
                <strong>Technical Observation Disclaimer:</strong>{" "}
                {visionMetrics?.observation_note ||
                  "Metrics reflect observable camera framing, lighting, approximate gaze alignment, and visible facial movements only. They are not psychological diagnoses and do not infer honesty, personality, or internal emotional states."}
              </p>
            </div>
          </div>
        </div>
      )}

      {/* Two Column Grid: Strengths vs Gaps (Only shown if answers were evaluated) */}
      {!isZeroAnswer && evaluation && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-7">
          {/* Key Strengths */}
          <div className="panel p-5 bg-white border border-line">
            <div className="flex items-center gap-2 text-emerald-800 text-xs font-bold uppercase tracking-wider mb-3">
              <CheckCircle2 size={16} className="text-emerald-600" />
              <span>Key Strengths</span>
            </div>
            <ul className="space-y-2.5 text-xs text-ink-primary">
              {(evaluation.key_strengths || []).map((strength, sIdx) => (
                <li key={sIdx} className="flex items-start gap-2 leading-relaxed">
                  <span className="text-emerald-600 font-bold mt-0.5">•</span>
                  <span>{strength}</span>
                </li>
              ))}
            </ul>
          </div>

          {/* Key Opportunities */}
          <div className="panel p-5 bg-white border border-line">
            <div className="flex items-center gap-2 text-amber-800 text-xs font-bold uppercase tracking-wider mb-3">
              <AlertCircle size={16} className="text-amber-600" />
              <span>Opportunities for Improvement</span>
            </div>
            <ul className="space-y-2.5 text-xs text-ink-primary">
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
        <div className="panel p-5 bg-white border border-line mb-7">
          <div className="flex items-center gap-2 text-ink-primary text-xs font-bold uppercase tracking-wider mb-2">
            <Sparkles size={15} className="text-brand-600" />
            <span>Interview Practice Advice</span>
          </div>
          <p className="text-xs text-ink-secondary leading-relaxed">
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
            const typedAnswer = (item.submitted_answer ?? responsesList[idx]?.answer ?? "").trim();
            const spokenTranscript = (item.audio_transcript ?? responsesList[idx]?.audio_transcript ?? "").trim();
            const qSpeechMeta = speechMetrics?.per_question?.[String(idx)];
            const qTransStatus = qSpeechMeta?.transcription_status || responsesList[idx]?.transcription_status;
            const isAnswered = Boolean(typedAnswer || spokenTranscript);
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
                className="border border-line rounded-xl overflow-hidden bg-white shadow-xs"
              >
                {/* Question Header Accordion Bar */}
                <div
                  onClick={() => toggleQuestion(idx)}
                  className="p-4 bg-surface/70 hover:bg-surface cursor-pointer flex items-center justify-between gap-3 border-b border-line/60 transition-colors"
                >
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="w-6 h-6 rounded-full bg-line-subtle text-ink-primary font-bold text-xs flex items-center justify-center">
                      {qNumber}
                    </span>
                    <Badge variant="slate">{categoryLabel}</Badge>
                    {topicLabel && (
                      <span className="text-[11px] text-ink-secondary font-medium">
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
                            ? "bg-brand-100 text-brand-800"
                            : scoreVal > 0
                            ? "bg-amber-100 text-amber-800"
                            : "bg-ocean-mist text-ink-secondary"
                        }`}
                      >
                        Score: {scoreVal} / 10
                      </span>
                    )}
                    {isZeroAnswer && (
                      <span className="px-2.5 py-1 rounded-full text-xs font-medium bg-ocean-mist text-ink-secondary">
                        Not scored
                      </span>
                    )}
                    {isExpanded ? (
                      <ChevronUp size={16} className="text-ink-muted" />
                    ) : (
                      <ChevronDown size={16} className="text-ink-muted" />
                    )}
                  </div>
                </div>

                {/* Collapsible Content Body */}
                {isExpanded && (
                  <div className="p-5 space-y-4 text-xs">
                    {/* Prompt Text */}
                    <div>
                      <span className="text-[10px] font-bold uppercase tracking-wider text-ink-muted block mb-1">
                        Question Prompt
                      </span>
                      <p className="font-semibold text-ink-primary text-sm leading-snug">
                        {qText}
                      </p>
                    </div>

                    {/* Candidate's Responses (Typed vs Spoken kept distinct) */}
                    <div className="space-y-3">
                      <div>
                        <span className="text-[10px] font-bold uppercase tracking-wider text-ink-muted block mb-1">
                          Your Typed Answer
                        </span>
                        {typedAnswer ? (
                          <div className="p-3.5 bg-surface rounded-lg border border-line text-ink-primary leading-relaxed whitespace-pre-wrap font-sans">
                            {typedAnswer}
                          </div>
                        ) : (
                          <div className="p-3 bg-surface rounded-lg border border-line text-ink-secondary italic flex items-center gap-2">
                            <AlertCircle size={14} className="text-ink-muted flex-shrink-0" />
                            <span>No typed response was submitted for this question.</span>
                          </div>
                        )}
                      </div>

                      {(spokenTranscript || qTransStatus) && (
                        <div>
                          <div className="flex items-center justify-between mb-1">
                            <span className="text-[10px] font-bold uppercase tracking-wider text-brand-700">
                              Your Spoken Transcript
                            </span>
                            {qSpeechMeta && (
                              <span className="text-[10px] text-ink-secondary">
                                {qSpeechMeta.speaking_pace?.wpm
                                  ? `${qSpeechMeta.speaking_pace.wpm} WPM`
                                  : "Pace unavailable"}
                                {qSpeechMeta.filler_analysis
                                  ? ` • ${qSpeechMeta.filler_analysis.total_fillers} filler(s)`
                                  : ""}
                              </span>
                            )}
                          </div>
                          {spokenTranscript ? (
                            <div className="p-3.5 bg-brand-50/40 rounded-lg border border-brand-100 text-ink-primary leading-relaxed whitespace-pre-wrap font-sans">
                              {spokenTranscript}
                            </div>
                          ) : (
                            <div className="p-3 bg-amber-50/60 rounded-lg border border-amber-200 text-amber-800 italic">
                              Spoken audio status: {formatStatus(qTransStatus)}
                            </div>
                          )}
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
                          <p className="text-ink-primary leading-relaxed">
                            {item.what_went_well}
                          </p>
                        </div>

                        {/* Areas for Improvement */}
                        <div className="p-3.5 bg-amber-50/50 border border-amber-100 rounded-lg">
                          <div className="flex items-center gap-1.5 text-amber-800 font-bold uppercase text-[10px] tracking-wider mb-1">
                            <AlertCircle size={13} className="text-amber-600" />
                            <span>Improvement Suggestions</span>
                          </div>
                          <p className="text-ink-primary leading-relaxed mb-1.5">
                            {item.areas_for_improvement}
                          </p>
                          {item.suggestions && (
                            <p className="text-brand-800 font-medium leading-relaxed bg-brand-50/60 p-2 rounded border border-brand-100 text-[11px]">
                              <strong>Action:</strong> {item.suggestions}
                            </p>
                          )}
                        </div>
                      </div>
                    )}

                    {/* Benchmark Strong Answer (Always displayed to assist candidate preparation) */}
                    {benchmarkAnswer && (
                      <div className="p-3.5 bg-brand-50/40 border border-brand-100 rounded-lg">
                        <div className="flex items-center gap-1.5 text-brand-900 font-bold uppercase text-[10px] tracking-wider mb-1.5">
                          <Sparkles size={13} className="text-brand-600" />
                          <span>Benchmark Strong Answer</span>
                        </div>
                        <p className="text-ink-primary leading-relaxed whitespace-pre-wrap text-[11px]">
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
        <div className="panel mb-7 p-5 bg-white border border-line">
          <SectionTitle
            title="Personalized Preparation Roadmap"
            subtitle="Targeted areas to review before your upcoming technical rounds"
          />

          <div className="grid grid-cols-1 md:grid-cols-2 gap-5 mt-4">
            <div>
              <span className="text-xs font-bold uppercase tracking-wider text-ink-primary block mb-2.5">
                Recommended Study Topics
              </span>
              <div className="flex flex-wrap gap-2">
                {(evaluation.recommended_topics || []).map((topic, tIdx) => (
                  <span
                    key={tIdx}
                    className="px-3 py-1.5 rounded-lg bg-brand-50 text-brand-800 border border-brand-100 text-xs font-semibold"
                  >
                    {topic}
                  </span>
                ))}
              </div>
            </div>

            <div>
              <span className="text-xs font-bold uppercase tracking-wider text-ink-primary block mb-2.5">
                Actionable Next Steps
              </span>
              <ul className="space-y-2 text-xs text-ink-primary">
                {(evaluation.next_steps || []).map((step, sIdx) => (
                  <li key={sIdx} className="flex items-start gap-2">
                    <CheckCircle2 size={14} className="text-brand-600 mt-0.5 flex-shrink-0" />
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
