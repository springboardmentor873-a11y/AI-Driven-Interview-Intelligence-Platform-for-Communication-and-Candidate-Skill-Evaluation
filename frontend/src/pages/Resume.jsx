import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  FileText,
  UploadCloud,
  CheckCircle2,
  Trash2,
  AlertCircle,
  FileCheck,
  Clock,
  Sparkles,
  ArrowRight,
  ShieldCheck,
  Download,
  RefreshCw,
  Award,
  Briefcase,
  GraduationCap,
  Layers,
  Code,
  ExternalLink,
  ChevronRight,
  Info,
  Check,
  TrendingUp,
  PlayCircle,
  X,
  Send,
} from "lucide-react";
import { PageHeading, SectionTitle, Badge, EmptyState } from "../components/UI";
import * as apiModule from "../lib/api";
import { formatStatus } from "../lib/status";

const { candidateApi } = apiModule;

const JOB_ROLES = [
  "Python Developer",
  "Java Developer",
  "Software Engineer",
  "Data Analyst",
  "AI/ML Engineer",
  "Full Stack Developer",
  "Cloud Engineer",
  "Custom Role",
];

const INTERVIEW_TYPES = [
  { id: "Technical", label: "Technical", desc: "Core coding concepts, architecture, debugging & API implementation." },
  { id: "HR", label: "HR", desc: "Company culture, pressure handling, career roadmap & workplace motivation." },
  { id: "Behavioral", label: "Behavioral", desc: "STAR-method situations probing teamwork, conflict resolution & ownership." },
  { id: "Mixed", label: "Mixed", desc: "Balanced combination of technical depth and situational leadership questions." },
];

const DIFFICULTIES = [
  { id: "Beginner", label: "Beginner", desc: "Foundational principles & straightforward syntax" },
  { id: "Intermediate", label: "Intermediate", desc: "Production practices, tradeoffs & debugging" },
  { id: "Advanced", label: "Advanced", desc: "Distributed systems, scalability & edge cases" },
];

const QUESTION_COUNTS = [3, 5, 10];

