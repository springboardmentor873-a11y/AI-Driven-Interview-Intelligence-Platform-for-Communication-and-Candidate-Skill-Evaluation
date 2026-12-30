import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  Search,
  Users,
  Filter,
  CheckCircle2,
  FileText,
  Clock,
  Award,
  Download,
  X,
  ExternalLink,
  ChevronLeft,
  ChevronRight,
  UserCheck,
  Mic,
  Eye,
  Info,
  AlertCircle,
} from "lucide-react";
import { PageHeading, Badge, SectionTitle, EmptyState, Modal } from "../components/UI";
import { recruiterApi } from "../lib/api";

const RECRUITER_PILLARS = [
  { key: "communication", label: "Communication (30%)" },
  { key: "confidence", label: "Confidence (25%)" },
  { key: "technical_relevance", label: "Technical Relevance (30%)" },
  { key: "professionalism", label: "Professionalism (15%)" },
];

function getRecruiterRatingLabel(score) {
  if (score === null || score === undefined) return "Not assessed";
  const val = Number(score);
  if (val >= 90) return "Excellent";
  if (val >= 75) return "Good";
  if (val >= 60) return "Average";
  if (val >= 40) return "Needs Improvement";
  return "Poor";
}

export default function CandidateDirectory() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [candidates, setCandidates] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  // Filters & pagination
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [difficultyFilter, setDifficultyFilter] = useState("all");
  const [minScoreFilter, setMinScoreFilter] = useState("");
  const [completedOnly, setCompletedOnly] = useState(false);
  const [sortBy, setSortBy] = useState("recent");
  const [page, setPage] = useState(0);
  const limit = 15;

  // Selected candidate for detail modal
  const [selectedCandidate, setSelectedCandidate] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [pdfDownloadingId, setPdfDownloadingId] = useState(null);
  const [errorMsg, setErrorMsg] = useState("");

  const fetchCandidates = () => {
    setLoading(true);
    setErrorMsg("");
    const params = {
      limit,
      offset: page * limit,
      sort_by: sortBy,
    };
    if (searchQuery.trim()) params.q = searchQuery.trim();
    if (statusFilter !== "all") params.status = statusFilter;
    if (categoryFilter !== "all") params.category = categoryFilter;
    if (difficultyFilter !== "all") params.difficulty = difficultyFilter;
    if (minScoreFilter !== "" && !Number.isNaN(Number(minScoreFilter))) {
      params.min_score = Number(minScoreFilter);
    }
    if (completedOnly) params.has_completed_interview = true;

    recruiterApi
      .getCandidates(params)
      .then((res) => {
        setCandidates(res.data?.items || []);
        setTotal(res.data?.total || 0);
      })
      .catch((err) => {
        setCandidates([]);
        setTotal(0);
        setErrorMsg(err?.message || "Could not load candidate directory.");
      })
      .finally(() => {
        setLoading(false);
      });
  };

  useEffect(() => {
    fetchCandidates();
  }, [page, statusFilter, categoryFilter, difficultyFilter, minScoreFilter, completedOnly, sortBy]);

  // Handle URL query parameter ?id=...
  useEffect(() => {
    const candidateId = searchParams.get("id");
    if (candidateId) {
      loadCandidateDetail(candidateId);
    }
  }, [searchParams]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    setPage(0);
    fetchCandidates();
  };

  const loadCandidateDetail = (candidateId) => {
    setDetailLoading(true);
    setErrorMsg("");
    recruiterApi
      .getCandidate(candidateId)
      .then((res) => {
        setSelectedCandidate(res.data);
      })
      .catch((err) => {
        setSelectedCandidate(null);
        setErrorMsg(err?.message || "Could not load candidate profile.");
      })
      .finally(() => {
        setDetailLoading(false);
      });
  };

  const closeDetail = () => {
    setSelectedCandidate(null);
    if (searchParams.get("id")) {
      searchParams.delete("id");
      setSearchParams(searchParams);
    }
  };

  const totalPages = Math.ceil(total / limit);

  return (
    <div>
      <PageHeading
        eyebrow="TALENT DISCOVERY"
        title="Candidate Directory"
        description="Search, inspect, and evaluate candidates registered across all mock interview tracks."
      />

      {errorMsg && candidates.length > 0 && (
        <div className="mb-6 p-3 bg-red-50 border border-red-200 text-red-700 text-xs rounded-lg flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertCircle size={15} />
            <span>{errorMsg}</span>
          </div>
          <button
            type="button"
            onClick={fetchCandidates}
            className="font-semibold underline hover:text-red-900"
          >
            Retry
          </button>
        </div>
      )}

      {/* Filter Toolbar */}
      <div className="panel mb-6 p-4 space-y-3">
        <form
          onSubmit={handleSearchSubmit}
          className="flex flex-col sm:flex-row items-center gap-3 justify-between"
        >
          <div className="field-wrap flex-1 w-full sm:max-w-md">
            <Search size={16} />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search by candidate name or email..."
            />
          </div>

          <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
            <select
              aria-label="Account status"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setPage(0);
              }}
              className="h-10 px-3 border border-line rounded-lg text-xs bg-white text-ink-primary outline-none focus:border-brand-600"
            >
              <option value="all">All Statuses</option>
              <option value="active">Active Only</option>
              <option value="suspended">Suspended</option>
            </select>

            <select
              aria-label="Interview track"
              value={categoryFilter}
              onChange={(e) => {
                setCategoryFilter(e.target.value);
                setPage(0);
              }}
              className="h-10 px-3 border border-line rounded-lg text-xs bg-white text-ink-primary outline-none focus:border-brand-600"
            >
              <option value="all">All Tracks</option>
              <option value="Technical">Technical</option>
              <option value="Behavioral">Behavioral</option>
              <option value="HR">HR</option>
              <option value="Mixed">Mixed</option>
            </select>

            <select
              aria-label="Difficulty level"
              value={difficultyFilter}
              onChange={(e) => {
                setDifficultyFilter(e.target.value);
                setPage(0);
              }}
              className="h-10 px-3 border border-line rounded-lg text-xs bg-white text-ink-primary outline-none focus:border-brand-600"
            >
              <option value="all">All Difficulties</option>
              <option value="Beginner">Beginner</option>
              <option value="Intermediate">Intermediate</option>
              <option value="Advanced">Advanced</option>
            </select>

            <select
              aria-label="Minimum average score"
              value={minScoreFilter}
              onChange={(e) => {
                setMinScoreFilter(e.target.value);
                setPage(0);
              }}
              className="h-10 px-3 border border-line rounded-lg text-xs bg-white text-ink-primary outline-none focus:border-brand-600"
            >
              <option value="">Any Score</option>
              <option value="60">60%+ Score</option>
              <option value="75">75%+ Score</option>
              <option value="85">85%+ Score</option>
            </select>

            <select
              aria-label="Sort candidates"
              value={sortBy}
              onChange={(e) => {
                setSortBy(e.target.value);
                setPage(0);
              }}
              className="h-10 px-3 border border-line rounded-lg text-xs bg-white text-ink-primary outline-none focus:border-brand-600"
            >
              <option value="recent">Newest Registered</option>
              <option value="score_desc">Highest Score First</option>
              <option value="score_asc">Lowest Score First</option>
              <option value="interviews_desc">Most Completed</option>
            </select>

            <button type="submit" className="btn-primary text-xs h-10 px-4">
              Search
            </button>
          </div>
        </form>

        <div className="flex items-center justify-between flex-wrap gap-2 text-xs pt-2 border-t border-line">
          <label className="inline-flex items-center gap-2 text-ink-secondary cursor-pointer">
            <input
              type="checkbox"
              checked={completedOnly}
              onChange={(e) => {
                setCompletedOnly(e.target.checked);
                setPage(0);
              }}
              className="rounded border-line text-brand-600 focus:ring-brand-500"
            />
            <span>Show only candidates with completed interviews</span>
          </label>

          {(searchQuery ||
            statusFilter !== "all" ||
            categoryFilter !== "all" ||
            difficultyFilter !== "all" ||
            minScoreFilter !== "" ||
            completedOnly ||
            sortBy !== "recent") && (
            <button
              type="button"
              onClick={() => {
                setSearchQuery("");
                setStatusFilter("all");
                setCategoryFilter("all");
                setDifficultyFilter("all");
                setMinScoreFilter("");
                setCompletedOnly(false);
                setSortBy("recent");
                setPage(0);
              }}
              className="text-brand-600 hover:underline font-semibold"
            >
              Clear all filters
            </button>
          )}
        </div>
      </div>

      {/* Candidate List Table */}
      <div className="panel mb-6">
        <div className="flex items-center justify-between mb-4">
          <SectionTitle
            title="Candidate Pool"
            subtitle={
              errorMsg && candidates.length === 0
                ? "Unable to load registered candidates"
                : `Showing ${candidates.length} of ${total} registered candidates`
            }
          />
        </div>

        {loading ? (
          <div className="py-16 text-center text-xs text-ink-secondary">
            Searching candidates...
          </div>
        ) : errorMsg && candidates.length === 0 ? (
          <div
            className="p-6 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-3"
            data-testid="candidate-directory-error"
          >
            <div className="flex items-center gap-2">
              <AlertCircle size={16} className="flex-shrink-0" />
              <span>{errorMsg}</span>
            </div>
            <button
              type="button"
              onClick={fetchCandidates}
              className="btn-secondary text-xs self-start sm:self-auto"
            >
              Retry
            </button>
          </div>
        ) : candidates.length > 0 ? (
          <div className="data-table-container">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Candidate</th>
                  <th>Status</th>
                  <th>Resume</th>
                  <th>Interviews</th>
                  <th>Avg. Score</th>
                  <th>Registered</th>
                  <th className="text-right">Action</th>
                </tr>
              </thead>
              <tbody>
                {candidates.map((c) => (
                  <tr key={c.id}>
                    <td>
                      <div className="font-semibold text-ink-primary">{c.full_name}</div>
                      <div className="text-xs text-ink-secondary font-mono">{c.email}</div>
                    </td>
                    <td>
                      <Badge variant={c.status === "active" ? "green" : "amber"}>
                        {c.status}
                      </Badge>
                    </td>
                    <td>
                      {c.resume_count > 0 ? (
                        <span className="text-emerald-700 font-medium text-xs flex items-center gap-1">
                          <CheckCircle2 size={13} />
                          <span>{c.resume_count} uploaded</span>
                        </span>
                      ) : (
                        <span className="text-xs text-ink-muted">None</span>
                      )}
                    </td>
                    <td>
                      <span className="font-semibold text-ink-primary text-xs block">
                        {c.interview_count} sessions
                      </span>
                      {c.completed_interview_count > 0 && (
                        <span className="text-[11px] text-ink-secondary">
                          {c.evaluated_interview_count ?? c.completed_interview_count} evaluated
                        </span>
                      )}
                    </td>
                    <td>
                      <span className="font-medium text-ink-primary text-xs block">
                        {c.average_score !== null && c.average_score !== undefined
                          ? `${c.average_score}%`
                          : "—"}
                      </span>
                      {c.best_score !== null && c.best_score !== undefined && (
                        <span className="text-[11px] text-ink-secondary">Best {c.best_score}%</span>
                      )}
                    </td>
                    <td>
                      <span className="text-xs text-ink-secondary">
                        {new Date(c.created_at).toLocaleDateString()}
                      </span>
                    </td>
                    <td className="text-right">
                      <button
                        onClick={() => loadCandidateDetail(c.id)}
                        className="btn-secondary text-xs py-1 px-3"
                      >
                        Inspect Profile
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            icon={Users}
            title="No candidates match your criteria"
            description="Try modifying your search query or removing the status filter."
            action={
              <button
                onClick={() => {
                  setSearchQuery("");
                  setStatusFilter("all");
                  setCategoryFilter("all");
                  setDifficultyFilter("all");
                  setMinScoreFilter("");
                  setCompletedOnly(false);
                  setSortBy("recent");
                  setPage(0);
                  fetchCandidates();
                }}
                className="btn-secondary text-xs"
              >
                Clear Filters
              </button>
            }
          />
        )}

        {/* Pagination */}
        {totalPages > 1 && (
          <div className="flex items-center justify-between mt-4 pt-4 border-t border-line text-xs text-ink-secondary">
            <span>
              Page {page + 1} of {totalPages}
            </span>
            <div className="flex items-center gap-2">
              <button
                disabled={page === 0}
                onClick={() => setPage((p) => p - 1)}
                className="btn-secondary py-1 px-2.5 text-xs"
              >
                <ChevronLeft size={14} />
                <span>Previous</span>
              </button>
              <button
                disabled={page + 1 >= totalPages}
                onClick={() => setPage((p) => p + 1)}
                className="btn-secondary py-1 px-2.5 text-xs"
              >
                <span>Next</span>
                <ChevronRight size={14} />
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Candidate Detail Modal / Drawer */}
      {selectedCandidate && (
        <Modal
          isOpen={true}
          onClose={closeDetail}
          title={selectedCandidate.full_name}
          description={`Registered candidate · ${selectedCandidate.email}`}
        >
          <div className="space-y-5 text-xs max-h-[75vh] overflow-y-auto pr-1">
            {/* Candidate Metadata */}
            <div className="p-3 bg-surface rounded-lg border border-line grid grid-cols-2 gap-3">
              <div>
                <span className="text-ink-secondary block mb-0.5">Status</span>
                <Badge
                  variant={selectedCandidate.status === "active" ? "green" : "amber"}
                >
                  {selectedCandidate.status}
                </Badge>
              </div>
              <div>
                <span className="text-ink-secondary block mb-0.5">Registration</span>
                <span className="text-ink-primary font-medium">
                  {new Date(selectedCandidate.created_at).toLocaleDateString()}
                </span>
              </div>
            </div>

            {/* Resumes */}
            <div>
              <h4 className="font-bold text-ink-primary mb-2 flex items-center gap-1.5">
                <FileText size={15} />
                <span>Uploaded Resumes ({selectedCandidate.resumes?.length || 0})</span>
              </h4>
              {selectedCandidate.resumes?.length > 0 ? (
                <div className="space-y-2">
                  {selectedCandidate.resumes.map((r) => (
                    <div
                      key={r.id}
                      className="p-3 border border-line rounded-lg bg-white space-y-2"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="min-w-0 flex-1">
                          <strong className="block text-ink-primary truncate">
                            {r.filename}
                          </strong>
                          <span className="text-[11px] text-ink-secondary">
                            {(r.file_size / 1024).toFixed(1)} KB ·{" "}
                            {new Date(r.created_at).toLocaleDateString()}
                            {r.analysis?.experience_level ? ` · ${r.analysis.experience_level}` : ""}
                          </span>
                        </div>
                        <Badge variant="blue">
                          {r.filename?.toLowerCase().endsWith(".docx") ? "DOCX Document" : "PDF Document"}
                        </Badge>
                      </div>
                      {r.extracted_skills?.length > 0 && (
                        <div className="flex flex-wrap gap-1">
                          {r.extracted_skills.slice(0, 8).map((skill) => (
                            <Badge key={skill} variant="slate">
                              {skill}
                            </Badge>
                          ))}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-ink-secondary text-xs italic">
                  Candidate has not uploaded a resume yet.
                </p>
              )}
            </div>

            {/* Interviews */}
            <div>
              <h4 className="font-bold text-ink-primary mb-2 flex items-center gap-1.5">
                <Clock size={15} />
                <span>
                  Interview Sessions ({selectedCandidate.interviews?.length || 0})
                </span>
              </h4>
              {selectedCandidate.interviews?.length > 0 ? (
                <div className="space-y-3" data-testid="recruiter-interview-list">
                  {selectedCandidate.interviews.map((iv) => {
                    const ev = iv.evaluation || null;
                    const breakdown = ev?.scoring_breakdown || null;
                    const pillars = ev?.pillar_scores || null;
                    const speech = iv.speech_metrics || null;
                    const vision = iv.vision_metrics || null;
                    const isDegradedVision = vision?.analysis_engine === "opencv_haar_fallback";
                    const coveragePct =
                      breakdown?.available_weight_coverage !== undefined
                        ? Math.round(breakdown.available_weight_coverage * 100)
                        : null;
                    const isComplete = breakdown?.is_complete_assessment;
                    const ratingText =
                      iv.score === null || iv.score === undefined
                        ? "Not assessed"
                        : ev?.rating_label || getRecruiterRatingLabel(iv.score);

                    return (
                      <div
                        key={iv.id}
                        className="p-3.5 border border-line rounded-lg bg-white space-y-2.5"
                      >
                        <div className="flex items-center justify-between gap-2 flex-wrap">
                          <div>
                            <span className="font-bold text-ink-primary block">
                              {iv.job_role || "Software Engineer"} · {iv.category} Track
                            </span>
                            <span className="text-[11px] text-ink-secondary">
                              Difficulty: {iv.difficulty} · Duration:{" "}
                              {Math.floor(iv.duration_seconds / 60)}m{" "}
                              {iv.duration_seconds % 60}s · {iv.question_count} questions
                            </span>
                          </div>
                          <div className="flex items-center gap-1.5 flex-wrap">
                            {iv.score !== null && iv.score !== undefined ? (
                              <Badge variant={iv.score >= 75 ? "green" : iv.score >= 60 ? "blue" : "amber"}>
                                {iv.score}% · {ratingText}
                              </Badge>
                            ) : (
                              <Badge variant="slate">Not assessed</Badge>
                            )}
                            {breakdown && iv.score !== null && (
                              <Badge variant={isComplete ? "green" : "amber"}>
                                {isComplete
                                  ? "Complete (100%)"
                                  : `Incomplete (${coveragePct ?? 75}% coverage)`}
                              </Badge>
                            )}
                            {ev?.ai_provider && (
                              <Badge variant={ev.ai_provider === "rule_based_fallback" ? "amber" : "slate"}>
                                {ev.ai_provider === "rule_based_fallback"
                                  ? "Rule-based baseline"
                                  : "AI-assisted"}
                              </Badge>
                            )}
                            <button
                              type="button"
                              disabled={pdfDownloadingId === iv.id}
                              onClick={async () => {
                                setPdfDownloadingId(iv.id);
                                try {
                                  const res = await recruiterApi.downloadCandidateInterviewReportPdf(
                                    selectedCandidate.id,
                                    iv.id
                                  );
                                  const blob =
                                    res.data instanceof Blob
                                      ? res.data
                                      : new Blob([res.data], { type: "application/pdf" });
                                  const disp = res.headers?.["content-disposition"] || "";
                                  const match = disp.match(/filename="?([^"]+)"?/i);
                                  const url = URL.createObjectURL(blob);
                                  const a = document.createElement("a");
                                  a.href = url;
                                  a.download =
                                    match?.[1] ||
                                    `smarthire-candidate-assessment.pdf`;
                                  a.click();
                                  URL.revokeObjectURL(url);
                                } catch (err) {
                                  setErrorMsg(
                                    err?.message || "Unable to download PDF assessment report."
                                  );
                                } finally {
                                  setPdfDownloadingId(null);
                                }
                              }}
                              className="btn-secondary text-[11px] py-1 px-2"
                            >
                              <Download size={12} />
                              <span>{pdfDownloadingId === iv.id ? "PDF..." : "PDF"}</span>
                            </button>
                          </div>
                        </div>

                        {/* Four-Pillar Summary */}
                        {pillars && iv.score !== null && (
                          <div className="grid grid-cols-2 gap-2 pt-1">
                            {RECRUITER_PILLARS.map((p) => {
                              const val = pillars[p.key];
                              const avail = val !== null && val !== undefined;
                              return (
                                <div
                                  key={p.key}
                                  className="px-2.5 py-1.5 rounded bg-surface border border-line flex items-center justify-between text-[11px]"
                                >
                                  <span className="text-ink-secondary font-medium">{p.label}</span>
                                  <span
                                    className={
                                      avail
                                        ? "font-bold text-ink-primary"
                                        : "text-ink-muted italic"
                                    }
                                  >
                                    {avail ? `${val}%` : "Unavailable"}
                                  </span>
                                </div>
                              );
                            })}
                          </div>
                        )}

                        {breakdown && !isComplete && iv.score !== null && (
                          <div className="p-2 rounded bg-amber-50/70 border border-amber-200 text-[11px] text-amber-900 flex items-start gap-1.5">
                            <Info size={13} className="mt-0.5 flex-shrink-0" />
                            <span>
                              Incomplete assessment ({coveragePct}% nominal weight coverage):{" "}
                              {breakdown.calculation_method}
                            </span>
                          </div>
                        )}

                        {/* Aggregated Multimodal Summary (No raw audio/video exposed) */}
                        {(speech || vision) && (
                          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[11px]">
                            <div className="p-2 rounded bg-surface border border-line">
                              <span className="font-semibold text-ink-primary flex items-center gap-1 mb-1">
                                <Mic size={12} className="text-brand-600" />
                                <span>Speech Delivery</span>
                              </span>
                              {speech?.status === "completed" ? (
                                <span className="text-ink-secondary block">
                                  Pace: {speech.average_wpm ? `${speech.average_wpm} WPM` : "Unavailable"} ·
                                  Fillers: {speech.total_fillers ?? 0} ({speech.filler_rate_percent ?? 0}%)
                                </span>
                              ) : (
                                <span className="text-ink-muted italic block">
                                  Speech metrics unavailable
                                </span>
                              )}
                            </div>

                            <div className="p-2 rounded bg-surface border border-line">
                              <span className="font-semibold text-ink-primary flex items-center gap-1 mb-1">
                                <Eye size={12} className="text-brand-600" />
                                <span>Visual Observations</span>
                              </span>
                              {vision && vision.total_frames > 0 ? (
                                <span className="text-ink-secondary block">
                                  {!isDegradedVision && vision.status === "completed"
                                    ? `Eye contact: ${vision.eye_contact_percentage}% · `
                                    : "Eye contact: Unavailable · "}
                                  Frames: {vision.valid_observation_frames ?? 0}/{vision.total_frames} valid
                                </span>
                              ) : (
                                <span className="text-ink-muted italic block">
                                  Camera observations unavailable
                                </span>
                              )}
                            </div>
                          </div>
                        )}

                        {vision && vision.total_frames > 0 && (
                          <p className="text-[10px] text-ink-muted">
                            Visual indicators reflect technical camera framing and gaze alignment only, not psychological state or honesty.
                          </p>
                        )}

                        {ev?.question_evaluations?.length > 0 ? (
                          <div className="mt-2 pt-2 border-t border-line space-y-2">
                            <span className="text-[10px] font-bold uppercase tracking-wider text-ink-muted block">
                              Question-Level Evaluations
                            </span>
                            {ev.question_evaluations.map((qe, qIdx) => {
                              const typed = (qe.submitted_answer || "").trim();
                              const spoken = (qe.audio_transcript || "").trim();
                              return (
                                <div key={qIdx} className="bg-surface p-2.5 rounded text-ink-primary space-y-1">
                                  <div className="flex items-center justify-between gap-2">
                                    <p className="font-semibold text-ink-primary">
                                      Q{qe.question_order || qIdx + 1}: {qe.question}
                                    </p>
                                    <Badge variant={qe.score >= 7 ? "green" : qe.score > 0 ? "blue" : "slate"}>
                                      {qe.status === "unanswered" ? "Unanswered" : `${qe.score}/10`}
                                    </Badge>
                                  </div>
                                  {typed && (
                                    <p className="text-ink-secondary line-clamp-2">
                                      Typed: {typed}
                                    </p>
                                  )}
                                  {spoken && (
                                    <p className="text-brand-800 line-clamp-2">
                                      Spoken: {spoken}
                                    </p>
                                  )}
                                  {qe.what_went_well && (
                                    <p className="text-[11px] text-emerald-800">
                                      Strength: {qe.what_went_well}
                                    </p>
                                  )}
                                  {qe.areas_for_improvement && (
                                    <p className="text-[11px] text-amber-800">
                                      Gap: {qe.areas_for_improvement}
                                    </p>
                                  )}
                                </div>
                              );
                            })}
                          </div>
                        ) : (
                          iv.responses?.length > 0 && (
                            <div className="mt-2 pt-2 border-t border-line space-y-1.5">
                              <span className="text-[10px] font-bold uppercase tracking-wider text-ink-muted">
                                Captured Answers Sample
                              </span>
                              {iv.responses.slice(0, 2).map((ans, idx) => {
                                const typed = (ans.answer || "").trim();
                                const spoken = (ans.audio_transcript || "").trim();
                                return (
                                  <div key={idx} className="bg-surface p-2 rounded text-ink-primary space-y-0.5">
                                    <p className="font-semibold text-ink-primary">
                                      Q: {ans.question}
                                    </p>
                                    {typed && (
                                      <p className="text-ink-secondary truncate">
                                        Typed: {typed}
                                      </p>
                                    )}
                                    {spoken && (
                                      <p className="text-brand-800 truncate">
                                        Spoken: {spoken}
                                      </p>
                                    )}
                                    {!typed && !spoken && (
                                      <p className="text-ink-muted italic">
                                        (No response recorded)
                                      </p>
                                    )}
                                  </div>
                                );
                              })}
                            </div>
                          )
                        )}
                      </div>
                    );
                  })}
                </div>
              ) : (
                <p className="text-ink-secondary text-xs italic">
                  Candidate has not completed any mock interviews yet.
                </p>
              )}
            </div>

            <div className="pt-3 border-t border-line flex justify-end">
              <button onClick={closeDetail} className="btn-secondary text-xs">
                Close Profile
              </button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
}

