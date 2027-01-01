import { useEffect, useState } from "react";
import {
  NotificationBell,
  NotificationHistoryView,
  useNotifications,
} from "../components/NotificationCentre";
import { Badge, SkillChip } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { DEFAULT_TEMPLATES, downloadInterviewReport, requestJson } from "../services/api";

function sessionStatusVariant(status) {
  if (status === "COMPLETED") return "success";
  if (status === "IN_PROGRESS" || status === "PAUSED") return "warning";
  if (status === "ABANDONED") return "danger";
  return "info";
}

const RECRUITER_NAV_ITEMS = [
  ["recruiter-overview", "Recruiter Overview", "M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6"],
  ["recruiter-compare", "Candidate Comparison", "M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z"],
  ["recruiter-templates", "Interview Templates", "M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2"],
  ["recruiter-sessions", "Session Monitor", "M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z"],
  ["notifications", "Notifications", "M15 17h5l-1.4-1.4A2 2 0 0118 14.2V11a6 6 0 10-12 0v3.2c0 .5-.2 1-.6 1.4L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9"],
];

export default function RecruiterDashboard() {
  const { accessToken, profile, logout } = useAuth();
  const notificationState = useNotifications(accessToken);
  const [activeNav, setActiveNav] = useState("recruiter-overview");
  const [recruiterCandidates, setRecruiterCandidates] = useState([]);
  const [recruiterSessions, setRecruiterSessions] = useState([]);
  const [templates, setTemplates] = useState(DEFAULT_TEMPLATES);
  const [selectedCompareIds, setSelectedCompareIds] = useState([]);
  const [editingTemplate, setEditingTemplate] = useState(null);
  const [templateFormMsg, setTemplateFormMsg] = useState("");
  const [selectedInterview, setSelectedInterview] = useState(null);
  const [interviewQuestions, setInterviewQuestions] = useState([]);
  const [recruiterInspectAssessment, setRecruiterInspectAssessment] = useState(null);
  const [recruiterInspectFeedback, setRecruiterInspectFeedback] = useState(null);
  const [sessionSearch, setSessionSearch] = useState("");
  const [sessionStatusFilter, setSessionStatusFilter] = useState("ALL");
  const [errorMessage, setErrorMessage] = useState("");
  const [downloadingPdf, setDownloadingPdf] = useState(false);

  useEffect(() => {
    if (!accessToken) return;
    requestJson("/interviews/templates/", { token: accessToken })
      .then((data) => Array.isArray(data) && data.length && setTemplates(data))
      .catch(() => {});
    requestJson("/interviews/recruiter/candidates/", { token: accessToken })
      .then((data) => Array.isArray(data) && setRecruiterCandidates(data))
      .catch(() => {});
    requestJson("/interviews/recruiter/sessions/", { token: accessToken })
      .then((data) => Array.isArray(data) && setRecruiterSessions(data))
      .catch(() => {});
  }, [accessToken]);

  async function handleRecruiterInspectInterview(interviewId) {
    setErrorMessage("");
    try {
      const data = await requestJson(
        `/interviews/recruiter/interviews/${interviewId}/`,
        { token: accessToken },
      );
      setSelectedInterview(data.interview);
      setInterviewQuestions(data.questions || []);
      setRecruiterInspectAssessment(data.assessment || null);
      setRecruiterInspectFeedback(data.feedback || null);
      setActiveNav("recruiter-sessions");
    } catch (error) {
      setErrorMessage(error.message);
    }
  }

  async function handleDownloadPdfReport(interviewId) {
    setErrorMessage("");
    setDownloadingPdf(true);
    try {
      await downloadInterviewReport(interviewId, "pdf");
    } catch (error) {
      setErrorMessage(error.message);
    } finally {
      setDownloadingPdf(false);
    }
  }

  function toggleCompareCandidate(candidateId) {
    setSelectedCompareIds((prev) =>
      prev.includes(candidateId)
        ? prev.filter((id) => id !== candidateId)
        : [...prev, candidateId],
    );
  }

  async function handleCreateTemplate(event) {
    event.preventDefault();
    setTemplateFormMsg("");
    const formEl = event.currentTarget;
    const form = new FormData(formEl);
    const payload = {
      name: String(form.get("name") || "").trim(),
      description: String(form.get("description") || "").trim(),
      interview_type: String(form.get("interview_type") || "TECHNICAL"),
      difficulty: String(form.get("difficulty") || "MEDIUM"),
      total_questions: Number(form.get("total_questions") || 5),
      time_limit_seconds: Number(form.get("time_limit_seconds") || 900),
      domain: String(form.get("domain") || "").trim(),
    };
    try {
      if (editingTemplate) {
        const targetId = editingTemplate.db_id || editingTemplate.id;
        const updated = await requestJson(`/interviews/templates/${targetId}/`, {
          method: "PATCH",
          token: accessToken,
          body: JSON.stringify(payload),
        });
        setTemplates((prev) =>
          prev.map((tpl) =>
            (tpl.db_id && tpl.db_id === targetId) || tpl.id === editingTemplate.id
              ? { ...tpl, ...updated }
              : tpl,
          ),
        );
        setEditingTemplate(null);
        setTemplateFormMsg(`Template "${updated.name}" updated.`);
      } else {
        const created = await requestJson("/interviews/templates/", {
          method: "POST",
          token: accessToken,
          body: JSON.stringify(payload),
        });
        setTemplates((prev) => [...prev, created]);
        setTemplateFormMsg(`Template "${created.name}" created.`);
      }
      formEl.reset();
    } catch (error) {
      setTemplateFormMsg(error.message);
    }
  }

  async function handleDeleteTemplate(tpl) {
    const targetId = tpl.db_id || tpl.id;
    setTemplateFormMsg("");
    try {
      await requestJson(`/interviews/templates/${targetId}/`, {
        method: "DELETE",
        token: accessToken,
      });
      setTemplates((prev) => prev.filter((item) => item.id !== tpl.id && item.db_id !== targetId));
      if (editingTemplate && (editingTemplate.id === tpl.id || editingTemplate.db_id === targetId)) {
        setEditingTemplate(null);
      }
      setTemplateFormMsg("Template deleted.");
    } catch (error) {
      setTemplateFormMsg(error.message);
    }
  }

  const displayName =
    [profile?.first_name, profile?.last_name].filter(Boolean).join(" ") ||
    profile?.username ||
    "Recruiter";
  const initials = displayName
    .split(/\s+/)
    .map((p) => p[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#overview" aria-label="SmartHire AI home">
          <span className="brand-mark">S</span>
          <span>
            SmartHire<span className="brand-light"> AI</span>
          </span>
        </a>
        <p className="nav-label">RECRUITER PORTAL</p>
        <nav aria-label="Recruiter workspace">
          {RECRUITER_NAV_ITEMS.map(([id, label, iconPath]) => (
            <a
              key={id}
              className={`nav-link${activeNav === id ? " active" : ""}`}
              href={`#${id}`}
              onClick={(e) => {
                e.preventDefault();
                setActiveNav(id);
              }}
            >
              <svg className="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" aria-hidden="true">
                <path d={iconPath} strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              <span>{label}</span>
            </a>
          ))}
        </nav>
        <div className="sidebar-note">
          <span className="status-dot" />
          <span>Recruiter intelligence</span>
        </div>
      </aside>

      <main className="main-content" id="overview">
        <header className="topbar">
          <span className="breadcrumb">Recruiter portal / {activeNav.replace("recruiter-", "")}</span>
          <div className="topbar-actions">
            <NotificationBell
              notifications={notificationState.notifications}
              unreadCount={notificationState.unreadCount}
              loading={notificationState.loading}
              error={notificationState.error}
              markingAll={notificationState.markingAll}
              busyIds={notificationState.busyIds}
              onOpenRefresh={notificationState.refreshNotifications}
              onMarkRead={notificationState.handleMarkRead}
              onMarkAllRead={notificationState.handleMarkAllRead}
              onDismiss={notificationState.handleDismiss}
              onViewAll={() => setActiveNav("notifications")}
              activeNav={activeNav}
            />
            <div className="user-chip">
              <span className="avatar">{initials}</span>
              <span>{displayName}</span>
            </div>
            <button className="text-button" onClick={logout}>
              Sign out
            </button>
          </div>
        </header>

        {errorMessage && (
          <p className="form-message error" role="alert">
            {errorMessage}
          </p>
        )}

        {activeNav === "recruiter-overview" && (
          <section className="panel recruiter-panel" id="recruiter-overview">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">RECRUITER INTELLIGENCE</p>
                <h2>Candidate Assessment Overview</h2>
              </div>
              <span className="step-count">{recruiterCandidates.length} candidate(s)</span>
            </div>
            <div className="metric-grid">
              <article className="metric-card">
                <span>Candidates</span>
                <strong>{recruiterCandidates.length}</strong>
              </article>
              <article className="metric-card">
                <span>Total Interviews</span>
                <strong>
                  {recruiterCandidates.reduce((sum, c) => sum + (c.total_interviews || 0), 0)}
                </strong>
              </article>
              <article className="metric-card">
                <span>Completed Sessions</span>
                <strong>
                  {recruiterCandidates.reduce((sum, c) => sum + (c.completed_interviews || 0), 0)}
                </strong>
              </article>
            </div>
            {recruiterCandidates.length ? (
              <table className="recruiter-candidates-table">
                <thead>
                  <tr>
                    <th>Candidate</th>
                    <th>Email</th>
                    <th>Completed</th>
                    <th>Average Score</th>
                    <th>Latest</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {recruiterCandidates.map((cand) => (
                    <tr key={cand.id}>
                      <td>
                        <strong>{cand.username}</strong>
                      </td>
                      <td>{cand.email}</td>
                      <td>
                        {cand.completed_interviews} / {cand.total_interviews}
                      </td>
                      <td className="tabular-nums">{cand.average_score ?? "—"}</td>
                      <td className="tabular-nums">
                        {cand.latest_score ?? "—"}
                        {cand.latest_rating ? ` (${cand.latest_rating})` : ""}
                      </td>
                      <td>
                        {cand.latest_interview_id ? (
                          <button
                            type="button"
                            className="text-button"
                            onClick={() => handleRecruiterInspectInterview(cand.latest_interview_id)}
                          >
                            Inspect
                          </button>
                        ) : (
                          <span className="muted">No session</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="muted">No candidate practice sessions registered yet.</p>
            )}
          </section>
        )}

        {activeNav === "recruiter-compare" && (
          <section className="panel recruiter-panel" id="recruiter-compare">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">RECRUITER ANALYTICS</p>
                <h2>Candidate Performance Comparison</h2>
              </div>
              <span className="step-count">
                {selectedCompareIds.length >= 2
                  ? `${selectedCompareIds.length} selected`
                  : "Select 2+ candidates to compare"}
              </span>
            </div>
            {recruiterCandidates.length ? (
              <>
                <table className="recruiter-candidates-table">
                  <thead>
                    <tr>
                      <th>Compare</th>
                      <th>Candidate</th>
                      <th>Latest Score</th>
                      <th>Average Score</th>
                      <th>Communication</th>
                      <th>Technical</th>
                      <th>Skills</th>
                    </tr>
                  </thead>
                  <tbody>
                    {recruiterCandidates.map((cand) => (
                      <tr key={`cmp-${cand.id}`}>
                        <td>
                          <input
                            type="checkbox"
                            aria-label={`Compare ${cand.name || cand.username}`}
                            checked={selectedCompareIds.includes(cand.id)}
                            onChange={() => toggleCompareCandidate(cand.id)}
                          />
                        </td>
                        <td>
                          <strong>{cand.name || cand.username}</strong>
                        </td>
                        <td className="tabular-nums">{cand.latest_score ?? "—"}</td>
                        <td className="tabular-nums">{cand.average_score ?? "—"}</td>
                        <td className="tabular-nums">{cand.category_scores?.communication ?? "—"}</td>
                        <td className="tabular-nums">{cand.category_scores?.technical ?? "—"}</td>
                        <td>
                          {cand.skills?.length ? (
                            <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
                              {cand.skills.slice(0, 3).map((sk) => (
                                <SkillChip key={`${cand.id}-${sk}`}>{sk}</SkillChip>
                              ))}
                              {cand.skills.length > 3 && (
                                <Badge variant="neutral">+{cand.skills.length - 3}</Badge>
                              )}
                            </div>
                          ) : (
                            <span className="muted">None extracted</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {(() => {
                  const compared = selectedCompareIds.length
                    ? recruiterCandidates.filter((c) => selectedCompareIds.includes(c.id))
                    : recruiterCandidates.slice(0, 3);
                  return (
                    compared.length > 0 && (
                      <div className="trends-chart-wrap" style={{ marginTop: 16 }}>
                        <p className="eyebrow" style={{ marginBottom: 8 }}>
                          SIDE-BY-SIDE SCORE COMPARISON ({compared.length})
                        </p>
                        <div className="trends-bar-chart" role="img" aria-label="Candidate comparison chart">
                          {compared.map((cand) => {
                            const val = cand.average_score ?? cand.latest_score ?? 0;
                            return (
                              <div className="trend-bar-col" key={`cmp-bar-${cand.id}`}>
                                <span className="trend-bar-val">{val || "N/A"}</span>
                                <div
                                  className="trend-bar-fill"
                                  style={{ height: `${Math.max(8, Math.round(Number(val) || 0))}%` }}
                                  title={`${cand.name || cand.username}: ${val}`}
                                />
                                <span className="trend-bar-label">
                                  {(cand.name || cand.username || "").slice(0, 12)}
                                </span>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    )
                  );
                })()}
              </>
            ) : (
              <p className="muted">No candidate data available for comparison.</p>
            )}
          </section>
        )}

        {activeNav === "recruiter-templates" && (
          <section className="panel recruiter-panel" id="recruiter-templates">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">INTERVIEW TEMPLATES</p>
                <h2>Create &amp; Manage Templates</h2>
              </div>
              <span className="step-count">{templates.length} template(s)</span>
            </div>
            <form
              key={editingTemplate?.id || "new-template"}
              className="configurator-card"
              onSubmit={handleCreateTemplate}
              style={{ marginBottom: 16 }}
            >
              <div className="interview-form-row">
                <label>
                  Template name
                  <input
                    name="name"
                    required
                    defaultValue={editingTemplate?.name || ""}
                    placeholder="e.g. Senior Backend Screen"
                  />
                </label>
                <label>
                  Interview type
                  <select name="interview_type" defaultValue={editingTemplate?.interview_type || "TECHNICAL"}>
                    <option value="TECHNICAL">Technical</option>
                    <option value="HR">HR</option>
                    <option value="BEHAVIORAL">Behavioral</option>
                    <option value="APTITUDE">Aptitude</option>
                  </select>
                </label>
                <label>
                  Difficulty
                  <select name="difficulty" defaultValue={editingTemplate?.difficulty || "MEDIUM"}>
                    <option value="EASY">Beginner</option>
                    <option value="MEDIUM">Intermediate</option>
                    <option value="HARD">Advanced</option>
                  </select>
                </label>
              </div>
              <label>
                Description
                <input
                  name="description"
                  defaultValue={editingTemplate?.description || ""}
                  placeholder="Short summary of focus areas"
                />
              </label>
              <div className="interview-form-row">
                <label>
                  Questions (1-10)
                  <input
                    name="total_questions"
                    type="number"
                    min="1"
                    max="10"
                    defaultValue={editingTemplate?.total_questions || 5}
                  />
                </label>
                <label>
                  Time limit (seconds)
                  <input
                    name="time_limit_seconds"
                    type="number"
                    min="60"
                    max="7200"
                    defaultValue={editingTemplate?.time_limit_seconds || 900}
                  />
                </label>
              </div>
              {templateFormMsg && (
                <p className="muted" role="status">
                  {templateFormMsg}
                </p>
              )}
              <div style={{ display: "flex", gap: 8 }}>
                <button className="primary-button" type="submit">
                  {editingTemplate ? "Save template changes" : "Create template"}
                </button>
                {editingTemplate && (
                  <button className="text-button" type="button" onClick={() => setEditingTemplate(null)}>
                    Cancel edit
                  </button>
                )}
              </div>
            </form>
            <div className="template-grid">
              {templates.map((tpl) => (
                <div className="template-card" key={tpl.id}>
                  <strong>{tpl.name}</strong>
                  <p>{tpl.description}</p>
                  <span className="template-meta">
                    {tpl.interview_type} · {tpl.difficulty} · {tpl.total_questions} q
                  </span>
                  {(tpl.custom || tpl.db_id || typeof tpl.id === "number") && (
                    <div style={{ display: "flex", gap: 10, marginTop: 8 }}>
                      <button type="button" className="text-button" onClick={() => setEditingTemplate(tpl)}>
                        Edit
                      </button>
                      <button type="button" className="text-button" onClick={() => handleDeleteTemplate(tpl)}>
                        Delete
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </section>
        )}

        {activeNav === "recruiter-sessions" && (
          <section className="panel recruiter-panel" id="recruiter-sessions">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">SESSION MONITOR</p>
                <h2>Candidate Session Inspection</h2>
              </div>
              <span className="step-count">{recruiterSessions.length} session(s)</span>
            </div>
            {recruiterSessions.length > 0 && (
              <>
                <div className="session-toolbar">
                  <input
                    type="search"
                    aria-label="Search recruiter sessions"
                    placeholder="Search candidate, role, or track..."
                    value={sessionSearch}
                    onChange={(e) => setSessionSearch(e.target.value)}
                  />
                  <select
                    aria-label="Filter recruiter sessions by status"
                    value={sessionStatusFilter}
                    onChange={(e) => setSessionStatusFilter(e.target.value)}
                  >
                    <option value="ALL">All statuses</option>
                    <option value="COMPLETED">Completed</option>
                    <option value="IN_PROGRESS">In Progress</option>
                    <option value="CREATED">Created</option>
                    <option value="ABANDONED">Abandoned</option>
                  </select>
                </div>
                <table className="recruiter-candidates-table" style={{ marginBottom: 16 }}>
                  <thead>
                    <tr>
                      <th>Candidate</th>
                      <th>Role &amp; Track</th>
                      <th>Status</th>
                      <th>Progress</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {recruiterSessions
                      .filter((sess) => {
                        const q = sessionSearch.trim().toLowerCase();
                        const matchesSearch =
                          !q ||
                          String(sess.candidate_name || sess.candidate_username || "").toLowerCase().includes(q) ||
                          String(sess.target_role || "").toLowerCase().includes(q) ||
                          String(sess.interview_type || "").toLowerCase().includes(q);
                        const matchesStatus =
                          sessionStatusFilter === "ALL" || sess.status === sessionStatusFilter;
                        return matchesSearch && matchesStatus;
                      })
                      .slice(0, 20)
                      .map((sess) => {
                        const totalQ = Number(sess.total_questions || 0);
                        const answeredQ =
                          sess.status === "COMPLETED"
                            ? totalQ
                            : Number(sess.answered_questions ?? sess.current_question ?? 0);
                        const pct = totalQ > 0 ? Math.min(100, Math.round((answeredQ / totalQ) * 100)) : 0;
                        return (
                          <tr key={`rsess-${sess.id}`}>
                            <td>{sess.candidate_name || sess.candidate_username}</td>
                            <td>
                              <div>
                                {sess.target_role} · {sess.interview_type}
                              </div>
                              {sess.scheduled_at && (
                                <small className="muted">
                                  Scheduled: {new Date(sess.scheduled_at).toLocaleString()}
                                </small>
                              )}
                            </td>
                            <td>
                              <Badge variant={sessionStatusVariant(sess.status)} dot>
                                {sess.status.replaceAll("_", " ")}
                              </Badge>
                            </td>
                            <td className="tabular-nums">
                              <div style={{ display: "grid", gap: 4, minWidth: 72 }}>
                                <span>
                                  {answeredQ} / {totalQ}
                                </span>
                                <div className="ui-progress-track">
                                  <div className="ui-progress-fill" style={{ width: `${pct}%` }} />
                                </div>
                              </div>
                            </td>
                            <td>
                              <button
                                type="button"
                                className="text-button"
                                onClick={() => handleRecruiterInspectInterview(sess.id)}
                              >
                                Inspect
                              </button>
                            </td>
                          </tr>
                        );
                      })}
                  </tbody>
                </table>
              </>
            )}
            {selectedInterview ? (
              <div>
                <div className="panel-heading">
                  <div>
                    <h3>
                      {selectedInterview.target_role} ({selectedInterview.status})
                    </h3>
                    <p className="muted">
                      {selectedInterview.interview_type} · {selectedInterview.difficulty}
                      {selectedInterview.scheduled_at
                        ? ` · Scheduled: ${new Date(selectedInterview.scheduled_at).toLocaleString()}`
                        : ""}
                    </p>
                  </div>
                  <button
                    className="secondary-button"
                    type="button"
                    disabled={downloadingPdf}
                    onClick={() => handleDownloadPdfReport(selectedInterview.id)}
                  >
                    {downloadingPdf ? "Downloading PDF..." : "Download PDF"}
                  </button>
                </div>
                {recruiterInspectAssessment && (
                  <div className="metric-grid" style={{ marginTop: 12, marginBottom: 12 }}>
                    <article className="metric-card">
                      <span>Overall Score</span>
                      <strong>{recruiterInspectAssessment.overall_score ?? "Unavailable"}</strong>
                    </article>
                    <article className="metric-card">
                      <span>Communication</span>
                      <strong>{recruiterInspectAssessment.communication_score ?? "Unavailable"}</strong>
                    </article>
                    <article className="metric-card">
                      <span>Technical</span>
                      <strong>
                        {recruiterInspectAssessment.technical_score ??
                          recruiterInspectAssessment.technical_relevance_score ??
                          "Unavailable"}
                      </strong>
                    </article>
                    <article className="metric-card">
                      <span>Rating</span>
                      <strong>
                        {recruiterInspectAssessment.rating ||
                          recruiterInspectAssessment.performance_rating ||
                          "Pending"}
                      </strong>
                    </article>
                  </div>
                )}
                {recruiterInspectFeedback?.summary && (
                  <p className="muted" style={{ marginBottom: 10 }}>
                    Feedback: {recruiterInspectFeedback.summary}
                  </p>
                )}
                {interviewQuestions.map((q) => (
                  <article className="evaluation-card" key={q.id} style={{ marginTop: 10 }}>
                    <h4>
                      Q{q.order}: {q.question_text}
                    </h4>
                    <p>{q.answer?.answer_text || "No answer submitted yet."}</p>
                  </article>
                ))}
              </div>
            ) : (
              <p className="muted">Select a session above or from Recruiter Overview to inspect details.</p>
            )}
          </section>
        )}

        {activeNav === "notifications" && (
          <NotificationHistoryView
            notifications={notificationState.notifications}
            unreadCount={notificationState.unreadCount}
            loading={notificationState.loading}
            error={notificationState.error}
            feedback={notificationState.feedback}
            markingAll={notificationState.markingAll}
            busyIds={notificationState.busyIds}
            emailRemindersEnabled={notificationState.emailRemindersEnabled}
            savingPreferences={notificationState.savingPreferences}
            onToggleEmailReminders={notificationState.handleToggleEmailReminders}
            onRefresh={notificationState.refreshNotifications}
            onMarkRead={notificationState.handleMarkRead}
            onMarkAllRead={notificationState.handleMarkAllRead}
            onDismiss={notificationState.handleDismiss}
            onBack={() => setActiveNav("recruiter-overview")}
          />
        )}

        <footer className="page-footer">
          <span>SmartHire AI</span>
          <span>Recruiter assessment workspace</span>
        </footer>
      </main>
    </div>
  );
}