export default function Resume() {
  const navigate = useNavigate();
  const [demoMode, setDemoMode] = useState(false);
  const fileInputRef = useRef(null);
  const detailsRef = useRef(null);
  const configRef = useRef(null);

  useEffect(() => {
    if (Object.keys(apiModule).includes("authApi")) {
      apiModule.authApi
        .getPublicConfig()
        .then((res) => setDemoMode(Boolean(res?.data?.demo_mode)))
        .catch(() => {});
    }
  }, []);

  // Resume states
  const [resumes, setResumes] = useState([]);
  const [selectedResumeId, setSelectedResumeId] = useState(null);
  const [parsedData, setParsedData] = useState(null);
  const [analysis, setAnalysis] = useState(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [isReplacing, setIsReplacing] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [successMsg, setSuccessMsg] = useState("");
  const [activeTab, setActiveTab] = useState("analysis"); // "analysis" | "parsed"

  // Inline Interview Configuration states
  const [showConfig, setShowConfig] = useState(false);
  const [jobRole, setJobRole] = useState("Full Stack Developer");
  const [customRole, setCustomRole] = useState("");
  const [category, setCategory] = useState("Technical");
  const [difficulty, setDifficulty] = useState("Intermediate");
  const [questionCount, setQuestionCount] = useState(5);
  const [launching, setLaunching] = useState(false);
  const [configError, setConfigError] = useState("");

  const fetchResumes = async (selectId = null) => {
    setLoading(true);
    try {
      const res = await candidateApi.getResumes();
      const list = res.data || [];
      setResumes(list);

      const targetId = selectId || selectedResumeId || (list[0]?.id ?? null);
      if (targetId && list.some((r) => r.id === targetId)) {
        setSelectedResumeId(targetId);
        await loadResumeDetails(targetId);
      } else if (list.length > 0) {
        setSelectedResumeId(list[0].id);
        await loadResumeDetails(list[0].id);
      } else {
        setSelectedResumeId(null);
        setParsedData(null);
        setAnalysis(null);
      }
    } catch {
      setResumes([]);
    } finally {
      setLoading(false);
    }
  };

  const loadResumeDetails = async (resumeId) => {
    setDetailLoading(true);
    try {
      const [parsedRes, analysisRes] = await Promise.all([
        candidateApi.getResumeParsed(resumeId).catch(() => ({ data: null })),
        candidateApi.getResumeAnalysis(resumeId).catch(() => ({ data: null })),
      ]);
      setParsedData(parsedRes.data?.parsed_data || null);
      setAnalysis(analysisRes.data || null);
    } finally {
      setDetailLoading(false);
    }
  };

  useEffect(() => {
    fetchResumes();
  }, []);

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFile(e.dataTransfer.files[0]);
    }
  };

  const handleFile = async (file) => {
    setErrorMsg("");
    setSuccessMsg("");

    if (!file) return;

    const name = file.name.toLowerCase();
    const isPdf = name.endsWith(".pdf") || file.type === "application/pdf";
    const isDocx =
      name.endsWith(".docx") ||
      file.type === "application/vnd.openxmlformats-officedocument.wordprocessingml.document";

    if (!isPdf && !isDocx) {
      setErrorMsg("Please upload a valid document in PDF (.pdf) or Word (.docx) format.");
      return;
    }

    if (file.size > 10 * 1024 * 1024) {
      setErrorMsg("Resume file size cannot exceed 10 MB.");
      return;
    }

    setUploading(true);
    const prevResumeId = isReplacing ? currentResume?.id : null;

    try {
      const res = await candidateApi.uploadResumeFile(file);
      const newResume = res.data;

      // If this was a replace action, delete the previous document to avoid duplicate clutter
      if (prevResumeId && prevResumeId !== newResume.id) {
        await candidateApi.deleteResume(prevResumeId).catch(() => {});
      }

      setSuccessMsg(`Resume "${file.name}" uploaded and parsed successfully.`);
      await fetchResumes(newResume.id);
    } catch (err) {
      setErrorMsg(err.message || "Failed to process resume file. Please ensure it is not corrupt.");
    } finally {
      setUploading(false);
      setIsReplacing(false);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
    }
  };

  const [downloading, setDownloading] = useState(false);

  const handleReplaceClick = () => {
    setIsReplacing(true);
    fileInputRef.current?.click();
  };

  const handleDownloadDocument = async (resume) => {
    if (!resume?.id) return;
    setDownloading(true);
    setErrorMsg("");
    try {
      const res = await candidateApi.downloadResumeFile(resume.id);
      const blob = new Blob([res.data], {
        type: resume.content_type || res.headers?.["content-type"] || "application/octet-stream",
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = resume.filename || "resume.pdf";
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setErrorMsg(err.message || "Could not download the stored resume document.");
    } finally {
      setDownloading(false);
    }
  };

  const handleDelete = async (id) => {
    if (!confirm("Are you sure you want to permanently delete this resume and all its extracted data?")) {
      return;
    }
    setErrorMsg("");
    setSuccessMsg("");
    try {
      await candidateApi.deleteResume(id);
      setSuccessMsg("Resume document deleted.");
      setShowConfig(false);
      await fetchResumes();
    } catch (err) {
      setErrorMsg(err.message || "Failed to delete resume.");
    }
  };

  const handleLaunchInterview = async () => {
    setConfigError("");
    const effectiveRole = jobRole === "Custom Role" ? customRole.trim() : jobRole;
    if (!effectiveRole) {
      setConfigError("Please enter a target job role name.");
      return;
    }

    if (!currentResume) {
      setConfigError("No active resume selected.");
      return;
    }

    setLaunching(true);
    try {
      const res = await candidateApi.generateInterview({
        job_role: effectiveRole,
        category,
        difficulty,
        question_count: questionCount,
        resume_id: currentResume.id,
      });

      const newSession = res.data;
      navigate(`/app/interview?session_id=${newSession.id}`);
    } catch (err) {
      setConfigError(err.message || "Failed to generate interview. Please try again.");
    } finally {
      setLaunching(false);
    }
  };

  const formatFileSize = (bytes) => {
    if (!bytes) return "0 KB";
    const kb = bytes / 1024;
    return kb >= 1024 ? `${(kb / 1024).toFixed(1)} MB` : `${Math.round(kb)} KB`;
  };

  const currentResume = resumes.find((r) => r.id === selectedResumeId) || resumes[0];

  return (
    <div className="max-w-5xl">
      <PageHeading
        eyebrow="CANDIDATE ASSETS"
        title="Resume & Profile Intelligence"
        description="Upload and analyze your professional resume. Extracted technical skills and project details directly personalize your AI mock interviews."
        action={
          resumes.length > 0 && (
            <button
              onClick={() => {
                setIsReplacing(false);
                fileInputRef.current?.click();
              }}
              className="btn-primary text-xs"
              disabled={uploading}
            >
              <UploadCloud size={14} />
              <span>{uploading ? "Processing..." : "Upload New Resume"}</span>
            </button>
          )
        }
      />

      {/* Notifications */}
      {successMsg && (
        <div className="mb-6 p-3 bg-emerald-50 text-emerald-800 text-xs rounded-lg flex items-center justify-between border border-emerald-200">
          <div className="flex items-center gap-2">
            <CheckCircle2 size={16} />
            <span>{successMsg}</span>
          </div>
          <button
            onClick={() => setSuccessMsg("")}
            className="text-emerald-700 font-bold hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {errorMsg && (
        <div className="mb-6 p-3 bg-red-50 text-red-700 text-xs rounded-lg flex items-center justify-between border border-red-200">
          <div className="flex items-center gap-2">
            <AlertCircle size={16} />
            <span>{errorMsg}</span>
          </div>
          <button
            onClick={() => setErrorMsg("")}
            className="text-red-700 font-bold hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Hidden File Input */}
      <input
        ref={fileInputRef}
        type="file"
        accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        onChange={(e) => handleFile(e.target.files?.[0])}
        className="hidden"
      />

      {/* Upload Zone (shown prominently if no resumes uploaded yet) */}
      {resumes.length === 0 && (
        <div
          onDragEnter={handleDrag}
          onDragLeave={handleDrag}
          onDragOver={handleDrag}
          onDrop={handleDrop}
          onClick={() => {
            setIsReplacing(false);
            fileInputRef.current?.click();
          }}
          className={`panel p-8 mb-8 border-2 border-dashed text-center cursor-pointer transition-all duration-200 ${
            dragActive
              ? "border-brand-600 bg-brand-50/50"
              : "border-line hover:border-ocean-sky bg-white"
          }`}
        >
          <div className="max-w-md mx-auto">
            <div className="w-12 h-12 rounded-xl bg-brand-50 text-brand-700 flex items-center justify-center mx-auto mb-4">
              <UploadCloud size={24} />
            </div>
            <h3 className="text-base font-bold text-ink-primary mb-1">
              Upload your resume to initialize AI personalization
            </h3>
            <p className="text-xs text-ink-secondary mb-4 leading-relaxed">
              Drag and drop your file here, or click to browse. We support PDF and Word (.docx) formats up to 10 MB.
            </p>
            <button
              type="button"
              disabled={uploading}
              className="btn-brand text-xs px-5 py-2.5 mx-auto"
            >
              <UploadCloud size={14} />
              <span>{uploading ? "Analyzing document..." : "Select Resume File"}</span>
            </button>
            <p
              className="mt-4 text-[11px] text-ink-secondary leading-relaxed"
              data-testid="resume-privacy-note"
            >
              {demoMode
                ? "Uploaded resumes are processed by AI to extract skills and tailor questions. Please upload sample or non-personal resume details only."
                : "Uploaded resumes are parsed securely solely to extract skills and personalize your practice questions."}
            </p>
          </div>
        </div>
      )}

      {/* Active Resume Management View */}
      {resumes.length > 0 && currentResume && (
        <div>
          {/* Multiple Resumes Selector (if candidate has multiple versions) */}
          {resumes.length > 1 && (
            <div className="panel p-3.5 mb-5 bg-white border border-line flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <span className="text-xs font-bold uppercase tracking-wider text-ink-secondary">
                  Select Active Resume ({resumes.length}):
                </span>
              </div>
              <div className="flex items-center gap-2 overflow-x-auto pb-1 sm:pb-0">
                {resumes.map((r) => {
                  const isSelected = r.id === currentResume.id;
                  return (
                    <button
                      key={r.id}
                      type="button"
                      onClick={() => {
                        setSelectedResumeId(r.id);
                        loadResumeDetails(r.id);
                        setShowConfig(false);
                      }}
                      className={`px-3 py-1.5 rounded-lg text-xs font-semibold whitespace-nowrap transition-all flex items-center gap-2 ${
                        isSelected
                          ? "bg-brand-600 text-white shadow-sm ring-2 ring-brand-200"
                          : "bg-ocean-mist text-ink-primary hover:bg-line-subtle"
                      }`}
                    >
                      <FileText size={13} />
                      <span className="max-w-[150px] truncate">{r.filename}</span>
                      <span
                        className={`w-1.5 h-1.5 rounded-full ${
                          r.status === "parsed" ? "bg-emerald-400" : "bg-amber-400"
                        }`}
                      />
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {/* Current Resume Header Card */}
          <div className="panel p-5 mb-6 bg-white border border-line">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div className="flex items-start gap-3.5">
                <div className="w-11 h-11 rounded-xl bg-ocean-mist text-ink-primary flex items-center justify-center flex-shrink-0">
                  <FileText size={22} />
                </div>
                <div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <h3 className="font-bold text-ink-primary text-base">
                      {currentResume.filename}
                    </h3>
                    <Badge
                      variant={
                        currentResume.status === "parsed"
                          ? "green"
                          : currentResume.status === "failed_ocr_required"
                          ? "amber"
                          : "slate"
                      }
                    >
                      {currentResume.status === "parsed"
                        ? "Parsed & Ready"
                        : currentResume.status === "failed_ocr_required"
                        ? "OCR Required"
                        : formatStatus(currentResume.status)}
                    </Badge>
                  </div>
                  <div className="flex items-center gap-4 text-xs text-ink-secondary mt-1">
                    <span>Size: {formatFileSize(currentResume.file_size)}</span>
                    <span>•</span>
                    <span>
                      Uploaded {new Date(currentResume.created_at).toLocaleDateString()}
                    </span>
                    {currentResume.extracted_skills && (
                      <>
                        <span>•</span>
                        <span className="text-brand-700 font-semibold">
                          {currentResume.extracted_skills.length} skills extracted
                        </span>
                      </>
                    )}
                  </div>
                </div>
              </div>

              {/* Action Buttons */}
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => handleDownloadDocument(currentResume)}
                  disabled={downloading}
                  className="btn-secondary text-xs"
                  title="Download original uploaded document"
                >
                  <Download size={13} />
                  <span>{downloading ? "Downloading..." : "Download Document"}</span>
                </button>
                <button
                  onClick={handleReplaceClick}
                  className="btn-secondary text-xs"
                  title="Upload a revised version to replace this resume"
                  disabled={uploading}
                >
                  <RefreshCw size={13} className={uploading ? "animate-spin" : ""} />
                  <span>Replace</span>
                </button>
                <button
                  onClick={() => handleDelete(currentResume.id)}
                  className="btn-secondary text-xs text-red-600 hover:text-red-700 hover:bg-red-50 border-red-200"
                  title="Delete resume"
                >
                  <Trash2 size={13} />
                </button>
              </div>
            </div>

            {demoMode && (
              <p
                className="mt-3 pt-3 border-t border-line text-[11px] text-ink-secondary"
                data-testid="resume-privacy-note"
              >
                Resumes are processed by AI for skill extraction and interview tailoring. Use sample or non-personal resume details when uploading replacements.
              </p>
            )}

            {/* Scanned PDF warning alert if applicable */}
            {currentResume.status === "failed_ocr_required" && (
              <div className="mt-4 p-3 bg-amber-50 border border-amber-200 rounded-lg text-xs text-amber-800 flex items-start gap-2">
                <AlertCircle size={16} className="mt-0.5 flex-shrink-0" />
                <div>
                  <span className="font-bold">OCR Processing Required:</span> This PDF appears to be a scanned image with no selectable text. Please upload a standard digital PDF or DOCX resume to enable automated skill extraction and AI question personalization.
                </div>
              </div>
            )}
          </div>

          {/* PROMINENT NEXT STEP SECTION: Ready to practise for your next interview? */}
          <div className="panel p-6 bg-gradient-to-r from-brand-50/80 via-white to-surface border border-brand-200 mb-6 shadow-sm rounded-xl">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="max-w-xl">
                <div className="flex items-center gap-2 text-brand-700 text-xs font-bold uppercase tracking-wider mb-1.5">
                  <Sparkles size={14} />
                  <span>Next Step: Practice & Evaluate</span>
                </div>
                <h3 className="text-base font-bold text-ink-primary mb-1">
                  Ready to practise for your next interview?
                </h3>
                <p className="text-xs text-ink-secondary leading-relaxed">
                  Your resume has been analyzed. Start a personalized mock interview based on your skills, projects and experience.
                </p>
                {currentResume.status !== "parsed" && (
                  <p className="text-xs text-amber-700 mt-2 font-medium flex items-center gap-1.5">
                    <AlertCircle size={13} />
                    <span>Upload a valid digital PDF/DOCX to unlock personalized mock interviews.</span>
                  </p>
                )}
              </div>

              <div className="flex items-center gap-2.5 flex-shrink-0">
                <button
                  type="button"
                  onClick={() => {
                    setActiveTab("parsed");
                    setTimeout(() => {
                      detailsRef.current?.scrollIntoView({ behavior: "smooth" });
                    }, 50);
                  }}
                  className="btn-secondary text-xs"
                >
                  <FileCheck size={13} />
                  <span>Review Resume Details</span>
                </button>

                <button
                  type="button"
                  onClick={() => {
                    const willShow = !showConfig;
                    setShowConfig(willShow);
                    if (willShow) {
                      setTimeout(() => {
                        configRef.current?.scrollIntoView({ behavior: "smooth" });
                      }, 50);
                    }
                  }}
                  disabled={currentResume.status !== "parsed" || uploading}
                  className="btn-brand text-xs px-4 py-2 flex items-center gap-1.5 shadow-sm"
                >
                  <PlayCircle size={14} />
                  <span>{showConfig ? "Close Setup" : "Start Mock Interview"}</span>
                </button>
              </div>
            </div>
          </div>

          {/* INLINE INTERVIEW CONFIGURATION DRAWER / PANEL (SAME PAGE) */}
          {showConfig && (
            <div
              ref={configRef}
              className="panel p-6 mb-7 bg-white border-2 border-brand-200 shadow-md rounded-2xl transition-all"
            >
              <div className="flex items-center justify-between pb-4 mb-5 border-b border-line">
                <div>
                  <div className="flex items-center gap-2 text-brand-700 text-xs font-bold uppercase tracking-wider mb-1">
                    <PlayCircle size={14} />
                    <span>Inline Session Setup</span>
                  </div>
                  <h3 className="text-base font-bold text-ink-primary">
                    Configure Your Personalized Mock Interview
                  </h3>
                </div>
                <button
                  type="button"
                  onClick={() => setShowConfig(false)}
                  className="p-1.5 text-ink-muted hover:text-ink-secondary rounded-lg hover:bg-ocean-mist"
                  title="Close configuration"
                >
                  <X size={18} />
                </button>
              </div>

              {/* Grounded Resume Details Summary */}
              <div className="p-3.5 mb-5 bg-surface border border-line rounded-xl">
                <div className="flex items-center justify-between text-xs mb-2">
                  <span className="font-semibold text-ink-primary">
                    Personalized based on active resume: <strong className="text-ink-primary">{currentResume.filename}</strong>
                  </span>
                  <Badge variant="purple">
                    {currentResume.extracted_skills?.length || 0} skills detected
                  </Badge>
                </div>
                {currentResume.extracted_skills && currentResume.extracted_skills.length > 0 ? (
                  <div className="flex flex-wrap gap-1.5">
                    {currentResume.extracted_skills.slice(0, 10).map((skill) => (
                      <Badge key={skill} variant="slate">
                        {skill}
                      </Badge>
                    ))}
                    {currentResume.extracted_skills.length > 10 && (
                      <span className="text-[11px] text-ink-secondary self-center">
                        +{currentResume.extracted_skills.length - 10} more
                      </span>
                    )}
                  </div>
                ) : (
                  <span className="text-xs text-ink-secondary">
                    General questions tailored to role will be synthesized.
                  </span>
                )}
              </div>

              {configError && (
                <div className="p-3 mb-5 bg-red-50 border border-red-200 text-red-700 rounded-lg text-xs flex items-center gap-2">
                  <AlertCircle size={15} />
                  <span>{configError}</span>
                </div>
              )}

              {/* Form Grid */}
              <div className="space-y-5">
                {/* 1. Job Role Selection */}
                <div>
                  <label className="block text-xs font-bold text-ink-primary uppercase tracking-wider mb-2">
                    Target Job Role
                  </label>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                    {JOB_ROLES.map((r) => {
                      const isSelected = jobRole === r;
                      return (
                        <button
                          key={r}
                          type="button"
                          onClick={() => {
                            setJobRole(r);
                            if (r !== "Custom Role") setCustomRole("");
                          }}
                          className={`p-2.5 rounded-lg text-xs font-medium border text-left transition-all ${
                            isSelected
                              ? "border-brand-600 bg-brand-50 text-brand-900 font-bold ring-1 ring-brand-500"
                              : "border-line bg-white text-ink-primary hover:border-line"
                          }`}
                        >
                          {r}
                        </button>
                      );
                    })}
                  </div>
                  {jobRole === "Custom Role" && (
                    <div className="mt-3">
                      <input
                        type="text"
                        value={customRole}
                        onChange={(e) => setCustomRole(e.target.value)}
                        placeholder="Enter custom role title (e.g. SRE, Solutions Architect, iOS Engineer)..."
                        className="w-full px-3 py-2 text-xs border border-line rounded-lg focus:border-brand-600 outline-none"
                      />
                    </div>
                  )}
                </div>

                {/* 2. Interview Type */}
                <div>
                  <label className="block text-xs font-bold text-ink-primary uppercase tracking-wider mb-2">
                    Interview Type / Track
                  </label>
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
                    {INTERVIEW_TYPES.map((t) => {
                      const isSelected = category === t.id;
                      return (
                        <button
                          key={t.id}
                          type="button"
                          onClick={() => setCategory(t.id)}
                          className={`p-3 rounded-xl border text-left transition-all ${
                            isSelected
                              ? "border-brand-600 bg-brand-50/70 text-brand-900 ring-1 ring-brand-500"
                              : "border-line bg-white text-ink-primary hover:border-line"
                          }`}
                        >
                          <div className="font-bold text-xs mb-1 text-ink-primary">{t.label}</div>
                          <div className="text-[11px] text-ink-secondary leading-relaxed">{t.desc}</div>
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* 3. Difficulty and Question Count Row */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  {/* Difficulty */}
                  <div>
                    <label className="block text-xs font-bold text-ink-primary uppercase tracking-wider mb-2">
                      Difficulty Level
                    </label>
                    <div className="space-y-1.5">
                      {DIFFICULTIES.map((d) => {
                        const isSelected = difficulty === d.id;
                        return (
                          <button
                            key={d.id}
                            type="button"
                            onClick={() => setDifficulty(d.id)}
                            className={`w-full p-2.5 rounded-lg border text-left flex items-center justify-between text-xs transition-all ${
                              isSelected
                                ? "border-brand-600 bg-brand-50 text-brand-900 font-bold"
                                : "border-line bg-white text-ink-primary hover:border-line"
                            }`}
                          >
                            <span>{d.label}</span>
                            <span className="text-[10px] text-ink-muted font-normal">{d.desc}</span>
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  {/* Question Count */}
                  <div>
                    <label className="block text-xs font-bold text-ink-primary uppercase tracking-wider mb-2">
                      Number of Questions
                    </label>
                    <div className="grid grid-cols-3 gap-2">
                      {QUESTION_COUNTS.map((cnt) => {
                        const isSelected = questionCount === cnt;
                        return (
                          <button
                            key={cnt}
                            type="button"
                            onClick={() => setQuestionCount(cnt)}
                            className={`p-3 rounded-lg border text-center transition-all ${
                              isSelected
                                ? "border-brand-600 bg-brand-600 text-white font-bold shadow-sm"
                                : "border-line bg-white text-ink-primary hover:bg-surface"
                            }`}
                          >
                            <span className="text-base font-bold block">{cnt}</span>
                            <span className="text-[10px] block opacity-80">
                              {cnt === 3 ? "Quick" : cnt === 5 ? "Standard" : "Full"}
                            </span>
                          </button>
                        );
                      })}
                    </div>
                    <p className="text-[11px] text-ink-secondary mt-3 leading-relaxed">
                      Questions are dynamically tailored to your resume's technical skills and projects using SmartHire AI.
                    </p>
                  </div>
                </div>

                {/* Configuration Action Buttons */}
                <div className="flex items-center justify-between pt-4 border-t border-line">
                  <button
                    type="button"
                    onClick={() => setShowConfig(false)}
                    className="btn-secondary text-xs"
                    disabled={launching}
                  >
                    Cancel / Back to Resume
                  </button>

                  <button
                    type="button"
                    onClick={handleLaunchInterview}
                    disabled={launching}
                    className="btn-brand text-xs px-6 py-2.5 flex items-center gap-2 shadow-sm"
                  >
                    {launching ? (
                      <>
                        <RefreshCw size={14} className="animate-spin" />
                        <span>Generating tailored questions...</span>
                      </>
                    ) : (
                      <>
                        <PlayCircle size={14} />
                        <span>Start Interview</span>
                      </>
                    )}
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* Tab Navigation */}
          <div className="flex items-center gap-2 border-b border-line mb-6">
            <button
              onClick={() => setActiveTab("analysis")}
              className={`pb-3 px-1 text-xs font-bold border-b-2 transition-colors flex items-center gap-1.5 ${
                activeTab === "analysis"
                  ? "border-brand-600 text-brand-700"
                  : "border-transparent text-ink-secondary hover:text-ink-primary"
              }`}
            >
              <Sparkles size={14} />
              <span>AI Profile & Skill Analysis</span>
            </button>
            <button
              onClick={() => setActiveTab("parsed")}
              className={`pb-3 px-1 text-xs font-bold border-b-2 transition-colors flex items-center gap-1.5 ${
                activeTab === "parsed"
                  ? "border-brand-600 text-brand-700"
                  : "border-transparent text-ink-secondary hover:text-ink-primary"
              }`}
            >
              <FileCheck size={14} />
              <span>Extracted Resume Details</span>
            </button>
          </div>

          {/* TAB 1: AI Analysis */}
          {activeTab === "analysis" && (
            <div className="space-y-6">
              {detailLoading ? (
                <div className="panel p-12 text-center text-xs text-ink-secondary">
                  Loading AI candidate analysis...
                </div>
              ) : analysis ? (
                <>
                  {/* Executive Summary Card */}
                  <div className="panel p-6 bg-gradient-to-br from-brand-50/40 via-white to-surface border border-brand-100">
                    <div className="flex items-center justify-between mb-3">
                      <div className="flex items-center gap-2 text-brand-700 text-xs font-bold uppercase tracking-wider">
                        <Sparkles size={14} />
                        <span>Executive Profile Summary</span>
                      </div>
                      <Badge variant="purple">
                        {analysis.experience_level || "Candidate"}
                      </Badge>
                    </div>
                    <p className="text-sm text-ink-primary leading-relaxed font-medium">
                      {analysis.summary}
                    </p>
                  </div>

                  {/* Strengths & Growth Areas Grid */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                    {/* Strengths */}
                    <div className="panel p-5 bg-white border border-line">
                      <div className="flex items-center gap-2 text-emerald-800 text-xs font-bold uppercase tracking-wider mb-3.5">
                        <CheckCircle2 size={15} />
                        <span>Identified Strengths</span>
                      </div>
                      <ul className="space-y-2.5 text-xs text-ink-primary">
                        {analysis.strengths && analysis.strengths.length > 0 ? (
                          analysis.strengths.map((str, idx) => (
                            <li key={idx} className="flex items-start gap-2 leading-relaxed">
                              <span className="text-emerald-500 font-bold mt-0.5">•</span>
                              <span>{str}</span>
                            </li>
                          ))
                        ) : (
                          <li className="text-ink-muted">Standard computer science competencies.</li>
                        )}
                      </ul>
                    </div>

                    {/* Skill Gaps / Focus Areas */}
                    <div className="panel p-5 bg-white border border-line">
                      <div className="flex items-center gap-2 text-amber-800 text-xs font-bold uppercase tracking-wider mb-3.5">
                        <TrendingUp size={15} />
                        <span>Recommended Growth Areas</span>
                      </div>
                      <ul className="space-y-2.5 text-xs text-ink-primary">
                        {analysis.skill_gaps && analysis.skill_gaps.length > 0 ? (
                          analysis.skill_gaps.map((gap, idx) => (
                            <li key={idx} className="flex items-start gap-2 leading-relaxed">
                              <span className="text-amber-500 font-bold mt-0.5">•</span>
                              <span>{gap}</span>
                            </li>
                          ))
                        ) : (
                          <li className="text-ink-muted">Continue deepening systems architecture.</li>
                        )}
                      </ul>
                    </div>
                  </div>

                  {/* Categorized Skills Pills */}
                  {analysis.categorized_technical_skills && (
                    <div className="panel p-5 bg-white border border-line">
                      <h4 className="text-xs font-bold uppercase tracking-wider text-ink-secondary mb-4">
                        Categorized Technical Competencies
                      </h4>
                      <div className="space-y-3.5">
                        {Object.entries(analysis.categorized_technical_skills).map(
                          ([cat, skills]) => {
                            if (!Array.isArray(skills) || skills.length === 0) return null;
                            const label = cat
                              .split("_")
                              .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
                              .join(" ");
                            return (
                              <div key={cat} className="flex flex-col sm:flex-row sm:items-start gap-2">
                                <span className="text-xs font-semibold text-ink-secondary w-48 flex-shrink-0">
                                  {label}
                                </span>
                                <div className="flex flex-wrap gap-1.5 flex-1">
                                  {skills.map((skill) => (
                                    <Badge key={skill} variant="slate">
                                      {skill}
                                    </Badge>
                                  ))}
                                </div>
                              </div>
                            );
                          }
                        )}
                      </div>
                    </div>
                  )}

                  {/* Recommended Target Roles */}
                  {analysis.recommended_roles && analysis.recommended_roles.length > 0 && (
                    <div className="panel p-5 bg-white border border-line">
                      <h4 className="text-xs font-bold uppercase tracking-wider text-ink-secondary mb-3">
                        Recommended Best-Fit Positions
                      </h4>
                      <div className="flex flex-wrap gap-2">
                        {analysis.recommended_roles.map((role) => (
                          <Badge key={role} variant="blue">
                            {role}
                          </Badge>
                        ))}
                      </div>
                    </div>
                  )}
                </>
              ) : (
                <div className="panel p-8 text-center text-xs text-ink-secondary">
                  Profile analysis not generated yet.
                </div>
              )}
            </div>
          )}

          {/* TAB 2: Parsed Information Details */}
          {activeTab === "parsed" && (
            <div ref={detailsRef} className="space-y-6">
              {detailLoading ? (
                <div className="panel p-12 text-center text-xs text-ink-secondary">
                  Loading extracted document details...
                </div>
              ) : parsedData ? (
                <>
                  {/* Personal Contact Info */}
                  {parsedData.personal_info && (
                    <div className="panel p-5 bg-white border border-line">
                      <h4 className="text-xs font-bold uppercase tracking-wider text-ink-secondary mb-3">
                        Extracted Contact Information
                      </h4>
                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
                        <div>
                          <span className="text-ink-muted block mb-0.5">Full Name</span>
                          <span className="font-semibold text-ink-primary">
                            {parsedData.personal_info.full_name || "Not identified"}
                          </span>
                        </div>
                        <div>
                          <span className="text-ink-muted block mb-0.5">Email</span>
                          <span className="font-semibold text-ink-primary font-mono">
                            {parsedData.personal_info.email || "Not identified"}
                          </span>
                        </div>
                        <div>
                          <span className="text-ink-muted block mb-0.5">Phone</span>
                          <span className="font-semibold text-ink-primary">
                            {parsedData.personal_info.phone || "Not identified"}
                          </span>
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Categorized Technical Skills */}
                  {parsedData.technical_skills && (
                    <div className="panel p-5 bg-white border border-line">
                      <h4 className="text-xs font-bold uppercase tracking-wider text-ink-secondary mb-4">
                        Categorized Technical Skills
                      </h4>
                      <div className="space-y-3.5">
                        {Object.entries(parsedData.technical_skills).map(([category, items]) => {
                          if (!Array.isArray(items) || items.length === 0) return null;
                          const label = category
                            .split("_")
                            .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
                            .join(" ");
                          return (
                            <div key={category} className="flex flex-col sm:flex-row sm:items-start gap-2">
                              <span className="text-xs font-semibold text-ink-secondary w-44 flex-shrink-0">
                                {label}
                              </span>
                              <div className="flex flex-wrap gap-1.5 flex-1">
                                {items.map((skill) => (
                                  <Badge key={skill} variant="slate">
                                    {skill}
                                  </Badge>
                                ))}
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}

                  {/* Education */}
                  {parsedData.education && parsedData.education.length > 0 && (
                    <div className="panel p-5 bg-white border border-line">
                      <div className="flex items-center gap-2 text-ink-primary text-xs font-bold uppercase tracking-wider mb-3">
                        <GraduationCap size={15} />
                        <span>Education & Qualifications</span>
                      </div>
                      <div className="space-y-3">
                        {parsedData.education.map((edu, idx) => (
                          <div key={idx} className="p-3 bg-surface rounded-lg text-xs">
                            <div className="font-bold text-ink-primary">{edu.degree}</div>
                            <div className="text-ink-secondary mt-0.5">{edu.institution}</div>
                            {edu.graduation_year && (
                              <div className="text-ink-muted mt-1">Graduation: {edu.graduation_year}</div>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Projects */}
                  {parsedData.projects && parsedData.projects.length > 0 && (
                    <div className="panel p-5 bg-white border border-line">
                      <div className="flex items-center gap-2 text-ink-primary text-xs font-bold uppercase tracking-wider mb-3">
                        <Layers size={15} />
                        <span>Identified Projects</span>
                      </div>
                      <div className="space-y-3">
                        {parsedData.projects.map((proj, idx) => (
                          <div key={idx} className="p-3.5 bg-surface rounded-lg text-xs">
                            <div className="font-bold text-ink-primary text-sm mb-1">{proj.name}</div>
                            <p className="text-ink-secondary leading-relaxed mb-2">{proj.description}</p>
                            {proj.technologies && proj.technologies.length > 0 && (
                              <div className="flex flex-wrap gap-1">
                                {proj.technologies.map((t) => (
                                  <Badge key={t} variant="blue">
                                    {t}
                                  </Badge>
                                ))}
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </>
              ) : (
                <div className="panel p-8 text-center text-xs text-ink-secondary">
                  No parsed fields found in this document.
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
