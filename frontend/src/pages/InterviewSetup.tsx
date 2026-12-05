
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
  const location = useLocation();

  const [interviewType, setInterviewType] = useState<InterviewType>(
    location.state?.interviewType || "Technical"
  );
  const [difficulty, setDifficulty] = useState<Difficulty>("Intermediate");
  const [domain, setDomain] = useState("Java");
  const [questionCount, setQuestionCount] = useState("10");

  // Recruiter interview templates
  const [templates, setTemplates] = useState<InterviewTemplate[]>([]);
  const [selectedTemplateId, setSelectedTemplateId] = useState("");
  const [templateLoading, setTemplateLoading] = useState(true);
  const [templateError, setTemplateError] = useState("");

  const [resumes, setResumes] = useState<Resume[]>([]);
  const [resumeId, setResumeId] = useState("");
  const [resumeLoading, setResumeLoading] = useState(true);
  const [resumeError, setResumeError] = useState("");

  // Camera and microphone verification
  const [deviceStream, setDeviceStream] = useState<MediaStream | null>(null);
  const [isCheckingDevices, setIsCheckingDevices] = useState(true);
  const [deviceError, setDeviceError] = useState("");
  const [devicesReady, setDevicesReady] = useState(false);
  const [deviceRetry, setDeviceRetry] = useState(0);

  const videoRef = useRef<HTMLVideoElement | null>(null);

  // Load recruiter-created templates available to candidates.
  useEffect(() => {
    const loadTemplates = async () => {
      try {
        const data = await getAvailableInterviewTemplates();
        setTemplates(data.templates || []);
      } catch (error) {
        console.error("Failed to load interview templates:", error);
        setTemplateError("Unable to load recruiter interview templates.");
      } finally {
        setTemplateLoading(false);
      }
    };

    loadTemplates();
  }, []);

  // Load the user's resumes.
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

  // Automatically request camera and microphone access.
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

  // Connect the camera stream to the live preview.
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

  const selectedTemplate = templates.find(
    (template) => String(template.id) === selectedTemplateId
  );

  const isTemplateSelected = Boolean(selectedTemplate);

  const handleTemplateChange = (value: string) => {
    setSelectedTemplateId(value);

    const template = templates.find(
      (item) => String(item.id) === value
    );

    if (template) {
      setInterviewType(template.interview_type);
      setDifficulty(template.difficulty);
      setDomain(template.domain);
      setQuestionCount(String(template.question_count));
    }
  };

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

  return (
    <div className="relative min-h-screen overflow-hidden bg-[#080b18] px-5 py-8 text-white sm:px-8">
      <div className="pointer-events-none fixed inset-0">
        <div className="absolute -left-40 top-20 h-96 w-96 rounded-full bg-purple-600/20 blur-[120px]" />
        <div className="absolute -right-40 bottom-0 h-96 w-96 rounded-full bg-cyan-500/10 blur-[120px]" />
      </div>

      <div className="relative z-10 mx-auto max-w-4xl">
        <button
          onClick={() => navigate("/interviews")}
          className="mb-8 flex items-center gap-2 text-sm text-gray-400 transition hover:text-cyan-300"
        >
          <ArrowLeft size={18} />
          Back to Interviews
        </button>

        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
        >
          <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-purple-400/20 bg-purple-400/10 px-4 py-2 text-sm text-purple-300">
            <Sparkles size={16} />
            Personalize Your Practice
          </div>

          <h1 className="text-3xl font-bold sm:text-4xl">
            Interview Setup
          </h1>

          <p className="mt-3 text-gray-400">
            Configure your interview preferences and verify your devices.
          </p>
        </motion.div>

        <div className="mt-9 space-y-8 rounded-3xl border border-white/10 bg-white/[0.04] p-6 shadow-2xl backdrop-blur-xl sm:p-9">

          {/* Recruiter Interview Template */}
          <section>
            <h2 className="mb-4 flex items-center gap-2 text-lg font-semibold">
              <ClipboardList size={20} className="text-purple-300" />
              Recruiter Interview Template (Optional)
            </h2>

            <select
              value={selectedTemplateId}
              onChange={(event) => handleTemplateChange(event.target.value)}
              disabled={templateLoading}
              className="w-full rounded-xl border border-white/10 bg-[#151a2e] px-4 py-4 text-white outline-none transition focus:border-purple-400 disabled:opacity-60"
            >
              <option value="">
                {templateLoading
                  ? "Loading recruiter templates..."
                  : "Choose your own interview settings"}
              </option>

              {templates.map((template) => (
                <option key={template.id} value={template.id}>
                  {template.title} â€” {template.interview_type} ({template.domain})
                </option>
              ))}
            </select>

            {templateLoading && (
              <p className="mt-2 flex items-center gap-2 text-sm text-purple-300">
                <LoaderCircle size={15} className="animate-spin" />
                Loading available templates...
              </p>
            )}

            {templateError && (
              <p className="mt-2 text-sm text-yellow-400">
                {templateError} You can continue with your own interview settings.
              </p>
            )}

            {!templateLoading && !templateError && templates.length === 0 && (
              <p className="mt-2 text-sm text-gray-400">
                No recruiter templates are currently available. You can create your own interview.
              </p>
            )}

            {selectedTemplate && (
              <div className="mt-4 rounded-xl border border-purple-400/20 bg-purple-400/5 p-4">
                <p className="font-semibold text-purple-300">
                  {selectedTemplate.title}
                </p>

                <div className="mt-3 grid grid-cols-2 gap-3 text-sm">
                  <div>
                    <p className="text-gray-500">Interview Type</p>
                    <p className="mt-1">{selectedTemplate.interview_type}</p>
                  </div>

                  <div>
                    <p className="text-gray-500">Difficulty</p>
                    <p className="mt-1">{selectedTemplate.difficulty}</p>
                  </div>

                  <div>
                    <p className="text-gray-500">Domain</p>
                    <p className="mt-1">{selectedTemplate.domain}</p>
                  </div>

                  <div>
                    <p className="text-gray-500">Questions</p>
                    <p className="mt-1">{selectedTemplate.question_count}</p>
                  </div>
                </div>

                <p className="mt-3 text-xs text-purple-200/80">
                  The selected template determines your interview settings.
                </p>
              </div>
            )}
          </section>

          <section>
            <h2 className="mb-4 text-lg font-semibold">
              1. Select Interview Type
            </h2>

            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {types.map((type) => (
                <button
                  key={type.name}
                  disabled={isTemplateSelected}
                  onClick={() => setInterviewType(type.name)}
                  className={`rounded-xl border p-4 transition ${
                    interviewType === type.name
                      ? "border-cyan-400 bg-cyan-400/10 text-cyan-300 shadow-lg shadow-cyan-950/20"
                      : "border-white/10 bg-white/[0.03] text-gray-400 hover:border-purple-400/40"
                  } disabled:cursor-not-allowed disabled:opacity-70`}
                >
                  <type.icon size={25} className="mx-auto mb-3" />
                  <span className="text-sm font-medium">{type.name}</span>
                </button>
              ))}
            </div>
          </section>

          <section>
            <h2 className="mb-4 text-lg font-semibold">
              2. Choose Difficulty
            </h2>

            <div className="grid grid-cols-3 gap-3">
              {(["Beginner", "Intermediate", "Advanced"] as Difficulty[]).map((level) => (
                <button
                  key={level}
                  disabled={isTemplateSelected}
                  onClick={() => setDifficulty(level)}
                  className={`rounded-xl border px-3 py-4 text-sm font-medium transition ${
                    difficulty === level
                      ? "border-purple-400 bg-purple-500/15 text-purple-300"
                      : "border-white/10 bg-white/[0.03] text-gray-400 hover:border-purple-400/40"
                  } disabled:cursor-not-allowed disabled:opacity-70`}
                >
                  {level}
                </button>
              ))}
            </div>
          </section>

          <section>
            <h2 className="mb-4 text-lg font-semibold">
              3. Select Your Domain
            </h2>

            <select
              value={domain}
              disabled={isTemplateSelected}
              onChange={(event) => setDomain(event.target.value)}
              className="w-full rounded-xl border border-white/10 bg-[#151a2e] px-4 py-4 text-white outline-none transition focus:border-cyan-400 disabled:cursor-not-allowed disabled:opacity-70"
            >
              <option value="Java">Java Development</option>
              <option value="Python">Python Development</option>
              <option value="C++">C++ Programming</option>
              <option value="Web Development">Web Development</option>
              <option value="Database">Database Management</option>
              <option value="Data Structures and Algorithms">
                Data Structures & Algorithms
              </option>
              <option value="AI/ML">Artificial Intelligence / ML</option>
              <option value="General">General</option>
            </select>
          </section>

          <section>
            <h2 className="mb-4 text-lg font-semibold">
              4. Number of Questions
            </h2>

            <div className="grid grid-cols-3 gap-3">
              {["5", "10", "15"].map((count) => (
                <button
                  key={count}
                  disabled={isTemplateSelected}
                  onClick={() => setQuestionCount(count)}
                  className={`rounded-xl border px-4 py-4 font-semibold transition ${
                    questionCount === count
                      ? "border-cyan-400 bg-cyan-400/10 text-cyan-300"
                      : "border-white/10 bg-white/[0.03] text-gray-400 hover:border-cyan-400/40"
                  } disabled:cursor-not-allowed disabled:opacity-70`}
                >
                  {count} Questions
                </button>
              ))}
            </div>

            <p className="mt-3 text-sm text-cyan-300">
              <span className="font-semibold">Interview Duration:</span>{" "}
              {interviewDuration} minutes
            </p>
          </section>

          <section>
            <h2 className="mb-4 flex items-center gap-2 text-lg font-semibold">
              <FileText size={20} className="text-cyan-300" />
              5. Select Resume (Optional)
            </h2>

            <select
              value={resumeId}
              onChange={(event) => setResumeId(event.target.value)}
              disabled={resumeLoading}
              className="w-full rounded-xl border border-white/10 bg-[#151a2e] px-4 py-4 text-white outline-none transition focus:border-cyan-400 disabled:opacity-60"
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
              <p className="mt-2 text-sm text-yellow-400">
                {resumeError} You can continue without a resume.
              </p>
            )}

            <p className="mt-2 text-xs text-gray-500">
              Selecting a resume allows AI to personalize questions
              using your extracted skills and work experience.
            </p>
          </section>

          {/* Camera and microphone verification */}
          <section className="rounded-2xl border border-white/10 bg-[#101629] p-5 sm:p-6">
            <h2 className="mb-2 text-lg font-semibold">
              6. Camera & Microphone Check
            </h2>

            <p className="mb-5 text-sm text-gray-400">
              Both devices must be available before you can start your interview.
            </p>

            <div className="grid gap-5 md:grid-cols-2">
              <div className="overflow-hidden rounded-xl border border-white/10 bg-black">
                <div className="relative aspect-video">
                  {deviceStream && devicesReady ? (
                    <video
                      ref={videoRef}
                      autoPlay
                      muted
                      playsInline
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    <div className="flex h-full min-h-40 flex-col items-center justify-center gap-3 text-gray-500">
                      <CameraOff size={34} />
                      <span className="text-sm">Camera preview unavailable</span>
                    </div>
                  )}

                  {devicesReady && (
                    <span className="absolute bottom-3 left-3 flex items-center gap-2 rounded-full bg-black/70 px-3 py-1.5 text-xs text-green-300">
                      <span className="h-2 w-2 rounded-full bg-green-400" />
                      Camera On
                    </span>
                  )}
                </div>

                <div className="flex items-center justify-between p-3">
                  <span className="flex items-center gap-2 text-sm">
                    <Camera size={17} className="text-cyan-300" />
                    Camera
                  </span>

                  {devicesReady ? (
                    <span className="flex items-center gap-1 text-xs text-green-400">
                      <CheckCircle2 size={15} />
                      Ready
                    </span>
                  ) : (
                    <span className="text-xs text-gray-500">
                      Not ready
                    </span>
                  )}
                </div>
              </div>

              <div className="flex flex-col justify-center rounded-xl border border-white/10 bg-white/[0.03] p-5">
                <div className="flex items-center gap-3">
                  <div className="rounded-xl bg-purple-400/10 p-3 text-purple-300">
                    <Mic size={25} />
                  </div>

                  <div>
                    <p className="font-semibold">Microphone</p>
                    <p className="mt-1 text-xs text-gray-400">
                      Audio input verification
                    </p>
                  </div>
                </div>

                <div className="mt-6 flex items-center gap-2">
                  {devicesReady ? (
                    <>
                      <CheckCircle2 size={19} className="text-green-400" />
                      <span className="text-sm text-green-400">
                        Microphone Ready
                      </span>
                    </>
                  ) : (
                    <>
                      <MicOff size={19} className="text-gray-500" />
                      <span className="text-sm text-gray-500">
                        Waiting for access
                      </span>
                    </>
                  )}
                </div>

                <p className="mt-4 text-xs leading-5 text-gray-500">
                  Your microphone will be available for spoken answers during
                  the interview.
                </p>
              </div>
            </div>

            {isCheckingDevices && (
              <div className="mt-5 flex items-center gap-2 text-sm text-cyan-300">
                <LoaderCircle size={17} className="animate-spin" />
                Requesting camera and microphone access...
              </div>
            )}

            {devicesReady && !isCheckingDevices && (
              <div className="mt-5 flex items-center gap-2 text-sm text-green-400">
                <CheckCircle2 size={18} />
                Both devices verified successfully.
              </div>
            )}

            {deviceError && (
              <div className="mt-5 rounded-xl border border-red-400/20 bg-red-400/5 p-4">
                <p className="text-sm leading-6 text-red-300">
                  {deviceError}
                </p>

                <button
                  type="button"
                  onClick={() => setDeviceRetry((previous) => previous + 1)}
                  disabled={isCheckingDevices}
                  className="mt-3 flex items-center gap-2 rounded-lg border border-red-400/30 px-4 py-2 text-sm text-red-300 transition hover:bg-red-400/10 disabled:opacity-50"
                >
                  <RefreshCw size={15} />
                  Retry Device Check
                </button>
              </div>
            )}
          </section>

          {/* Interview summary */}
          <div className="rounded-2xl border border-cyan-400/20 bg-cyan-400/5 p-5">
            <h3 className="mb-3 flex items-center gap-2 font-semibold text-cyan-300">
              <BrainCircuit size={20} />
              Interview Summary
            </h3>

            <div className="grid grid-cols-2 gap-4 text-sm">
              <div>
                <p className="text-gray-500">Interview Type</p>
                <p className="mt-1 font-medium">{interviewType}</p>
              </div>

              <div>
                <p className="text-gray-500">Difficulty</p>
                <p className="mt-1 font-medium">{difficulty}</p>
              </div>

              <div>
                <p className="text-gray-500">Domain</p>
                <p className="mt-1 font-medium">{domain}</p>
              </div>

              <div>
                <p className="text-gray-500">Questions</p>
                <p className="mt-1 font-medium">{questionCount}</p>
              </div>

              <div>
                <p className="text-gray-500">Duration</p>
                <p className="mt-1 font-medium text-cyan-300">
                  {interviewDuration} minutes
                </p>
              </div>

              <div className="col-span-2">
                <p className="text-gray-500">Selected Resume</p>
                <p className="mt-1 font-medium">
                  {resumes.find(
                    (resume) => String(resume.id) === resumeId
                  )?.original_filename || "No resume selected"}
                </p>
              </div>

              {selectedTemplate && (
                <div className="col-span-2">
                  <p className="text-gray-500">Recruiter Template</p>
                  <p className="mt-1 font-medium text-purple-300">
                    {selectedTemplate.title}
                  </p>
                </div>
              )}
            </div>
          </div>

          <button
            onClick={handleStart}
            disabled={!devicesReady || isCheckingDevices || !deviceStream}
            className="flex w-full items-center justify-center gap-3 rounded-xl bg-gradient-to-r from-cyan-500 to-purple-600 py-4 font-semibold shadow-lg shadow-purple-950/30 transition hover:scale-[1.01] disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:scale-100"
          >
            {!devicesReady || isCheckingDevices ? (
              <>
                <LoaderCircle size={19} className="animate-spin" />
                Verify Camera & Microphone First
              </>
            ) : (
              <>
                Continue to Interview
                <ArrowRight size={19} />
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
};

export default InterviewSetup;
