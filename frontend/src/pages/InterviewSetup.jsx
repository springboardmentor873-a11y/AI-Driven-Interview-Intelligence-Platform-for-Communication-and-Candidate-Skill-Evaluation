import { useState, useEffect, useRef, useCallback } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import {
  Code2,
  Handshake,
  Brain,
  Calculator,
  Zap,
  Camera,
  Mic,
  CheckCircle2,
  AlertCircle,
  Sparkles,
  ArrowRight,
  VideoOff,
} from 'lucide-react';
import api from '../api';
import AppShell from '../components/AppShell';
import { AIBadge, LuminousButton, PageMotion } from '../components/LuminousUI';

export default function InterviewSetup() {
  const [user, setUser] = useState(null);
  const [resumes, setResumes] = useState([]);
  const [templates, setTemplates] = useState([]);
  const [selectedTemplateId, setSelectedTemplateId] = useState('');
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState('');

  const location = useLocation();
  const searchParams = new URLSearchParams(location.search);
  const initialResumeId = searchParams.get('resume_id') || '';
  const initialRoleParam = searchParams.get('role') || '';

  const standardRoles = [
    'Full Stack Developer',
    'Frontend Engineer (React)',
    'Backend Engineer (Python/Django)',
    'Software Engineer',
    'Data Scientist / ML Engineer',
    'DevOps / Cloud Engineer',
    'Product Manager',
    'Custom Role',
  ];

  const initialMatched = standardRoles.includes(initialRoleParam)
    ? initialRoleParam
    : initialRoleParam
    ? 'Custom Role'
    : 'Full Stack Developer';

  const [targetRole, setTargetRole] = useState(initialMatched);
  const [customRole, setCustomRole] = useState(
    initialRoleParam && !standardRoles.includes(initialRoleParam) ? initialRoleParam : ''
  );
  const [interviewType, setInterviewType] = useState('technical');
  const [difficulty, setDifficulty] = useState('medium');
  const [selectedResumeId, setSelectedResumeId] = useState(initialResumeId);
  const [totalQuestions, setTotalQuestions] = useState(5);
  const [timeLimit, setTimeLimit] = useState(120);

  // Hardware check state
  const [cameraActive, setCameraActive] = useState(false);
  const [micActive, setMicActive] = useState(false);
  const [hardwareError, setHardwareError] = useState('');
  const videoRef = useRef(null);
  const streamRef = useRef(null);

  const nav = useNavigate();

  const roundTypes = [
    {
      id: 'technical',
      name: 'Technical Interview',
      desc: 'Architecture, algorithms, debugging, framework internals, system design.',
      icon: Code2,
    },
    {
      id: 'hr',
      name: 'HR & Cultural Fit',
      desc: 'Motivation, career path, culture alignment, teamwork, professionalism.',
      icon: Handshake,
    },
    {
      id: 'behavioral',
      name: 'Behavioral Round',
      desc: 'STAR method, conflict resolution, leadership, resilience under pressure.',
      icon: Brain,
    },
    {
      id: 'aptitude',
      name: 'Aptitude & Reasoning',
      desc: 'Problem solving estimation, analytical logic, system deduction.',
      icon: Calculator,
    },
    {
      id: 'mixed',
      name: 'Comprehensive (Mixed)',
      desc: 'Balanced combination of technical depth and behavioral scenarios.',
      icon: Zap,
    },
  ];

  const stopCamera = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    setCameraActive(false);
    setMicActive(false);
  }, []);

  useEffect(() => {
    const fetchInit = async () => {
      try {
        const userRes = await api.get('/auth/me/');
        if (userRes.data.role !== 'candidate') {
          nav('/dashboard');
          return;
        }
        setUser(userRes.data);

        const [resRes, tplRes] = await Promise.all([
          api.get('/resumes/'),
          api.get('/interviews/templates/'),
        ]);
        setResumes(resRes.data);
        setTemplates(tplRes.data || []);

        if (!initialResumeId && resRes.data.length > 0) {
          setSelectedResumeId(resRes.data[0].id);
        }
      } catch {
        nav('/login');
      } finally {
        setLoading(false);
      }
    };
    fetchInit();

    return () => {
      stopCamera();
    };
  }, [nav, initialResumeId, stopCamera]);

  const startCamera = async () => {
    setHardwareError('');
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: 640, height: 480 },
        audio: true,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
      }
      setCameraActive(true);
      setMicActive(true);
    } catch {
      setHardwareError('Camera or Microphone access denied. Please allow permissions in your browser.');
      setCameraActive(false);
      setMicActive(false);
    }
  };

  const handleLaunch = async (e) => {
    e.preventDefault();
    setError('');
    setCreating(true);

    const effectiveRole = targetRole === 'Custom Role' ? customRole.trim() : targetRole;
    if (!effectiveRole) {
      setError('Please provide a target role for the interview.');
      setCreating(false);
      return;
    }

    try {
      const payload = {
        target_role: effectiveRole,
        interview_type: interviewType,
        difficulty: difficulty,
        total_questions: Number(totalQuestions),
        time_limit_per_question: Number(timeLimit),
        resume_id: selectedResumeId ? Number(selectedResumeId) : null,
        template_id: selectedTemplateId ? Number(selectedTemplateId) : null,
      };

      const { data } = await api.post('/interviews/sessions/', payload);
      stopCamera();
      nav(`/interview/room/${data.id}`);
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          err.response?.data?.error ||
          'Failed to generate interview session. Please check your Groq API configuration and try again.'
      );
      setCreating(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-[#F7F8FC] flex items-center justify-center">
        <div className="text-sm font-medium text-[#737B91]">Preparing Luminous interview engine...</div>
      </div>
    );
  }

  return (
    <AppShell user={user} pageTitle="Mock Interview Studio" tourKey="setup" autoStartTour>
      <PageMotion className="space-y-7">
        <div className="space-y-1.5">
          <AIBadge tone="violet">Dynamic AI Interview Engine</AIBadge>
          <h1 className="font-display text-2xl sm:text-3xl font-extrabold text-[#20243A] tracking-tight">
            Configure Your Mock Interview
          </h1>
          <p className="text-sm text-[#737B91]">
            Powered by Groq LPU inference. Questions adapt dynamically to your target role, attached resume, and round type.
          </p>
        </div>

        {error && (
          <div className="flex items-center gap-2 p-4 rounded-xl bg-[#FFF1F3] border border-[#FBC5CC] text-[#C24554] text-xs font-semibold">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleLaunch} className="grid grid-cols-1 lg:grid-cols-12 gap-7">
          {/* Left Configuration Column */}
          <div className="lg:col-span-8 space-y-6">
            {templates.length > 0 && (
              <div className="luminous-ai-card p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold uppercase tracking-wider text-[#635BEB]">
                    Optional: Load Recruiter Screening Template
                  </span>
                </div>
                <select
                  value={selectedTemplateId}
                  onChange={(e) => {
                    const tid = e.target.value;
                    setSelectedTemplateId(tid);
                    const tpl = templates.find((t) => String(t.id) === tid);
                    if (tpl) {
                      if (standardRoles.includes(tpl.target_role)) {
                        setTargetRole(tpl.target_role);
                      } else {
                        setTargetRole('Custom Role');
                        setCustomRole(tpl.target_role);
                      }
                      setInterviewType(tpl.interview_type || 'technical');
                      setDifficulty(tpl.difficulty || 'medium');
                      setTotalQuestions(tpl.total_questions || 5);
                      setTimeLimit(tpl.time_limit_per_question || 120);
                    }
                  }}
                  className="w-full px-3.5 py-2.5 bg-white border border-[#DCD7FE] rounded-xl text-xs font-medium text-[#20243A]"
                >
                  <option value="">Custom Setup (No Template)</option>
                  {templates.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.title} — {t.target_role} ({t.interview_type}, {t.difficulty})
                    </option>
                  ))}
                </select>
              </div>
            )}

            {/* Step 1: Role */}
            <div data-tour="setup-role" className="luminous-card p-6 space-y-4">
              <div className="flex items-center gap-2.5">
                <span className="w-6 h-6 rounded-full bg-[#F0EEFF] text-[#635BEB] flex items-center justify-center text-xs font-bold tabular-nums">
                  1
                </span>
                <h2 className="font-display text-base font-bold text-[#20243A]">
                  Target Job Role &amp; Domain
                </h2>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                {standardRoles.map((role) => (
                  <button
                    key={role}
                    type="button"
                    onClick={() => setTargetRole(role)}
                    className={`p-3 text-xs font-semibold rounded-xl border text-center transition cursor-pointer ${
                      targetRole === role
                        ? 'bg-[#F0EEFF] border-[#635BEB] text-[#635BEB] shadow-xs'
                        : 'bg-white border-[#E8EAF2] text-[#20243A] hover:bg-[#F7F8FC]'
                    }`}
                  >
                    {role}
                  </button>
                ))}
              </div>

              {targetRole === 'Custom Role' && (
                <input
                  type="text"
                  placeholder="Enter custom role title (e.g. Cloud Security Architect)"
                  value={customRole}
                  onChange={(e) => setCustomRole(e.target.value)}
                  className="w-full px-4 py-2.5 bg-[#F7F8FC] border border-[#E8EAF2] rounded-xl text-sm text-[#20243A] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#635BEB]/25 focus:border-[#635BEB]"
                  required
                />
              )}
            </div>

            {/* Step 2: Interview Round Type */}
            <div data-tour="setup-rounds" className="luminous-card p-6 space-y-4">
              <div className="flex items-center gap-2.5">
                <span className="w-6 h-6 rounded-full bg-[#F0EEFF] text-[#635BEB] flex items-center justify-center text-xs font-bold tabular-nums">
                  2
                </span>
                <h2 className="font-display text-base font-bold text-[#20243A]">
                  Interview Round Type
                </h2>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {roundTypes.map((t) => {
                  const Icon = t.icon;
                  const active = interviewType === t.id;
                  return (
                    <div
                      key={t.id}
                      onClick={() => setInterviewType(t.id)}
                      className={`p-4 rounded-xl border cursor-pointer transition flex items-start gap-3 ${
                        active
                          ? 'border-[#635BEB] bg-[#F0EEFF]/60 ring-1 ring-[#635BEB]'
                          : 'border-[#E8EAF2] hover:border-[#D5D1FF] bg-white'
                      }`}
                    >
                      <div
                        className={`w-9 h-9 rounded-xl flex items-center justify-center shrink-0 ${
                          active ? 'bg-brand-gradient text-white' : 'bg-[#F7F8FC] text-[#635BEB]'
                        }`}
                      >
                        <Icon className="w-4 h-4" />
                      </div>
                      <div>
                        <div className="text-sm font-bold text-[#20243A]">{t.name}</div>
                        <div className="text-xs text-[#737B91] mt-0.5 leading-relaxed">{t.desc}</div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Step 3: Difficulty & Parameters */}
            <div className="luminous-card p-6 space-y-5">
              <div className="flex items-center gap-2.5">
                <span className="w-6 h-6 rounded-full bg-[#F0EEFF] text-[#635BEB] flex items-center justify-center text-xs font-bold tabular-nums">
                  3
                </span>
                <h2 className="font-display text-base font-bold text-[#20243A]">
                  Difficulty &amp; Session Parameters
                </h2>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-[#20243A] mb-1.5">
                    Difficulty Level
                  </label>
                  <select
                    value={difficulty}
                    onChange={(e) => setDifficulty(e.target.value)}
                    className="w-full px-3 py-2.5 border border-[#E8EAF2] rounded-xl text-sm bg-[#F7F8FC] text-[#20243A] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#635BEB]/25"
                  >
                    <option value="easy">Easy (Fundamentals)</option>
                    <option value="medium">Medium (Mid-Level)</option>
                    <option value="hard">Hard (Senior / Deep)</option>
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-[#20243A] mb-1.5">
                    Number of Questions
                  </label>
                  <select
                    value={totalQuestions}
                    onChange={(e) => setTotalQuestions(e.target.value)}
                    className="w-full px-3 py-2.5 border border-[#E8EAF2] rounded-xl text-sm bg-[#F7F8FC] text-[#20243A] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#635BEB]/25"
                  >
                    <option value="3">3 Questions (Quick)</option>
                    <option value="5">5 Questions (Standard)</option>
                    <option value="10">10 Questions (Extended)</option>
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-[#20243A] mb-1.5">
                    Time Limit per Question
                  </label>
                  <select
                    value={timeLimit}
                    onChange={(e) => setTimeLimit(e.target.value)}
                    className="w-full px-3 py-2.5 border border-[#E8EAF2] rounded-xl text-sm bg-[#F7F8FC] text-[#20243A] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#635BEB]/25"
                  >
                    <option value="90">90 Seconds</option>
                    <option value="120">2 Minutes (Default)</option>
                    <option value="180">3 Minutes</option>
                  </select>
                </div>
              </div>

              <div className="pt-3 border-t border-[#E8EAF2]">
                <label className="block text-xs font-semibold text-[#20243A] mb-1.5">
                  Attach Resume for Personalized Questions (Optional)
                </label>
                {resumes.length === 0 ? (
                  <p className="text-xs text-[#737B91]">
                    No uploaded resumes found. AI will tailor questions directly to the target role.
                  </p>
                ) : (
                  <select
                    value={selectedResumeId}
                    onChange={(e) => setSelectedResumeId(e.target.value)}
                    className="w-full px-3 py-2.5 border border-[#E8EAF2] rounded-xl text-sm bg-[#F7F8FC] text-[#20243A] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#635BEB]/25"
                  >
                    <option value="">Do not attach resume (role-based questions)</option>
                    {resumes.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.file_name || `Resume #${r.id}`} ({r.parsing_status === 'completed' ? 'AI Parsed' : 'Uploaded'})
                      </option>
                    ))}
                  </select>
                )}
              </div>
            </div>
          </div>

          {/* Right Pre-Check & Launch Column */}
          <div className="lg:col-span-4 space-y-6">
            <div data-tour="setup-hardware" className="luminous-card p-6 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="font-display text-base font-bold text-[#20243A] flex items-center gap-2">
                  <Camera className="w-4 h-4 text-[#635BEB]" />
                  Hardware Pre-Check
                </h2>
                <span className="text-[11px] font-semibold text-[#9AA2B2]">Webcam &amp; Mic</span>
              </div>

              <p className="text-xs text-[#737B91]">
                Verify camera alignment and microphone permission before entering the interview room.
              </p>

              {hardwareError && (
                <div className="p-3 bg-[#FFF1F3] border border-[#FBC5CC] rounded-xl text-xs text-[#C24554]">
                  {hardwareError}
                </div>
              )}

              <div className="relative aspect-video bg-[#15172B] rounded-xl overflow-hidden flex items-center justify-center border border-[#27214D]">
                <video
                  ref={videoRef}
                  autoPlay
                  playsInline
                  muted
                  className={`w-full h-full object-cover -scale-x-100 ${cameraActive ? 'block' : 'hidden'}`}
                />
                {!cameraActive && (
                  <div className="text-center p-4 space-y-1.5">
                    <VideoOff className="w-7 h-7 text-[#9AA2B2] mx-auto" />
                    <p className="text-xs text-[#9AA2B2]">Camera preview inactive</p>
                  </div>
                )}
              </div>

              {!cameraActive ? (
                <LuminousButton type="button" variant="secondary" onClick={startCamera} icon={Camera} className="w-full">
                  Test Camera &amp; Mic
                </LuminousButton>
              ) : (
                <LuminousButton type="button" variant="danger" onClick={stopCamera} className="w-full">
                  Stop Preview
                </LuminousButton>
              )}

              {(cameraActive || micActive) && (
                <div className="flex items-center justify-between text-xs text-[#128A76] bg-[#E6FAF6] p-3 rounded-xl border border-[#A7EDE0] font-semibold">
                  <span className="inline-flex items-center gap-1.5">
                    <CheckCircle2 className="w-3.5 h-3.5" /> Camera Active
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <Mic className="w-3.5 h-3.5" /> Mic Ready
                  </span>
                </div>
              )}
            </div>

            {/* Midnight Navy + Gradient Launch Card */}
            <div className="bg-dark-gradient rounded-[20px] p-6 text-white relative overflow-hidden shadow-[0_14px_34px_rgba(21,23,43,0.28)] space-y-4">
              <div
                className="absolute -right-10 -top-10 w-36 h-36 rounded-full blur-2xl opacity-45 pointer-events-none"
                style={{ background: 'radial-gradient(circle, #38BDF8 0%, transparent 70%)' }}
              />
              <div className="relative z-10 space-y-2">
                <AIBadge tone="dark">Ready to Launch</AIBadge>
                <h3 className="font-display text-lg font-bold">Generate &amp; Enter Room</h3>
                <p className="text-xs text-[#9AA2B2] leading-relaxed">
                  Luminous AI will generate tailored questions and activate real-time speech &amp; eye-contact monitoring.
                </p>
              </div>

              <LuminousButton
                type="submit"
                variant="ai"
                loading={creating}
                icon={creating ? Sparkles : ArrowRight}
                className="w-full py-3 relative z-10"
              >
                {creating ? 'Generating Questions...' : 'Launch Interview Room'}
              </LuminousButton>
            </div>
          </div>
        </form>
      </PageMotion>
    </AppShell>
  );
}
