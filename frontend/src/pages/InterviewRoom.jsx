import { useState, useEffect, useRef, useCallback } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import api from '../api';
import { getFaceLandmarker, analyzeVideoFrameWithMediaPipe } from '../utils/interviewMonitor';

export default function InterviewRoom() {
  const { id } = useParams();
  const nav = useNavigate();

  const [session, setSession] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [evaluating, setEvaluating] = useState(false);

  // Active question & answer state
  const [currentIndex, setCurrentIndex] = useState(0);
  const [candidateAnswer, setCandidateAnswer] = useState('');
  const [liveTranscript, setLiveTranscript] = useState('');
  const [isRecording, setIsRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [speechMetrics, setSpeechMetrics] = useState(null);
  const [timeLeft, setTimeLeft] = useState(120);
  const [elapsedTime, setElapsedTime] = useState(0);

  // Live AI Vision & Audio Monitoring state
  const [cameraActive, setCameraActive] = useState(false);
  const [micLevel, setMicLevel] = useState(0);
  const [visionMode, setVisionMode] = useState('Initializing...');
  const [liveMonitor, setLiveMonitor] = useState({
    face_detected: false,
    eye_contact: false,
    attention: 0,
    engagement: 0,
    emotion: 'Initializing',
    eyeContactPct: 0,
    framesAnalyzed: 0,
  });

  // Media & Hardware Refs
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

  // Flush visual telemetry to backend periodically
  const flushTelemetry = useCallback(async (extraBase64Frame = null) => {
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
      // Non-fatal: avoid disrupting interview flow
    }
  }, [id]);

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

        // Start full session video+audio recording for Milestone 2/3 session storage & playback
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

        // Initialize Web Audio volume meter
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
          // Ignore AudioContext restriction if blocked
        }

        // Load MediaPipe FaceLandmarker for real-time Emotion + Eye-Contact + Attention tracking
        const lm = await getFaceLandmarker();
        if (cancelled) return;
        landmarkerRef.current = lm;
        setVisionMode(lm ? 'MediaPipe FaceLandmarker (Live)' : 'OpenCV Backend Vision');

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

  // Countdown tick effect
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

    // Start Browser Web Speech Recognition for real-time instant captioning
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
        // Browser speech API optional; Groq Whisper remains primary server transcriber
      }
    }

    // Start Audio MediaRecorder for Groq Whisper Speech-to-Text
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

  const handlePauseAndTranscribe = async () => {
    const audioBlob = await stopRecordingAndGetAudioBlob();
    await runWhisperTranscription(audioBlob);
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

  const submitRef = useRef(null);

  // Auto-submit when timer reaches zero while recording
  useEffect(() => {
    submitRef.current = handleSubmitAnswer;
  });

  useEffect(() => {
    if (isRecording && timeLeft === 0 && !submitting && !evaluating && submitRef.current) {
      submitRef.current('answered');
    }
  }, [isRecording, timeLeft, submitting, evaluating]);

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
      // Transcribe & analyze audio via Groq Whisper before saving answer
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

  const handleEndEarly = async () => {
    if (!window.confirm('Conclude interview now and generate your AI Assessment Report?')) {
      return;
    }
    await stopRecordingAndGetAudioBlob();
    await finalizeAndEvaluateSession(session.id);
  };

  if (loading || evaluating) {
    return (
      <div className="min-h-screen bg-slate-900 text-white flex items-center justify-center p-6">
        <div className="text-center space-y-4 max-w-md">
          <div className="w-12 h-12 border-4 border-blue-500 border-t-transparent rounded-full animate-spin mx-auto"></div>
          <div className="text-lg font-bold text-slate-100">
            {evaluating ? 'Running AI Scoring & Feedback Engine...' : 'Entering interview room...'}
          </div>
          {evaluating && (
            <p className="text-xs text-slate-400 leading-relaxed">
              Evaluating speech pace (WPM), filler-word frequency, grammar, eye contact, facial emotions, and technical relevance against rubric parameters.
            </p>
          )}
        </div>
      </div>
    );
  }

  if (error && !session) {
    return (
      <div className="min-h-screen bg-slate-900 text-white flex items-center justify-center p-4">
        <div className="bg-slate-800 p-6 rounded-2xl max-w-md w-full text-center space-y-4 border border-slate-700">
          <div className="text-3xl">⚠️</div>
          <h2 className="text-lg font-bold">Interview Session Error</h2>
          <p className="text-sm text-slate-400">{error}</p>
          <Link
            to="/interview/setup"
            className="inline-block py-2.5 px-6 bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold rounded-xl transition"
          >
            Return to Setup
          </Link>
        </div>
      </div>
    );
  }

  if (session?.status === 'completed') {
    const answeredCount = session.questions.filter((q) => q.status === 'answered').length;
    return (
      <div className="min-h-screen bg-slate-900 text-white flex items-center justify-center p-4">
        <div className="bg-slate-800/90 backdrop-blur-md p-8 rounded-3xl max-w-lg w-full text-center space-y-6 border border-slate-700 shadow-2xl">
          <div className="w-16 h-16 rounded-2xl bg-emerald-500/20 text-emerald-400 flex items-center justify-center text-3xl mx-auto border border-emerald-500/30">
            ✓
          </div>
          <div>
            <h2 className="text-2xl font-bold tracking-tight">Mock Interview Completed!</h2>
            <p className="text-sm text-slate-400 mt-1">
              {session.target_role} • {session.interview_type.toUpperCase()}
            </p>
          </div>

          <div className="grid grid-cols-3 gap-3 bg-slate-900/50 p-4 rounded-2xl border border-slate-700/50 text-left">
            <div>
              <div className="text-xs text-slate-400">Questions</div>
              <div className="text-xl font-bold text-slate-100">{session.total_questions}</div>
            </div>
            <div>
              <div className="text-xs text-slate-400">Answered</div>
              <div className="text-xl font-bold text-emerald-400">{answeredCount}</div>
            </div>
            <div>
              <div className="text-xs text-slate-400">Eye Contact</div>
              <div className="text-xl font-bold text-blue-400">
                {session.monitoring_metrics?.eye_contact_percentage ?? 0}%
              </div>
            </div>
          </div>

          <div className="flex flex-col sm:flex-row gap-3">
            <Link
              to={`/interview/report/${session.id}`}
              className="flex-1 py-3 px-4 bg-emerald-600 hover:bg-emerald-500 rounded-xl text-xs font-bold transition text-center shadow-lg"
            >
              View AI Evaluation Report →
            </Link>
            <Link
              to="/dashboard"
              className="py-3 px-4 bg-slate-700 hover:bg-slate-600 rounded-xl text-xs font-bold transition text-center"
            >
              Dashboard
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const currentQ = session.questions[currentIndex] || session.questions[0];

  const emotionColors = {
    Confident: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40',
    Happy: 'bg-blue-500/20 text-blue-300 border-blue-500/40',
    Focused: 'bg-indigo-500/20 text-indigo-300 border-indigo-500/40',
    Neutral: 'bg-slate-700/60 text-slate-300 border-slate-600',
    Nervous: 'bg-amber-500/20 text-amber-300 border-amber-500/40',
    Distracted: 'bg-rose-500/20 text-rose-300 border-rose-500/40',
    'No Face Detected': 'bg-rose-500/20 text-rose-300 border-rose-500/40',
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      {/* Hidden canvas for OpenCV snapshot fallback */}
      <canvas ref={canvasRef} className="hidden" />

      {/* Top Bar */}
      <header className="bg-slate-900 border-b border-slate-800 px-6 py-3.5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link to="/dashboard" className="h-8 w-8 rounded-lg bg-blue-600 flex items-center justify-center font-bold text-sm text-white">
            S
          </Link>
          <div>
            <h1 className="text-sm font-bold text-slate-100 flex items-center gap-2 flex-wrap">
              {session.target_role}
              <span className="text-xs px-2 py-0.5 rounded-full bg-blue-500/20 text-blue-400 border border-blue-500/30 capitalize">
                {session.interview_type}
              </span>
              <span className="text-xs px-2 py-0.5 rounded-full bg-slate-800 text-slate-300 capitalize">
                {session.difficulty}
              </span>
            </h1>
            <p className="text-[11px] text-slate-400">
              AI Monitoring Active • {visionMode} • Groq Whisper STT
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <div className="text-xs font-bold text-slate-300 bg-slate-800 px-3 py-1.5 rounded-lg border border-slate-700">
            Question {currentIndex + 1} / {session.total_questions}
          </div>

          <div
            className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-mono font-bold border transition ${
              timeLeft < 30
                ? 'bg-rose-500/20 text-rose-400 border-rose-500/40 animate-pulse'
                : 'bg-slate-800 text-blue-400 border-slate-700'
            }`}
          >
            <span>⏱️</span>
            <span>
              {Math.floor(timeLeft / 60)}:{(timeLeft % 60).toString().padStart(2, '0')}
            </span>
          </div>

          <button
            onClick={handleEndEarly}
            className="text-xs font-semibold px-3 py-1.5 rounded-lg text-rose-400 hover:bg-rose-500/10 border border-rose-500/20 transition cursor-pointer"
          >
            Finish & Score
          </button>
        </div>
      </header>

      {error && (
        <div className="max-w-7xl w-full mx-auto px-6 pt-4">
          <div className="p-3 bg-rose-500/10 border border-rose-500/30 rounded-xl text-rose-300 text-xs">
            {error}
          </div>
        </div>
      )}

      {/* Main Interview Area */}
      <div className="flex-1 max-w-7xl w-full mx-auto p-4 sm:p-6 grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left: AI Question, Live Speech & Answer Area (7 Cols) */}
        <div className="lg:col-span-7 space-y-4">
          {/* AI Question Card */}
          <div className="bg-slate-900 rounded-2xl p-6 border border-slate-800 shadow-xl space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase tracking-wider text-blue-400">
                AI Interviewer Question #{currentQ?.order || currentIndex + 1}
              </span>
              <span className="text-xs text-slate-400 capitalize">
                Round: {currentQ?.question_type}
              </span>
            </div>

            <h2 className="text-xl font-semibold text-slate-100 leading-snug">
              {currentQ?.question_text}
            </h2>

            {currentQ?.expected_answer_points && currentQ.expected_answer_points.length > 0 && (
              <details className="text-xs text-slate-400 bg-slate-800/40 p-3 rounded-xl border border-slate-800">
                <summary className="cursor-pointer font-semibold text-slate-300">
                  Rubric Focus Key Points (Evaluation Criteria)
                </summary>
                <ul className="list-disc list-inside mt-2 space-y-1 text-slate-400">
                  {currentQ.expected_answer_points.map((pt, i) => (
                    <li key={i}>{pt}</li>
                  ))}
                </ul>
              </details>
            )}
          </div>

          {/* Candidate Response & Speech Analytics Area */}
          <div className="bg-slate-900 rounded-2xl p-6 border border-slate-800 shadow-xl space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <label className="text-xs font-bold text-slate-300 uppercase tracking-wider">
                Spoken Transcript & Written Notes
              </label>

              <div className="flex items-center gap-3">
                {/* Real-time Mic Level Meter */}
                <div className="flex items-center gap-1.5 text-[11px] text-slate-400">
                  <span>Mic</span>
                  <div className="w-16 h-2 bg-slate-800 rounded-full overflow-hidden">
                    <div
                      className={`h-full transition-all duration-100 ${
                        micLevel > 50 ? 'bg-emerald-400' : micLevel > 15 ? 'bg-blue-400' : 'bg-slate-600'
                      }`}
                      style={{ width: `${micLevel}%` }}
                    />
                  </div>
                </div>

                {isRecording ? (
                  <span className="inline-flex items-center gap-1.5 text-xs text-rose-400 bg-rose-500/20 px-2.5 py-1 rounded-full font-semibold animate-pulse">
                    <span className="w-2 h-2 rounded-full bg-rose-500"></span>
                    REC ({elapsedTime}s)
                  </span>
                ) : (
                  <span className="text-xs text-slate-500">Click Start Speaking to record</span>
                )}
              </div>
            </div>

            {/* Real-time Browser Caption Preview */}
            {(isRecording || liveTranscript) && (
              <div className="bg-slate-950/90 border border-blue-500/30 rounded-xl p-3 text-xs space-y-1">
                <div className="text-[10px] font-bold uppercase tracking-wider text-blue-400">
                  Live Speech Captions (Real-Time)
                </div>
                <p className="text-slate-300 italic">
                  {liveTranscript || 'Listening to microphone... speak clearly into your mic.'}
                </p>
              </div>
            )}

            <textarea
              rows={6}
              value={candidateAnswer}
              onChange={(e) => setCandidateAnswer(e.target.value)}
              placeholder="Your Groq Whisper speech transcript will appear here automatically after speaking, or you can type/refine your response directly..."
              className="w-full bg-slate-950 border border-slate-800 rounded-xl p-4 text-sm text-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500 placeholder-slate-600 font-sans"
            />

            {/* Live Speech & Filler Word Metrics Card */}
            {transcribing && (
              <div className="p-3 rounded-xl bg-blue-500/10 border border-blue-500/30 text-xs text-blue-300 flex items-center gap-2">
                <span className="w-3.5 h-3.5 border-2 border-blue-400 border-t-transparent rounded-full animate-spin"></span>
                Transcribing via Groq Whisper & analyzing WPM, filler words, grammar, and pronunciation...
              </div>
            )}

            {speechMetrics && !transcribing && (
              <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-400">
                    Speech & Communication Diagnostics
                  </span>
                  <span className="text-xs font-bold text-slate-200">
                    Communication: {speechMetrics.communication_score}/100
                  </span>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                  <div className="bg-slate-900 p-2 rounded-lg border border-slate-800">
                    <div className="text-[10px] text-slate-400">Speaking Pace</div>
                    <div className="font-bold text-blue-300">
                      {speechMetrics.wpm} WPM ({speechMetrics.pace_label})
                    </div>
                  </div>
                  <div className="bg-slate-900 p-2 rounded-lg border border-slate-800">
                    <div className="text-[10px] text-slate-400">Filler Words</div>
                    <div className={`font-bold ${speechMetrics.filler_count > 3 ? 'text-amber-400' : 'text-emerald-400'}`}>
                      {speechMetrics.filler_count} ({speechMetrics.filler_rate_pct}%)
                    </div>
                  </div>
                  <div className="bg-slate-900 p-2 rounded-lg border border-slate-800">
                    <div className="text-[10px] text-slate-400">Grammar Quality</div>
                    <div className="font-bold text-slate-200">{speechMetrics.grammar_score}%</div>
                  </div>
                  <div className="bg-slate-900 p-2 rounded-lg border border-slate-800">
                    <div className="text-[10px] text-slate-400">Pronunciation</div>
                    <div className="font-bold text-slate-200">{speechMetrics.pronunciation_score}%</div>
                  </div>
                </div>
                {speechMetrics.filler_words && Object.keys(speechMetrics.filler_words).length > 0 && (
                  <div className="flex items-center gap-1.5 flex-wrap text-[11px] text-amber-300">
                    <span className="text-slate-400">Detected Fillers:</span>
                    {Object.entries(speechMetrics.filler_words).map(([word, count]) => (
                      <span key={word} className="px-2 py-0.5 bg-amber-500/10 border border-amber-500/30 rounded-md">
                        "{word}" ×{count}
                      </span>
                    ))}
                  </div>
                )}
                {speechMetrics.grammar_issues && speechMetrics.grammar_issues.length > 0 && (
                  <div className="text-[11px] text-slate-300 bg-slate-900/70 p-2 rounded-lg border border-slate-800 space-y-0.5">
                    <span className="text-slate-400 font-semibold">Grammar Feedback:</span>
                    <ul className="list-disc list-inside text-slate-300">
                      {speechMetrics.grammar_issues.map((gi, idx) => (
                        <li key={idx}>{gi}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {speechMetrics.communication_summary && (
                  <p className="text-[11px] text-slate-400 italic">
                    {speechMetrics.communication_summary}
                  </p>
                )}
              </div>
            )}

            {/* Answer Control Buttons */}
            <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
              <div className="flex items-center gap-2">
                {!isRecording ? (
                  <button
                    type="button"
                    onClick={handleStartAnswer}
                    disabled={transcribing || submitting}
                    className="py-2.5 px-5 bg-emerald-600 hover:bg-emerald-500 text-white rounded-xl text-xs font-bold shadow transition cursor-pointer flex items-center gap-2 disabled:opacity-50"
                  >
                    <span>🎙️</span> Start Speaking
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={handlePauseAndTranscribe}
                    className="py-2.5 px-5 bg-amber-600 hover:bg-amber-500 text-white rounded-xl text-xs font-bold shadow transition cursor-pointer flex items-center gap-2"
                  >
                    <span>⏹️</span> Stop & Transcribe (Whisper)
                  </button>
                )}
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => handleSubmitAnswer('skipped')}
                  disabled={submitting || evaluating}
                  className="py-2.5 px-4 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-xl text-xs font-semibold transition cursor-pointer"
                >
                  Skip Question
                </button>

                <button
                  type="button"
                  onClick={() => handleSubmitAnswer('answered')}
                  disabled={submitting || transcribing || evaluating}
                  className="py-2.5 px-6 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-xs font-bold shadow-lg shadow-blue-500/20 transition cursor-pointer flex items-center gap-2 disabled:opacity-50"
                >
                  {submitting
                    ? 'Saving & Analyzing...'
                    : currentIndex + 1 === session.total_questions
                    ? 'Submit & Generate AI Report →'
                    : 'Save & Next Question →'}
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Right: Live Camera + Real-Time AI Vision Telemetry & Question Drawer (5 Cols) */}
        <div className="lg:col-span-5 space-y-4">
          {/* Live Video & AI Telemetry Card */}
          <div className="bg-slate-900 rounded-2xl p-4 border border-slate-800 shadow-xl space-y-3">
            <div className="flex items-center justify-between text-xs font-bold text-slate-300">
              <span className="flex items-center gap-2">
                <span className={`w-2 h-2 rounded-full ${isRecording ? 'bg-rose-500 animate-ping' : cameraActive ? 'bg-emerald-400' : 'bg-slate-500'}`}></span>
                Live Vision & Behavior Monitor
              </span>
              <span
                className={`text-[11px] px-2 py-0.5 rounded-full border ${
                  emotionColors[liveMonitor.emotion] || emotionColors.Neutral
                }`}
              >
                Emotion: {liveMonitor.emotion}
              </span>
            </div>

            <div className="relative aspect-video bg-black rounded-xl overflow-hidden border border-slate-800">
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                className="w-full h-full object-cover -scale-x-100"
              />
              {isRecording && (
                <div className="absolute top-3 left-3 bg-rose-600/90 text-white text-[10px] font-bold px-2 py-0.5 rounded shadow flex items-center gap-1">
                  <span className="w-1.5 h-1.5 rounded-full bg-white"></span>
                  REC
                </div>
              )}
              {cameraActive && (
                <div
                  className={`absolute bottom-3 left-3 px-2.5 py-1 rounded-lg text-[10px] font-bold backdrop-blur-md border ${
                    liveMonitor.eye_contact
                      ? 'bg-emerald-500/20 border-emerald-400/40 text-emerald-200'
                      : 'bg-amber-500/20 border-amber-400/40 text-amber-200'
                  }`}
                >
                  {liveMonitor.face_detected
                    ? liveMonitor.eye_contact
                      ? '👁️ Eye Contact: Centered'
                      : '👁️ Eye Contact: Look at Camera'
                    : '⚠️ Face Not Centered'}
                </div>
              )}
            </div>

            {/* Live AI Behavioral Gauges */}
            <div className="grid grid-cols-3 gap-2 pt-1">
              <div className="bg-slate-950 p-2.5 rounded-xl border border-slate-800">
                <div className="text-[10px] text-slate-400">Eye Contact</div>
                <div className="text-sm font-bold text-emerald-400">{liveMonitor.eyeContactPct}%</div>
              </div>
              <div className="bg-slate-950 p-2.5 rounded-xl border border-slate-800">
                <div className="text-[10px] text-slate-400">Attention</div>
                <div className="text-sm font-bold text-blue-400">{liveMonitor.attention}%</div>
              </div>
              <div className="bg-slate-950 p-2.5 rounded-xl border border-slate-800">
                <div className="text-[10px] text-slate-400">Engagement</div>
                <div className="text-sm font-bold text-indigo-400">{liveMonitor.engagement}%</div>
              </div>
            </div>
          </div>

          {/* Question Navigation List */}
          <div className="bg-slate-900 rounded-2xl p-5 border border-slate-800 shadow-xl space-y-3">
            <h3 className="text-xs font-bold text-slate-300 uppercase tracking-wider">
              Question Progress ({session.questions.filter((q) => q.status !== 'unanswered').length}/{session.total_questions})
            </h3>

            <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
              {session.questions.map((q, idx) => (
                <div
                  key={q.id}
                  onClick={() => {
                    setCurrentIndex(idx);
                    setCandidateAnswer(q.candidate_answer || '');
                    setSpeechMetrics(q.speech_analysis && Object.keys(q.speech_analysis).length > 0 ? q.speech_analysis : null);
                  }}
                  className={`p-3 rounded-xl border text-xs cursor-pointer transition flex items-center justify-between ${
                    idx === currentIndex
                      ? 'bg-blue-600/20 border-blue-500 text-blue-300 font-semibold'
                      : q.status === 'answered'
                      ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-400'
                      : q.status === 'skipped'
                      ? 'bg-slate-800/40 border-slate-800 text-slate-500'
                      : 'bg-slate-900 border-slate-800 text-slate-400 hover:border-slate-700'
                  }`}
                >
                  <div className="flex items-center gap-2">
                    <span className="font-mono">Q{q.order}</span>
                    <span className="truncate max-w-[200px]">{q.question_text}</span>
                  </div>
                  <div>
                    {q.status === 'answered' && <span className="text-emerald-400">✓</span>}
                    {q.status === 'skipped' && <span className="text-slate-500">Skipped</span>}
                    {idx === currentIndex && <span className="text-blue-400 font-bold">Current</span>}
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
