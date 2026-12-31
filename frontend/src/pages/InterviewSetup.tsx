import { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import {
  ArrowLeft,
  ArrowRight,
  BrainCircuit,
  Code2,
  MessageCircle,
  Target,
  Sparkles,
  FileText,
  Camera,
  CameraOff,
  Mic,
  MicOff,
  RefreshCw,
  LoaderCircle,
  CheckCircle2,
  ClipboardList,
  Clock3,
  ShieldCheck,
} from "lucide-react";
import { useLocation, useNavigate } from "react-router-dom";

import { getMyResumes, type Resume } from "../services/resumeService";
import {
  getAvailableInterviewTemplates,
  type InterviewTemplate,
  type InterviewType,
  type Difficulty,
} from "../services/interviewService";

const InterviewSetup = () => {
  const navigate = useNavigate();
  useEffect(() => {
    window.scrollTo({
      top: 0,
      left: 0,
      behavior: "instant",
    });
  }, []);
  const location = useLocation();

  const [interviewType, setInterviewType] = useState<InterviewType>(
    location.state?.interviewType || "Technical"
  );
  const [difficulty, setDifficulty] =
    useState<Difficulty>("Intermediate");
  const [domain, setDomain] = useState("Java");
  const [questionCount, setQuestionCount] = useState("10");

  const [selectedTemplate, setSelectedTemplate] =
    useState<InterviewTemplate | null>(null);

  const [resumes, setResumes] = useState<Resume[]>([]);
  const [resumeId, setResumeId] = useState("");
  const [resumeLoading, setResumeLoading] = useState(true);
  const [resumeError, setResumeError] = useState("");

  const [deviceStream, setDeviceStream] = useState<MediaStream | null>(null);
  const [isCheckingDevices, setIsCheckingDevices] = useState(true);
  const [deviceError, setDeviceError] = useState("");
  const [devicesReady, setDevicesReady] = useState(false);
  const [deviceRetry, setDeviceRetry] = useState(0);

  const videoRef = useRef<HTMLVideoElement | null>(null);

  useEffect(() => {
    const templateId = location.state?.templateId;

    if (!templateId) return;

    const loadSelectedTemplate = async () => {
      try {
        const data = await getAvailableInterviewTemplates();

        const template =
          data.templates?.find(
            (item) => item.id === Number(templateId)
          ) || null;

        if (template) {
          setSelectedTemplate(template);
          setInterviewType(template.interview_type);
          setDifficulty(template.difficulty);
          setDomain(template.domain);
          setQuestionCount(String(template.question_count));
        }
      } catch (error) {
        console.error(
          "Failed to load selected recruiter template:",
          error
        );
      }
    };

    void loadSelectedTemplate();
  }, [location.state?.templateId]);

  useEffect(() => {
    const loadResumes = async () => {
      try {
        const data = await getMyResumes();
        setResumes(data);
      } catch (error) {
        console.error("Failed to load resumes:", error);
        setResumeError("Unable to load your resumes.");
      } finally {
        setResumeLoading(false);
      }
    };

    loadResumes();
  }, []);

  useEffect(() => {
    let cancelled = false;
    let activeStream: MediaStream | null = null;

    const checkDevices = async () => {
      setIsCheckingDevices(true);
      setDevicesReady(false);
      setDeviceError("");
      setDeviceStream(null);

      try {
        if (!navigator.mediaDevices?.getUserMedia) {
          throw new Error(
            "Camera and microphone access is unavailable. Please use HTTPS or localhost in a supported browser."
          );
        }

        const stream = await navigator.mediaDevices.getUserMedia({
          video: true,
          audio: true,
        });

        activeStream = stream;

        if (cancelled) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }

        const videoTrack = stream.getVideoTracks()[0];
        const audioTrack = stream.getAudioTracks()[0];

        if (
          !videoTrack ||
          !audioTrack ||
          videoTrack.readyState !== "live" ||
          audioTrack.readyState !== "live"
        ) {
          throw new Error(
            "Both camera and microphone must be available to start the interview."
          );
        }

        setDeviceStream(stream);
        setDevicesReady(true);
      } catch (error: any) {
        console.error("Device verification failed:", error);

        if (!cancelled) {
          setDevicesReady(false);
          setDeviceStream(null);

          setDeviceError(
            error.name === "NotAllowedError"
              ? "Camera or microphone permission was denied. Allow access in your browser settings and try again."
              : error.name === "NotFoundError"
                ? "Camera or microphone was not found. Connect both devices and try again."
                : error.name === "NotReadableError"
                  ? "Camera or microphone is being used by another application. Close it and try again."
                  : error.message ||
                    "Unable to access your camera and microphone."
          );
        }

        activeStream?.getTracks().forEach((track) => track.stop());
      } finally {
        if (!cancelled) {
          setIsCheckingDevices(false);
        }
      }
    };

    checkDevices();

    return () => {
      cancelled = true;
      activeStream?.getTracks().forEach((track) => track.stop());
    };
  }, [deviceRetry]);

  useEffect(() => {
    const video = videoRef.current;

    if (video && deviceStream) {
      video.srcObject = deviceStream;

      video.play().catch((error) => {
        console.error("Camera preview playback failed:", error);
      });
    }

    return () => {
      if (video) {
        video.srcObject = null;
      }
    };
  }, [deviceStream]);

  const types: { name: InterviewType; icon: typeof Code2 }[] = [
    { name: "Technical", icon: Code2 },
    { name: "HR", icon: MessageCircle },
    { name: "Behavioral", icon: BrainCircuit },
    { name: "Aptitude", icon: Target },
  ];

  const interviewDuration = Number(questionCount);

  const handleStart = () => {
    if (!devicesReady || !deviceStream) {
      setDeviceError(
        "Camera and microphone must both be ready before starting."
      );
      return;
    }

    navigate("/interviews/room/preview", {
      state: {
        interviewType,
        difficulty,
        domain,
        questionCount: Number(questionCount),
        resumeId: resumeId ? Number(resumeId) : null,
        templateId: selectedTemplate ? selectedTemplate.id : null,
        durationMinutes: interviewDuration,
      },
    });
  };

  const inputClass =
    "w-full rounded border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-800 outline-none transition placeholder:text-slate-400 focus:border-[#0b4f8a] disabled:cursor-not-allowed disabled:bg-slate-100 disabled:opacity-70";

  const labelClass =
    "mb-1.5 block text-xs font-bold uppercase tracking-wide text-slate-700";

  return (
    <div className="min-h-screen bg-[#eef2f6] text-slate-800">
      {/* Top JKBOSE-style Latest Update Ticker */}
      <div className="flex items-center border-b border-amber-500 bg-[#f4b400] text-slate-900">
        <div className="shrink-0 bg-[#083b68] px-4 py-2 text-[11px] font-bold uppercase tracking-wider text-white">
          Latest Update
        </div>
        <div className="flex items-center gap-2 overflow-x-auto whitespace-nowrap px-4 py-1.5 text-xs font-semibold">
          <span className="rounded-full bg-red-600 px-2 py-0.5 text-[10px] font-bold uppercase text-white">
            Setup
          </span>
          <span>
            SmartHire AI Pre-Interview Checklist — Configure track &amp; verify camera/mic before starting.
          </span>
        </div>
      </div>

      {/* Portal Top Header */}
      <header className="border-b border-slate-200 bg-[#0b4f8a] px-4 py-3.5 text-white shadow-sm sm:px-8">
        <div className="mx-auto flex max-w-5xl items-center justify-between gap-4">
          <button
            type="button"
            onClick={() => navigate("/job-seeker")}
            className="inline-flex items-center gap-2 rounded bg-white/10 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-white/20"
          >
            <ArrowLeft size={15} />
            Back to Dashboard
          </button>
          <span className="text-xs font-bold uppercase tracking-wider text-amber-300">
            Interview Configuration
          </span>
        </div>
      </header>

      <div className="mx-auto max-w-5xl space-y-5 px-4 py-6 sm:px-6 lg:px-8">
        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35 }}
          className="overflow-hidden rounded border border-slate-200 bg-white shadow-sm"
        >
          <div className="flex items-center justify-between bg-[#0b4f8a] px-5 py-2.5 text-white">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider">
              <Sparkles size={15} className="text-[#f4b400]" />
              <span>Interview Preparation</span>
            </div>
            <span className="rounded bg-[#f4b400] px-2.5 py-0.5 text-[10px] font-bold text-slate-950">
              READY CHECK
            </span>
          </div>

          <div className="border-l-4 border-l-[#f4b400] p-5 sm:p-6">
            <h1 className="text-2xl font-bold text-[#0b4f8a] sm:text-3xl">
              Interview Setup
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Configure your interview and verify your devices before getting started.
            </p>
          </div>
        </motion.div>

        <div className="space-y-5">
          {/* Recruiter template information */}
          {selectedTemplate && (
            <section className="overflow-hidden rounded border border-slate-200 bg-white shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-3 bg-[#0b4f8a] px-5 py-3 text-white">
                <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider">
                  <ClipboardList size={15} className="text-[#f4b400]" />
                  <span>Recruiter Interview Template</span>
                </div>

                <span className="inline-flex items-center gap-1 rounded bg-emerald-400 px-2.5 py-0.5 text-[10px] font-bold text-slate-950">
                  <ShieldCheck size={12} />
                  Settings Applied
                </span>
              </div>

              <div className="border-l-4 border-l-[#f4b400] p-5">
                <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-lg font-bold text-[#0b4f8a]">
                      {selectedTemplate.title}
                    </h2>
                  </div>

                  <button
                    type="button"
                    onClick={() => navigate("/recruiter-interviews")}
                    className="rounded border border-red-300 bg-red-50 px-3 py-1.5 text-xs font-bold text-red-700 transition hover:bg-red-100"
                  >
                    Back to Interviews
                  </button>
                </div>

                <div className="grid grid-cols-2 gap-4 border-t border-slate-100 pt-4 sm:grid-cols-4">
                  {[
                    ["Interview Type", selectedTemplate.interview_type],
                    ["Difficulty", selectedTemplate.difficulty],
                    ["Domain", selectedTemplate.domain],
                    ["Questions", String(selectedTemplate.question_count)],
                  ].map(([label, value]) => (
                    <div key={label}>
                      <p className="text-[11px] font-bold uppercase text-slate-400">{label}</p>
                      <p className="mt-1 text-sm font-bold text-slate-800">
                        {value}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            </section>
          )}

          {/* Interview preferences */}
          <section className="overflow-hidden rounded border border-slate-200 bg-white shadow-sm">
            <div className="flex items-center gap-2.5 bg-[#0b4f8a] px-5 py-3 text-white">
              <BrainCircuit size={16} className="text-[#f4b400]" />
              <h2 className="text-sm font-bold uppercase tracking-wider">
                Interview Preferences
              </h2>
            </div>

            <div className="p-5 sm:p-6">
              <p className="mb-4 text-xs text-slate-500">
                Choose your interview settings.
              </p>

              <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
                <div>
                  <label className={labelClass}>Interview Type</label>
                  <select
                    value={interviewType}
                    disabled={Boolean(selectedTemplate)}
                    onChange={(event) =>
                      setInterviewType(event.target.value as InterviewType)
                    }
                    className={inputClass}
                  >
                    {types.map((type) => (
                      <option key={type.name} value={type.name}>
                        {type.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className={labelClass}>Difficulty</label>
                  <select
                    value={difficulty}
                    disabled={Boolean(selectedTemplate)}
                    onChange={(event) =>
                      setDifficulty(event.target.value as Difficulty)
                    }
                    className={inputClass}
                  >
                    {["Beginner", "Intermediate", "Advanced"].map((value) => (
                      <option key={value} value={value}>
                        {value}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className={labelClass}>Domain</label>
                  <select
                    value={domain}
                    disabled={Boolean(selectedTemplate)}
                    onChange={(event) => setDomain(event.target.value)}
                    className={inputClass}
                  >
                    <option value="Java">Java Development</option>
                    <option value="Python">Python Development</option>
                    <option value="C++">C++ Programming</option>
                    <option value="Web Development">Web Development</option>
                    <option value="Database">Database Management</option>
                    <option value="Data Structures and Algorithms">
                      Data Structures &amp; Algorithms
                    </option>
                    <option value="AI/ML">Artificial Intelligence / ML</option>
                    <option value="General">General</option>
                  </select>
                </div>

                <div>
                  <label className={labelClass}>Number of Questions</label>
                  <select
                    value={questionCount}
                    disabled={Boolean(selectedTemplate)}
                    onChange={(event) => setQuestionCount(event.target.value)}
                    className={inputClass}
                  >
                    {[5, 10, 15].map((value) => (
                      <option key={value} value={value}>
                        {value} Questions
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="mt-5 flex items-center gap-2 rounded border border-blue-200 border-l-4 border-l-[#0b4f8a] bg-blue-50 px-4 py-3 text-sm text-[#0b4f8a]">
                <Clock3 size={17} />
                <span className="font-bold">Estimated Duration:</span>
                <span className="font-semibold">{interviewDuration} minutes</span>
              </div>
            </div>
          </section>

          {/* Resume selection */}
          <section className="overflow-hidden rounded border border-slate-200 bg-white shadow-sm">
            <div className="flex items-center gap-2.5 bg-[#0b4f8a] px-5 py-3 text-white">
              <FileText size={16} className="text-[#f4b400]" />
              <h2 className="text-sm font-bold uppercase tracking-wider">
                Select Resume (Optional)
              </h2>
            </div>

            <div className="p-5 sm:p-6">
              <p className="mb-3 text-xs text-slate-500">
                Personalize questions using your resume.
              </p>

              <select
                value={resumeId}
                onChange={(event) => setResumeId(event.target.value)}
                disabled={resumeLoading}
                className={inputClass}
              >
                <option value="">
                  {resumeLoading
                    ? "Loading your resumes..."
                    : "Continue without a resume"}
                </option>

                {resumes.map((resume) => (
                  <option key={resume.id} value={resume.id}>
                    {resume.original_filename}
                  </option>
                ))}
              </select>

              {resumeError && (
                <p className="mt-2 text-xs font-semibold text-amber-700">
                  {resumeError} You can continue without a resume.
                </p>
              )}
            </div>
          </section>

          {/* Device verification */}
          <section className="overflow-hidden rounded border border-slate-200 bg-white shadow-sm">
            <div className="flex items-center gap-2.5 bg-[#0b4f8a] px-5 py-3 text-white">
              <Camera size={16} className="text-[#f4b400]" />
              <h2 className="text-sm font-bold uppercase tracking-wider">
                Camera &amp; Microphone
              </h2>
            </div>

            <div className="p-5 sm:p-6">
              <p className="mb-4 text-xs text-slate-500">
                Both devices must be ready before starting.
              </p>

              <div className="grid items-stretch gap-4 md:grid-cols-[1.15fr_0.85fr]">
                <div className="overflow-hidden rounded border border-slate-300 bg-slate-900">
                  <div className="relative aspect-video min-h-[170px]">
                    {deviceStream && devicesReady ? (
                      <video
                        ref={videoRef}
                        autoPlay
                        muted
                        playsInline
                        className="h-full w-full object-cover"
                      />
                    ) : (
                      <div className="flex h-full min-h-[170px] flex-col items-center justify-center gap-2 text-slate-400">
                        <CameraOff size={30} />
                        <span className="text-xs">
                          Camera preview unavailable
                        </span>
                      </div>
                    )}
                    {devicesReady && (
                      <span className="absolute bottom-3 left-3 inline-flex items-center gap-1.5 rounded bg-slate-950/80 px-2.5 py-1 text-xs font-bold text-white">
                        <span className="h-2 w-2 rounded-full bg-emerald-400" />
                        Camera On
                      </span>
                    )}
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-3">
                  <div className="flex items-center justify-between rounded border border-slate-200 border-l-4 border-l-[#0b4f8a] bg-slate-50 px-4 py-3.5">
                    <div className="flex items-center gap-3">
                      <div className="rounded bg-blue-100 p-2 text-[#0b4f8a]">
                        <Camera size={18} />
                      </div>
                      <div>
                        <p className="text-sm font-bold text-slate-800">
                          Camera
                        </p>
                        <p className="text-xs text-slate-500">Video input</p>
                      </div>
                    </div>
                    {devicesReady ? (
                      <span className="inline-flex items-center gap-1 rounded bg-emerald-100 px-2.5 py-0.5 text-xs font-bold text-emerald-800">
                        <CheckCircle2 size={14} /> Ready
                      </span>
                    ) : (
                      <span className="text-xs font-semibold text-slate-400">
                        Not ready
                      </span>
                    )}
                  </div>

                  <div className="flex items-center justify-between rounded border border-slate-200 border-l-4 border-l-[#f4b400] bg-slate-50 px-4 py-3.5">
                    <div className="flex items-center gap-3">
                      <div className="rounded bg-amber-100 p-2 text-amber-700">
                        <Mic size={18} />
                      </div>
                      <div>
                        <p className="text-sm font-bold text-slate-800">
                          Microphone
                        </p>
                        <p className="text-xs text-slate-500">Audio input</p>
                      </div>
                    </div>
                    {devicesReady ? (
                      <span className="inline-flex items-center gap-1 rounded bg-emerald-100 px-2.5 py-0.5 text-xs font-bold text-emerald-800">
                        <CheckCircle2 size={14} /> Ready
                      </span>
                    ) : (
                      <span className="text-xs font-semibold text-slate-400">
                        <MicOff size={14} className="inline" /> Not ready
                      </span>
                    )}
                  </div>
                </div>
              </div>

              {isCheckingDevices && (
                <div className="mt-4 flex items-center gap-2 rounded border border-blue-200 bg-blue-50 p-3 text-xs font-bold text-[#0b4f8a]">
                  <LoaderCircle size={16} className="animate-spin" />
                  Requesting camera and microphone access...
                </div>
              )}

              {devicesReady && !isCheckingDevices && (
                <div className="mt-4 flex items-center gap-2 rounded border border-emerald-200 bg-emerald-50 p-3 text-xs font-bold text-emerald-800">
                  <CheckCircle2 size={16} />
                  Both devices verified successfully.
                </div>
              )}

              {deviceError && (
                <div className="mt-4 rounded border-l-4 border-red-600 bg-red-50 p-4">
                  <p className="text-xs font-medium leading-5 text-red-800">
                    {deviceError}
                  </p>
                  <button
                    type="button"
                    onClick={() =>
                      setDeviceRetry((previous) => previous + 1)
                    }
                    disabled={isCheckingDevices}
                    className="mt-3 inline-flex items-center gap-1.5 rounded border border-red-300 bg-white px-4 py-2 text-xs font-bold text-red-700 transition hover:bg-red-100 disabled:opacity-50"
                  >
                    <RefreshCw size={14} />
                    Retry Device Check
                  </button>
                </div>
              )}
            </div>
          </section>

          {/* Compact summary */}
          <section className="overflow-hidden rounded border border-slate-200 bg-white shadow-sm">
            <div className="flex items-center gap-2.5 bg-[#0b4f8a] px-5 py-3 text-white">
              <ClipboardList size={16} className="text-[#f4b400]" />
              <h2 className="text-sm font-bold uppercase tracking-wider">
                Interview Summary
              </h2>
            </div>

            <div className="p-5 sm:p-6">
              <p className="mb-4 text-xs text-slate-500">
                Review your settings before continuing.
              </p>

              <div className="grid grid-cols-2 gap-4 border-t border-slate-100 pt-4 sm:grid-cols-3">
                {[
                  ["Interview Type", interviewType],
                  ["Difficulty", difficulty],
                  ["Domain", domain],
                  ["Questions", questionCount],
                  ["Duration", `${interviewDuration} minutes`],
                  [
                    "Resume",
                    resumes.find(
                      (resume) => String(resume.id) === resumeId
                    )?.original_filename || "Not selected",
                  ],
                ].map(([label, value]) => (
                  <div key={label} className="min-w-0">
                    <p className="text-[11px] font-bold uppercase text-slate-400">{label}</p>
                    <p className="mt-1 break-words text-sm font-bold text-slate-800">
                      {value}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          </section>

          {/* Continue */}
          <div className="rounded border border-slate-200 bg-white p-5 shadow-sm">
            <button
              type="button"
              onClick={handleStart}
              disabled={
                !devicesReady ||
                isCheckingDevices ||
                !deviceStream
              }
              className="flex w-full items-center justify-center gap-2.5 rounded bg-[#0b4f8a] px-6 py-3.5 text-xs font-bold uppercase tracking-wider text-white shadow-sm transition hover:bg-[#083b68] disabled:cursor-not-allowed disabled:opacity-40"
            >
              {!devicesReady || isCheckingDevices ? (
                <>
                  <LoaderCircle size={17} className="animate-spin" />
                  Verify Camera &amp; Microphone First
                </>
              ) : (
                <>
                  Continue to Interview
                  <ArrowRight size={17} />
                </>
              )}
            </button>

            <p className="mt-2 text-center text-xs text-slate-500">
              Make sure both devices are ready before continuing.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};

export default InterviewSetup;
