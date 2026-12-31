import { useState, useEffect, useRef, useCallback } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  Mic,
  Square,
  Video,
  Clock,
  Sparkles,
  Eye,
  Activity,
  SkipForward,
  Send,
  CheckCircle2,
  AlertTriangle,
  BrainCircuit,
  Volume2,
  VolumeX,
} from 'lucide-react';
import api from '../api';
import { getFaceLandmarker, analyzeVideoFrameWithMediaPipe } from '../utils/interviewMonitor';
import { BrandMark, LuminousButton, AIBadge } from '../components/LuminousUI';
import { useConfirm } from '../components/ConfirmProvider';

export default function InterviewRoom() {
  const { id } = useParams();
  const nav = useNavigate();
  const confirm = useConfirm();
  const [isSpeakingTTS, setIsSpeakingTTS] = useState(false);

  const [session, setSession] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [evaluating, setEvaluating] = useState(false);

  const [currentIndex, setCurrentIndex] = useState(0);
  const [candidateAnswer, setCandidateAnswer] = useState('');
  const [liveTranscript, setLiveTranscript] = useState('');
  const [isRecording, setIsRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [speechMetrics, setSpeechMetrics] = useState(null);
  const [timeLeft, setTimeLeft] = useState(120);
  const [elapsedTime, setElapsedTime] = useState(0);

  const [cameraActive, setCameraActive] = useState(false);
  const [micLevel, setMicLevel] = useState(0);
  const [visionMode, setVisionMode] = useState('Initializing Vision...');
  const [liveMonitor, setLiveMonitor] = useState({
    face_detected: false,
    eye_contact: false,
    attention: 0,
    engagement: 0,
    emotion: 'Initializing',
    eyeContactPct: 0,
    framesAnalyzed: 0,
  });

  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const streamRef = useRef(null);
  const videoRecorderRef = useRef(null);
  const videoChunksRef = useRef([]);
  const audioRecorderRef = useRef(null);
  const audioChunksRef = useRef([]);
  const recognitionRef = useRef(null);
  const timerRef = useRef(null);
  const monitorLoopRef = useRef(null);
  const telemetryBufferRef = useRef([]);
  const telemetryStatsRef = useRef({ frames: 0, eyeYes: 0 });
  const landmarkerRef = useRef(null);
  const sessionStartMsRef = useRef(0);
  const audioCtxRef = useRef(null);
  const micIntervalRef = useRef(null);
  const submitRef = useRef(null);

  const flushTelemetry = useCallback(
    async (extraBase64Frame = null) => {
      const batch = [...telemetryBufferRef.current];
      telemetryBufferRef.current = [];
      if (batch.length === 0 && !extraBase64Frame) return;

      try {
        const payload = { samples: batch };
        if (extraBase64Frame) {
          payload.frame_base64 = extraBase64Frame;
          payload.t = Math.round((Date.now() - (sessionStartMsRef.current || Date.now())) / 1000);
        }
        const { data } = await api.post(`/interviews/sessions/${id}/telemetry/`, payload);
        if (data?.frame_analysis && batch.length === 0) {
          const fa = data.frame_analysis;
          telemetryStatsRef.current.frames += 1;
          if (fa.eye_contact) telemetryStatsRef.current.eyeYes += 1;
          setLiveMonitor({
            face_detected: fa.face_detected,
            eye_contact: fa.eye_contact,
            attention: Math.round(fa.attention || 0),
            engagement: Math.round(fa.engagement || 0),
            emotion: fa.emotion || 'Neutral',
            eyeContactPct: Math.round(
              (telemetryStatsRef.current.eyeYes / Math.max(telemetryStatsRef.current.frames, 1)) * 100
            ),
            framesAnalyzed: telemetryStatsRef.current.frames,
          });
        }
      } catch {
        // Non-fatal telemetry warning
      }
    },
    [id]
  );

  const cleanupAllHardware = useCallback(() => {
    clearInterval(timerRef.current);
    clearInterval(monitorLoopRef.current);
    clearInterval(micIntervalRef.current);
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {}
    }
    if (audioRecorderRef.current && audioRecorderRef.current.state !== 'inactive') {
      try {
        audioRecorderRef.current.stop();
      } catch {}
    }
    if (videoRecorderRef.current && videoRecorderRef.current.state !== 'inactive') {
      try {
        videoRecorderRef.current.stop();
      } catch {}
    }
    if (audioCtxRef.current) {
      try {
        audioCtxRef.current.close();
      } catch {}
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
  }, []);

  useEffect(() => {
    sessionStartMsRef.current = Date.now();
    let cancelled = false;

    const fetchSession = async () => {
      try {
        const { data } = await api.get(`/interviews/sessions/${id}/`);
        if (cancelled) return;
        setSession(data);
        const startIdx = Math.min(data.current_question_index || 0, Math.max((data.questions?.length || 1) - 1, 0));
        setCurrentIndex(startIdx);
        setTimeLeft(data.time_limit_per_question || 120);
        const q = data.questions?.[startIdx];
        if (q?.candidate_answer) setCandidateAnswer(q.candidate_answer);
        if (q?.speech_analysis && Object.keys(q.speech_analysis).length > 0) {
          setSpeechMetrics(q.speech_analysis);
        }
      } catch (err) {
        if (!cancelled) setError(err.response?.data?.detail || 'Failed to load interview session.');
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    const startMediaAndVision = async () => {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { width: { ideal: 640 }, height: { ideal: 480 } },
          audio: { echoCancellation: true, noiseSuppression: true },
        });
        if (cancelled) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        streamRef.current = stream;
        setCameraActive(true);
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
        }

        // Start full session video+audio recording
        try {
          videoChunksRef.current = [];
          const vidMime = MediaRecorder.isTypeSupported('video/webm;codecs=vp8,opus')
            ? 'video/webm;codecs=vp8,opus'
            : MediaRecorder.isTypeSupported('video/webm')
            ? 'video/webm'
            : '';
          const vRec = vidMime
            ? new MediaRecorder(stream, { mimeType: vidMime, videoBitsPerSecond: 350000, audioBitsPerSecond: 64000 })
            : new MediaRecorder(stream);
          vRec.ondataavailable = (ev) => {
            if (ev.data && ev.data.size > 0) {
              videoChunksRef.current.push(ev.data);
            }
          };
          vRec.start(1000);
          videoRecorderRef.current = vRec;
        } catch (vidErr) {
          console.warn('Session video MediaRecorder unavailable:', vidErr);
        }

        // Web Audio level meter
        try {
          const AudioCtx = window.AudioContext || window.webkitAudioContext;
          const ctx = new AudioCtx();
          const src = ctx.createMediaStreamSource(stream);
          const analyser = ctx.createAnalyser();
          analyser.fftSize = 256;
          src.connect(analyser);
          audioCtxRef.current = ctx;
          const buf = new Uint8Array(analyser.frequencyBinCount);
          micIntervalRef.current = setInterval(() => {
            analyser.getByteFrequencyData(buf);
            const avg = buf.reduce((a, b) => a + b, 0) / buf.length;
            setMicLevel(Math.min(100, Math.round((avg / 90) * 100)));
          }, 120);
        } catch {
          // Optional level visualizer
        }

        const lm = await getFaceLandmarker();
        if (cancelled) return;
        landmarkerRef.current = lm;
        setVisionMode(lm ? 'MediaPipe FaceLandmarker' : 'OpenCV Vision');

        let lastFlushTs = Date.now();
        monitorLoopRef.current = setInterval(() => {
          if (!videoRef.current || videoRef.current.readyState < 2) return;
          const tSec = Math.round((Date.now() - sessionStartMsRef.current) / 1000);

          if (landmarkerRef.current) {
            const sample = analyzeVideoFrameWithMediaPipe(landmarkerRef.current, videoRef.current, performance.now());
            if (sample) {
              telemetryStatsRef.current.frames += 1;
              if (sample.eye_contact) telemetryStatsRef.current.eyeYes += 1;
              const pct = Math.round((telemetryStatsRef.current.eyeYes / telemetryStatsRef.current.frames) * 100);

              setLiveMonitor({
                ...sample,
                eyeContactPct: pct,
                framesAnalyzed: telemetryStatsRef.current.frames,
              });
              telemetryBufferRef.current.push({ ...sample, t: tSec });
            }

            if (Date.now() - lastFlushTs >= 5000 && telemetryBufferRef.current.length > 0) {
              lastFlushTs = Date.now();
              flushTelemetry();
            }
          } else if (Date.now() - lastFlushTs >= 4000) {
            lastFlushTs = Date.now();
            if (canvasRef.current && videoRef.current) {
              const c = canvasRef.current;
              c.width = 320;
              c.height = 240;
              const ctx2d = c.getContext('2d');
              ctx2d.drawImage(videoRef.current, 0, 0, c.width, c.height);
              const b64 = c.toDataURL('image/jpeg', 0.65);
              flushTelemetry(b64);
            }
          }
        }, 650);
      } catch (err) {
        console.warn('Webcam/Mic permission not granted:', err);
        setVisionMode('Camera Disabled');
      }
    };

    fetchSession();
    startMediaAndVision();

    return () => {
      cancelled = true;
      cleanupAllHardware();
    };
  }, [id, cleanupAllHardware, flushTelemetry]);

  useEffect(() => {
    if (session?.status === 'in_progress' && isRecording) {
      timerRef.current = setInterval(() => {
        setTimeLeft((prev) => (prev <= 1 ? 0 : prev - 1));
        setElapsedTime((prev) => prev + 1);
      }, 1000);
    } else {
      clearInterval(timerRef.current);
    }
    return () => clearInterval(timerRef.current);
  }, [isRecording, session?.status]);

  const stopRecordingAndGetAudioBlob = () => {
    return new Promise((resolve) => {
      setIsRecording(false);
      if (recognitionRef.current) {
        try {
          recognitionRef.current.stop();
        } catch {}
        recognitionRef.current = null;
      }

      const rec = audioRecorderRef.current;
      if (rec && rec.state !== 'inactive') {
        rec.onstop = () => {
          const blob = new Blob(audioChunksRef.current, { type: rec.mimeType || 'audio/webm' });
          resolve(blob.size > 200 ? blob : null);
        };
        rec.stop();
      } else {
        resolve(null);
      }
    });
  };

  const handleStartAnswer = () => {
    setError('');
    setIsRecording(true);
    setLiveTranscript('');

    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SpeechRec) {
      try {
        const rec = new SpeechRec();
        rec.continuous = true;
        rec.interimResults = true;
        rec.lang = 'en-US';
        rec.onresult = (event) => {
          let finalStr = '';
          let interimStr = '';
          for (let i = 0; i < event.results.length; i++) {
            const part = event.results[i][0].transcript;
            if (event.results[i].isFinal) {
              finalStr += part + ' ';
            } else {
              interimStr += part;
            }
          }
          setLiveTranscript((finalStr + interimStr).trim());
        };
        rec.start();
        recognitionRef.current = rec;
      } catch {
        // Optional captioning
      }
    }

    if (streamRef.current) {
      try {
        const audioTracks = streamRef.current.getAudioTracks();
        if (audioTracks.length > 0) {
          const audioStream = new MediaStream(audioTracks);
          audioChunksRef.current = [];
          const mimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
            ? 'audio/webm;codecs=opus'
            : MediaRecorder.isTypeSupported('audio/webm')
            ? 'audio/webm'
            : '';
          const recorder = mimeType
            ? new MediaRecorder(audioStream, { mimeType })
            : new MediaRecorder(audioStream);

          recorder.ondataavailable = (event) => {
            if (event.data && event.data.size > 0) {
              audioChunksRef.current.push(event.data);
            }
          };
          recorder.start(250);
          audioRecorderRef.current = recorder;
        }
      } catch (e) {
        console.warn('Audio MediaRecorder error:', e);
      }
    }
  };

  const runWhisperTranscription = async (audioBlob) => {
    const currentQuestion = session?.questions?.[currentIndex];
    if (!currentQuestion) return null;

    const hintText = (candidateAnswer || liveTranscript || '').trim();
    if (!audioBlob && !hintText) return null;

    setTranscribing(true);
    try {
      const formData = new FormData();
      if (audioBlob) {
        formData.append('audio', audioBlob, `q${currentQuestion.order}_answer.webm`);
      }
      formData.append('duration_seconds', String(Math.max(elapsedTime, 1)));
      if (hintText) {
        formData.append('transcript_hint', hintText);
      }

      const { data } = await api.post(
        `/interviews/sessions/${session.id}/questions/${currentQuestion.id}/transcribe/`,
        formData,
        { headers: { 'Content-Type': 'multipart/form-data' } }
      );

      if (data.transcript) {
        setCandidateAnswer((prev) => {
          const p = prev.trim();
          if (!p) return data.transcript;
          if (data.whisper?.text && !p.includes(data.whisper.text.slice(0, 20))) {
            return data.transcript;
          }
          return prev;
        });
      }
      if (data.speech_analysis && Object.keys(data.speech_analysis).length > 0) {
        setSpeechMetrics(data.speech_analysis);
      }
      return data;
    } catch (e) {
      console.warn('Transcription error:', e);
      return null;
    } finally {
      setTranscribing(false);
    }
  };

  const handlePauseAndTranscribe = async () => {
    const audioBlob = await stopRecordingAndGetAudioBlob();
    await runWhisperTranscription(audioBlob);
  };

  const stopSessionVideoAndGetBlob = () => {
    return new Promise((resolve) => {
      const vRec = videoRecorderRef.current;
      if (vRec && vRec.state !== 'inactive') {
        vRec.onstop = () => {
          const blob = new Blob(videoChunksRef.current, { type: vRec.mimeType || 'video/webm' });
          resolve(blob.size > 500 ? blob : null);
        };
        vRec.stop();
      } else if (videoChunksRef.current.length > 0) {
        const blob = new Blob(videoChunksRef.current, { type: 'video/webm' });
        resolve(blob.size > 500 ? blob : null);
      } else {
        resolve(null);
      }
    });
  };

  const finalizeAndEvaluateSession = async (sessionId) => {
    setEvaluating(true);
    try {
      await flushTelemetry();
      const videoBlob = await stopSessionVideoAndGetBlob();
      if (videoBlob) {
        try {
          const fd = new FormData();
          fd.append('recording', videoBlob, `session_${sessionId}.webm`);
          await api.post(`/interviews/sessions/${sessionId}/recording/`, fd, {
            headers: { 'Content-Type': 'multipart/form-data' },
          });
        } catch (upErr) {
          console.warn('Video recording upload warning:', upErr);
        }
      }
      cleanupAllHardware();
      await api.post(`/interviews/sessions/${sessionId}/evaluate/`);
      nav(`/interview/report/${sessionId}`);
    } catch {
      nav(`/interview/report/${sessionId}`);
    } finally {
      setEvaluating(false);
    }
  };

  const handleSubmitAnswer = async (answerStatus = 'answered') => {
    if (submitting || evaluating) return;
    setSubmitting(true);
    setError('');

    const audioBlob = await stopRecordingAndGetAudioBlob();
    const currentQuestion = session.questions[currentIndex];
    let finalAnswerText = candidateAnswer.trim();

    try {
      if (answerStatus === 'answered' && (audioBlob || (!speechMetrics && (finalAnswerText || liveTranscript.trim())))) {
        const transRes = await runWhisperTranscription(audioBlob);
        if (transRes?.transcript && !finalAnswerText) {
          finalAnswerText = transRes.transcript;
        }
      } else {
        await flushTelemetry();
      }

      const payload = {
        candidate_answer: finalAnswerText || liveTranscript.trim(),
        transcript: finalAnswerText || liveTranscript.trim(),
        time_taken_seconds: elapsedTime,
        status: answerStatus,
      };

      const { data } = await api.post(
        `/interviews/sessions/${session.id}/questions/${currentQuestion.id}/answer/`,
        payload
      );

      setSession(data);
      setCandidateAnswer('');
      setLiveTranscript('');
      setSpeechMetrics(null);
      setElapsedTime(0);
      setTimeLeft(data.time_limit_per_question || 120);

      const nextIdx = currentIndex + 1;
      if (data.status === 'completed' || nextIdx >= data.questions.length) {
        await finalizeAndEvaluateSession(data.id);
      } else {
        setCurrentIndex(nextIdx);
      }
    } catch {
      setError('Failed to record answer. Please try again.');
    } finally {
      setSubmitting(false);
    }
  };

  useEffect(() => {
    submitRef.current = handleSubmitAnswer;
  });

  useEffect(() => {
    if (isRecording && timeLeft === 0 && !submitting && !evaluating && submitRef.current) {
      submitRef.current('answered');
    }
  }, [isRecording, timeLeft, submitting, evaluating]);

  const handleToggleReadAloud = (text) => {
    if (!('speechSynthesis' in window) || !text) return;
    if (isSpeakingTTS) {
      window.speechSynthesis.cancel();
      setIsSpeakingTTS(false);
      return;
    }
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.rate = 0.98;
    utter.onend = () => setIsSpeakingTTS(false);
    utter.onerror = () => setIsSpeakingTTS(false);
    setIsSpeakingTTS(true);
    window.speechSynthesis.speak(utter);
  };

  const handleEndEarly = async () => {
    const ok = await confirm({
      title: 'Finish Interview & Score?',
      message: 'This will stop recording, upload your session video, and trigger the AI Assessment Report right now.',
      confirmLabel: 'Finish & Score',
      variant: 'primary',
    });
    if (!ok) return;
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    await stopRecordingAndGetAudioBlob();
    await finalizeAndEvaluateSession(session.id);
  };

  if (loading || evaluating) {
    return (
      <div className="min-h-screen bg-dark-gradient text-white flex items-center justify-center p-6">
        <div className="luminous-glass-dark rounded-3xl p-8 text-center space-y-4 max-w-md shadow-2xl">
          <div className="w-12 h-12 rounded-2xl bg-ai-gradient flex items-center justify-center mx-auto shadow-lg">
            <BrainCircuit className="w-6 h-6 text-white animate-pulse" />
          </div>
          <div className="font-display text-lg font-bold">
            {evaluating ? 'Running Luminous AI Scoring Engine...' : 'Preparing Live Interview Room...'}
          </div>
          {evaluating && (
            <p className="text-xs text-[#9AA2B2] leading-relaxed">
              Evaluating speech clarity, WPM pace, filler frequency, grammar, eye contact, facial expressions, and technical rubric coverage.
            </p>
          )}
        </div>
      </div>
    );
  }

  if (error && !session) {
    return (
      <div className="min-h-screen bg-dark-gradient text-white flex items-center justify-center p-4">
        <div className="luminous-glass-dark p-7 rounded-2xl max-w-md w-full text-center space-y-4">
          <AlertTriangle className="w-9 h-9 text-[#F5B94C] mx-auto" />
          <h2 className="font-display text-lg font-bold">Interview Session Error</h2>
          <p className="text-xs text-[#9AA2B2]">{error}</p>
          <Link to="/interview/setup" className="inline-block">
            <LuminousButton variant="primary">Return to Setup</LuminousButton>
          </Link>
        </div>
      </div>
    );
  }

  if (session?.status === 'completed') {
    const answeredCount = session.questions.filter((q) => q.status === 'answered').length;
    return (
      <div className="min-h-screen bg-dark-gradient text-white flex items-center justify-center p-4">
        <div className="luminous-glass-dark p-8 rounded-3xl max-w-lg w-full text-center space-y-6 shadow-2xl">
          <div className="w-16 h-16 rounded-2xl bg-[#20BFA5]/20 text-[#20BFA5] flex items-center justify-center mx-auto border border-[#20BFA5]/30">
            <CheckCircle2 className="w-8 h-8" />
          </div>
          <div>
            <h2 className="font-display text-2xl font-bold tracking-tight">Interview Session Completed</h2>
            <p className="text-xs text-[#9AA2B2] mt-1">
              {session.target_role} • {session.interview_type.toUpperCase()}
            </p>
          </div>

          <div className="grid grid-cols-3 gap-3 bg-white/5 p-4 rounded-2xl border border-white/10 text-left">
            <div>
              <div className="text-[11px] text-[#9AA2B2]">Questions</div>
              <div className="text-xl font-bold text-white tabular-nums">{session.total_questions}</div>
            </div>
            <div>
              <div className="text-[11px] text-[#9AA2B2]">Answered</div>
              <div className="text-xl font-bold text-[#20BFA5] tabular-nums">{answeredCount}</div>
            </div>
            <div>
              <div className="text-[11px] text-[#9AA2B2]">Eye Contact</div>
              <div className="text-xl font-bold text-[#38BDF8] tabular-nums">
                {session.monitoring_metrics?.eye_contact_percentage ?? 0}%
              </div>
            </div>
          </div>

          <div className="flex flex-col sm:flex-row gap-3">
            <Link to={`/interview/report/${session.id}`} className="flex-1">
              <LuminousButton variant="ai" className="w-full py-3">
                View AI Evaluation Report
              </LuminousButton>
            </Link>
            <Link to="/dashboard">
              <LuminousButton variant="dark" className="w-full sm:w-auto py-3">
                Dashboard
              </LuminousButton>
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const currentQ = session.questions[currentIndex] || session.questions[0];

  const emotionColors = {
    Confident: 'bg-[#20BFA5]/20 text-[#20BFA5] border-[#20BFA5]/40',
    Happy: 'bg-[#38BDF8]/20 text-[#38BDF8] border-[#38BDF8]/40',
    Focused: 'bg-[#635BEB]/25 text-[#C4C0FF] border-[#635BEB]/50',
    Neutral: 'bg-white/10 text-[#E8EAF2] border-white/15',
    Nervous: 'bg-[#F5B94C]/20 text-[#F5B94C] border-[#F5B94C]/40',
    Distracted: 'bg-[#F47C88]/20 text-[#F47C88] border-[#F47C88]/40',
    'No Face Detected': 'bg-[#F47C88]/20 text-[#F47C88] border-[#F47C88]/40',
  };

  return (
    <div className="min-h-screen bg-[#15172B] text-white flex flex-col relative overflow-x-hidden">
      <div className="fixed inset-0 bg-fine-grid-dark opacity-45 pointer-events-none" />
      <div
        className="fixed -top-40 right-10 w-[500px] h-[500px] rounded-full blur-3xl opacity-20 pointer-events-none"
        style={{ background: 'radial-gradient(circle, #635BEB 0%, transparent 70%)' }}
      />
      <canvas ref={canvasRef} className="hidden" />

      {/* Top Glassmorphic Studio Header */}
      <header className="relative z-10 bg-[#15172B]/85 backdrop-blur-md border-b border-white/10 px-6 py-3.5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-4">
          <Link to="/dashboard">
            <BrandMark dark compact />
          </Link>
          <div>
            <h1 className="font-display text-sm font-bold text-white flex items-center gap-2 flex-wrap">
              <span>{session.target_role}</span>
              <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-[#635BEB]/25 text-[#C7C4FF] border border-[#635BEB]/40 capitalize">
                {session.interview_type}
              </span>
              <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-white/10 text-[#9AA2B2] capitalize">
                {session.difficulty}
              </span>
            </h1>
            <p className="text-[11px] text-[#9AA2B2] flex items-center gap-1.5 mt-0.5">
              <Sparkles className="w-3 h-3 text-[#38BDF8]" />
              {visionMode} • Groq Whisper STT Active
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <div className="text-xs font-semibold text-[#E8EAF2] bg-white/8 px-3 py-1.5 rounded-xl border border-white/10 tabular-nums">
            Question {currentIndex + 1} / {session.total_questions}
          </div>

          <div
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-mono font-bold border tabular-nums transition ${
              timeLeft < 30
                ? 'bg-[#F47C88]/20 text-[#F47C88] border-[#F47C88]/40'
                : 'bg-white/8 text-[#38BDF8] border-white/15'
            }`}
          >
            <Clock className="w-3.5 h-3.5" />
            <span>
              {Math.floor(timeLeft / 60)}:{(timeLeft % 60).toString().padStart(2, '0')}
            </span>
          </div>

          <LuminousButton
            type="button"
            variant="danger"
            onClick={handleEndEarly}
            className="py-1.5 px-3 text-xs"
          >
            Finish &amp; Score
          </LuminousButton>
        </div>
      </header>

      {error && (
        <div className="relative z-10 max-w-7xl w-full mx-auto px-6 pt-4">
          <div className="p-3 bg-[#F47C88]/15 border border-[#F47C88]/35 rounded-xl text-[#FFB8C0] text-xs">
            {error}
          </div>
        </div>
      )}

      {/* Main Two-Column Studio Workspace */}
      <div className="relative z-10 flex-1 max-w-7xl w-full mx-auto p-4 sm:p-6 grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Primary Focus: Question Prompt & Spoken Response Studio (7 Cols) */}
        <div className="lg:col-span-7 space-y-5">
          {/* AI Question Prompt Card */}
          <motion.div
            key={currentQ?.id}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            className="rounded-2xl bg-[#1E213C]/90 border border-white/12 p-6 shadow-2xl space-y-4"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-3">
                {/* Pulsing AI Voice Orb */}
                <div className="relative flex items-center justify-center w-8 h-8">
                  {(isRecording || transcribing || isSpeakingTTS) && (
                    <span className="absolute inset-0 rounded-full bg-[#38BDF8]/35 animate-ping" />
                  )}
                  <span className="relative w-7 h-7 rounded-full bg-ai-gradient flex items-center justify-center shadow-[0_0_16px_rgba(56,189,248,0.45)]">
                    <BrainCircuit className="w-3.5 h-3.5 text-white" />
                  </span>
                </div>
                <AIBadge tone="dark">Question #{currentQ?.order || currentIndex + 1}</AIBadge>
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => handleToggleReadAloud(currentQ?.question_text)}
                  className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-white/8 hover:bg-white/15 border border-white/10 text-[11px] font-semibold text-[#E8EAF2] transition cursor-pointer"
                  title="Read question aloud"
                >
                  {isSpeakingTTS ? (
                    <>
                      <VolumeX className="w-3.5 h-3.5 text-[#F47C88]" /> Stop Audio
                    </>
                  ) : (
                    <>
                      <Volume2 className="w-3.5 h-3.5 text-[#38BDF8]" /> Read Aloud
                    </>
                  )}
                </button>
                <span className="text-xs text-[#9AA2B2] capitalize">
                  {currentQ?.question_type}
                </span>
              </div>
            </div>

            <h2 className="font-display text-lg sm:text-xl font-semibold text-white leading-snug">
              {currentQ?.question_text}
            </h2>

            {currentQ?.expected_answer_points && currentQ.expected_answer_points.length > 0 && (
              <details className="text-xs text-[#9AA2B2] bg-[#15172B]/70 p-3.5 rounded-xl border border-white/10">
                <summary className="cursor-pointer font-semibold text-[#E8EAF2]">
                  Rubric Focus Key Points
                </summary>
                <ul className="list-disc list-inside mt-2 space-y-1 text-[#9AA2B2]">
                  {currentQ.expected_answer_points.map((pt, i) => (
                    <li key={i}>{pt}</li>
                  ))}
                </ul>
              </details>
            )}
          </motion.div>

          {/* Response & Speech Diagnostics Card */}
          <div className="rounded-2xl bg-[#1E213C]/90 border border-white/12 p-6 shadow-2xl space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <label className="text-xs font-bold text-[#E8EAF2] uppercase tracking-wider flex items-center gap-2">
                <Mic className="w-3.5 h-3.5 text-[#38BDF8]" />
                Spoken Transcript &amp; Notes
              </label>

              <div className="flex items-center gap-3">
                <div className="flex items-center gap-1.5 text-[11px] text-[#9AA2B2]">
                  <span>Mic</span>
                  <div className="w-16 h-1.5 bg-white/10 rounded-full overflow-hidden">
                    <div
                      className={`h-full transition-all duration-100 ${
                        micLevel > 50 ? 'bg-[#20BFA5]' : micLevel > 15 ? 'bg-[#38BDF8]' : 'bg-white/30'
                      }`}
                      style={{ width: `${micLevel}%` }}
                    />
                  </div>
                </div>

                {isRecording ? (
                  <span className="inline-flex items-center gap-1.5 text-xs text-[#F47C88] bg-[#F47C88]/20 border border-[#F47C88]/30 px-2.5 py-0.5 rounded-full font-semibold tabular-nums">
                    <span className="w-2 h-2 rounded-full bg-[#F47C88] animate-pulse" />
                    REC {elapsedTime}s
                  </span>
                ) : (
                  <span className="text-xs text-[#9AA2B2]">Press Start Speaking</span>
                )}
              </div>
            </div>

            {(isRecording || liveTranscript) && (
              <div className="luminous-glass-dark rounded-xl p-3 text-xs space-y-1 border border-[#38BDF8]/30">
                <div className="text-[10px] font-bold uppercase tracking-wider text-[#38BDF8]">
                  Live Captions
                </div>
                <p className="text-[#E8EAF2] italic">
                  {liveTranscript || 'Listening... speak naturally into your microphone.'}
                </p>
              </div>
            )}

            <textarea
              rows={5}
              value={candidateAnswer}
              onChange={(e) => setCandidateAnswer(e.target.value)}
              placeholder="Your Groq Whisper speech transcript appears here automatically after recording, or you can type/edit notes directly..."
              className="w-full bg-[#15172B] border border-white/12 rounded-xl p-4 text-sm text-white focus:outline-none focus:ring-2 focus:ring-[#635BEB] placeholder-[#737B91]"
            />

            {transcribing && (
              <div className="p-3 rounded-xl bg-[#635BEB]/20 border border-[#635BEB]/40 text-xs text-[#C7C4FF] flex items-center gap-2">
                <span className="w-3.5 h-3.5 border-2 border-[#38BDF8] border-t-transparent rounded-full animate-spin" />
                Transcribing via Groq Whisper &amp; running communication diagnostics...
              </div>
            )}

            {speechMetrics && !transcribing && (
              <div className="p-4 rounded-xl bg-[#15172B]/85 border border-white/10 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-bold uppercase tracking-wider text-[#20BFA5]">
                    Communication Diagnostics
                  </span>
                  <span className="text-xs font-bold text-white tabular-nums">
                    Score: {speechMetrics.communication_score}/100
                  </span>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                  <div className="bg-white/5 p-2.5 rounded-xl border border-white/10">
                    <div className="text-[10px] text-[#9AA2B2]">Pace</div>
                    <div className="font-bold text-[#38BDF8] tabular-nums">
                      {speechMetrics.wpm} WPM
                    </div>
                  </div>
                  <div className="bg-white/5 p-2.5 rounded-xl border border-white/10">
                    <div className="text-[10px] text-[#9AA2B2]">Fillers</div>
                    <div className={`font-bold tabular-nums ${speechMetrics.filler_count > 3 ? 'text-[#F5B94C]' : 'text-[#20BFA5]'}`}>
                      {speechMetrics.filler_count} ({speechMetrics.filler_rate_pct}%)
                    </div>
                  </div>
                  <div className="bg-white/5 p-2.5 rounded-xl border border-white/10">
                    <div className="text-[10px] text-[#9AA2B2]">Grammar</div>
                    <div className="font-bold text-white tabular-nums">{speechMetrics.grammar_score}%</div>
                  </div>
                  <div className="bg-white/5 p-2.5 rounded-xl border border-white/10">
                    <div className="text-[10px] text-[#9AA2B2]">Pronunciation</div>
                    <div className="font-bold text-white tabular-nums">{speechMetrics.pronunciation_score}%</div>
                  </div>
                </div>
                {speechMetrics.filler_words && Object.keys(speechMetrics.filler_words).length > 0 && (
                  <div className="flex items-center gap-1.5 flex-wrap text-[11px] text-[#F5B94C]">
                    <span className="text-[#9AA2B2]">Detected Fillers:</span>
                    {Object.entries(speechMetrics.filler_words).map(([word, count]) => (
                      <span key={word} className="px-2 py-0.5 bg-[#F5B94C]/15 border border-[#F5B94C]/30 rounded-md">
                        &quot;{word}&quot; ×{count}
                      </span>
                    ))}
                  </div>
                )}
                {speechMetrics.grammar_issues && speechMetrics.grammar_issues.length > 0 && (
                  <div className="text-[11px] text-[#E8EAF2] bg-white/5 p-2.5 rounded-lg border border-white/10 space-y-0.5">
                    <span className="text-[#9AA2B2] font-semibold">Grammar Feedback:</span>
                    <ul className="list-disc list-inside">
                      {speechMetrics.grammar_issues.map((gi, idx) => (
                        <li key={idx}>{gi}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {speechMetrics.communication_summary && (
                  <p className="text-[11px] text-[#9AA2B2] italic">{speechMetrics.communication_summary}</p>
                )}
              </div>
            )}

            {/* Answer Controls with soft glowing primary accent */}
            <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
              <div>
                {!isRecording ? (
                  <LuminousButton
                    type="button"
                    variant="ai"
                    icon={Mic}
                    disabled={transcribing || submitting}
                    onClick={handleStartAnswer}
                    className="shadow-[0_0_24px_rgba(56,189,248,0.32)]"
                  >
                    Start Speaking
                  </LuminousButton>
                ) : (
                  <LuminousButton
                    type="button"
                    variant="danger"
                    icon={Square}
                    onClick={handlePauseAndTranscribe}
                    className="shadow-[0_0_22px_rgba(244,124,136,0.35)]"
                  >
                    Stop &amp; Transcribe (Whisper)
                  </LuminousButton>
                )}
              </div>

              <div className="flex items-center gap-2">
                <LuminousButton
                  type="button"
                  variant="dark"
                  icon={SkipForward}
                  disabled={submitting || evaluating}
                  onClick={() => handleSubmitAnswer('skipped')}
                >
                  Skip
                </LuminousButton>

                <LuminousButton
                  type="button"
                  variant="primary"
                  icon={Send}
                  loading={submitting}
                  disabled={submitting || transcribing || evaluating}
                  onClick={() => handleSubmitAnswer('answered')}
                >
                  {submitting
                    ? 'Saving...'
                    : currentIndex + 1 === session.total_questions
                    ? 'Submit & Generate Report'
                    : 'Save & Next'}
                </LuminousButton>
              </div>
            </div>
          </div>
        </div>

        {/* Secondary Focus: Clean Video Container & AI Observations Overlay (5 Cols) */}
        <div className="lg:col-span-5 space-y-5">
          <div className="rounded-2xl bg-[#1E213C]/90 border border-white/12 p-4 shadow-2xl space-y-3.5">
            <div className="flex items-center justify-between text-xs font-semibold text-[#E8EAF2]">
              <span className="flex items-center gap-2">
                <Video className="w-4 h-4 text-[#38BDF8]" />
                Candidate Video Stream
              </span>
              <span
                className={`text-[11px] px-2.5 py-0.5 rounded-full border ${
                  emotionColors[liveMonitor.emotion] || emotionColors.Neutral
                }`}
              >
                {liveMonitor.emotion}
              </span>
            </div>

            <div className="relative aspect-video bg-[#0B0D1A] rounded-xl overflow-hidden border border-white/10">
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                className="w-full h-full object-cover -scale-x-100"
              />
              {/* Delicate Dashed Eye-Level Face Guide Oval */}
              {cameraActive && (
                <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
                  <div
                    className={`w-[36%] h-[68%] rounded-full border-2 border-dashed transition-colors duration-300 ${
                      liveMonitor.eye_contact
                        ? 'border-[#20BFA5]/65 shadow-[0_0_24px_rgba(32,191,165,0.18)]'
                        : 'border-[#F5B94C]/55'
                    }`}
                  />
                </div>
              )}
              {isRecording && (
                <div className="absolute top-3 left-3 bg-[#F47C88] text-white text-[10px] font-bold px-2.5 py-0.5 rounded-full shadow flex items-center gap-1.5">
                  <span className="w-1.5 h-1.5 rounded-full bg-white animate-pulse" />
                  REC
                </div>
              )}
              {cameraActive && (
                <div
                  className={`luminous-glass-dark absolute bottom-3 left-3 px-3 py-1.5 rounded-xl text-[11px] font-semibold flex items-center gap-1.5 ${
                    liveMonitor.eye_contact ? 'text-[#20BFA5]' : 'text-[#F5B94C]'
                  }`}
                >
                  <Eye className="w-3.5 h-3.5" />
                  {liveMonitor.face_detected
                    ? liveMonitor.eye_contact
                      ? 'Eye Contact Centered'
                      : 'Look Toward Camera'
                    : 'Center Face in Frame'}
                </div>
              )}
            </div>

            {/* Secondary AI Observations Strip */}
            <div className="grid grid-cols-3 gap-2.5">
              <div className="bg-[#15172B] p-3 rounded-xl border border-white/10">
                <div className="text-[10px] text-[#9AA2B2] flex items-center gap-1">
                  <Eye className="w-3 h-3 text-[#20BFA5]" /> Eye Contact
                </div>
                <div className="text-sm font-bold text-[#20BFA5] mt-0.5 tabular-nums">
                  {liveMonitor.eyeContactPct}%
                </div>
              </div>
              <div className="bg-[#15172B] p-3 rounded-xl border border-white/10">
                <div className="text-[10px] text-[#9AA2B2] flex items-center gap-1">
                  <Activity className="w-3 h-3 text-[#38BDF8]" /> Attention
                </div>
                <div className="text-sm font-bold text-[#38BDF8] mt-0.5 tabular-nums">
                  {liveMonitor.attention}%
                </div>
              </div>
              <div className="bg-[#15172B] p-3 rounded-xl border border-white/10">
                <div className="text-[10px] text-[#9AA2B2] flex items-center gap-1">
                  <Sparkles className="w-3 h-3 text-[#7957E8]" /> Engagement
                </div>
                <div className="text-sm font-bold text-[#C7C4FF] mt-0.5 tabular-nums">
                  {liveMonitor.engagement}%
                </div>
              </div>
            </div>
          </div>

          {/* Question Stepper */}
          <div className="rounded-2xl bg-[#1E213C]/90 border border-white/12 p-5 shadow-2xl space-y-3">
            <h3 className="text-xs font-bold text-[#E8EAF2] uppercase tracking-wider tabular-nums">
              Session Progress ({session.questions.filter((q) => q.status !== 'unanswered').length}/{session.total_questions})
            </h3>

            <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
              {session.questions.map((q, idx) => (
                <div
                  key={q.id}
                  onClick={() => {
                    setCurrentIndex(idx);
                    setCandidateAnswer(q.candidate_answer || '');
                    setSpeechMetrics(
                      q.speech_analysis && Object.keys(q.speech_analysis).length > 0 ? q.speech_analysis : null
                    );
                  }}
                  className={`p-3 rounded-xl border text-xs cursor-pointer transition flex items-center justify-between ${
                    idx === currentIndex
                      ? 'bg-[#635BEB]/25 border-[#635BEB] text-white font-semibold'
                      : q.status === 'answered'
                      ? 'bg-[#20BFA5]/10 border-[#20BFA5]/30 text-[#20BFA5]'
                      : q.status === 'skipped'
                      ? 'bg-white/5 border-white/10 text-[#737B91]'
                      : 'bg-[#15172B] border-white/10 text-[#9AA2B2] hover:border-white/25'
                  }`}
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="font-mono tabular-nums">Q{q.order}</span>
                    <span className="truncate">{q.question_text}</span>
                  </div>
                  <div className="shrink-0 ml-2">
                    {q.status === 'answered' && <CheckCircle2 className="w-3.5 h-3.5 text-[#20BFA5]" />}
                    {q.status === 'skipped' && <span className="text-[11px] text-[#737B91]">Skipped</span>}
                    {idx === currentIndex && <span className="text-[11px] text-[#38BDF8] font-bold">Active</span>}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
