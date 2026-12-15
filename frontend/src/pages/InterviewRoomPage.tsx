import React, { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  Clock,
  Mic,
  MicOff,
  Pause,
  Play,
  Send,
  Sparkles,
  Volume2,
  VolumeX,
} from "lucide-react";
import { api, ApiError, Interview, Resume } from "../lib/api";

interface Template {
  id: number;
  name: string;
  type: "technical" | "hr" | "behavioral" | "aptitude";
  domain: string;
  difficulty: "easy" | "medium" | "hard";
  num_questions: number;
  duration_minutes: number;
}

interface TurnMetrics {
  words: number;
  wpm: number | null;
  fillers: number;
  hedges: number;
  grammar_score?: number;
}

interface HistoryTurn {
  question: string;
  answer: string;
  source: string;
}

function sourceLabel(src: string) {
  if (src === "llm") return "AI Generated (Qwen 2.5)";
  if (src === "llm_followup") return "AI Follow-up (Qwen 2.5)";
  if (src === "resume_template") return "Resume-Tailored Fallback";
  return "Template Fallback";
}

export default function InterviewRoomPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const qType = searchParams.get("type");
  const qDomain = searchParams.get("domain");
  const qDiff = searchParams.get("difficulty");

  // Setup state
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [templates, setTemplates] = useState<Template[]>([]);
  const [type, setType] = useState<"technical" | "hr" | "behavioral" | "aptitude">(
    (qType === "hr" || qType === "behavioral" || qType === "aptitude" ? qType : "technical")
  );
  const [domain, setDomain] = useState(qDomain || "backend engineering");
  const [difficulty, setDifficulty] = useState<"easy" | "medium" | "hard">(
    (qDiff === "easy" || qDiff === "hard" ? qDiff : "medium")
  );
  const [numQuestions, setNumQuestions] = useState(5);
  const [durationMinutes, setDurationMinutes] = useState(20);
  const [resumeId, setResumeId] = useState<string>("");
  const [templateId, setTemplateId] = useState<string>("");

  // Active interview state
  const [interview, setInterview] = useState<(Interview & { status: any }) | null>(null);
  const [consentRecording, setConsentRecording] = useState(false);
  const [consentBehavioral, setConsentBehavioral] = useState(false);
  const [consentShare, setConsentShare] = useState(false);
  const [ackLimitations, setAckLimitations] = useState(false);

  const [question, setQuestion] = useState("");
  const [questionSource, setQuestionSource] = useState("template");
  const [qIndex, setQIndex] = useState(0);
  const [totalQ, setTotalQ] = useState(5);
  const [secondsLeft, setSecondsLeft] = useState(0);
  const [transcript, setTranscript] = useState("");
  const [inputMode, setInputMode] = useState<"typed" | "spoken">("typed");
  const [asrConfidence, setAsrConfidence] = useState<number | null>(null);
  const [pauseCount, setPauseCount] = useState<number | null>(null);
  const [qStartTime, setQStartTime] = useState<number>(Date.now());
  const [firstInputTime, setFirstInputTime] = useState<number | null>(null);
  const [lastMetrics, setLastMetrics] = useState<TurnMetrics | null>(null);
  const [history, setHistory] = useState<HistoryTurn[]>([]);
  const [doneQuestions, setDoneQuestions] = useState(false);

  // AI & Voice UX states
  const [autoSpeak, setAutoSpeak] = useState(true);
  const [speaking, setSpeaking] = useState(false);
  const [listening, setListening] = useState(false);
  const [paused, setPaused] = useState(false);

  // Real MediaPipe/OpenCV observable webcam samples (when consented)
  const [visionStatus, setVisionStatus] = useState<string>("unmeasured");
  const visionSamplesRef = useRef<Array<{ eye: number; att: number; eng: number }>>([]);

  // Media / Speech state
  const [mediaActive, setMediaActive] = useState(false);
  const [micMuted, setMicMuted] = useState(false);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const recognitionRef = useRef<any>(null);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<Resume[]>("/api/resumes").then(setResumes).catch(() => {});
    api<Template[]>("/api/templates").then(setTemplates).catch(() => {});
    return () => {
      stopMedia();
      stopDictation();
      if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    };
  }, []);

  useEffect(() => {
    const active = interview?.status === "in_progress";
    window.dispatchEvent(new CustomEvent("smarthire:interview-active", { detail: active }));
    return () => {
      window.dispatchEvent(new CustomEvent("smarthire:interview-active", { detail: false }));
    };
  }, [interview?.status]);

  useEffect(() => {
    if (interview?.status !== "in_progress" || paused || secondsLeft <= 0) return;
    const t = setInterval(() => setSecondsLeft((s) => Math.max(0, s - 1)), 1000);
    return () => clearInterval(t);
  }, [interview?.status, paused, secondsLeft > 0]);

  // Real MediaPipe/OpenCV frame sampling when behavioral consent & camera are active
  useEffect(() => {
    if (!interview || interview.status !== "in_progress" || paused || !interview.consent.behavioral || !mediaActive) {
      return;
    }
    const timer = setInterval(async () => {
      const vid = videoRef.current;
      if (!vid || vid.readyState < 2) return;
      const canvas = document.createElement("canvas");
      canvas.width = 320;
      canvas.height = 240;
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      ctx.drawImage(vid, 0, 0, 320, 240);
      canvas.toBlob(async (blob) => {
        if (!blob) return;
        const form = new FormData();
        form.append("file", blob, "frame.jpg");
        try {
          const res = await api<{
            status: string;
            eye_contact_ratio: number | null;
            attention: number | null;
            engagement: number | null;
          }>(`/api/interviews/${interview.id}/analyze-frame`, { method: "POST", body: form });
          setVisionStatus(res.status);
          if (res.status === "ok" && res.eye_contact_ratio != null && res.attention != null && res.engagement != null) {
            visionSamplesRef.current.push({
              eye: res.eye_contact_ratio,
              att: res.attention,
              eng: res.engagement,
            });
          }
        } catch {
          // ignore transient frame error
        }
      }, "image/jpeg", 0.7);
    }, 5000);
    return () => clearInterval(timer);
  }, [interview?.id, interview?.status, interview?.consent.behavioral, paused, mediaActive]);

  function stopMedia() {
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop();
    }
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    setMediaActive(false);
  }

  function stopDictation() {
    if (recognitionRef.current) {
      recognitionRef.current.stop();
      recognitionRef.current = null;
    }
    setListening(false);
  }

  function toggleMicMute() {
    const tracks = streamRef.current?.getAudioTracks() || [];
    tracks.forEach((t) => {
      t.enabled = micMuted;
    });
    setMicMuted(!micMuted);
  }

  function toggleDictation() {
    if (listening) {
      stopDictation();
      return;
    }
    const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) {
      setError("Browser speech recognition is not supported in this browser. Type your answer directly.");
      return;
    }
    const rec = new SpeechRec();
    rec.continuous = true;
    rec.interimResults = true;
    rec.lang = "en-US";
    rec.onresult = (ev: any) => {
      let finalText = "";
      for (let i = ev.resultIndex; i < ev.results.length; i++) {
        if (ev.results[i].isFinal) {
          finalText += ev.results[i][0].transcript + " ";
        }
      }
      if (finalText) {
        if (!firstInputTime) setFirstInputTime(Date.now());
        setInputMode("spoken");
        setTranscript((prev) => (prev ? `${prev.trim()} ${finalText.trim()}` : finalText.trim()));
      }
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    rec.start();
    recognitionRef.current = rec;
    setListening(true);
  }

  async function startCameraMic() {
    if (!navigator.mediaDevices?.getUserMedia) {
      setError("Camera/microphone API is unavailable in this browser. Continuing in text mode.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
      }
      const rec = new MediaRecorder(stream);
      chunksRef.current = [];
      rec.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      rec.start();
      recorderRef.current = rec;
      setMediaActive(true);
    } catch {
      setError("Camera/microphone permission denied or unavailable. You can still complete the interview in text mode.");
    }
  }

  function speakQuestion(text: string) {
    if (!("speechSynthesis" in window) || !text) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.onstart = () => setSpeaking(true);
    utter.onend = () => setSpeaking(false);
    utter.onerror = () => setSpeaking(false);
    window.speechSynthesis.speak(utter);
  }

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const body: Record<string, unknown> = {
        type,
        domain,
        difficulty,
        num_questions: numQuestions,
        duration_minutes: durationMinutes,
      };
      if (resumeId) body.resume_id = Number(resumeId);
      if (templateId) body.template_id = Number(templateId);
      const iv = await api<Interview>("/api/interviews", {
        method: "POST",
        body: JSON.stringify(body),
      });
      setInterview(iv);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create interview");
    } finally {
      setBusy(false);
    }
  }

  async function handleConsent(e: React.FormEvent) {
    e.preventDefault();
    if (!interview) return;
    setError(null);
    setBusy(true);
    try {
      const updated = await api<Interview>(`/api/interviews/${interview.id}/consent`, {
        method: "POST",
        body: JSON.stringify({
          recording: consentRecording,
          behavioral_analysis: consentBehavioral,
          share_with_recruiters: consentShare,
          acknowledged_limitations: ackLimitations,
        }),
      });
      setInterview(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Consent failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleStart() {
    if (!interview) return;
    setError(null);
    setBusy(true);
    try {
      const res = await api<{
        question: string;
        question_source?: string;
        index: number;
        total: number;
        deadline_seconds: number;
      }>(`/api/interviews/${interview.id}/start`, { method: "POST" });
      setInterview({ ...interview, status: "in_progress" });
      setQuestion(res.question);
      setQuestionSource(res.question_source || "template");
      setQIndex(res.index);
      setTotalQ(res.total);
      setSecondsLeft(res.deadline_seconds);
      setQStartTime(Date.now());
      setFirstInputTime(null);
      if (autoSpeak) speakQuestion(res.question);
      if (interview.consent.recording) {
        startCameraMic();
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to start interview");
    } finally {
      setBusy(false);
    }
  }

  async function handlePauseResume() {
    if (!interview) return;
    setError(null);
    try {
      if (!paused) {
        await api(`/api/interviews/${interview.id}/pause`, { method: "POST" });
        setPaused(true);
        stopDictation();
        if ("speechSynthesis" in window) window.speechSynthesis.cancel();
        if (recorderRef.current?.state === "recording") recorderRef.current.pause();
      } else {
        await api(`/api/interviews/${interview.id}/resume`, { method: "POST" });
        setPaused(false);
        if (recorderRef.current?.state === "paused") recorderRef.current.resume();
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update interview state");
    }
  }

  async function handleSubmitAnswer(e: React.FormEvent) {
    e.preventDefault();
    if (!interview || !transcript.trim() || paused) return;
    setError(null);
    setBusy(true);
    try {
      const durationSec = Math.max(1, (Date.now() - qStartTime) / 1000);
      const hesitationSec = firstInputTime ? Math.max(0, (firstInputTime - qStartTime) / 1000) : null;
      const body: Record<string, unknown> = {
        transcript: transcript.trim(),
        duration_seconds: Number(durationSec.toFixed(1)),
        input_mode: inputMode,
      };
      if (inputMode === "spoken") {
        if (asrConfidence != null) body.asr_confidence = asrConfidence;
        if (pauseCount != null) body.pause_count = pauseCount;
      }
      if (interview.consent.behavioral) {
        const samples = visionSamplesRef.current;
        const avg = (fn: (s: { eye: number; att: number; eng: number }) => number) =>
          samples.length ? Number((samples.reduce((a, b) => a + fn(b), 0) / samples.length).toFixed(3)) : null;
        const sig: Record<string, number> = {};
        const eyeAvg = avg((s) => s.eye);
        const engAvg = avg((s) => s.eng);
        const attAvg = avg((s) => s.att);
        if (eyeAvg != null) sig.eye_contact_ratio = eyeAvg;
        if (engAvg != null) sig.engagement = engAvg;
        if (attAvg != null) sig.attention = attAvg;
        if (hesitationSec != null) sig.hesitation_latency_seconds = Number(hesitationSec.toFixed(1));
        if (Object.keys(sig).length > 0) body.signals = sig;
      }
      visionSamplesRef.current = [];
      const res = await api<{
        metrics: TurnMetrics;
        done: boolean;
        next_question: string | null;
        next_question_source?: string | null;
        index: number;
        difficulty: "easy" | "medium" | "hard";
      }>(`/api/interviews/${interview.id}/answer`, {
        method: "POST",
        body: JSON.stringify(body),
      });
      setHistory((prev) => [...prev, { question, answer: transcript.trim(), source: questionSource }]);
      setLastMetrics(res.metrics);
      setInterview({ ...interview, current_difficulty: res.difficulty });
      setTranscript("");
      setInputMode("typed");
      setAsrConfidence(null);
      setPauseCount(null);
      setFirstInputTime(null);
      setQStartTime(Date.now());
      if (res.done) {
        setDoneQuestions(true);
      } else if (res.next_question) {
        setQuestion(res.next_question);
        setQuestionSource(res.next_question_source || "template");
        setQIndex(res.index);
        if (autoSpeak) speakQuestion(res.next_question);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to submit answer");
    } finally {
      setBusy(false);
    }
  }

  async function handleComplete() {
    if (!interview) return;
    setBusy(true);
    setError(null);
    try {
      stopDictation();
      if ("speechSynthesis" in window) window.speechSynthesis.cancel();
      if (interview.consent.recording && chunksRef.current.length > 0) {
        const blob = new Blob(chunksRef.current, { type: "video/webm" });
        const form = new FormData();
        form.append("file", blob, "recording.webm");
        await api(`/api/interviews/${interview.id}/recording?kind=video`, {
          method: "POST",
          body: form,
        }).catch(() => {});
      }
      stopMedia();
      try {
        await api(`/api/interviews/${interview.id}/complete`, { method: "POST" });
      } catch (postErr) {
        if (postErr instanceof ApiError && postErr.status >= 400 && postErr.status < 500) {
          throw postErr;
        }
        // Recover from transient proxy/network drops while backend finishes Ollama evaluation
        let recovered = false;
        for (let attempt = 0; attempt < 20; attempt++) {
          await new Promise((r) => setTimeout(r, 2500));
          const latest = await api<Interview>(`/api/interviews/${interview.id}`).catch(() => null);
          if (latest?.status === "completed" && latest.evaluation) {
            recovered = true;
            break;
          }
        }
        if (!recovered) {
          await api(`/api/interviews/${interview.id}/complete`, { method: "POST" });
        }
      }
      navigate(`/results?id=${interview.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to complete interview");
    } finally {
      setBusy(false);
    }
  }

  const formatTime = (s: number) => {
    const m = Math.floor(s / 60);
    const rem = s % 60;
    return `${String(m).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
  };

  const aiStateLabel = paused
    ? "Paused"
    : busy
    ? "Thinking..."
    : speaking
    ? "Speaking..."
    : listening
    ? "Listening..."
    : "Ready";

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-[#172033]">Interview Room</h1>
        <p className="text-sm text-[#172033]/65">
          Configure your mock interview, review consent options, and practice with adaptive AI questions.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-[#FF9275] bg-[#FF9275]/20 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {/* Step 1: Create interview */}
      {!interview && (
        <form
          onSubmit={handleCreate}
          data-tour="interview-config"
          className="rounded-2xl border border-[#172033]/12 bg-white p-6 space-y-5"
        >
          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-[#172033]/80 mb-1.5">Interview Type</label>
              <select
                value={type}
                onChange={(e) => setType(e.target.value as any)}
                className="w-full px-3 py-2.5 rounded-lg bg-[#FFFDF5] border border-[#172033]/12 text-sm text-[#172033]"
              >
                <option value="technical">Technical</option>
                <option value="hr">HR</option>
                <option value="behavioral">Behavioral</option>
                <option value="aptitude">Aptitude</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#172033]/80 mb-1.5">Domain / Role</label>
              <input
                type="text"
                required
                value={domain}
                onChange={(e) => setDomain(e.target.value)}
                placeholder="e.g. backend engineering, data science"
                className="w-full px-3 py-2.5 rounded-lg bg-[#FFFDF5] border border-[#172033]/12 text-sm text-[#172033]"
              />
            </div>

            <div data-tour="interview-difficulty">
              <label className="block text-xs font-medium text-[#172033]/80 mb-1.5">Difficulty</label>
              <select
                value={difficulty}
                onChange={(e) => setDifficulty(e.target.value as any)}
                className="w-full px-3 py-2.5 rounded-lg bg-[#FFFDF5] border border-[#172033]/12 text-sm text-[#172033]"
              >
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
              </select>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-[#172033]/80 mb-1.5">Questions</label>
                <input
                  type="number"
                  min={1}
                  max={15}
                  value={numQuestions}
                  onChange={(e) => setNumQuestions(Number(e.target.value))}
                  className="w-full px-3 py-2.5 rounded-lg bg-[#FFFDF5] border border-[#172033]/12 text-sm text-[#172033]"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#172033]/80 mb-1.5">Duration (min)</label>
                <input
                  type="number"
                  min={5}
                  max={90}
                  value={durationMinutes}
                  onChange={(e) => setDurationMinutes(Number(e.target.value))}
                  className="w-full px-3 py-2.5 rounded-lg bg-[#FFFDF5] border border-[#172033]/12 text-sm text-[#172033]"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#172033]/80 mb-1.5">
                Resume (Optional)
              </label>
              <select
                value={resumeId}
                onChange={(e) => setResumeId(e.target.value)}
                className="w-full px-3 py-2.5 rounded-lg bg-[#FFFDF5] border border-[#172033]/12 text-sm text-[#172033]"
              >
                <option value="">None (general questions)</option>
                {resumes.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.filename}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#172033]/80 mb-1.5">
                Recruiter Template (Optional)
              </label>
              <select
                value={templateId}
                onChange={(e) => {
                  const id = e.target.value;
                  setTemplateId(id);
                  const tpl = templates.find((t) => String(t.id) === id);
                  if (tpl) {
                    setType(tpl.type);
                    setDomain(tpl.domain);
                    setDifficulty(tpl.difficulty);
                    setNumQuestions(tpl.num_questions);
                    setDurationMinutes(tpl.duration_minutes);
                  }
                }}
                className="w-full px-3 py-2.5 rounded-lg bg-[#FFFDF5] border border-[#172033]/12 text-sm text-[#172033]"
              >
                <option value="">Custom configuration</option>
                {templates.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name} ({t.type} • {t.difficulty})
                  </option>
                ))}
              </select>
            </div>
          </div>

          <button
            type="submit"
            disabled={busy}
            className="px-5 py-2.5 rounded-lg bg-[#3454D1] hover:bg-[#2742B0] disabled:opacity-50 text-white text-sm font-medium transition-colors"
          >
            {busy ? "Generating personalized questions..." : "Continue to Consent"}
          </button>
        </form>
      )}

      {/* Step 2: Consent gate */}
      {interview && interview.status === "created" && !interview.consent.given && (
        <form
          onSubmit={handleConsent}
          className="rounded-2xl border border-[#172033]/12 bg-white p-6 space-y-5"
        >
          <div className="flex items-start gap-3">
            <AlertTriangle className="w-5 h-5 text-[#B45309] shrink-0 mt-0.5" />
            <div>
              <h2 className="text-lg font-semibold text-[#172033]">Session Consent & Disclosures</h2>
              <p className="text-sm text-[#172033]/65 mt-1">
                Choose what data may be collected during this session. Behavioural indicators are treated as
                supplementary signals only — never as measures of emotion, competence, or honesty.
              </p>
            </div>
          </div>

          <div className="space-y-3 text-sm">
            <label className="flex items-start gap-3 p-3 rounded-xl bg-[#FFFDF5] border border-[#172033]/12 cursor-pointer">
              <input
                type="checkbox"
                checked={consentRecording}
                onChange={(e) => setConsentRecording(e.target.checked)}
                className="mt-1 accent-indigo-500"
              />
              <div>
                <div className="font-medium text-[#172033]">Allow Audio/Video Recording</div>
                <div className="text-xs text-[#172033]/65">
                  Stores local webcam/microphone recording for this session.
                </div>
              </div>
            </label>

            <label className="flex items-start gap-3 p-3 rounded-xl bg-[#FFFDF5] border border-[#172033]/12 cursor-pointer">
              <input
                type="checkbox"
                checked={consentBehavioral}
                onChange={(e) => setConsentBehavioral(e.target.checked)}
                className="mt-1 accent-indigo-500"
              />
              <div>
                <div className="font-medium text-[#172033]">Include Behavioural Indicators</div>
                <div className="text-xs text-[#172033]/65">
                  Allows eye-contact, engagement, attention, and hesitation latency indicators in scoring.
                </div>
              </div>
            </label>

            <label className="flex items-start gap-3 p-3 rounded-xl bg-[#FFFDF5] border border-[#172033]/12 cursor-pointer">
              <input
                type="checkbox"
                checked={consentShare}
                onChange={(e) => setConsentShare(e.target.checked)}
                className="mt-1 accent-indigo-500"
              />
              <div>
                <div className="font-medium text-[#172033]">Share Results with Recruiters</div>
                <div className="text-xs text-[#172033]/65">
                  Only shared sessions are visible to recruiters in candidate analytics and comparisons.
                </div>
              </div>
            </label>

            <label className="flex items-start gap-3 p-3 rounded-xl bg-[#C4B5FD]/25 border border-[#3454D1]/25 cursor-pointer">
              <input
                type="checkbox"
                required
                checked={ackLimitations}
                onChange={(e) => setAckLimitations(e.target.checked)}
                className="mt-1 accent-indigo-500"
              />
              <div>
                <div className="font-medium text-[#172033]">
                  I acknowledge the limitations of automated behavioural & speech analysis *
                </div>
                <div className="text-xs text-[#172033]/65">
                  Required before starting. Heuristic metrics are uncalibrated indicators.
                </div>
              </div>
            </label>
          </div>

          <button
            type="submit"
            disabled={busy || !ackLimitations}
            className="px-5 py-2.5 rounded-lg bg-[#3454D1] hover:bg-[#2742B0] disabled:opacity-50 text-white text-sm font-medium transition-colors"
          >
            {busy ? "Saving..." : "Confirm Consent"}
          </button>
        </form>
      )}

      {/* Step 3: Ready to start */}
      {interview && interview.status === "created" && interview.consent.given && (
        <div className="rounded-2xl border border-[#172033]/12 bg-white p-8 text-center space-y-4">
          <CheckCircle2 className="w-10 h-10 text-[#3454D1] mx-auto" />
          <h2 className="text-xl font-semibold text-[#172033]">Session #{interview.id} Ready</h2>
          <p className="text-sm text-[#172033]/65">
            {interview.num_questions} {interview.type} questions • {interview.domain} •{" "}
            {Math.round(interview.duration_limit_seconds / 60)} minutes
          </p>
          <button
            onClick={handleStart}
            disabled={busy}
            className="inline-flex items-center gap-2 px-6 py-3 rounded-lg bg-[#FBE477] hover:bg-[#F5D954] text-slate-950 font-semibold text-sm transition-colors"
          >
            <Play className="w-4 h-4" />
            {busy ? "Starting..." : "Start Interview"}
          </button>
        </div>
      )}

      {/* Step 4: Active interview */}
      {interview && (interview.status === "in_progress" || interview.status === "paused") && (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#172033]/12 bg-white px-4 py-3">
            <div className="flex flex-wrap items-center gap-3">
              <span className="text-sm font-semibold text-[#172033]">
                Question {Math.min(qIndex + 1, totalQ)} of {totalQ}
              </span>
              <span className="px-2.5 py-0.5 rounded-full text-xs font-medium bg-indigo-500/20 text-[#3454D1] border border-[#3454D1]/25 capitalize">
                {interview.current_difficulty}
              </span>
              <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium bg-[#FBE477]/35 text-[#3454D1] border border-[#172033]/15">
                <Sparkles className="w-3 h-3" />
                {aiStateLabel}
              </span>
            </div>

            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setAutoSpeak((v) => !v)}
                className="p-1.5 rounded-lg bg-[#FBE477]/35 hover:bg-[#FBE477]/35 text-[#172033]/80"
                title={autoSpeak ? "Auto-read enabled" : "Auto-read muted"}
              >
                {autoSpeak ? <Volume2 className="w-4 h-4 text-[#3454D1]" /> : <VolumeX className="w-4 h-4" />}
              </button>
              <button
                type="button"
                onClick={handlePauseResume}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#FBE477]/35 hover:bg-[#FBE477]/35 text-xs text-[#172033]"
              >
                {paused ? <Play className="w-3.5 h-3.5 text-[#3454D1]" /> : <Pause className="w-3.5 h-3.5 text-[#B45309]" />}
                {paused ? "Resume" : "Pause"}
              </button>
              <div className="flex items-center gap-1.5 text-sm font-mono text-[#3454D1]">
                <Clock className="w-4 h-4" />
                {formatTime(secondsLeft)}
              </div>
            </div>
          </div>

          {interview.consent.recording && (
            <div className="rounded-2xl border border-[#172033]/12 bg-white p-4 flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-center gap-4">
                <video
                  ref={videoRef}
                  autoPlay
                  muted
                  playsInline
                  className="w-40 h-28 rounded-lg bg-[#FFFDF5] object-cover border border-[#172033]/12"
                />
                <div className="text-xs text-[#172033]/65 space-y-1">
                  <div className="flex items-center gap-1.5 text-[#172033] font-medium">
                    <Camera className="w-4 h-4 text-[#3454D1]" />
                    {mediaActive ? (paused ? "Recording paused" : "Recording active") : "Camera standby"}
                  </div>
                  <p>Your video/audio stream is recorded locally and uploaded on completion.</p>
                </div>
              </div>
              {mediaActive && (
                <button
                  type="button"
                  onClick={toggleMicMute}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium ${
                    micMuted ? "bg-rose-500/20 text-rose-700" : "bg-[#FBE477]/35 text-[#172033]"
                  }`}
                >
                  {micMuted ? <MicOff className="w-3.5 h-3.5" /> : <Mic className="w-3.5 h-3.5" />}
                  {micMuted ? "Mic Muted" : "Mic Active"}
                </button>
              )}
            </div>
          )}

          {!doneQuestions ? (
            <form
              onSubmit={handleSubmitAnswer}
              className="rounded-2xl border border-[#172033]/12 bg-white p-6 space-y-4"
            >
              <div className="flex items-start justify-between gap-4">
                <div className="space-y-1.5">
                  <span className="inline-block text-[11px] font-medium px-2 py-0.5 rounded bg-indigo-500/15 text-[#3454D1] border border-[#3454D1]/25">
                    {sourceLabel(questionSource)}
                  </span>
                  <h2 className="text-lg font-medium text-[#172033] leading-relaxed">{question}</h2>
                </div>
                <button
                  type="button"
                  onClick={() => speakQuestion(question)}
                  className="p-2 rounded-lg bg-[#FBE477]/35 hover:bg-[#FBE477]/35 text-[#172033] shrink-0"
                  title="Read question aloud"
                >
                  <Volume2 className="w-4 h-4" />
                </button>
              </div>

              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <label className="text-xs font-medium text-[#172033]/65">Your Answer</label>
                  <button
                    type="button"
                    disabled={paused}
                    onClick={toggleDictation}
                    className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-medium transition-colors ${
                      listening
                        ? "bg-rose-500/20 text-rose-700 border border-[#FF9275]"
                        : "bg-[#FBE477]/35 text-[#172033]/80 hover:text-[#172033]"
                    }`}
                  >
                    {listening ? <MicOff className="w-3.5 h-3.5" /> : <Mic className="w-3.5 h-3.5" />}
                    {listening ? "Stop Dictation" : "Voice Dictation"}
                  </button>
                </div>

                <textarea
                  rows={6}
                  required
                  disabled={paused}
                  value={transcript}
                  onChange={(e) => {
                    if (!firstInputTime) setFirstInputTime(Date.now());
                    setTranscript(e.target.value);
                  }}
                  placeholder={paused ? "Interview paused. Click Resume to continue..." : "Type or dictate your response here..."}
                  className="w-full rounded-xl bg-[#FFFDF5] border border-[#172033]/12 p-3.5 text-sm text-[#172033] placeholder-slate-500 focus:outline-none focus:border-indigo-500 disabled:opacity-50"
                />
              </div>

              {interview.consent.behavioral && (
                <div className="rounded-lg bg-[#FFFDF5] border border-[#172033]/12 px-3 py-2 text-xs text-[#172033]/65 flex items-center justify-between">
                  <span>
                    Observable webcam analysis:{" "}
                    <strong className="text-[#172033] capitalize">{visionStatus.replace(/_/g, " ")}</strong>
                  </span>
                  <span className="text-[11px] text-[#172033]/55">
                    {mediaActive ? "Sampling every 5s (MediaPipe)" : "Camera inactive — Unmeasured"}
                  </span>
                </div>
              )}

              <div className="flex items-center justify-between pt-2">
                <button
                  type="button"
                  onClick={handleComplete}
                  disabled={busy || qIndex === 0}
                  className="text-xs text-[#172033]/65 hover:text-[#172033] disabled:opacity-40"
                >
                  End & Evaluate Early
                </button>
                <button
                  type="submit"
                  disabled={busy || paused || !transcript.trim()}
                  className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-[#3454D1] hover:bg-[#2742B0] disabled:opacity-50 text-white text-sm font-medium"
                >
                  <Send className="w-4 h-4" />
                  {busy ? "Thinking..." : "Submit Answer"}
                </button>
              </div>
            </form>
          ) : (
            <div className="rounded-2xl border border-[#172033]/12 bg-white p-8 text-center space-y-4">
              <CheckCircle2 className="w-10 h-10 text-[#3454D1] mx-auto" />
              <h2 className="text-xl font-semibold text-[#172033]">All Questions Answered</h2>
              <p className="text-sm text-[#172033]/65">
                Click below to generate your rubric evaluation and downloadable PDF report.
              </p>
              <button
                onClick={handleComplete}
                disabled={busy}
                className="px-6 py-3 rounded-lg bg-[#FBE477] hover:bg-[#F5D954] text-slate-950 font-semibold text-sm"
              >
                {busy ? "Evaluating..." : "Complete & View Results"}
              </button>
            </div>
          )}

          {lastMetrics && (
            <div className="rounded-xl border border-[#172033]/12 bg-white/50 p-4 flex flex-wrap gap-6 text-xs text-[#172033]/80">
              <div>
                <span className="text-[#172033]/55">Words:</span>{" "}
                <strong className="text-[#172033]">{lastMetrics.words}</strong>
              </div>
              <div>
                <span className="text-[#172033]/55">Pace:</span>{" "}
                <strong className="text-[#172033]">
                  {lastMetrics.wpm != null ? `${Math.round(lastMetrics.wpm)} WPM` : "—"}
                </strong>
              </div>
              <div>
                <span className="text-[#172033]/55">Fillers:</span>{" "}
                <strong className="text-[#172033]">{lastMetrics.fillers}</strong>
              </div>
              <div>
                <span className="text-[#172033]/55">Hedges:</span>{" "}
                <strong className="text-[#172033]">{lastMetrics.hedges}</strong>
              </div>
            </div>
          )}

          {history.length > 0 && (
            <div className="rounded-2xl border border-[#172033]/12 bg-white/50 p-4 space-y-3">
              <div className="text-xs font-semibold uppercase tracking-wider text-[#172033]/65">
                Conversation History ({history.length})
              </div>
              <div className="space-y-2 max-h-60 overflow-y-auto">
                {history.map((h, i) => (
                  <div key={i} className="rounded-lg bg-[#FFFDF5] border border-[#172033]/12 p-3 text-xs space-y-1">
                    <div className="font-medium text-[#3454D1]">Q{i + 1}: {h.question}</div>
                    <div className="text-[#172033]/80">A: {h.answer}</div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
