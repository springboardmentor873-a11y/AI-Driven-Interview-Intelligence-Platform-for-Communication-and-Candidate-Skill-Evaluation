
import { useEffect, useRef, useState } from "react";
import {
  useLocation,
  useNavigate,
  Link,
  useSearchParams,
} from "react-router-dom";

import {
  ArrowLeft,
  CheckCircle2,
  Circle,
  ClipboardCheck,
  BrainCircuit,
  RotateCcw,
  Home,
  Loader2,
  AlertCircle,
  Sparkles,
  TrendingUp,
  Lightbulb,
} from "lucide-react";

import type {
  GenerateInterviewQuestionsResponse,
  InterviewEvaluationResponse,
  CommunicationAnalysisResponse,
  VideoAnalysisResponse,
} from "../../api/interview";

import {
  evaluateInterviewAnswers,
  getInterviewSession,
  analyzeInterviewCommunication,
  analyzeInterviewVideo,
} from "../../api/interview";

/* ==========================================
   ADDITIONAL ANALYSIS TYPES
========================================== */

interface AudioAnalysisResponse {
  status: "success" | "unavailable" | "failed";
  audio_duration_seconds?: number;
  sample_rate?: number;
  channels?: number;
  speech_duration_seconds?: number;
  total_silence_seconds?: number;
  silence_percentage?: number;
  total_internal_pauses?: number;
  long_pause_count?: number;
  average_internal_pause_seconds?: number;
  transcript_word_count?: number | null;
  speaking_rate_wpm?: number | null;

  internal_pause_details?: {
    start_seconds: number;
    end_seconds: number;
    duration_seconds: number;
  }[];

  long_pause_details?: {
    start_seconds: number;
    end_seconds: number;
    duration_seconds: number;
  }[];

  limitations?: string[];
  message?: string;
}

interface VideoAnalysisExtended extends VideoAnalysisResponse {
  detected_frames?: number;
  visual_indicators?: {
    eye_gaze_proxy?: Record<string, unknown>;
    facial_blendshape_indicators?: Record<string, number>;
    facial_samples_analyzed?: number;
  };
}

interface InterviewResultState {
  interview: GenerateInterviewQuestionsResponse;
  answers: Record<number, string>;
  sessionId: number;
}

type SavedSession = Awaited<
  ReturnType<typeof getInterviewSession>
>;

/* ==========================================
   MAIN COMPONENT
========================================== */

