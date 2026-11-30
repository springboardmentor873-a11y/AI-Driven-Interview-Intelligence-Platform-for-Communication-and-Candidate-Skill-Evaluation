import { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams, Link } from "react-router-dom";
import {
  PlayCircle,
  Clock,
  Video,
  VideoOff,
  Mic,
  MicOff,
  CheckCircle2,
  ArrowRight,
  ArrowLeft,
  AlertCircle,
  ShieldCheck,
  Send,
  HelpCircle,
  Sliders,
  Sparkles,
  FileText,
  Save,
  Check,
  ChevronRight,
  LogOut,
  ChevronDown,
  ChevronUp,
} from "lucide-react";
import { PageHeading, Badge, SectionTitle, ProgressBar, Modal } from "../components/UI";
import { candidateApi } from "../lib/api";

const STANDARD_ROLES = [
  "Software Engineer",
  "Full Stack Developer",
  "Python Developer",
  "Java Developer",
  "AI/ML Engineer",
  "Data Analyst",
  "Cloud Engineer",
  "Other / Custom Role",
];

export default function Interview() {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const existingSessionId = searchParams.get("session_id");

  // Configuration state
  const [jobRole, setJobRole] = useState("Software Engineer");
  const [customRole, setCustomRole] = useState("");
  const [category, setCategory] = useState("Technical");
  const [difficulty, setDifficulty] = useState("Intermediate");
  const [questionCount, setQuestionCount] = useState(5);

  // Resume context
  const [resumes, setResumes] = useState([]);
  const [selectedResumeId, setSelectedResumeId] = useState("");

  // Room state
  const [activeSession, setActiveSession] = useState(null);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [currentAnswer, setCurrentAnswer] = useState("");
  const [saveStatus, setSaveStatus] = useState("saved"); // "saved" | "saving" | "unsaved"
  const [sessionSeconds, setSessionSeconds] = useState(0);
  const [questionSeconds, setQuestionSeconds] = useState(0);
  const [showGuidance, setShowGuidance] = useState(false);
  const [submitModalOpen, setSubmitModalOpen] = useState(false);

  // Loading & error state
  const [initLoading, setInitLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");

  // Media preview
  const [cameraActive, setCameraActive] = useState(false);
  const [micActive, setMicActive] = useState(false);
  const [deviceError, setDeviceError] = useState("");
  const videoRef = useRef(null);
  const streamRef = useRef(null);

  // Auto-save debounce timer
  const autoSaveTimerRef = useRef(null);

  // 1. Initial Load: Check for existing session or load resumes
  useEffect(() => {
    setInitLoading(true);

    const init = async () => {
      try {
        // Fetch candidate resumes for setup personalization
        const resumesRes = await candidateApi.getResumes().catch(() => ({ data: [] }));
        const resumeList = resumesRes.data || [];
        setResumes(resumeList);
        if (resumeList.length > 0) {
          setSelectedResumeId(resumeList[0].id);
        }

        // If resuming a session by ID
        if (existingSessionId) {
          const sessionRes = await candidateApi.getInterview(existingSessionId);
          const s = sessionRes.data;
          if (s) {
            if (s.status === "completed") {
              navigate(`/app/report?id=${s.id}`, { replace: true });
              return;
            }
            setActiveSession(s);
            const idx = s.current_question_index || 0;
            setCurrentIndex(idx);
            setCurrentAnswer(s.responses?.[idx]?.answer || "");
            setSessionSeconds(s.duration_seconds || 0);
          }
        }
      } catch (err) {
        setErrorMsg(err.message || "Failed to initialize interview.");
      } finally {
        setInitLoading(false);
      }
    };

    init();
  }, [existingSessionId, navigate]);

  // 2. Timer interval for active session
  useEffect(() => {
    if (!activeSession || activeSession.status !== "in_progress") return;
    const interval = setInterval(() => {
      setSessionSeconds((s) => s + 1);
      setQuestionSeconds((q) => q + 1);
    }, 1000);
    return () => clearInterval(interval);
  }, [activeSession]);

  // 3. Media devices cleanup
  useEffect(() => {
    return () => {
      streamRef.current?.getTracks().forEach((track) => track.stop());
    };
  }, []);

  const enableMedia = async () => {
    setDeviceError("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: true,
        audio: true,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
      }
      setCameraActive(true);
      setMicActive(true);
    } catch {
      setDeviceError("Camera/microphone permission not granted. You can proceed with written answers.");
      setCameraActive(false);
      setMicActive(false);
    }
  };

  const toggleCamera = () => {
    if (streamRef.current) {
      const track = streamRef.current.getVideoTracks()[0];
      if (track) {
        track.enabled = !track.enabled;
        setCameraActive(track.enabled);
      }
    } else {
      enableMedia();
    }
  };

  const toggleMic = () => {
    if (streamRef.current) {
      const track = streamRef.current.getAudioTracks()[0];
      if (track) {
        track.enabled = !track.enabled;
        setMicActive(track.enabled);
      }
    } else {
      enableMedia();
    }
  };

  // 4. Start New Interview Session
  const handleStartInterview = async () => {
    setErrorMsg("");
    setGenerating(true);

    const effectiveRole = jobRole === "Other / Custom Role" ? (customRole.trim() || "Software Engineer") : jobRole;

    try {
      const res = await candidateApi.generateInterview({
        job_role: effectiveRole,
        category,
        difficulty,
        question_count: questionCount,
        resume_id: selectedResumeId || null,
      });

      const newSession = res.data;
      setActiveSession(newSession);
      setCurrentIndex(0);
      setCurrentAnswer(newSession.responses?.[0]?.answer || "");
      setSessionSeconds(0);
      setQuestionSeconds(0);
      setSearchParams({ session_id: newSession.id });
    } catch (err) {
      setErrorMsg(err.message || "Failed to generate interview questions. Please try again.");
    } finally {
      setGenerating(false);
    }
  };

  // 5. Save Current Answer
  const saveCurrentAnswer = async (textToSave, index = currentIndex) => {
    if (!activeSession) return;
    setSaveStatus("saving");
    try {
      const res = await candidateApi.saveAnswer(activeSession.id, {
        question_index: index,
        answer: textToSave,
        duration_seconds: sessionSeconds,
      });
      setActiveSession(res.data);
      setSaveStatus("saved");
    } catch {
      setSaveStatus("unsaved");
    }
  };

  const handleAnswerChange = (e) => {
    const text = e.target.value;
    setCurrentAnswer(text);
    setSaveStatus("unsaved");

    if (autoSaveTimerRef.current) {
      clearTimeout(autoSaveTimerRef.current);
    }
    autoSaveTimerRef.current = setTimeout(() => {
      saveCurrentAnswer(text, currentIndex);
    }, 1500);
  };

  // 6. Navigation
  const navigateToQuestion = async (targetIndex) => {
    if (!activeSession || targetIndex === currentIndex) return;
    // Save current before switching
    await saveCurrentAnswer(currentAnswer, currentIndex);
    setCurrentIndex(targetIndex);
    const existing = activeSession.responses?.[targetIndex]?.answer || "";
    setCurrentAnswer(existing);
    setQuestionSeconds(0);
    setShowGuidance(false);
  };

  const handleNext = () => {
    if (currentIndex < (activeSession?.questions?.length || 0) - 1) {
      navigateToQuestion(currentIndex + 1);
    }
  };

  const handlePrev = () => {
    if (currentIndex > 0) {
      navigateToQuestion(currentIndex - 1);
    }
  };

  // 7. Submit Interview
  const handleOpenReviewModal = async () => {
    if (activeSession && currentAnswer !== (activeSession.responses?.[currentIndex]?.answer || "")) {
      await saveCurrentAnswer(currentAnswer, currentIndex);
    }
    setSubmitModalOpen(true);
  };

  const handleSubmitInterview = async () => {
    if (!activeSession) return;
    setSubmitting(true);
    setErrorMsg("");
    try {
      await saveCurrentAnswer(currentAnswer, currentIndex);
      const res = await candidateApi.submitInterview(activeSession.id, {
        duration_seconds: sessionSeconds,
      });
      navigate(`/app/report?id=${res.data.id}`);
    } catch (err) {
      setErrorMsg(err.message || "Failed to submit interview.");
      setSubmitting(false);
    }
  };

  const formatTimer = (seconds) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins.toString().padStart(2, "0")}:${secs.toString().padStart(2, "0")}`;
  };

  if (initLoading) {
    return (
      <div className="py-24 text-center text-xs text-slate-500">
        Loading interview workspace...
      </div>
    );
  }

  // =========================================================================
  // VIEW 1: INTERVIEW SETUP & LAUNCHER
  // =========================================================================
  if (!activeSession) {
    const activeResume = resumes.find((r) => r.id === selectedResumeId) || resumes[0];

    return (
      <div className="max-w-4xl mx-auto">
        <PageHeading
          eyebrow="AI-POWERED PREPARATION ENGINE"
          title="Personalized Mock Interview"
          description="Configure your practice interview session. Questions are dynamically generated based on your uploaded resume skills, target job role, and technical competencies."
        />

        {errorMsg && (
          <div className="mb-6 p-3 bg-red-50 text-red-700 text-xs rounded-lg flex items-center justify-between border border-red-200">
            <div className="flex items-center gap-2">
              <AlertCircle size={16} />
              <span>{errorMsg}</span>
            </div>
            <button onClick={() => setErrorMsg("")} className="text-red-700 font-bold hover:underline">
              Dismiss
            </button>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Main Configuration Panel */}
          <div className="lg:col-span-2 space-y-6">
            <div className="panel p-6 bg-white border border-slate-200">
              <SectionTitle
                title="Interview Specifications"
                subtitle="Tailor the evaluation domain, target job role, and difficulty"
              />

              {/* Job Role Selection */}
              <div className="mb-5">
                <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">
                  Target Job Role
                </label>
                <select
                  value={jobRole}
                  onChange={(e) => setJobRole(e.target.value)}
                  className="w-full h-10 px-3 border border-slate-300 rounded-lg text-xs bg-white text-slate-800 outline-none focus:border-indigo-600"
                >
                  {STANDARD_ROLES.map((role) => (
                    <option key={role} value={role}>
                      {role}
                    </option>
                  ))}
                </select>

                {jobRole === "Other / Custom Role" && (
                  <input
                    type="text"
                    value={customRole}
                    onChange={(e) => setCustomRole(e.target.value)}
                    placeholder="Enter custom job role (e.g. DevOps Engineer, Security Specialist)..."
                    className="w-full h-10 px-3 mt-2 border border-slate-300 rounded-lg text-xs outline-none focus:border-indigo-600"
                  />
                )}
              </div>

              {/* Track / Category */}
              <div className="mb-5">
                <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">
                  Interview Track
                </label>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                  {["Technical", "Behavioral", "HR", "Mixed"].map((cat) => (
                    <button
                      key={cat}
                      type="button"
                      onClick={() => setCategory(cat)}
                      className={`py-2.5 px-3 rounded-lg text-xs font-semibold border transition-all text-center ${
                        category === cat
                          ? "bg-indigo-50 border-indigo-600 text-indigo-700 shadow-sm"
                          : "bg-white border-slate-200 text-slate-600 hover:border-slate-300"
                      }`}
                    >
                      {cat}
                    </button>
                  ))}
                </div>
              </div>

              {/* Difficulty & Question Count */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-5">
                <div>
                  <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">
                    Difficulty Level
                  </label>
                  <select
                    value={difficulty}
                    onChange={(e) => setDifficulty(e.target.value)}
                    className="w-full h-10 px-3 border border-slate-300 rounded-lg text-xs bg-white text-slate-800 outline-none focus:border-indigo-600"
                  >
                    <option value="Beginner">Beginner (Foundations)</option>
                    <option value="Intermediate">Intermediate (Real-world)</option>
                    <option value="Advanced">Advanced (Architecture & Edge Cases)</option>
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">
                    Number of Questions
                  </label>
                  <div className="flex items-center gap-2">
                    {[3, 5, 10, 15].map((cnt) => (
                      <button
                        key={cnt}
                        type="button"
                        onClick={() => setQuestionCount(cnt)}
                        className={`flex-1 h-10 rounded-lg text-xs font-bold border transition-all ${
                          questionCount === cnt
                            ? "bg-indigo-600 text-white border-indigo-600"
                            : "bg-white text-slate-700 border-slate-200 hover:border-slate-300"
                        }`}
                      >
                        {cnt}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              {/* Start Button */}
              <button
                type="button"
                onClick={handleStartInterview}
                disabled={generating}
                className="w-full btn-brand py-3 text-sm justify-center mt-3 shadow-md"
              >
                <Sparkles size={16} className={generating ? "animate-spin" : ""} />
                <span>{generating ? "Synthesizing AI Questions..." : "Start AI Interview"}</span>
              </button>
            </div>
          </div>

          {/* Right Column: Resume Grounding & Devices */}
          <div className="space-y-6">
            {/* Resume Personalization Grounding Card */}
            <div className="panel p-5 bg-white border border-slate-200">
              <div className="flex items-center gap-2 text-indigo-700 text-xs font-bold uppercase tracking-wider mb-3">
                <FileText size={15} />
                <span>Resume Grounding</span>
              </div>

              {activeResume ? (
                <div>
                  <div className="flex items-center gap-2 mb-2">
                    <CheckCircle2 size={16} className="text-emerald-600 flex-shrink-0" />
                    <span className="font-bold text-xs text-slate-900 truncate">
                      {activeResume.filename}
                    </span>
                  </div>
                  <p className="text-xs text-slate-500 leading-relaxed mb-3">
                    Your questions will be personalized against your extracted skills:
                  </p>
                  <div className="flex flex-wrap gap-1 mb-3">
                    {activeResume.extracted_skills?.slice(0, 6).map((sk) => (
                      <Badge key={sk} variant="slate">
                        {sk}
                      </Badge>
                    ))}
                    {(activeResume.extracted_skills?.length || 0) > 6 && (
                      <span className="text-[10px] text-slate-400 self-center">
                        +{activeResume.extracted_skills.length - 6} more
                      </span>
                    )}
                  </div>
                  <Link
                    to="/app/resume"
                    className="text-xs text-indigo-700 font-semibold hover:underline inline-flex items-center gap-1"
                  >
                    <span>Manage resume</span>
                    <ArrowRight size={12} />
                  </Link>
                </div>
              ) : (
                <div>
                  <p className="text-xs text-slate-500 leading-relaxed mb-3">
                    No resume uploaded. Standard domain questions will be generated. Upload your resume for deep personalization.
                  </p>
                  <Link to="/app/resume" className="btn-secondary text-xs w-full justify-center">
                    Upload Resume
                  </Link>
                </div>
              )}
            </div>

            {/* Media Device Check Card */}
            <div className="panel p-5 bg-white border border-slate-200">
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Camera & Microphone Test
                </span>
                <Badge variant={cameraActive ? "green" : "slate"}>
                  {cameraActive ? "Live" : "Inactive"}
                </Badge>
              </div>
              <p className="text-[11px] text-slate-500 mb-3 leading-relaxed">
                Client-side hardware preview via browser media permissions. No automated AI proctoring is active.
              </p>

              <div className="aspect-video bg-slate-900 rounded-lg overflow-hidden relative flex items-center justify-center mb-3">
                <video
                  ref={videoRef}
                  autoPlay
                  playsInline
                  muted
                  className={`w-full h-full object-cover ${cameraActive ? "block" : "hidden"}`}
                />
                {!cameraActive && (
                  <div className="text-center text-slate-500 p-4">
                    <VideoOff size={28} className="mx-auto mb-1 opacity-50" />
                    <span className="text-[11px] block">Camera preview off</span>
                  </div>
                )}
              </div>

              {deviceError && (
                <p className="text-[11px] text-amber-700 mb-2 leading-relaxed">{deviceError}</p>
              )}

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={toggleCamera}
                  className="btn-secondary text-xs flex-1 justify-center"
                >
                  {cameraActive ? <Video size={13} /> : <VideoOff size={13} />}
                  <span>{cameraActive ? "Cam On" : "Cam Off"}</span>
                </button>
                <button
                  type="button"
                  onClick={toggleMic}
                  className="btn-secondary text-xs flex-1 justify-center"
                >
                  {micActive ? <Mic size={13} /> : <MicOff size={13} />}
                  <span>{micActive ? "Mic On" : "Mic Off"}</span>
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  // =========================================================================
  // VIEW 2: INTERACTIVE INTERVIEW ROOM
  // =========================================================================
  const questions = activeSession.questions || [];
  const currentQ = questions[currentIndex] || {};
  const totalQuestions = questions.length;
  const answeredCount = (activeSession.responses || []).filter(
    (r) => r && r.answer && r.answer.trim().length > 0
  ).length;

  return (
    <div className="max-w-5xl mx-auto">
      {/* Top Header Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6 pb-4 border-b border-slate-200">
        <div>
          <div className="flex items-center gap-2 flex-wrap mb-1">
            <span className="text-xs font-bold uppercase tracking-wider text-indigo-700">
              Active Interview Session
            </span>
            <span className="text-slate-300">•</span>
            <Badge variant="purple">{activeSession.job_role}</Badge>
            <Badge variant="slate">{activeSession.category}</Badge>
            <Badge variant="blue">{activeSession.difficulty}</Badge>
          </div>
          <h1 className="text-lg font-bold text-slate-900 tracking-tight">
            Question {currentIndex + 1} of {totalQuestions}
          </h1>
        </div>

        {/* Timers & Control Actions */}
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-1.5 px-3 py-1.5 bg-slate-100 rounded-lg text-xs font-mono font-bold text-slate-700">
            <Clock size={14} className="text-slate-500" />
            <span>{formatTimer(sessionSeconds)}</span>
          </div>

          <button
            type="button"
            onClick={async () => {
              await saveCurrentAnswer(currentAnswer, currentIndex);
              navigate("/app");
            }}
            className="btn-secondary text-xs"
            title="Leave and resume later from candidate dashboard"
          >
            <LogOut size={13} />
            <span>Leave & Resume Later</span>
          </button>

          <button
            type="button"
            onClick={() => setSubmitModalOpen(true)}
            className="btn-brand text-xs"
          >
            <Send size={13} />
            <span>Submit Interview</span>
          </button>
        </div>
      </div>

      {/* Progress Bar & Question Palette */}
      <div className="mb-6">
        <div className="flex items-center justify-between text-xs text-slate-500 mb-2">
          <span>{answeredCount} of {totalQuestions} questions answered</span>
          <span>{Math.round((answeredCount / totalQuestions) * 100)}% Complete</span>
        </div>
        <div className="w-full bg-slate-200 rounded-full h-2 mb-4 overflow-hidden">
          <div
            className="bg-indigo-600 h-2 rounded-full transition-all duration-300"
            style={{ width: `${(answeredCount / totalQuestions) * 100}%` }}
          />
        </div>

        {/* Clickable Question Number Palette */}
        <div className="flex flex-wrap items-center gap-2">
          {questions.map((q, idx) => {
            const hasAnswer = (activeSession.responses?.[idx]?.answer || "").trim().length > 0;
            const isCurrent = idx === currentIndex;
            return (
              <button
                key={idx}
                type="button"
                onClick={() => navigateToQuestion(idx)}
                className={`w-8 h-8 rounded-lg text-xs font-bold transition-all flex items-center justify-center ${
                  isCurrent
                    ? "bg-indigo-600 text-white shadow-md ring-2 ring-indigo-200"
                    : hasAnswer
                    ? "bg-emerald-100 text-emerald-800 hover:bg-emerald-200"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                }`}
              >
                {idx + 1}
              </button>
            );
          })}
        </div>
      </div>

      {/* Main Interview Card Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left 2 Cols: Question & Response Editor */}
        <div className="lg:col-span-2 space-y-5">
          {/* Question Card */}
          <div className="panel p-6 bg-white border border-slate-200">
            <div className="flex items-center justify-between gap-2 mb-3">
              <span className="text-[11px] font-bold uppercase tracking-wider text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded">
                Topic: {currentQ.related_skill_or_topic || activeSession.job_role}
              </span>
              <span className="text-xs text-slate-400">
                Paced: {formatTimer(questionSeconds)}
              </span>
            </div>

            <h2 className="text-base font-bold text-slate-900 leading-relaxed mb-4">
              {currentQ.question_text}
            </h2>

            {/* Evaluation Guidance Accordion */}
            {currentQ.evaluation_guidance && (
              <div className="border border-slate-100 rounded-lg overflow-hidden bg-slate-50/70">
                <button
                  type="button"
                  onClick={() => setShowGuidance(!showGuidance)}
                  className="w-full p-2.5 text-xs text-slate-600 font-semibold flex items-center justify-between hover:bg-slate-100/70 transition-colors"
                >
                  <div className="flex items-center gap-1.5">
                    <HelpCircle size={13} className="text-slate-400" />
                    <span>Evaluation guidance for this question</span>
                  </div>
                  {showGuidance ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                </button>
                {showGuidance && (
                  <div className="p-3 text-xs text-slate-600 border-t border-slate-200/60 leading-relaxed bg-white">
                    {currentQ.evaluation_guidance}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Answer Input Area */}
          <div className="panel p-6 bg-white border border-slate-200">
            <div className="flex items-center justify-between mb-2">
              <label className="text-xs font-bold text-slate-700 uppercase tracking-wider">
                Your Response
              </label>
              <div className="flex items-center gap-2 text-xs">
                {saveStatus === "saving" && (
                  <span className="text-indigo-600 flex items-center gap-1">
                    <Clock size={12} className="animate-spin" />
                    <span>Saving...</span>
                  </span>
                )}
                {saveStatus === "saved" && (
                  <span className="text-emerald-700 flex items-center gap-1">
                    <Check size={12} />
                    <span>Answer saved</span>
                  </span>
                )}
                {saveStatus === "unsaved" && (
                  <span className="text-amber-700">Unsaved changes</span>
                )}
              </div>
            </div>

            <textarea
              rows={8}
              value={currentAnswer}
              onChange={handleAnswerChange}
              placeholder="Type your structured answer here. Speak to key architectural tradeoffs, code design, problem breakdown, or relevant real-world project experience..."
              className="w-full p-3.5 border border-slate-300 rounded-xl text-xs sm:text-sm text-slate-800 leading-relaxed outline-none focus:border-indigo-600 focus:ring-1 focus:ring-indigo-600"
            />

            <div className="flex items-center justify-between mt-3 text-xs text-slate-400">
              <span>{currentAnswer.trim().split(/\s+/).filter(Boolean).length} words</span>
              <button
                type="button"
                onClick={() => saveCurrentAnswer(currentAnswer, currentIndex)}
                className="btn-secondary text-xs text-slate-700"
              >
                <Save size={12} />
                <span>Save Now</span>
              </button>
            </div>
          </div>

          {/* Navigation Controls */}
          <div className="flex items-center justify-between gap-3">
            <button
              type="button"
              onClick={handlePrev}
              disabled={currentIndex === 0}
              className="btn-secondary text-xs"
            >
              <ArrowLeft size={14} />
              <span>Previous Question</span>
            </button>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={handleOpenReviewModal}
                className="btn-secondary text-xs"
              >
                <span>Review All ({answeredCount}/{totalQuestions})</span>
              </button>

              {currentIndex < totalQuestions - 1 ? (
                <button
                  type="button"
                  onClick={handleNext}
                  className="btn-primary text-xs"
                >
                  <span>Next Question</span>
                  <ArrowRight size={14} />
                </button>
              ) : (
                <button
                  type="button"
                  onClick={handleOpenReviewModal}
                  className="btn-brand text-xs"
                >
                  <span>Final Review & Submit</span>
                  <Send size={14} />
                </button>
              )}
            </div>
          </div>
        </div>

        {/* Right Col: Media & Progress summary */}
        <div className="space-y-5">
          {/* Camera View Box */}
          <div className="panel p-4 bg-white border border-slate-200">
            <div className="flex items-center justify-between mb-2.5">
              <span className="text-xs font-bold text-slate-700 uppercase tracking-wider">
                Camera Feed (Hardware Check)
              </span>
              <Badge variant={cameraActive ? "green" : "slate"}>
                {cameraActive ? "Live" : "Standby"}
              </Badge>
            </div>

            <div className="aspect-video bg-slate-900 rounded-lg overflow-hidden relative flex items-center justify-center mb-3">
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                className={`w-full h-full object-cover ${cameraActive ? "block" : "hidden"}`}
              />
              {!cameraActive && (
                <div className="text-center text-slate-500 p-2">
                  <VideoOff size={24} className="mx-auto mb-1 opacity-50" />
                  <span className="text-[10px] block">Camera not enabled</span>
                </div>
              )}
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={toggleCamera}
                className="btn-secondary text-xs flex-1 justify-center py-1.5"
              >
                {cameraActive ? <Video size={12} /> : <VideoOff size={12} />}
                <span>{cameraActive ? "Mute Cam" : "Enable Cam"}</span>
              </button>
              <button
                type="button"
                onClick={toggleMic}
                className="btn-secondary text-xs flex-1 justify-center py-1.5"
              >
                {micActive ? <Mic size={12} /> : <MicOff size={12} />}
                <span>{micActive ? "Mute Mic" : "Enable Mic"}</span>
              </button>
            </div>
          </div>

          {/* Quick Summary Panel */}
          <div className="panel p-5 bg-white border border-slate-200">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-3">
              Session Overview
            </h4>
            <div className="space-y-2.5 text-xs">
              <div className="flex justify-between py-1 border-b border-slate-100">
                <span className="text-slate-500">Track</span>
                <span className="font-semibold text-slate-800">{activeSession.category}</span>
              </div>
              <div className="flex justify-between py-1 border-b border-slate-100">
                <span className="text-slate-500">Difficulty</span>
                <span className="font-semibold text-slate-800">{activeSession.difficulty}</span>
              </div>
              <div className="flex justify-between py-1 border-b border-slate-100">
                <span className="text-slate-500">Questions Answered</span>
                <span className="font-semibold text-slate-800">
                  {answeredCount} / {totalQuestions}
                </span>
              </div>
              <div className="flex justify-between py-1 border-b border-slate-100">
                <span className="text-slate-500">Status</span>
                <span className="text-emerald-700 font-semibold">Progress saved</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Submit Confirmation Modal */}
      <Modal
        isOpen={submitModalOpen}
        onClose={() => !submitting && setSubmitModalOpen(false)}
        title="Final Review & Submit Interview"
        description="Review all questions and responses before submitting for AI assessment."
        maxWidth="max-w-2xl"
      >
        <div className="space-y-4">
          {/* Quick Metrics Bar */}
          <div className="grid grid-cols-4 gap-2 text-center p-3 bg-slate-50 border border-slate-200 rounded-lg">
            <div>
              <span className="text-[10px] text-slate-500 block uppercase font-bold">Total</span>
              <span className="text-sm font-bold text-slate-800">{totalQuestions}</span>
            </div>
            <div>
              <span className="text-[10px] text-emerald-700 block uppercase font-bold">Answered</span>
              <span className="text-sm font-bold text-emerald-700">{answeredCount}</span>
            </div>
            <div>
              <span className="text-[10px] text-amber-700 block uppercase font-bold">Unanswered</span>
              <span className="text-sm font-bold text-amber-700">{totalQuestions - answeredCount}</span>
            </div>
            <div>
              <span className="text-[10px] text-slate-500 block uppercase font-bold">Time Spent</span>
              <span className="text-sm font-bold text-slate-700">{formatTimer(sessionSeconds)}</span>
            </div>
          </div>

          {/* Status Alert Banner */}
          {answeredCount < totalQuestions ? (
            <div className="p-3 bg-amber-50 border border-amber-200 rounded-lg flex items-start gap-2.5">
              <AlertCircle size={16} className="text-amber-600 mt-0.5 flex-shrink-0" />
              <div className="text-xs text-amber-800 leading-relaxed">
                <strong>Attention:</strong> {totalQuestions - answeredCount} question(s) remain unanswered. Unanswered questions will receive <strong>0 points</strong> in your evaluation. You can click <strong>Edit</strong> on any question below to complete your response, or proceed to submit.
              </div>
            </div>
          ) : (
            <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg flex items-start gap-2.5">
              <CheckCircle2 size={16} className="text-emerald-600 mt-0.5 flex-shrink-0" />
              <div className="text-xs text-emerald-800 leading-relaxed">
                <strong>All {totalQuestions} questions answered!</strong> Your answers are saved and ready for automated evaluation against industry standards.
              </div>
            </div>
          )}

          {errorMsg && (
            <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700 flex items-center justify-between">
              <span>{errorMsg}</span>
              <button onClick={() => setErrorMsg("")} className="font-bold underline text-red-800">Dismiss</button>
            </div>
          )}

          {/* Question-by-Question Review List */}
          <div>
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-700">
                Question Checklist & Answer Preview
              </span>
              <span className="text-[11px] text-slate-500">
                Click Edit to jump back to any question
              </span>
            </div>

            <div className="max-h-72 overflow-y-auto space-y-2.5 pr-1 border border-slate-200 rounded-lg p-2.5 bg-slate-50/50">
              {activeSession.questions?.map((q, idx) => {
                const resp = activeSession.responses?.[idx];
                const ans = (resp?.answer || "").trim();
                const isAnswered = Boolean(ans);

                return (
                  <div
                    key={q.id || idx}
                    className={`p-3 rounded-lg border text-xs transition-all ${
                      isAnswered
                        ? "bg-white border-slate-200"
                        : "bg-amber-50/50 border-amber-200"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 mb-1.5">
                      <div className="flex items-center gap-1.5 flex-wrap">
                        <span className="font-bold text-slate-800">Q{idx + 1}.</span>
                        <Badge variant="slate">{q.category || activeSession.category}</Badge>
                        {q.related_skill_or_topic && (
                          <span className="text-[11px] text-slate-500 font-medium">
                            • {q.related_skill_or_topic}
                          </span>
                        )}
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge variant={isAnswered ? "green" : "amber"}>
                          {isAnswered ? "Answered" : "Unanswered"}
                        </Badge>
                        <button
                          type="button"
                          onClick={() => {
                            setSubmitModalOpen(false);
                            navigateToQuestion(idx);
                          }}
                          disabled={submitting}
                          className="px-2 py-1 text-[11px] font-semibold text-indigo-700 bg-indigo-50 hover:bg-indigo-100 rounded border border-indigo-200 flex items-center gap-1 transition-colors"
                        >
                          <span>Edit</span>
                          <ChevronRight size={12} />
                        </button>
                      </div>
                    </div>

                    <p className="font-medium text-slate-800 text-xs mb-2">
                      {q.question_text || q.question}
                    </p>

                    {isAnswered ? (
                      <div className="bg-slate-50 p-2 rounded text-[11px] text-slate-600 border border-slate-100 line-clamp-3 whitespace-pre-wrap">
                        {ans}
                      </div>
                    ) : (
                      <div className="text-[11px] text-amber-700 italic flex items-center gap-1">
                        <AlertCircle size={12} />
                        <span>No answer recorded yet. Click Edit to answer.</span>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>

          {/* Footer Action Buttons */}
          <div className="flex items-center justify-between pt-3 border-t border-slate-200">
            <button
              type="button"
              onClick={() => setSubmitModalOpen(false)}
              className="btn-secondary text-xs"
              disabled={submitting}
            >
              Back to Interview
            </button>

            <button
              type="button"
              onClick={handleSubmitInterview}
              disabled={submitting}
              className="btn-brand text-xs px-5 py-2 flex items-center gap-2 shadow-sm"
            >
              {submitting ? (
                <>
                  <Sparkles size={14} className="animate-spin" />
                  <span>Evaluating & Submitting...</span>
                </>
              ) : (
                <>
                  <Send size={14} />
                  <span>Confirm & Submit Interview</span>
                </>
              )}
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
