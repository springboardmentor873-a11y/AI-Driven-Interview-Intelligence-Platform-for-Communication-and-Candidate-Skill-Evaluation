import { useState, useEffect, useRef } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import {
  FileText,
  Upload,
  Sparkles,
  Briefcase,
  GraduationCap,
  Cpu,
  Trash2,
  ExternalLink,
  ArrowRight,
  CheckCircle2,
  AlertCircle,
  X,
} from 'lucide-react';
import api from '../api';
import AppShell from '../components/AppShell';
import { AIBadge, LuminousButton, PageMotion } from '../components/LuminousUI';
import { useConfirm } from '../components/ConfirmProvider';
import { useToast } from '../components/ToastProvider';

export default function ResumeUpload() {
  const [user, setUser] = useState(null);
  const [resumes, setResumes] = useState([]);
  const [file, setFile] = useState(null);
  const [dragActive, setDragActive] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [parsingId, setParsingId] = useState(null);
  const [deletingId, setDeletingId] = useState(null);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const fileInputRef = useRef(null);
  const nav = useNavigate();
  const confirm = useConfirm();
  const toast = useToast();

  useEffect(() => {
    const fetchProfileAndResumes = async () => {
      try {
        const userRes = await api.get('/auth/me/');
        if (userRes.data.role !== 'candidate') {
          nav('/dashboard');
          return;
        }
        setUser(userRes.data);
        const resumeRes = await api.get('/resumes/');
        setResumes(resumeRes.data);
      } catch {
        localStorage.removeItem('access');
        localStorage.removeItem('refresh');
        nav('/login');
      }
    };
    fetchProfileAndResumes();
  }, [nav]);

  const handleFileChange = (e) => {
    const selectedFile = e.target.files?.[0] || null;
    setError('');
    setSuccess('');

    if (selectedFile) {
      if (!selectedFile.name.toLowerCase().endsWith('.pdf')) {
        setError('Invalid file type. Only PDF (.pdf) files are allowed.');
        setFile(null);
        e.target.value = '';
        return;
      }
      if (selectedFile.size > 5 * 1024 * 1024) {
        setError('File size exceeds the 5 MB limit. Please select a smaller PDF.');
        setFile(null);
        e.target.value = '';
        return;
      }
    }
    setFile(selectedFile);
  };

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!file) {
      setError('Please select a valid PDF resume file to upload.');
      return;
    }
    setError('');
    setSuccess('');
    setUploading(true);

    const formData = new FormData();
    formData.append('file', file);

    try {
      const { data } = await api.post('/resumes/', formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });
      setSuccess('Resume uploaded and parsed with Luminous AI successfully!');
      setResumes([data, ...resumes]);
      setFile(null);
      e.target.reset();
    } catch (err) {
      const backendErr =
        err.response?.data?.file?.[0] ||
        err.response?.data?.detail ||
        err.response?.data?.error ||
        'Failed to upload resume. Please check the file and try again.';
      setError(backendErr);
    } finally {
      setUploading(false);
    }
  };

  const handleParseAI = async (id) => {
    setError('');
    setSuccess('');
    setParsingId(id);

    try {
      const { data } = await api.post(`/resumes/${id}/parse/`);
      setResumes(resumes.map((r) => (r.id === id ? data : r)));
      setSuccess('Groq AI successfully extracted skills, experience, education, and target roles!');
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to extract skills via Groq AI.');
    } finally {
      setParsingId(null);
    }
  };

  const handleDelete = async (id) => {
    const ok = await confirm({
      title: 'Delete Resume?',
      message: 'This PDF resume and its extracted AI skills will be permanently removed.',
      confirmLabel: 'Delete Resume',
      variant: 'danger',
    });
    if (!ok) return;
    setError('');
    setSuccess('');
    setDeletingId(id);

    try {
      await api.delete(`/resumes/${id}/`);
      setResumes(resumes.filter((r) => r.id !== id));
      setSuccess('Resume deleted successfully.');
      toast.success('Resume Deleted', 'Your resume has been removed from your profile.');
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to delete resume. Please try again.');
      toast.error('Delete Failed', 'Could not delete resume.');
    } finally {
      setDeletingId(null);
    }
  };

  const formatFileSize = (bytes) => {
    if (!bytes) return 'N/A';
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  };

  return (
    <AppShell user={user} pageTitle="Resume Intelligence & Skill Studio" tourKey="resumes" autoStartTour>
      <PageMotion className="space-y-7">
        {/* Page Header */}
        <div className="space-y-1.5">
          <AIBadge tone="violet">AI Skill &amp; Experience Extraction</AIBadge>
          <h1 className="font-display text-2xl sm:text-3xl font-extrabold text-[#20243A] tracking-tight">
            Resume Intelligence &amp; Skill Profile
          </h1>
          <p className="text-sm text-[#737B91]">
            Upload your PDF resume to extract technical proficiencies, work experience, education, and launch role-tailored interviews.
          </p>
        </div>

        {/* Upload Studio Card */}
        <div data-tour="resume-upload-box" className="luminous-card p-6 sm:p-8 space-y-5">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[#F0EEFF] text-[#635BEB] flex items-center justify-center">
              <Upload className="w-5 h-5" />
            </div>
            <div>
              <h2 className="font-display text-base font-bold text-[#20243A]">Upload PDF Resume</h2>
              <p className="text-xs text-[#737B91]">PDF format • Max 5 MB • Automatically parsed via Groq LPU</p>
            </div>
          </div>

          {error && (
            <div className="flex items-center gap-2 p-3.5 rounded-xl bg-[#FFF1F3] border border-[#FBC5CC] text-[#C24554] text-xs font-semibold">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {success && (
            <div className="flex items-center gap-2 p-3.5 rounded-xl bg-[#E6FAF6] border border-[#A7EDE0] text-[#128A76] text-xs font-semibold">
              <CheckCircle2 className="w-4 h-4 shrink-0" />
              <span>{success}</span>
            </div>
          )}

          <form onSubmit={handleUpload} className="space-y-4">
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragActive(true);
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragActive(false);
                const dropped = e.dataTransfer?.files?.[0];
                if (dropped) {
                  handleFileChange({ target: { files: [dropped], value: '' } });
                }
              }}
              onClick={() => fileInputRef.current?.click()}
              className={`rounded-2xl border-2 border-dashed p-7 text-center cursor-pointer transition-all ${
                dragActive
                  ? 'border-[#635BEB] bg-[#F0EEFF]/80 scale-[1.01]'
                  : 'border-[#DCD7FE] bg-[#F7F8FC] hover:border-[#635BEB]/60 hover:bg-[#F0EEFF]/40'
              }`}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,application/pdf"
                onChange={handleFileChange}
                className="hidden"
              />
              {file ? (
                <div className="flex flex-col sm:flex-row items-center justify-center gap-3">
                  <div className="inline-flex items-center gap-2.5 px-4 py-2.5 rounded-xl bg-white border border-[#DCD7FE] shadow-xs">
                    <FileText className="w-5 h-5 text-[#635BEB]" />
                    <div className="text-left">
                      <div className="text-xs font-bold text-[#20243A]">{file.name}</div>
                      <div className="text-[11px] text-[#737B91] tabular-nums">{formatFileSize(file.size)}</div>
                    </div>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setFile(null);
                      }}
                      className="ml-2 p-1 rounded-lg hover:bg-[#FFF1F3] text-[#9AA2B2] hover:text-[#C24554] cursor-pointer"
                      aria-label="Remove selected file"
                    >
                      <X className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              ) : (
                <div className="space-y-2">
                  <div className="w-11 h-11 rounded-2xl bg-brand-gradient text-white flex items-center justify-center mx-auto shadow-[0_6px_16px_rgba(99,91,235,0.28)]">
                    <Upload className="w-5 h-5" />
                  </div>
                  <div className="text-sm font-bold text-[#20243A]">
                    Drag &amp; drop your PDF resume here, or <span className="text-[#635BEB]">browse files</span>
                  </div>
                  <p className="text-xs text-[#9AA2B2]">
                    Supports .pdf up to 5 MB • Auto-extracts skills, experience, education &amp; target roles
                  </p>
                </div>
              )}
            </div>

            <div className="flex justify-end">
              <LuminousButton
                type="submit"
                variant="primary"
                loading={uploading}
                disabled={!file}
                icon={Sparkles}
                className="whitespace-nowrap py-2.5 px-6"
              >
                {uploading ? 'Parsing PDF...' : 'Upload & Analyze'}
              </LuminousButton>
            </div>
          </form>
        </div>

        {/* Parsed Resumes List */}
        <div data-tour="resume-list" className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-lg font-bold text-[#20243A] tabular-nums">
              Uploaded Resumes ({resumes.length})
            </h2>
          </div>

          {resumes.length === 0 ? (
            <div className="luminous-card p-10 text-center text-sm text-[#737B91]">
              No resumes uploaded yet. Upload your first PDF resume above to unlock AI role recommendations.
            </div>
          ) : (
            <div className="space-y-6">
              {resumes.map((r) => (
                <div key={r.id} className="luminous-card p-6 sm:p-7 space-y-6">
                  {/* Card Header */}
                  <div className="flex flex-col lg:flex-row justify-between lg:items-center gap-4 pb-4 border-b border-[#E8EAF2]">
                    <div className="flex items-start gap-3">
                      <div className="w-10 h-10 rounded-xl bg-[#F0EEFF] text-[#635BEB] flex items-center justify-center shrink-0">
                        <FileText className="w-5 h-5" />
                      </div>
                      <div>
                        <div className="flex items-center gap-2.5 flex-wrap">
                          <span className="font-display font-bold text-[#20243A] text-base">
                            {r.file_name || `Resume #${r.id}`}
                          </span>
                          <span
                            className={`text-[11px] px-2.5 py-0.5 rounded-full font-semibold ${
                              r.parsing_status === 'completed'
                                ? 'bg-[#E6FAF6] text-[#128A76] border border-[#A7EDE0]'
                                : r.parsing_status === 'failed'
                                ? 'bg-[#FFF1F3] text-[#C24554]'
                                : 'bg-[#FFF7E6] text-[#B57B12]'
                            }`}
                          >
                            {r.parsing_status === 'completed' ? 'AI Parsed' : r.parsing_status}
                          </span>
                        </div>
                        <span className="text-xs text-[#9AA2B2] mt-0.5 block tabular-nums">
                          {formatFileSize(r.file_size)} • Uploaded {new Date(r.uploaded_at).toLocaleString()}
                        </span>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <Link to={`/interview/setup?resume_id=${r.id}`}>
                        <LuminousButton variant="primary" icon={ArrowRight} className="py-1.5 px-3 text-xs">
                          Start Mock Interview
                        </LuminousButton>
                      </Link>

                      <LuminousButton
                        type="button"
                        variant="secondary"
                        loading={parsingId === r.id}
                        icon={Sparkles}
                        onClick={() => handleParseAI(r.id)}
                        className="py-1.5 px-3 text-xs"
                      >
                        {parsingId === r.id ? 'Analyzing...' : 'Re-Extract AI'}
                      </LuminousButton>

                      {r.file && (
                        <a
                          href={r.file}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#737B91] hover:text-[#20243A] px-3 py-1.5 border border-[#E8EAF2] rounded-xl hover:bg-[#F7F8FC] transition"
                        >
                          <ExternalLink className="w-3.5 h-3.5" />
                          PDF
                        </a>
                      )}

                      <LuminousButton
                        type="button"
                        variant="danger"
                        loading={deletingId === r.id}
                        onClick={() => handleDelete(r.id)}
                        className="py-1.5 px-2.5 text-xs"
                        aria-label="Delete resume"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </LuminousButton>
                    </div>
                  </div>

                  {/* AI Summary */}
                  {r.summary && (
                    <div className="luminous-ai-card p-4 sm:p-5 space-y-1.5">
                      <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-[#635BEB]">
                        <Sparkles className="w-3.5 h-3.5" />
                        Executive Profile Summary
                      </span>
                      <p className="text-sm text-[#20243A] leading-relaxed">{r.summary}</p>
                    </div>
                  )}

                  {/* Categorized Skills */}
                  {r.skills && typeof r.skills === 'object' && Object.keys(r.skills).length > 0 && (
                    <div className="space-y-3">
                      <h4 className="text-xs font-bold text-[#737B91] uppercase tracking-wider">
                        Extracted Skills &amp; Proficiencies
                      </h4>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                        {Object.entries(r.skills).map(([category, items]) =>
                          Array.isArray(items) && items.length > 0 ? (
                            <div key={category} className="bg-[#F7F8FC] p-4 rounded-xl border border-[#E8EAF2]">
                              <span className="text-xs font-semibold text-[#20243A] capitalize block mb-2.5">
                                {category.replace(/_/g, ' ')} ({items.length})
                              </span>
                              <div className="flex flex-wrap gap-1.5">
                                {items.map((item, idx) => (
                                  <span
                                    key={idx}
                                    className="px-2.5 py-0.5 bg-white border border-[#E8EAF2] text-[#20243A] rounded-lg text-xs font-medium"
                                  >
                                    {item}
                                  </span>
                                ))}
                              </div>
                            </div>
                          ) : null
                        )}
                      </div>
                    </div>
                  )}

                  {/* Experience & Education Intelligence */}
                  {((Array.isArray(r.experience) && r.experience.length > 0) ||
                    (Array.isArray(r.education) && r.education.length > 0)) && (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      {Array.isArray(r.experience) && r.experience.length > 0 && (
                        <div className="bg-[#F7F8FC] p-4 rounded-xl border border-[#E8EAF2] space-y-2.5">
                          <h4 className="text-xs font-bold text-[#20243A] uppercase tracking-wider flex items-center gap-1.5">
                            <Briefcase className="w-3.5 h-3.5 text-[#635BEB]" />
                            Parsed Experience ({r.experience.length})
                          </h4>
                          <div className="space-y-2.5">
                            {r.experience.map((exp, idx) => (
                              <div key={idx} className="bg-white p-3.5 rounded-xl border border-[#E8EAF2] text-xs space-y-1">
                                <div className="flex items-center justify-between gap-2">
                                  <span className="font-bold text-[#20243A]">{exp.role || 'Role'}</span>
                                  {exp.duration && <span className="text-[11px] text-[#9AA2B2]">{exp.duration}</span>}
                                </div>
                                {exp.company && <div className="text-[#635BEB] font-semibold">{exp.company}</div>}
                                {exp.description && <p className="text-[#737B91] leading-relaxed">{exp.description}</p>}
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {Array.isArray(r.education) && r.education.length > 0 && (
                        <div className="bg-[#F7F8FC] p-4 rounded-xl border border-[#E8EAF2] space-y-2.5">
                          <h4 className="text-xs font-bold text-[#20243A] uppercase tracking-wider flex items-center gap-1.5">
                            <GraduationCap className="w-3.5 h-3.5 text-[#20BFA5]" />
                            Education Analysis ({r.education.length})
                          </h4>
                          <div className="space-y-2.5">
                            {r.education.map((edu, idx) => (
                              <div key={idx} className="bg-white p-3.5 rounded-xl border border-[#E8EAF2] text-xs space-y-1">
                                <div className="flex items-center justify-between gap-2">
                                  <span className="font-bold text-[#20243A]">{edu.degree || 'Degree'}</span>
                                  {edu.year && <span className="text-[11px] text-[#9AA2B2]">{edu.year}</span>}
                                </div>
                                {edu.institution && <div className="text-[#20243A] font-medium">{edu.institution}</div>}
                                {edu.field && <div className="text-[#737B91]">Field: {edu.field}</div>}
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  )}

                  {/* Flat Detected Technologies Summary */}
                  {Array.isArray(r.technologies) && r.technologies.length > 0 && (
                    <div className="flex items-center gap-1.5 flex-wrap">
                      <span className="inline-flex items-center gap-1 text-xs font-bold text-[#737B91] uppercase mr-1">
                        <Cpu className="w-3.5 h-3.5 text-[#635BEB]" /> Tech Stack:
                      </span>
                      {r.technologies.map((tech, idx) => (
                        <span
                          key={idx}
                          className="text-[11px] font-medium px-2.5 py-0.5 rounded-lg bg-[#F7F8FC] text-[#20243A] border border-[#E8EAF2]"
                        >
                          {tech}
                        </span>
                      ))}
                    </div>
                  )}

                  {/* Recommended Roles (Click to Launch Targeted Interview) */}
                  {r.recommended_roles && r.recommended_roles.length > 0 && (
                    <div className="flex items-center gap-2 flex-wrap pt-1">
                      <span className="text-xs font-bold text-[#737B91] uppercase">
                        Recommended Roles (Practice):
                      </span>
                      {r.recommended_roles.map((role, i) => (
                        <Link
                          key={i}
                          to={`/interview/setup?resume_id=${r.id}&role=${encodeURIComponent(role)}`}
                          className="inline-flex items-center gap-1 text-xs font-semibold px-3 py-1 rounded-full bg-[#F0EEFF] text-[#635BEB] border border-[#DCD7FE] hover:bg-[#E4E0FF] transition"
                        >
                          <span>{role}</span>
                          <ArrowRight className="w-3 h-3" />
                        </Link>
                      ))}
                    </div>
                  )}

                  {/* Raw Text Drawer */}
                  <details className="text-xs text-[#737B91]">
                    <summary className="cursor-pointer font-medium hover:text-[#20243A]">
                      View Raw Extracted Text ({r.text ? r.text.length : 0} characters)
                    </summary>
                    <div className="mt-2 bg-[#F7F8FC] p-4 rounded-xl text-xs font-mono text-[#737B91] max-h-40 overflow-y-auto whitespace-pre-wrap border border-[#E8EAF2]">
                      {r.text || 'No text extracted.'}
                    </div>
                  </details>
                </div>
              ))}
            </div>
          )}
        </div>
      </PageMotion>
    </AppShell>
  );
}
