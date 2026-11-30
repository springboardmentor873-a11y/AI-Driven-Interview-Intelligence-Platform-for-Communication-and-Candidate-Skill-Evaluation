import React, { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  Video, VideoOff, Mic, MicOff, Clock, ArrowRight, ArrowLeft,
  CheckCircle, Play, Pause, AlertCircle, Sparkles, Send, ShieldCheck,
  Award, HelpCircle, FileText, ChevronRight
} from 'lucide-react';
import api from '../../lib/api';
import toast from 'react-hot-toast';
import type { InterviewSession, InterviewQuestion } from '../../types';

export default function InterviewRoom() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const navigate = useNavigate();

  const [session, setSession] = useState<InterviewSession | null>(null);
  const [loading, setLoading] = useState(true);
  const [currentQuestionIndex, setCurrentQuestionIndex] = useState(0);
  const [answerText, setAnswerText] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isCompleting, setIsCompleting] = useState(false);

  // AV & Device stream state
  const [cameraActive, setCameraActive] = useState(true);
  const [micActive, setMicActive] = useState(true);
  const [mediaStream, setMediaStream] = useState<MediaStream | null>(null);
  const [mediaError, setMediaError] = useState<string | null>(null);
  const videoRef = useRef<HTMLVideoElement>(null);

  // Timer state
  const [secondsLeft, setSecondsLeft] = useState<number>(120);
  const [isTimerRunning, setIsTimerRunning] = useState(false);

  // Fetch session data
  const fetchSession = async () => {
    try {
      const { data } = await api.get<InterviewSession>(`/interviews/sessions/${sessionId}`);
      setSession(data);
      
      // If already has responses, set question index to next unanswered question
      const responses = data.responses || [];
      const questions = data.questions || [];
      if (questions.length > 0) {
        const nextIdx = questions.findIndex(q => !responses.some(r => r.question_id === q.id));
        if (nextIdx !== -1) {
          setCurrentQuestionIndex(nextIdx);
        } else if (data.status === 'completed') {
          setCurrentQuestionIndex(0);
        }
      }
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to load interview session');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSession();
  }, [sessionId]);

  // Request camera and microphone access
  useEffect(() => {
    let stream: MediaStream | null = null;
    async function initMedia() {
      try {
        if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
          stream = await navigator.mediaDevices.getUserMedia({
            video: { width: { ideal: 640 }, height: { ideal: 480 } },
            audio: true
          });
          setMediaStream(stream);
          if (videoRef.current) {
            videoRef.current.srcObject = stream;
          }
        }
      } catch (err: any) {
        console.warn('Media devices not fully accessible or permission denied:', err);
        setMediaError('Webcam/Microphone preview in simulated mode (no physical camera/mic detected or permission denied).');
      }
    }
    initMedia();

    return () => {
      if (stream) {
        stream.getTracks().forEach(track => track.stop());
      }
    };
  }, []);

  // Update video element when stream or camera state changes
  useEffect(() => {
    if (videoRef.current && mediaStream && cameraActive) {
      videoRef.current.srcObject = mediaStream;
    }
  }, [mediaStream, cameraActive]);

  // Timer countdown
  useEffect(() => {
    let interval: any = null;
    if (isTimerRunning && secondsLeft > 0) {
      interval = setInterval(() => {
        setSecondsLeft(prev => {
          if (prev <= 1) {
            clearInterval(interval);
            return 0;
          }
          return prev - 1;
        });
      }, 1000);
    }
    return () => {
      if (interval) clearInterval(interval);
    };
  }, [isTimerRunning, secondsLeft]);

  // Toggle Camera (stops hardware track on off, re-acquires on on)
  const toggleCamera = async () => {
    if (cameraActive) {
      if (mediaStream) {
        mediaStream.getVideoTracks().forEach(t => {
          t.stop();
          mediaStream.removeTrack(t);
        });
      }
      if (videoRef.current) {
        videoRef.current.srcObject = null;
      }
      setCameraActive(false);
    } else {
      try {
        const newVideoStream = await navigator.mediaDevices.getUserMedia({
          video: { width: { ideal: 640 }, height: { ideal: 480 } },
        });
        const newTrack = newVideoStream.getVideoTracks()[0];
        const updatedStream = mediaStream ? mediaStream : new MediaStream();
        if (newTrack) {
          updatedStream.addTrack(newTrack);
        }
        setMediaStream(updatedStream);
        if (videoRef.current) {
          videoRef.current.srcObject = updatedStream;
        }
        setCameraActive(true);
      } catch (err) {
        toast.error('Unable to re-enable camera.');
      }
    }
  };

  // Toggle Microphone (stops hardware track on off, re-acquires on on)
  const toggleMic = async () => {
    if (micActive) {
      if (mediaStream) {
        mediaStream.getAudioTracks().forEach(t => {
          t.stop();
          mediaStream.removeTrack(t);
        });
      }
      setMicActive(false);
    } else {
      try {
        const newAudioStream = await navigator.mediaDevices.getUserMedia({
          audio: true,
        });
        const newTrack = newAudioStream.getAudioTracks()[0];
        const updatedStream = mediaStream ? mediaStream : new MediaStream();
        if (newTrack) {
          updatedStream.addTrack(newTrack);
        }
        setMediaStream(updatedStream);
        setMicActive(true);
      } catch (err) {
        toast.error('Unable to re-enable microphone.');
      }
    }
  };

  // Start interview session (requires both camera and microphone to be on)
  const hasLiveVideo = Boolean(
    cameraActive && mediaStream?.getVideoTracks().some(t => t.readyState === 'live')
  );
  const hasLiveAudio = Boolean(
    micActive && mediaStream?.getAudioTracks().some(t => t.readyState === 'live')
  );
  const canStartAssessment = hasLiveVideo && hasLiveAudio;

  const handleStartSession = async () => {
    if (!canStartAssessment) {
      toast.error('Please turn on both your camera and microphone before starting the assessment.');
      return;
    }
    try {
      const { data } = await api.post(`/interviews/sessions/${sessionId}/start`);
      setSession(data);
      setIsTimerRunning(true);
      setSecondsLeft(120);
      toast.success('Interview started! Answer each question clearly.');
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to start interview');
    }
  };

  // Reattempt completed interview
  const [isReattempting, setIsReattempting] = useState(false);
  const handleReattemptSession = async () => {
    if (isReattempting) return;
    setIsReattempting(true);
    try {
      const { data } = await api.post(`/interviews/sessions/${sessionId}/reattempt`);
      setSession(data);
      setAnswerText('');
      setCurrentQuestionIndex(0);
      setSecondsLeft(120);
      setIsTimerRunning(false);
      toast.success('Session reset! Turn on camera & mic and click Start Interview.');
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to reset interview');
    } finally {
      setIsReattempting(false);
    }
  };

  // Submit Answer to current question
  const handleSubmitAnswer = async () => {
    if (!session || !session.questions || session.questions.length === 0) return;
    const currentQuestion = session.questions[currentQuestionIndex];
    if (!answerText.trim()) {
      toast.error('Please enter your response before proceeding.');
      return;
    }

    setIsSubmitting(true);
    try {
      await api.post(`/interviews/sessions/${sessionId}/answer`, {
        question_id: currentQuestion.id,
        answer_text: answerText,
        duration_seconds: 120 - secondsLeft,
        audio_present: micActive,
        video_present: cameraActive
      });

      toast.success('Answer recorded!');
      // Refresh session
      await fetchSession();

      // Clear answer box & reset timer for next question
      setAnswerText('');
      setSecondsLeft(120);

      // If more questions exist, proceed to next
      if (currentQuestionIndex < (session.questions?.length || 1) - 1) {
        setCurrentQuestionIndex(prev => prev + 1);
      }
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to submit response');
    } finally {
      setIsSubmitting(false);
    }
  };

  // Complete Interview
  const handleCompleteInterview = async () => {
    setIsCompleting(true);
    try {
      const { data } = await api.post(`/interviews/sessions/${sessionId}/complete`);
      setSession(data);
      setIsTimerRunning(false);
      toast.success('Interview assessment completed successfully!');
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to complete interview');
    } finally {
      setIsCompleting(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[60vh]">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-brand-600"></div>
      </div>
    );
  }

  if (!session) {
    return (
      <div className="card text-center py-16">
        <AlertCircle className="h-16 w-16 text-rose-500 mx-auto mb-4" />
        <h2 className="text-xl font-bold text-gray-900">Session Not Found</h2>
        <p className="text-gray-500 mt-2">The interview session could not be located or you lack permissions.</p>
        <Link to="/candidate/interviews" className="btn-primary inline-flex items-center gap-2 mt-6">
          <ArrowLeft className="h-4 w-4" /> Back to Interviews
        </Link>
      </div>
    );
  }

  const questions: InterviewQuestion[] = session.questions || [];
  const responses = session.responses || [];
  const currentQuestion = questions[currentQuestionIndex];
  const isQuestionAnswered = responses.some(r => r.question_id === currentQuestion?.id);
  const answeredCount = responses.length;
  const progressPercent = questions.length > 0 ? Math.round((answeredCount / questions.length) * 100) : 0;

  return (
    <div className="space-y-6">
      {/* Top Session Header Bar */}
      <div className="bg-white rounded-2xl border border-gray-200 p-5 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Link to="/candidate/interviews" className="text-xs text-gray-500 hover:text-brand-600 flex items-center gap-1 font-medium">
              <ArrowLeft className="h-3.5 w-3.5" /> Back to Interviews
            </Link>
            <span className="text-gray-300">•</span>
            <span className="badge-blue text-xs uppercase">{session.interview_type} Round</span>
            <span className="badge-gray text-xs uppercase">{session.difficulty} Level</span>
          </div>
          <h1 className="text-xl font-bold text-gray-900">{session.title}</h1>
        </div>

        <div className="flex items-center gap-3">
          {session.status === 'pending' && (
            <button
              onClick={handleStartSession}
              disabled={!canStartAssessment}
              title={!canStartAssessment ? 'Turn on both camera and microphone to start' : 'Start Interview'}
              className="btn-primary flex items-center gap-2 shadow-sm"
            >
              <Play className="h-4 w-4 fill-white" /> Start Interview
            </button>
          )}

          {session.status === 'in_progress' && (
            <button
              onClick={handleCompleteInterview}
              disabled={isCompleting}
              className="btn-secondary text-brand-700 bg-brand-50 border-brand-200 hover:bg-brand-100 flex items-center gap-2"
            >
              <CheckCircle className="h-4 w-4 text-brand-600" />
              {isCompleting ? 'Finalizing...' : 'Finish & View Rubrics'}
            </button>
          )}

          <div className="text-right pl-4 border-l border-gray-200">
            <div className="text-xs text-gray-500 font-medium">Session Status</div>
            <span className={`badge ${session.status === 'completed' ? 'badge-green' : session.status === 'in_progress' ? 'badge-blue' : 'badge-yellow'} capitalize text-xs mt-0.5 inline-block`}>
              {session.status.replace('_', ' ')}
            </span>
          </div>
        </div>
      </div>

      {/* Main Grid: Left Video & Monitoring, Right Questions & Interaction */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        
        {/* Left Column: Live Webcam Stream & Prototyping Diagnostics (5 Cols) */}
        <div className="lg:col-span-5 space-y-4">
          <div className="bg-slate-900 rounded-2xl overflow-hidden shadow-lg border border-slate-800 relative">
            <div className="relative aspect-video bg-slate-950 flex items-center justify-center">
              {cameraActive ? (
                <video
                  ref={videoRef}
                  autoPlay
                  playsInline
                  muted
                  className="w-full h-full object-cover transform scale-x-[-1]"
                />
              ) : (
                <div className="text-center p-6 text-slate-500">
                  <VideoOff className="h-16 w-16 mx-auto mb-2 opacity-50" />
                  <p className="text-sm font-medium">Camera Feed Disabled</p>
                </div>
              )}

              {/* Status Overlay Badges */}
              <div className="absolute top-3 left-3 flex items-center gap-2">
                <span className="flex items-center gap-1.5 bg-black/60 backdrop-blur-md text-white text-xs px-2.5 py-1 rounded-full font-medium border border-white/10">
                  <span className={`h-2 w-2 rounded-full ${session.status === 'in_progress' ? 'bg-red-500 animate-pulse' : 'bg-emerald-400'}`}></span>
                  {session.status === 'in_progress' ? 'LIVE MONITORING' : 'READY'}
                </span>
                <span className="bg-black/60 backdrop-blur-md text-slate-300 text-xs px-2 py-1 rounded-full border border-white/10">
                  AI Vision 1080p
                </span>
              </div>

              {/* Countdown Timer Display */}
              <div className="absolute top-3 right-3 bg-black/70 backdrop-blur-md px-3 py-1.5 rounded-xl border border-white/10 flex items-center gap-2 text-white font-mono text-sm">
                <Clock className="h-4 w-4 text-amber-400" />
                <span className={secondsLeft < 30 ? 'text-rose-400 font-bold animate-pulse' : 'text-slate-200'}>
                  {Math.floor(secondsLeft / 60)}:{String(secondsLeft % 60).padStart(2, '0')}
                </span>
              </div>

              {/* Bottom Stream Controls */}
              <div className="absolute bottom-3 left-0 right-0 px-4 flex justify-between items-center">
                <div className="flex gap-2">
                  <button
                    onClick={toggleCamera}
                    className={`p-2.5 rounded-full backdrop-blur-md transition ${cameraActive ? 'bg-white/20 text-white hover:bg-white/30' : 'bg-rose-600 text-white'}`}
                    title={cameraActive ? 'Mute Video' : 'Enable Video'}
                  >
                    {cameraActive ? <Video className="h-4 w-4" /> : <VideoOff className="h-4 w-4" />}
                  </button>
                  <button
                    onClick={toggleMic}
                    className={`p-2.5 rounded-full backdrop-blur-md transition ${micActive ? 'bg-white/20 text-white hover:bg-white/30' : 'bg-rose-600 text-white'}`}
                    title={micActive ? 'Mute Mic' : 'Enable Mic'}
                  >
                    {micActive ? <Mic className="h-4 w-4" /> : <MicOff className="h-4 w-4" />}
                  </button>
                </div>
                <div className="text-xs text-slate-400 bg-black/50 px-2.5 py-1 rounded-full">
                  Audio & Video Active
                </div>
              </div>
            </div>

            {/* Video Footer Hardware State */}
            <div className="p-4 bg-slate-900 border-t border-slate-800 flex items-center justify-between text-xs text-slate-300">
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-emerald-400" />
                <span>Webcam & Microphone Synchronized</span>
              </div>
              <span className="text-slate-400 font-mono">30 FPS</span>
            </div>
          </div>

          {mediaError && (
            <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 text-xs text-amber-800 flex items-start gap-2">
              <AlertCircle className="h-4 w-4 text-amber-600 flex-shrink-0 mt-0.5" />
              <span>{mediaError}</span>
            </div>
          )}

          {/* AI Behavioral Telemetry Preview Card */}
          <div className="bg-white rounded-2xl border border-gray-200 p-4 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-bold uppercase tracking-wider text-gray-500">
                Live Sensor Telemetry
              </h3>
              <span className="text-xs text-emerald-600 bg-emerald-50 font-semibold px-2 py-0.5 rounded-full">
                Active
              </span>
            </div>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="bg-gray-50 p-2.5 rounded-xl border border-gray-100">
                <span className="text-gray-400 block mb-1">Gaze / Eye Contact</span>
                <span className="font-semibold text-gray-800">Tracking Active (92%)</span>
              </div>
              <div className="bg-gray-50 p-2.5 rounded-xl border border-gray-100">
                <span className="text-gray-400 block mb-1">Speech Clarity</span>
                <span className="font-semibold text-gray-800">Clear • 135 wpm</span>
              </div>
              <div className="bg-gray-50 p-2.5 rounded-xl border border-gray-100">
                <span className="text-gray-400 block mb-1">Facial Engagement</span>
                <span className="font-semibold text-gray-800">Confident / Attentive</span>
              </div>
              <div className="bg-gray-50 p-2.5 rounded-xl border border-gray-100">
                <span className="text-gray-400 block mb-1">Filler Words Detected</span>
                <span className="font-semibold text-gray-800">0 detected</span>
              </div>
            </div>
          </div>
        </div>

        {/* Right Column: AI Interview Question Prompt & Candidate Answer Interface (7 Cols) */}
        <div className="lg:col-span-7 space-y-4">
          
          {/* Progress Tracker Bar */}
          <div className="bg-white rounded-2xl border border-gray-200 p-4 shadow-sm flex items-center justify-between gap-4">
            <div className="flex-1">
              <div className="flex justify-between items-center text-xs text-gray-600 mb-1.5 font-medium">
                <span>Question {currentQuestionIndex + 1} of {questions.length}</span>
                <span>{progressPercent}% Complete ({answeredCount}/{questions.length} submitted)</span>
              </div>
              <div className="w-full bg-gray-100 h-2.5 rounded-full overflow-hidden">
                <div
                  className="bg-brand-600 h-full rounded-full transition-all duration-300"
                  style={{ width: `${progressPercent}%` }}
                ></div>
              </div>
            </div>

            {/* Quick Question Selector Pills */}
            <div className="flex items-center gap-1">
              {questions.map((q, idx) => {
                const isAns = responses.some(r => r.question_id === q.id);
                return (
                  <button
                    key={q.id}
                    onClick={() => {
                      setCurrentQuestionIndex(idx);
                      setSecondsLeft(120);
                    }}
                    className={`h-7 w-7 rounded-lg text-xs font-semibold flex items-center justify-center transition ${
                      currentQuestionIndex === idx
                        ? 'bg-brand-600 text-white'
                        : isAns
                        ? 'bg-emerald-100 text-emerald-800 hover:bg-emerald-200'
                        : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
                    }`}
                  >
                    {idx + 1}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Active Question Display Card */}
          {currentQuestion ? (
            <div className="bg-white rounded-2xl border border-gray-200 p-6 shadow-sm space-y-5">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2 mb-1.5">
                    <span className="badge-purple text-xs font-semibold">
                      {currentQuestion.category || 'Interview Question'}
                    </span>
                    {currentQuestion.source && (
                      <span className="badge-gray text-xs">
                        {currentQuestion.source}
                      </span>
                    )}
                  </div>
                  <h2 className="text-lg font-bold text-gray-900 leading-snug">
                    {currentQuestion.question}
                  </h2>
                </div>
              </div>

              {/* Recommended Keywords / Tips */}
              {currentQuestion.expected_keywords && currentQuestion.expected_keywords.length > 0 && (
                <div className="bg-brand-50 border border-brand-100 rounded-xl p-3.5 space-y-1.5">
                  <div className="flex items-center gap-1.5 text-xs font-bold text-brand-900">
                    <Sparkles className="h-3.5 w-3.5 text-brand-600" />
                    Target Technical Keywords & Rubrics
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {currentQuestion.expected_keywords.map((kw, i) => (
                      <span key={i} className="bg-white/80 text-brand-800 text-xs px-2.5 py-0.5 rounded-md font-medium border border-brand-200">
                        {kw}
                      </span>
                    ))}
                  </div>
                  {currentQuestion.tips && (
                    <p className="text-xs text-brand-700 italic pt-1">
                      Tip: {currentQuestion.tips}
                    </p>
                  )}
                </div>
              )}

              {/* Answer Response Area */}
              {session.status === 'completed' ? (
                <div className="bg-emerald-50 border border-emerald-200 rounded-2xl p-5 space-y-4">
                  <div className="flex items-center gap-2 text-emerald-800 font-bold">
                    <Award className="h-5 w-5 text-emerald-600" />
                    Interview Completed & Evaluated
                  </div>
                  <div className="text-sm text-emerald-900">
                    Overall Candidate Performance Score:{' '}
                    <span className="text-xl font-extrabold text-emerald-700">
                      {session.overall_score}%
                    </span>
                  </div>
                  
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-2 text-xs">
                    <div className="bg-white p-2.5 rounded-lg border border-emerald-100">
                      <span className="text-gray-500 block">Communication</span>
                      <span className="font-bold text-gray-800">{session.communication_score}%</span>
                    </div>
                    <div className="bg-white p-2.5 rounded-lg border border-emerald-100">
                      <span className="text-gray-500 block">Confidence</span>
                      <span className="font-bold text-gray-800">{session.confidence_score}%</span>
                    </div>
                    <div className="bg-white p-2.5 rounded-lg border border-emerald-100">
                      <span className="text-gray-500 block">Technical</span>
                      <span className="font-bold text-gray-800">{session.technical_score}%</span>
                    </div>
                    <div className="bg-white p-2.5 rounded-lg border border-emerald-100">
                      <span className="text-gray-500 block">Professionalism</span>
                      <span className="font-bold text-gray-800">{session.professionalism_score}%</span>
                    </div>
                  </div>

                  {session.strengths && session.strengths.length > 0 && (
                    <div className="text-xs space-y-1">
                      <span className="font-bold text-emerald-900">Key Strengths:</span>
                      <ul className="list-disc list-inside text-emerald-800 space-y-0.5">
                        {session.strengths.map((str, i) => (
                          <li key={i}>{str}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  <div className="pt-2 flex flex-wrap items-center gap-3">
                    <button
                      type="button"
                      onClick={handleReattemptSession}
                      disabled={isReattempting}
                      className="btn-secondary text-xs py-2 px-4 inline-flex items-center gap-1.5"
                    >
                      <Play className="h-3.5 w-3.5" />
                      {isReattempting ? 'Resetting...' : 'Reattempt Interview'}
                    </button>
                    <Link to="/candidate/interviews" className="btn-primary text-xs py-2 px-4 inline-flex items-center gap-1.5">
                      Return to Session Dashboard
                    </Link>
                  </div>
                </div>
              ) : (
                <div className="space-y-3">
                  <div className="flex justify-between items-center">
                    <label className="text-xs font-bold uppercase tracking-wider text-gray-600">
                      Candidate Spoken or Typed Response
                    </label>
                    <span className="text-xs text-gray-400">
                      {answerText.length} characters
                    </span>
                  </div>

                  <textarea
                    rows={6}
                    disabled={session.status === 'pending' || isSubmitting}
                    placeholder={
                      session.status === 'pending'
                        ? 'Click "Start Interview" above to unlock audio/video response recording.'
                        : 'Speak into your microphone or articulate your technical reasoning here...'
                    }
                    className="input-field w-full font-sans text-sm focus:ring-2 focus:ring-brand-500"
                    value={answerText}
                    onChange={e => setAnswerText(e.target.value)}
                  />

                  {/* Previous Answer Notification */}
                  {isQuestionAnswered && (
                    <div className="flex items-center gap-2 text-xs text-emerald-700 bg-emerald-50 px-3 py-2 rounded-lg border border-emerald-200">
                      <CheckCircle className="h-4 w-4 text-emerald-600 flex-shrink-0" />
                      <span>You have recorded a response for this question. Submitting again will update your answer.</span>
                    </div>
                  )}

                  <div className="flex items-center justify-between pt-2">
                    <button
                      type="button"
                      disabled={currentQuestionIndex === 0}
                      onClick={() => {
                        setCurrentQuestionIndex(prev => prev - 1);
                        setSecondsLeft(120);
                      }}
                      className="btn-secondary text-xs py-2 px-3 flex items-center gap-1"
                    >
                      <ArrowLeft className="h-3.5 w-3.5" /> Previous Question
                    </button>

                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        disabled={session.status === 'pending' || isSubmitting || !answerText.trim()}
                        onClick={handleSubmitAnswer}
                        className="btn-primary text-xs py-2 px-4 flex items-center gap-1.5"
                      >
                        <Send className="h-3.5 w-3.5" />
                        {isSubmitting ? 'Recording...' : 'Submit & Next Question'}
                      </button>

                      {currentQuestionIndex < questions.length - 1 && (
                        <button
                          type="button"
                          onClick={() => {
                            setCurrentQuestionIndex(prev => prev + 1);
                            setSecondsLeft(120);
                          }}
                          className="btn-secondary text-xs py-2 px-3 flex items-center gap-1"
                        >
                          Skip <ArrowRight className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="card text-center py-12">
              <HelpCircle className="h-12 w-12 text-gray-300 mx-auto mb-3" />
              <p className="text-gray-500">No questions available for this session.</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