function InterviewResult() {
  const location = useLocation();
  const navigate = useNavigate();

  const [searchParams] = useSearchParams();

  const fromHistory = searchParams.get("from") === "history";

  const result = location.state as InterviewResultState | null;

  const urlSessionId = Number(searchParams.get("sessionId"));

  const sessionId =
    Number.isInteger(urlSessionId) && urlSessionId > 0
      ? urlSessionId
      : result?.sessionId;

  /* ==========================================
     MAIN STATES
  ========================================== */

  const [evaluation, setEvaluation] =
    useState<InterviewEvaluationResponse | null>(null);

  const [isEvaluating, setIsEvaluating] = useState(false);
  const [evaluationError, setEvaluationError] = useState("");

  const [communicationAnalysis, setCommunicationAnalysis] =
    useState<CommunicationAnalysisResponse | null>(null);

  const [isAnalyzingCommunication, setIsAnalyzingCommunication] =
    useState(false);

  const [communicationError, setCommunicationError] = useState("");

  const [videoAnalysis, setVideoAnalysis] =
    useState<VideoAnalysisExtended | null>(null);

  const [isAnalyzingVideo, setIsAnalyzingVideo] = useState(false);
  const [videoAnalysisError, setVideoAnalysisError] = useState("");

  const [audioAnalysis, setAudioAnalysis] =
    useState<AudioAnalysisResponse | null>(null);

  const [savedSession, setSavedSession] =
    useState<SavedSession | null>(null);

  const [isLoadingSession, setIsLoadingSession] = useState(true);

  /* ==========================================
     PREVENT DUPLICATE API CALLS
  ========================================== */

  const hasStartedEvaluation = useRef(false);
  const hasStartedCommunicationAnalysis = useRef(false);
  const hasStartedVideoAnalysis = useRef(false);

  /* ==========================================
     LOAD SAVED INTERVIEW SESSION
  ========================================== */

  useEffect(() => {
    let isMounted = true;

    const loadSession = async () => {
      if (!sessionId) {
        setEvaluationError("Interview session ID not found.");
        setIsLoadingSession(false);
        return;
      }

      try {
        const session = await getInterviewSession(sessionId);

        if (!isMounted) return;

        setSavedSession(session);

        if (session.evaluation) {
          const savedEvaluation = session.evaluation as
            InterviewEvaluationResponse & {
              communication_analysis?: CommunicationAnalysisResponse;
              video_analysis?: VideoAnalysisExtended;
              audio_analysis?: AudioAnalysisResponse;
            };

          setEvaluation(savedEvaluation);

          if (savedEvaluation.communication_analysis) {
            setCommunicationAnalysis(
              savedEvaluation.communication_analysis
            );
          }

          if (savedEvaluation.video_analysis) {
            setVideoAnalysis(savedEvaluation.video_analysis);
          }

          if (savedEvaluation.audio_analysis) {
            setAudioAnalysis(savedEvaluation.audio_analysis);
          }
        }
      } catch (error: any) {
        console.error("Failed to fetch interview session:", error);

        if (!isMounted) return;

        setEvaluationError(
          error?.response?.data?.detail ||
            error?.message ||
            "Failed to load interview result."
        );
      } finally {
        if (isMounted) {
          setIsLoadingSession(false);
        }
      }
    };

    loadSession();

    return () => {
      isMounted = false;
    };
  }, [sessionId]);

  /* ==========================================
     RESTORE INTERVIEW AND ANSWERS
  ========================================== */

  const interview =
    result?.interview ||
    (savedSession
      ? {
          message: "Interview session restored",
          candidate_id: savedSession.candidate_id,
          resume_id: 0,
          difficulty: savedSession.difficulty as
            | "easy"
            | "medium"
            | "hard",
          question_type: savedSession.interview_type as
            | "technical"
            | "behavioral"
            | "mixed",
          total_questions: savedSession.questions?.length || 0,
          questions: savedSession.questions || [],
        }
      : undefined);

  const answers =
    result?.answers ||
    (savedSession?.answers
      ? Object.fromEntries(
          savedSession.answers.map((item) => [
            item.question_number - 1,
            item.answer,
          ])
        )
      : {});

  const totalQuestions = interview?.questions.length || 0;

  const answeredQuestions = interview
    ? interview.questions.filter(
        (_, index) => (answers[index] || "").trim().length > 0
      ).length
    : 0;

  const unansweredQuestions = totalQuestions - answeredQuestions;

  /* ==========================================
     TECHNICAL ANSWER EVALUATION
  ========================================== */

  const runEvaluation = async () => {
    if (!interview || !sessionId) {
      setEvaluationError(
        "Interview session not found. Please try again."
      );
      return;
    }

    setIsEvaluating(true);
    setEvaluationError("");

    try {
      const payload = {
        session_id: sessionId,
        questions: interview.questions.map((question, index) => ({
          question_number: question.question_number ?? index + 1,
          question: question.question,
          category: question.category,
          skill: question.skill || question.category || "General",
          difficulty: (
            question.difficulty ||
            interview.difficulty ||
            "medium"
          ).toLowerCase() as "easy" | "medium" | "hard",
          expected_answer_points:
            question.expected_answer_points?.length
              ? question.expected_answer_points
              : [
                  "Provide a correct and relevant explanation of the concept.",
                ],
          answer: (answers[index] || "").trim(),
        })),
      };

      const response = await evaluateInterviewAnswers(payload);

      setEvaluation(response);
    } catch (error: any) {
      console.error("Interview evaluation error:", error);

      const detail = error?.response?.data?.detail;

      let errorMessage =
        "Unable to evaluate your answers. Please try again.";

      if (typeof detail === "string") {
        errorMessage = detail;
      } else if (Array.isArray(detail)) {
        errorMessage = detail
          .map((item: any) => item.msg || JSON.stringify(item))
          .join("; ");
      } else if (detail) {
        errorMessage = JSON.stringify(detail);
      } else if (error?.message) {
        errorMessage = error.message;
      }

      setEvaluationError(errorMessage);
    } finally {
      setIsEvaluating(false);
    }
  };

  /* ==========================================
     COMMUNICATION ANALYSIS
  ========================================== */

  const runCommunicationAnalysis = async () => {
    if (!sessionId || isAnalyzingCommunication) return;

    if (hasStartedCommunicationAnalysis.current) return;

    hasStartedCommunicationAnalysis.current = true;

    setIsAnalyzingCommunication(true);
    setCommunicationError("");

    try {
      const response =
        await analyzeInterviewCommunication(sessionId);

      setCommunicationAnalysis(response);
    } catch (error: any) {
      console.error("Communication analysis error:", error);

      const detail = error?.response?.data?.detail;

      setCommunicationError(
        typeof detail === "string"
          ? detail
          : "Communication analysis could not be completed."
      );

      hasStartedCommunicationAnalysis.current = false;
    } finally {
      setIsAnalyzingCommunication(false);
    }
  };

  /* ==========================================
     VIDEO + AUDIO ANALYSIS
  ========================================== */

  const runVideoAnalysis = async () => {
    if (!sessionId || isAnalyzingVideo) return;

    if (hasStartedVideoAnalysis.current) return;

    hasStartedVideoAnalysis.current = true;

    setIsAnalyzingVideo(true);
    setVideoAnalysisError("");

    try {
      const response = await analyzeInterviewVideo(sessionId);

      const analysisResponse = response as typeof response & {
        video_analysis: VideoAnalysisExtended;
        audio_analysis?: AudioAnalysisResponse;
      };

      setVideoAnalysis(analysisResponse.video_analysis);

      setAudioAnalysis(
        analysisResponse.audio_analysis ?? null
      );

    
    } catch (error: any) {
      console.error("Video/audio analysis error:", error);

      const detail = error?.response?.data?.detail;

      setVideoAnalysisError(
        typeof detail === "string"
          ? detail
          : error?.message ||
              "Video analysis could not be completed."
      );

      hasStartedVideoAnalysis.current = false;
    } finally {
      setIsAnalyzingVideo(false);
    }
  };

  /* ==========================================
     AUTOMATIC TECHNICAL EVALUATION
  ========================================== */

  useEffect(() => {
    if (isLoadingSession || !savedSession || !interview || !sessionId) {
      return;
    }

    if (savedSession.status !== "completed") return;

    if (savedSession.evaluation) {
      setEvaluation(savedSession.evaluation);
      return;
    }

    if (hasStartedEvaluation.current) return;

    hasStartedEvaluation.current = true;

    runEvaluation();
  }, [isLoadingSession, savedSession, interview, sessionId]);

  /* ==========================================
     AUTOMATIC COMMUNICATION ANALYSIS
  ========================================== */

  useEffect(() => {
    if (isLoadingSession || !savedSession || !sessionId) return;

    if (savedSession.status !== "completed") return;

    const savedEvaluation = savedSession.evaluation as
      | (InterviewEvaluationResponse & {
          communication_analysis?: CommunicationAnalysisResponse;
        })
      | null;

    if (savedEvaluation?.communication_analysis) {
      setCommunicationAnalysis(
        savedEvaluation.communication_analysis
      );
      return;
    }

    const hasSpokenTranscript = savedSession.answers?.some(
      (item) =>
        typeof item.spoken_transcript === "string" &&
        item.spoken_transcript.trim().length > 0
    );

    if (!hasSpokenTranscript) return;

    if (hasStartedCommunicationAnalysis.current) return;

    runCommunicationAnalysis();
  }, [isLoadingSession, savedSession, sessionId]);

  /* ==========================================
     AUTOMATIC VIDEO + AUDIO ANALYSIS
  ========================================== */

  useEffect(() => {
    if (isLoadingSession || !savedSession || !sessionId) return;

    if (savedSession.status !== "completed") return;

    const savedEvaluation = savedSession.evaluation as
      | (InterviewEvaluationResponse & {
          video_analysis?: VideoAnalysisExtended;
          audio_analysis?: AudioAnalysisResponse;
        })
      | null;

    if (
      savedEvaluation?.video_analysis ||
      savedEvaluation?.audio_analysis
    ) {
      if (savedEvaluation.video_analysis) {
        setVideoAnalysis(savedEvaluation.video_analysis);
      }

      if (savedEvaluation.audio_analysis) {
        setAudioAnalysis(savedEvaluation.audio_analysis);
      }

      return;
    }

    if (hasStartedVideoAnalysis.current) return;

    runVideoAnalysis();
  }, [isLoadingSession, savedSession, sessionId]);

  /* ==========================================
     SCORE HELPERS
  ========================================== */

  const getScoreColor = (score: number) => {
    if (score >= 75) return "text-teal-700";
    if (score >= 60) return "text-yellow-600";
    return "text-orange-600";
  };

  const getScoreBarColor = (score: number) => {
    if (score >= 75) return "bg-teal-600";
    if (score >= 60) return "bg-yellow-500";
    return "bg-orange-500";
  };

  const renderScoreBar = (score: number) => (
    <div className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden">
      <div
        className={`h-full rounded-full ${getScoreBarColor(score)}`}
        style={{
          width: `${Math.min(Math.max(score, 0), 100)}%`,
        }}
      />
    </div>
  );

  /* ==========================================
     LOADING SCREEN
  ========================================== */

  if (isLoadingSession) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#F8FAFC]">
        <div className="text-center">
          <Loader2
            size={35}
            className="animate-spin text-[#0F766E] mx-auto mb-3"
          />

          <p className="text-slate-600 font-medium">
            Loading your interview result...
          </p>
        </div>
      </div>
    );
  }

  /* ==========================================
     NO RESULT SCREEN
  ========================================== */

  if (!interview?.questions?.length) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center p-6">
        <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-8 max-w-md w-full text-center">
          <ClipboardCheck className="w-14 h-14 text-teal-600 mx-auto mb-4" />

          <h1 className="text-2xl font-bold text-slate-800 mb-2">
            No Interview Result Found
          </h1>

          <p className="text-slate-500 mb-6">
            Please start an interview first to view your result.
          </p>

          <button
            onClick={() => navigate("/candidate/interview")}
            className="bg-teal-700 hover:bg-teal-800 text-white px-6 py-3 rounded-xl font-semibold"
          >
            Start Interview
          </button>
        </div>
      </div>
    );
  }

  const currentInterview = interview;

  /* ==========================================
     MAIN UI
  ========================================== */

  return (
    <div className="min-h-screen bg-slate-50">
      {/* HEADER */}

      <header className="bg-white border-b border-slate-200">
        <div className="max-w-6xl mx-auto px-6 py-5 flex items-center justify-between">
          <Link
            to={
              fromHistory
                ? "/candidate/interview/history"
                : "/candidate/dashboard"
            }
            className="flex items-center gap-2 text-slate-600 hover:text-teal-700"
          >
            <ArrowLeft size={18} />

            <span className="font-medium">
              {fromHistory ? "Interview History" : "Dashboard"}
            </span>
          </Link>

          <div className="flex items-center gap-2">
            <BrainCircuit className="text-teal-700" size={25} />

            <span className="text-xl font-bold text-[#172554]">
              SmartHire AI
            </span>
          </div>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-6 py-10">
        {/* PAGE HEADING */}

        <div className="text-center mb-10">
          <div className="w-20 h-20 bg-teal-100 rounded-full flex items-center justify-center mx-auto mb-5">
            <CheckCircle2 className="w-11 h-11 text-teal-700" />
          </div>

          <p className="text-sm font-semibold text-teal-700 uppercase tracking-wider mb-2">
            Interview Completed
          </p>

          <h1 className="text-3xl md:text-4xl font-bold text-[#172554] mb-3">
            Great Job!
          </h1>

          <p className="text-slate-500 max-w-xl mx-auto">
            Your AI mock interview has been completed. Review your answers
            and AI-powered performance evaluation below.
          </p>
        </div>

        {/* INTERVIEW STATISTICS */}

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-5 mb-8">
          <div className="bg-white border border-slate-200 rounded-2xl p-6">
            <p className="text-sm text-slate-500 mb-2">Total Questions</p>
            <p className="text-3xl font-bold text-[#172554]">
              {totalQuestions}
            </p>
          </div>

          <div className="bg-white border border-slate-200 rounded-2xl p-6">
            <p className="text-sm text-slate-500 mb-2">Answered</p>
            <p className="text-3xl font-bold text-teal-700">
              {answeredQuestions}
            </p>
          </div>

          <div className="bg-white border border-slate-200 rounded-2xl p-6">
            <p className="text-sm text-slate-500 mb-2">Unanswered</p>
            <p className="text-3xl font-bold text-orange-600">
              {unansweredQuestions}
            </p>
          </div>
        </div>

        {/* INTERVIEW SUMMARY */}

        <div className="bg-white border border-slate-200 rounded-2xl p-6 mb-8">
          <h2 className="text-lg font-bold text-[#172554] mb-5">
            Interview Summary
          </h2>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-5">
            <div>
              <p className="text-sm text-slate-500 mb-1">Difficulty</p>
              <p className="font-semibold text-slate-800 capitalize">
                {currentInterview.difficulty}
              </p>
            </div>

            <div>
              <p className="text-sm text-slate-500 mb-1">Question Type</p>
              <p className="font-semibold text-slate-800 capitalize">
                {currentInterview.question_type}
              </p>
            </div>

            <div>
              <p className="text-sm text-slate-500 mb-1">Completion</p>
              <p className="font-semibold text-slate-800">
                {totalQuestions > 0
                  ? Math.round(
                      (answeredQuestions / totalQuestions) * 100
                    )
                  : 0}
                %
              </p>
            </div>
          </div>

          <div className="mt-5">
            <div className="h-2.5 bg-slate-100 rounded-full overflow-hidden">
              <div
                className="h-full bg-teal-600 rounded-full"
                style={{
                  width: `${
                    totalQuestions > 0
                      ? (answeredQuestions / totalQuestions) * 100
                      : 0
                  }%`,
                }}
              />
            </div>
          </div>
        </div>

        {/* EVALUATION LOADING */}

        {isEvaluating && (
          <div className="bg-white border border-teal-200 rounded-2xl p-8 mb-8 text-center">
            <Loader2 className="w-10 h-10 text-teal-700 animate-spin mx-auto mb-4" />

            <h2 className="text-xl font-bold text-[#172554] mb-2">
              AI is Evaluating Your Answers
            </h2>

            <p className="text-sm text-slate-500">
              Please wait while SmartHire AI analyzes your responses.
            </p>
          </div>
        )}

        {/* EVALUATION ERROR */}

        {evaluationError && !isEvaluating && (
          <div className="bg-red-50 border border-red-200 rounded-2xl p-6 mb-8">
            <div className="flex items-start gap-3">
              <AlertCircle className="text-red-600 shrink-0 mt-1" />

              <div className="flex-1">
                <h2 className="font-bold text-red-800 mb-1">
                  Evaluation Failed
                </h2>

                <p className="text-sm text-red-700 mb-4">
                  {evaluationError}
                </p>

                <button
                  onClick={() => {
                    hasStartedEvaluation.current = false;
                    runEvaluation();
                  }}
                  disabled={isEvaluating}
                  className="flex items-center gap-2 bg-red-600 hover:bg-red-700 disabled:opacity-50 text-white px-5 py-2.5 rounded-lg font-semibold text-sm"
                >
                  <RotateCcw size={16} />
                  Retry Evaluation
                </button>
              </div>
            </div>
          </div>
        )}

        {/* ==========================================
            AI PERFORMANCE EVALUATION
        ========================================== */}

        {evaluation && (
          <div className="space-y-8 mb-10">
            {/* OVERALL SCORE */}

            <div className="bg-white border border-slate-200 rounded-2xl p-7">
              <div className="flex items-center gap-2 mb-6">
                <Sparkles className="text-teal-700" size={23} />

                <h2 className="text-xl font-bold text-[#172554]">
                  AI Performance Evaluation
                </h2>
              </div>

              <div className="flex flex-col sm:flex-row items-center gap-8">
                <div className="w-36 h-36 rounded-full border-8 border-teal-100 flex flex-col items-center justify-center shrink-0">
                  <span className="text-4xl font-bold text-teal-700">
                    {Math.round(evaluation.overall_score)}
                  </span>

                  <span className="text-xs text-slate-500">
                    out of 100
                  </span>
                </div>

                <div className="flex-1 text-center sm:text-left">
                  <p className="text-sm text-slate-500 mb-2">
                    Overall Performance Rating
                  </p>

                  <h3 className="text-2xl font-bold text-[#172554] mb-3">
                    {evaluation.rating}
                  </h3>

                  <p className="text-sm text-slate-600">
                    Your answers have been evaluated based on technical
                    relevance, communication and professionalism.
                  </p>
                </div>
              </div>
            </div>

            {/* CATEGORY SCORES */}

            <div className="bg-white border border-slate-200 rounded-2xl p-6">
              <h2 className="text-lg font-bold text-[#172554] mb-6">
                Category-wise Performance
              </h2>

              <div className="space-y-6">
                {[
                  {
                    label: "Communication",
                    score: evaluation.category_scores.communication,
                  },
                  {
                    label: "Technical Relevance",
                    score: evaluation.category_scores.technical_relevance,
                  },
                  {
                    label: "Professionalism",
                    score: evaluation.category_scores.professionalism,
                  },
                ].map((item) => (
                  <div key={item.label}>
                    <div className="flex justify-between items-center mb-2">
                      <span className="font-medium text-slate-700">
                        {item.label}
                      </span>

                      <span className={`font-bold ${getScoreColor(item.score)}`}>
                        {item.score}/100
                      </span>
                    </div>

                    {renderScoreBar(item.score)}
                  </div>
                ))}
              </div>

              <div className="mt-6 bg-slate-50 rounded-xl p-4">
                <p className="text-sm text-slate-600">
                  <strong>Confidence:</strong>{" "}
                  {evaluation.category_scores.confidence === null
                    ? "Not evaluated"
                    : `${evaluation.category_scores.confidence}/100`}
                </p>
              </div>
            </div>

            {/* SKILL ASSESSMENT */}

            <div className="bg-white border border-slate-200 rounded-2xl p-6">
              <div className="flex items-center gap-2 mb-2">
                <BrainCircuit className="text-teal-700" size={22} />

                <h2 className="text-lg font-bold text-[#172554]">
                  Skill Assessment
                </h2>
              </div>

              <p className="text-sm text-slate-500 mb-6">
                Your performance across individual skills evaluated during
                this interview.
              </p>

              {evaluation.skill_wise_scores &&
              Object.keys(evaluation.skill_wise_scores).length > 0 ? (
                <div className="space-y-6">
                  {Object.entries(evaluation.skill_wise_scores).map(
                    ([skill, details]) => (
                      <div
                        key={skill}
                        className="border border-slate-100 rounded-xl p-5"
                      >
                        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mb-4">
                          <div>
                            <h3 className="font-bold text-slate-800">
                              {skill}
                            </h3>

                            <p className="text-xs text-slate-500 mt-1">
                              {details.total_questions} question(s) evaluated
                            </p>
                          </div>

                          <div className="text-left sm:text-right">
                            <p className={`text-2xl font-bold ${getScoreColor(details.score)}`}>
                              {details.score}/100
                            </p>

                            <span className={`text-xs font-semibold ${getScoreColor(details.score)}`}>
                              {details.rating}
                            </span>
                          </div>
                        </div>

                        {renderScoreBar(details.score)}
                      </div>
                    )
                  )}
                </div>
              ) : (
                <div className="bg-slate-50 rounded-xl p-5 text-center">
                  <p className="text-sm text-slate-600">
                    Skill-wise assessment is not available for this interview.
                  </p>
                </div>
              )}
            </div>

            {/* OVERALL STRENGTHS */}

            <div className="bg-white border border-slate-200 rounded-2xl p-6">
              <div className="flex items-center gap-2 mb-4">
                <CheckCircle2 className="text-teal-700" size={21} />

                <h2 className="text-lg font-bold text-[#172554]">
                  Overall Strengths
                </h2>
              </div>

              <ul className="space-y-3">
                {evaluation.overall_strengths.map((item, index) => (
                  <li
                    key={index}
                    className="flex gap-3 text-sm text-slate-700"
                  >
                    <CheckCircle2
                      size={17}
                      className="text-teal-600 shrink-0 mt-0.5"
                    />
                    {item}
                  </li>
                ))}
              </ul>
            </div>

            {/* AREAS TO IMPROVE */}

            <div className="bg-white border border-slate-200 rounded-2xl p-6">
              <div className="flex items-center gap-2 mb-4">
                <TrendingUp className="text-orange-600" size={21} />

                <h2 className="text-lg font-bold text-[#172554]">
                  Areas to Improve
                </h2>
              </div>

              <ul className="space-y-3">
                {evaluation.areas_to_improve.map((item, index) => (
                  <li
                    key={index}
                    className="flex gap-3 text-sm text-slate-700"
                  >
                    <Circle
                      size={16}
                      className="text-orange-500 shrink-0 mt-0.5"
                    />
                    {item}
                  </li>
                ))}
              </ul>
            </div>

            {/* RECOMMENDATIONS */}

            <div className="bg-teal-50 border border-teal-100 rounded-2xl p-6">
              <div className="flex items-center gap-2 mb-4">
                <Lightbulb className="text-teal-700" size={22} />

                <h2 className="text-lg font-bold text-[#172554]">
                  AI Recommendations
                </h2>
              </div>

              <ul className="space-y-3">
                {evaluation.recommendations.map((item, index) => (
                  <li
                    key={index}
                    className="flex gap-3 text-sm text-slate-700"
                  >
                    <span className="font-bold text-teal-700">
                      {index + 1}.
                    </span>
                    {item}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}

        {/* ==========================================
            SPOKEN COMMUNICATION ANALYSIS
        ========================================== */}

        <div className="bg-white border border-slate-200 rounded-2xl p-6 mb-8">
          <div className="flex items-center gap-2 mb-2">
            <Sparkles className="text-teal-700" size={23} />

            <h2 className="text-xl font-bold text-[#172554]">
              Spoken Communication Analysis
            </h2>
          </div>

          <p className="text-sm text-slate-500 mb-6">
            Analysis of recorded spoken responses, including filler words,
            vocabulary usage, grammar and clarity.
          </p>

          {isAnalyzingCommunication && (
            <div className="py-10 text-center">
              <Loader2 className="w-9 h-9 text-teal-700 animate-spin mx-auto mb-3" />

              <p className="font-semibold text-slate-700">
                Analyzing your spoken responses...
              </p>
            </div>
          )}

          {!isAnalyzingCommunication && communicationError && (
            <div className="bg-orange-50 border border-orange-200 rounded-xl p-4">
              <p className="font-semibold text-orange-800">
                Communication analysis unavailable
              </p>

              <p className="text-sm text-orange-700 mt-1">
                {communicationError}
              </p>

              <button
                onClick={() => {
                  hasStartedCommunicationAnalysis.current = false;
                  runCommunicationAnalysis();
                }}
                className="mt-3 text-sm font-semibold text-orange-800 underline"
              >
                Retry Analysis
              </button>
            </div>
          )}

          {!isAnalyzingCommunication &&
            !communicationAnalysis &&
            !communicationError && (
              <div className="bg-slate-50 rounded-xl p-5 text-center">
                <p className="text-sm text-slate-600">
                  No spoken response is available for this interview.
                  Communication analysis requires recorded speech transcripts.
                </p>
              </div>
            )}

          {communicationAnalysis && (
            <div className="space-y-6">
              {/* COMMUNICATION STATISTICS */}

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="bg-teal-50 rounded-xl p-5">
                  <p className="text-sm text-teal-800 mb-2">
                    Preliminary Communication Score
                  </p>

                  <p className="text-3xl font-bold text-teal-700">
                    {Math.round(communicationAnalysis.communication_score ?? 0)}/100
                  </p>
                </div>

                <div className="bg-slate-50 rounded-xl p-5">
                  <p className="text-sm text-slate-500 mb-2">Total Words</p>

                  <p className="text-3xl font-bold text-[#172554]">
                    {communicationAnalysis.total_words}
                  </p>
                </div>

                <div className="bg-slate-50 rounded-xl p-5">
                  <p className="text-sm text-slate-500 mb-2">Filler Words</p>

                  <p className="text-3xl font-bold text-orange-600">
                    {communicationAnalysis.filler_count}
                  </p>
                </div>

                <div className="bg-slate-50 rounded-xl p-5">
                  <p className="text-sm text-slate-500 mb-2">
                    Vocabulary Variety
                  </p>

                  <p className="text-3xl font-bold text-[#172554]">
                    {Math.round(communicationAnalysis.vocabulary_variety)}%
                  </p>
                </div>
              </div>

              {/* FILLER WORD ANALYSIS */}

              <div className="border border-slate-100 rounded-xl p-5">
                <h3 className="font-bold text-[#172554] mb-3">
                  Filler Word Analysis
                </h3>

                <div className="flex justify-between text-sm mb-2">
                  <span className="text-slate-600">
                    Filler word percentage
                  </span>

                  <span className="font-bold text-orange-600">
                    {Number(
                      communicationAnalysis.filler_percentage ?? 0
                    ).toFixed(2)}%
                  </span>
                </div>

                <div className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-orange-500 rounded-full"
                    style={{
                      width: `${Math.min(
                        Math.max(
                          Number(
                            communicationAnalysis.filler_percentage ?? 0
                          ),
                          0
                        ),
                        100
                      )}%`,
                    }}
                  />
                </div>

                {Object.entries(
                  communicationAnalysis.filler_words ?? {}
                ).length > 0 ? (
                  <div className="flex flex-wrap gap-2 mt-4">
                    {Object.entries(
                      communicationAnalysis.filler_words ?? {}
                    ).map(([word, count]) => (
                      <span
                        key={word}
                        className="bg-orange-50 text-orange-700 px-3 py-2 rounded-lg text-sm font-medium"
                      >
                        {word}: {count}
                      </span>
                    ))}
                  </div>
                ) : (
                  <p className="text-sm text-slate-500 mt-3">
                    No filler words detected.
                  </p>
                )}
              </div>

              {/* COMMUNICATION STRENGTHS */}

              <div>
                <h3 className="font-bold text-teal-700 mb-3">
                  Communication Strengths
                </h3>

                <ul className="space-y-2">
                  {(communicationAnalysis.strengths ?? []).length > 0 ? (
                    communicationAnalysis.strengths.map((item, index) => (
                      <li
                        key={index}
                        className="flex gap-2 text-sm text-slate-700"
                      >
                        <CheckCircle2
                          size={17}
                          className="text-teal-600 shrink-0 mt-0.5"
                        />
                        {item}
                      </li>
                    ))
                  ) : (
                    <li className="text-sm text-slate-500">
                      No communication strengths available.
                    </li>
                  )}
                </ul>
              </div>

              {/* SUGGESTIONS */}

              <div>
                <h3 className="font-bold text-orange-600 mb-3">
                  Suggestions for Improvement
                </h3>

                <ul className="space-y-2">
                  {(communicationAnalysis.suggestions ?? []).map(
                    (item, index) => (
                      <li
                        key={index}
                        className="flex gap-2 text-sm text-slate-700"
                      >
                        <Lightbulb
                          size={17}
                          className="text-orange-500 shrink-0 mt-0.5"
                        />
                        {item}
                      </li>
                    )
                  )}
                </ul>
              </div>

              {/* GRAMMAR FEEDBACK */}

              <div className="bg-blue-50 rounded-xl p-5">
                <h3 className="font-bold text-blue-900 mb-2">
                  Grammar Feedback
                </h3>

                <p className="text-sm text-blue-800">
                  {communicationAnalysis.grammar_feedback}
                </p>
              </div>

              {/* CLARITY FEEDBACK */}

              <div className="bg-slate-50 rounded-xl p-5">
                <h3 className="font-bold text-[#172554] mb-2">
                  Clarity Feedback
                </h3>

                <p className="text-sm text-slate-700">
                  {communicationAnalysis.clarity_feedback}
                </p>
              </div>

              {/* IMPROVED EXPRESSIONS */}

              {communicationAnalysis.improved_expressions?.length > 0 && (
                <div className="border border-teal-100 rounded-xl p-5">
                  <h3 className="font-bold text-teal-800 mb-3">
                    Suggested Better Expressions
                  </h3>

                  <ul className="space-y-3">
                    {communicationAnalysis.improved_expressions.map(
                      (item, index) => (
                        <li key={index} className="text-sm text-slate-700">
                          <span className="font-semibold text-teal-700">
                            {index + 1}.
                          </span>{" "}
                          {item}
                        </li>
                      )
                    )}
                  </ul>
                </div>
              )}

              {/* OVERALL FEEDBACK */}

              <div className="bg-teal-50 border border-teal-100 rounded-xl p-5">
                <h3 className="font-bold text-teal-900 mb-2">
                  Overall Communication Feedback
                </h3>

                <p className="text-sm text-teal-900">
                  {communicationAnalysis.overall_feedback}
                </p>
              </div>

              {communicationAnalysis.note && (
                <p className="text-xs text-slate-500 bg-slate-50 p-3 rounded-lg">
                  Note: {communicationAnalysis.note}
                </p>
              )}

              <p className="text-xs text-slate-400">
                This is a preliminary transcript-based analysis. Speech
                recognition errors may affect the results. It does not
                independently measure pronunciation, eye contact, emotions
                or psychological confidence.
              </p>
            </div>
          )}
        </div>

        {/* ==========================================
            VIDEO ANALYSIS
        ========================================== */}

        <div className="bg-white border border-slate-200 rounded-2xl p-6 mb-8">
          <div className="flex items-center gap-2 mb-2">
            <BrainCircuit className="text-teal-700" size={23} />

            <h2 className="text-xl font-bold text-[#172554]">
              Interview Video Analysis
            </h2>
          </div>

          <p className="text-sm text-slate-500 mb-6">
            Analysis of face visibility, approximate head-position movement
            and visual indicators from your recorded interview.
          </p>

          {isAnalyzingVideo && (
            <div className="py-10 text-center">
              <Loader2 className="w-9 h-9 text-teal-700 animate-spin mx-auto mb-3" />

              <p className="font-semibold text-slate-700">
                Analyzing your interview video and audio...
              </p>

              <p className="text-sm text-slate-500 mt-1">
                Please wait while the system processes the recording.
              </p>
            </div>
          )}

          {!isAnalyzingVideo && videoAnalysisError && (
            <div className="bg-orange-50 border border-orange-200 rounded-xl p-4">
              <div className="flex items-start gap-2">
                <AlertCircle
                  className="text-orange-600 shrink-0 mt-0.5"
                  size={18}
                />

                <div>
                  <p className="font-semibold text-orange-800">
                    Video analysis unavailable
                  </p>

                  <p className="text-sm text-orange-700 mt-1">
                    {videoAnalysisError}
                  </p>

                  <button
                    onClick={() => {
                      hasStartedVideoAnalysis.current = false;
                      runVideoAnalysis();
                    }}
                    className="mt-3 text-sm font-semibold text-orange-800 underline"
                  >
                    Retry Video Analysis
                  </button>
                </div>
              </div>
            </div>
          )}

          {!isAnalyzingVideo &&
            !videoAnalysis &&
            !videoAnalysisError && (
              <div className="bg-slate-50 rounded-xl p-5 text-center">
                <p className="text-sm text-slate-600">
                  Video analysis is not available for this interview.
                  A recorded interview video is required.
                </p>
              </div>
            )}

          {videoAnalysis && (
            <div className="space-y-6">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                {/* FACE VISIBILITY */}

                <div className="bg-teal-50 rounded-xl p-5">
                  <p className="text-sm text-teal-800 mb-2">
                    Face Visibility
                  </p>

                  <p className="text-3xl font-bold text-teal-700">
                    {Number(
                      videoAnalysis.face_visibility_percentage
                    ).toFixed(2)}%
                  </p>

                  <p className="text-xs text-teal-800 mt-2">
                    Face detected in{" "}
                    {videoAnalysis.detected_frames ??
                      (videoAnalysis as any).face_detected_frames ??
                      0}{" "}
                    of {videoAnalysis.sampled_frames} sampled frames.
                  </p>
                </div>

                {/* FACE POSITION STABILITY */}

                <div className="bg-blue-50 rounded-xl p-5">
                  <p className="text-sm text-blue-800 mb-2">
                    Face Position Stability
                  </p>

                  <p className="text-3xl font-bold text-blue-700">
                    {Number(
                      videoAnalysis.face_position_stability_score
                    ).toFixed(2)}%
                  </p>

                  <p className="text-xs text-blue-800 mt-2">
                    Approximate consistency of face position across sampled
                    frames.
                  </p>
                </div>

                {/* VIDEO DURATION */}

                <div className="bg-slate-50 rounded-xl p-5">
                  <p className="text-sm text-slate-500 mb-2">
                    Video Duration
                  </p>

                  <p className="text-2xl font-bold text-[#172554]">
                    {Math.floor(videoAnalysis.duration_seconds / 60)} min{" "}
                    {Math.round(videoAnalysis.duration_seconds % 60)} sec
                  </p>
                </div>

                {/* FRAMES ANALYZED */}

                <div className="bg-slate-50 rounded-xl p-5">
                  <p className="text-sm text-slate-500 mb-2">
                    Frames Analyzed
                  </p>

                  <p className="text-2xl font-bold text-[#172554]">
                    {videoAnalysis.sampled_frames}
                  </p>

                  <p className="text-xs text-slate-500 mt-2">
                    Total decoded frames:{" "}
                    {videoAnalysis.total_decoded_frames}
                  </p>
                </div>
              </div>

              {/* FACE DETECTION COVERAGE */}

              <div className="border border-slate-100 rounded-xl p-5">
                <div className="flex justify-between items-center mb-2">
                  <h3 className="font-bold text-[#172554]">
                    Face Detection Coverage
                  </h3>

                  <span className="font-bold text-teal-700">
                    {Number(
                      videoAnalysis.face_visibility_percentage
                    ).toFixed(2)}%
                  </span>
                </div>

                <div className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-teal-600 rounded-full"
                    style={{
                      width: `${Math.min(
                        Math.max(
                          Number(
                            videoAnalysis.face_visibility_percentage
                          ),
                          0
                        ),
                        100
                      )}%`,
                    }}
                  />
                </div>
              </div>

              {/* VISUAL INDICATORS */}

              {videoAnalysis.visual_indicators && (
                <div className="border border-slate-100 rounded-xl p-5">
                  <h3 className="font-bold text-[#172554] mb-3">
                    Additional Visual Indicators
                  </h3>

                  <p className="text-sm text-slate-600 mb-3">
                    Facial landmark and blendshape measurements from sampled
                    frames, where available.
                  </p>

                  <p className="text-sm text-slate-700">
                    Facial samples analyzed:{" "}
                    <strong>
                      {videoAnalysis.visual_indicators
                        .facial_samples_analyzed ?? "—"}
                    </strong>
                  </p>
                </div>
              )}

              {/* LIMITATIONS */}

              <div className="bg-amber-50 border border-amber-100 rounded-xl p-5">
                <h3 className="font-bold text-amber-900 mb-3">
                  Analysis Notes & Limitations
                </h3>

                <ul className="space-y-2">
                  {(videoAnalysis.limitations ?? []).map((item, index) => (
                    <li
                      key={index}
                      className="flex gap-2 text-sm text-amber-900"
                    >
                      <AlertCircle size={16} className="shrink-0 mt-0.5" />
                      {item}
                    </li>
                  ))}
                </ul>
              </div>

              <p className="text-xs text-slate-400">
                This analysis uses sampled video frames to estimate face
                visibility and face-position stability. Visual indicators do
                not establish attention, emotions or psychological confidence.
              </p>
            </div>
          )}
        </div>

        {/* ==========================================
            AUDIO ANALYSIS
        ========================================== */}

        <div className="bg-white border border-slate-200 rounded-2xl p-6 mb-8">
          <div className="flex items-center gap-2 mb-2">
            <Sparkles className="text-teal-700" size={23} />

            <h2 className="text-xl font-bold text-[#172554]">
              Interview Audio Analysis
            </h2>
          </div>

          <p className="text-sm text-slate-500 mb-6">
            Analysis of audio duration, estimated speech activity, detected
            silence and pauses in your recorded interview.
          </p>

          {/* AUDIO NOT AVAILABLE */}

          {!audioAnalysis && (
            <div className="bg-slate-50 rounded-xl p-5 text-center">
              <p className="text-sm text-slate-600">
                Audio analysis is not available yet. Run interview video
                analysis to process the recording's audio.
              </p>
            </div>
          )}

          {/* AUDIO ERROR */}

          {audioAnalysis && audioAnalysis.status !== "success" && (
            <div className="bg-orange-50 border border-orange-200 rounded-xl p-4">
              <div className="flex items-start gap-2">
                <AlertCircle
                  className="text-orange-600 shrink-0"
                  size={18}
                />

                <div>
                  <p className="font-semibold text-orange-800">
                    Audio analysis unavailable
                  </p>

                  <p className="text-sm text-orange-700 mt-1">
                    {audioAnalysis.message ||
                      "Audio could not be analyzed for this interview."}
                  </p>
                </div>
              </div>
            </div>
          )}

          {/* AUDIO SUCCESS */}

          {audioAnalysis?.status === "success" && (
            <div className="space-y-6">
              {/* AUDIO METRICS */}

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                <div className="bg-teal-50 rounded-xl p-5">
                  <p className="text-sm text-teal-800 mb-2">
                    Audio Duration
                  </p>

                  <p className="text-3xl font-bold text-teal-700">
                    {audioAnalysis.audio_duration_seconds?.toFixed(2) ?? "—"}s
                  </p>
                </div>

                <div className="bg-blue-50 rounded-xl p-5">
                  <p className="text-sm text-blue-800 mb-2">
                    Estimated Speech Duration
                  </p>

                  <p className="text-3xl font-bold text-blue-700">
                    {audioAnalysis.speech_duration_seconds?.toFixed(2) ?? "—"}s
                  </p>
                </div>

                <div className="bg-orange-50 rounded-xl p-5">
                  <p className="text-sm text-orange-800 mb-2">
                    Detected Silence
                  </p>

                  <p className="text-3xl font-bold text-orange-700">
                    {audioAnalysis.silence_percentage?.toFixed(2) ?? "—"}%
                  </p>
                </div>

                <div className="bg-slate-50 rounded-xl p-5">
                  <p className="text-sm text-slate-500 mb-2">
                    Total Internal Pauses
                  </p>

                  <p className="text-3xl font-bold text-[#172554]">
                    {audioAnalysis.total_internal_pauses ?? "—"}
                  </p>
                </div>

                <div className="bg-slate-50 rounded-xl p-5">
                  <p className="text-sm text-slate-500 mb-2">
                    Long Pauses Detected
                  </p>

                  <p className="text-3xl font-bold text-[#172554]">
                    {audioAnalysis.long_pause_count ?? "—"}
                  </p>
                </div>

                <div className="bg-slate-50 rounded-xl p-5">
                  <p className="text-sm text-slate-500 mb-2">
                    Average Internal Pause
                  </p>

                  <p className="text-3xl font-bold text-[#172554]">
                    {audioAnalysis.average_internal_pause_seconds?.toFixed(2) ?? "—"}s
                  </p>
                </div>
              </div>

              {/* SPEECH AND SILENCE DISTRIBUTION */}

              <div className="border border-slate-100 rounded-xl p-5">
                <h3 className="font-bold text-[#172554] mb-4">
                  Speech and Silence Distribution
                </h3>

                <div className="flex justify-between text-sm mb-2">
                  <span className="text-teal-700 font-medium">
                    Estimated Speech
                  </span>

                  <span className="font-bold text-teal-700">
                    {(
                      100 - (audioAnalysis.silence_percentage ?? 0)
                    ).toFixed(2)}%
                  </span>
                </div>

                <div className="w-full h-3 bg-slate-100 rounded-full overflow-hidden flex">
                  <div
                    className="h-full bg-teal-600"
                    style={{
                      width: `${Math.min(
                        Math.max(
                          100 - (audioAnalysis.silence_percentage ?? 0),
                          0
                        ),
                        100
                      )}%`,
                    }}
                  />

                  <div
                    className="h-full bg-orange-400"
                    style={{
                      width: `${Math.min(
                        Math.max(
                          audioAnalysis.silence_percentage ?? 0,
                          0
                        ),
                        100
                      )}%`,
                    }}
                  />
                </div>

                <div className="flex flex-wrap gap-5 mt-3 text-xs">
                  <span className="flex items-center gap-2 text-slate-600">
                    <span className="w-2.5 h-2.5 bg-teal-600 rounded-full" />
                    Estimated Speech
                  </span>

                  <span className="flex items-center gap-2 text-slate-600">
                    <span className="w-2.5 h-2.5 bg-orange-400 rounded-full" />
                    Detected Silence
                  </span>
                </div>
              </div>

              {/* SPEAKING RATE */}

              <div className="bg-slate-50 rounded-xl p-5">
                <h3 className="font-bold text-[#172554] mb-2">
                  Speaking Rate
                </h3>

                {audioAnalysis.speaking_rate_wpm != null ? (
                  <p className="text-2xl font-bold text-teal-700">
                    {audioAnalysis.speaking_rate_wpm.toFixed(2)} WPM
                  </p>
                ) : (
                  <p className="text-sm text-slate-500">
                    Not available. A transcript is required to calculate
                    speaking rate.
                  </p>
                )}
              </div>

              {/* LONG PAUSE DETAILS */}

              {(audioAnalysis.long_pause_details?.length ?? 0) > 0 && (
                <div className="border border-slate-100 rounded-xl p-5">
                  <h3 className="font-bold text-[#172554] mb-4">
                    Detected Long Pause Details
                  </h3>

                  <div className="space-y-3">
                    {audioAnalysis.long_pause_details!
                      .slice(0, 10)
                      .map((pause, index) => (
                        <div
                          key={`${pause.start_seconds}-${index}`}
                          className="flex items-center justify-between gap-3 bg-slate-50 rounded-lg p-3"
                        >
                          <div>
                            <p className="text-sm font-semibold text-slate-700">
                              Pause {index + 1}
                            </p>

                            <p className="text-xs text-slate-500">
                              {pause.start_seconds.toFixed(2)}s –{" "}
                              {pause.end_seconds.toFixed(2)}s
                            </p>
                          </div>

                          <span className="text-sm font-bold text-orange-600">
                            {pause.duration_seconds.toFixed(2)}s
                          </span>
                        </div>
                      ))}
                  </div>

                  {audioAnalysis.long_pause_details!.length > 10 && (
                    <p className="text-xs text-slate-500 mt-3">
                      Showing 10 of{" "}
                      {audioAnalysis.long_pause_details!.length} detected
                      long pauses.
                    </p>
                  )}
                </div>
              )}

              {/* AUDIO LIMITATIONS */}

              <div className="bg-amber-50 border border-amber-100 rounded-xl p-5">
                <h3 className="font-bold text-amber-900 mb-3">
                  Audio Analysis Notes & Limitations
                </h3>

                <ul className="space-y-2">
                  {(audioAnalysis.limitations ?? []).map((item, index) => (
                    <li
                      key={index}
                      className="flex gap-2 text-sm text-amber-900"
                    >
                      <AlertCircle
                        size={16}
                        className="shrink-0 mt-0.5"
                      />
                      {item}
                    </li>
                  ))}
                </ul>
              </div>

              <p className="text-xs text-slate-400">
                Silence detection identifies low-volume audio intervals.
                These intervals do not necessarily represent hesitation or
                lack of confidence. Background noise, microphone quality and
                speaking volume can affect the results.
              </p>
            </div>
          )}
        </div>

        {/* ==========================================
            QUESTION RESPONSES
        ========================================== */}

        <div className="mb-8">
          <h2 className="text-xl font-bold text-[#172554] mb-5">
            Your Responses & Question-wise Evaluation
          </h2>

          <div className="space-y-5">
            {currentInterview.questions.map((question, index) => {
              const answer = (answers[index] || "").trim();

              const savedAnswer = savedSession?.answers?.find(
                (item) =>
                  item.question_number === question.question_number
              );

              const spokenAnswer =
                savedAnswer?.spoken_transcript?.trim() || "";

              const typedAnswer =
                savedAnswer?.typed_answer?.trim() || "";

              const questionEvaluation =
                evaluation?.question_evaluations?.find(
                  (item) =>
                    item.question_number === question.question_number
                );

              return (
                <div
                  key={question.question_number}
                  className="bg-white border border-slate-200 rounded-2xl p-6"
                >
                  <div className="flex items-start justify-between gap-4 mb-4">
                    <div>
                      <p className="text-xs font-semibold text-teal-700 mb-2">
                        QUESTION {question.question_number}
                      </p>

                      <h3 className="text-base font-semibold text-slate-800">
                        {question.question}
                      </h3>

                      <div className="flex flex-wrap gap-2 mt-2">
                        <span className="text-xs text-slate-500">
                          {question.category}
                        </span>

                        <span className="text-xs font-medium text-teal-700 bg-teal-50 px-2 py-1 rounded-md">
                          Skill:{" "}
                          {question.skill || question.category || "General"}
                        </span>
                      </div>
                    </div>

                    <div className="shrink-0">
                      {answer ? (
                        <CheckCircle2 className="text-teal-600" size={22} />
                      ) : (
                        <Circle className="text-orange-500" size={22} />
                      )}
                    </div>
                  </div>

                  {/* CANDIDATE ANSWER */}

                  <div className="bg-slate-50 rounded-xl p-4">
                    <p className="text-xs font-semibold text-slate-500 mb-2">
                      YOUR ANSWER
                    </p>

                    <p className="text-sm text-slate-700 whitespace-pre-wrap">
                      {answer || "No answer submitted."}
                    </p>
                  </div>

                  {/* TYPED ANSWER */}

                  {typedAnswer && (
                    <div className="bg-blue-50 rounded-xl p-4 mt-3">
                      <p className="text-xs font-semibold text-blue-700 mb-2">
                        TYPED ANSWER
                      </p>

                      <p className="text-sm text-blue-900 whitespace-pre-wrap">
                        {typedAnswer}
                      </p>
                    </div>
                  )}

                  {/* SPOKEN TRANSCRIPT */}

                  {spokenAnswer && (
                    <div className="bg-teal-50 rounded-xl p-4 mt-3">
                      <p className="text-xs font-semibold text-teal-700 mb-2">
                        SPOKEN TRANSCRIPT
                      </p>

                      <p className="text-sm text-teal-900 whitespace-pre-wrap">
                        {spokenAnswer}
                      </p>
                    </div>
                  )}

                  {/* QUESTION EVALUATION */}

                  {questionEvaluation && (
                    <div className="mt-5 border-t border-slate-100 pt-5 space-y-4">
                      <div className="flex items-center justify-between">
                        <h3 className="font-bold text-[#172554]">
                          AI Evaluation
                        </h3>

                        <span className={`font-bold ${getScoreColor(questionEvaluation.score)}`}>
                          {questionEvaluation.score}/100
                        </span>
                      </div>

                      {renderScoreBar(questionEvaluation.score)}

                      <p className="text-sm font-semibold text-slate-700">
                        Verdict: {questionEvaluation.verdict}
                      </p>

                      {/* STRENGTHS */}

                      <div>
                        <p className="text-sm font-semibold text-teal-700 mb-2">
                          Strengths
                        </p>

                        <ul className="space-y-2">
                          {questionEvaluation.strengths.map(
                            (item, itemIndex) => (
                              <li
                                key={itemIndex}
                                className="text-sm text-slate-600 flex gap-2"
                              >
                                <CheckCircle2
                                  size={16}
                                  className="text-teal-600 shrink-0 mt-0.5"
                                />
                                {item}
                              </li>
                            )
                          )}
                        </ul>
                      </div>

                      {/* MISSING POINTS */}

                      <div>
                        <p className="text-sm font-semibold text-orange-600 mb-2">
                          Missing Points
                        </p>

                        <ul className="space-y-2">
                          {questionEvaluation.missing_points.map(
                            (item, itemIndex) => (
                              <li
                                key={itemIndex}
                                className="text-sm text-slate-600 flex gap-2"
                              >
                                <Circle
                                  size={15}
                                  className="text-orange-500 shrink-0 mt-0.5"
                                />
                                {item}
                              </li>
                            )
                          )}
                        </ul>
                      </div>

                      {/* AI FEEDBACK */}

                      <div className="bg-blue-50 rounded-xl p-4">
                        <p className="text-sm font-semibold text-blue-900 mb-2">
                          AI Feedback
                        </p>

                        <p className="text-sm text-blue-800">
                          {questionEvaluation.feedback}
                        </p>
                      </div>

                      {/* IMPROVED ANSWER */}

                      {questionEvaluation.improved_answer && (
                        <div className="bg-teal-50 rounded-xl p-4">
                          <p className="text-sm font-semibold text-teal-900 mb-2">
                            Suggested Improved Answer
                          </p>

                          <p className="text-sm text-teal-900 whitespace-pre-wrap">
                            {questionEvaluation.improved_answer}
                          </p>
                        </div>
                      )}
                    </div>
                  )}

                  {isEvaluating && (
                    <p className="mt-4 text-xs text-slate-400">
                      AI evaluation is being generated...
                    </p>
                  )}
                </div>
              );
            })}
          </div>
        </div>

        {/* NEXT STEPS */}

        <div className="bg-teal-50 border border-teal-100 rounded-2xl p-6 mb-8">
          <h3 className="font-bold text-[#172554] mb-2">
            What's Next?
          </h3>

          <p className="text-sm text-slate-600">
            Review your AI feedback, focus on the missing concepts and
            practice the recommended topics to improve your next interview.
          </p>
        </div>

        {/* FOOTER BUTTONS */}

        <div className="flex flex-col sm:flex-row justify-center gap-4">
          <button
            onClick={() => navigate("/candidate/interview")}
            className="flex items-center justify-center gap-2 bg-teal-700 hover:bg-teal-800 text-white px-6 py-3 rounded-xl font-semibold"
          >
            <RotateCcw size={18} />
            Start New Interview
          </button>

          <button
            onClick={() =>
              navigate(
                fromHistory
                  ? "/candidate/interview/history"
                  : "/candidate/dashboard"
              )
            }
            className="flex items-center justify-center gap-2 bg-white border border-slate-300 hover:bg-slate-50 text-slate-700 px-6 py-3 rounded-xl font-semibold"
          >
            <Home size={18} />

            {fromHistory
              ? "Back to Interview History"
              : "Back to Dashboard"}
          </button>
        </div>
      </main>
    </div>
  );
}

export default InterviewResult;
