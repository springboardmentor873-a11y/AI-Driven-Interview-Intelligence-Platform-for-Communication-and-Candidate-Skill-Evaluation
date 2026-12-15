# Architecture

Spec diagram (PDF p.2): React frontend -> API gateway (FastAPI) -> Auth / Session / Question / Speech / Scoring / Notification services -> AI services, PostgreSQL, Redis, media storage, external services.
Implemented as a **modular monolith**: `backend/app/routers/*` (HTTP + WebSocket) -> `evaluation.py`, `questions.py`, `nlp.py`, `vision.py`, `reports.py`, `notify.py` (services) -> `providers.py` (swappable Ollama LLM + Faster-Whisper `tiny` int8 CPU STT).

## Scoring (rubric.py - from PDF section 7)
Overall = Comm x30% + Conf x25% + Tech x30% + Prof x15%. Bands: 90-100 Excellent, 75-89 Good, 60-74 Average, 40-59 Needs Improvement, <40 Poor (score is rounded to 1 decimal first; 89.5-89.9 is "Good").

| Parameter | How it is obtained |
|---|---|
| filler_word_frequency, speaking_pace, speaking_confidence | computed from transcript/timing **only when `input_mode == "spoken"`** (`None`/unmeasured for typed answers) |
| response_completeness, answer_completeness, keyword_relevance | computed from transcript/keywords/difficulty (`nlp.py`) |
| speech_clarity | ASR confidence (Faster-Whisper `exp(avg_logprob)`) and/or Ollama judge; else unmeasured |
| grammar_quality | LanguageTool if installed; else unmeasured |
| eye_contact_consistency, facial_engagement, attention_level | OpenCV Haar-cascade / MediaPipe frame analyzer (`vision.py` via `POST /interviews/{id}/analyze-frame`, 5s canvas sampling in `InterviewRoomPage.tsx`); strictly observable metrics, only stored/scored with behavioral consent |
| response_hesitation | client-measured `hesitation_latency_seconds` between question presentation and answer start |
| technical_accuracy, problem_solving_ability, domain_knowledge, response_organization, professional_communication, interview_etiquette | Ollama (`qwen2.5:1.5b`) Pydantic-validated `TurnJudgeOut` with score calibration (`_calibrate_score`) + evidence + improved answer example; else unmeasured |
| time_management | wall-clock duration vs. session limit |

A category score = mean of its measured parameters. Categories with no data are excluded and weights renormalised; `complete` is `True` **only** when `coverage == 1.0` AND `parameter_coverage == 1.0` (all 19 rubric criteria measured). Partial evaluations include `provisional_note`, `feedback.parameter_coverage`, and `not_measured`. **Scores and observable behavioral indicators are practice decision-support only, never measures of emotion, personality, competence, or hiring suitability.**

## Schema (Alembic `0001_initial_schema` .. `0004_milestone4`)
users (with `auth_provider`, `email_verified`), revoked_tokens (access `jti` revocation), refresh_tokens (hashed rotation + family reuse detection), password_reset_tokens, email_verification_tokens, resumes (structured `parsed` JSON), interview_templates, interviews (`assigned_by_id`), turns, evaluations (`rubric_version`), candidate_goals, notification_preferences, notifications, audit_logs, platform_settings. Composite PostgreSQL indexes on interviews, notifications, and audit_logs. FK `ON DELETE CASCADE` from users; media directory purged on deletion.

## API (all under `/api`; OpenAPI at `/docs`)
- Auth: `POST auth/register|login|refresh|logout|forgot-password|reset-password|verify-email|resend-verification`, `GET|DELETE auth/sessions[/{id}]`, `GET auth/oauth/{providers|{provider}/login|{provider}/callback}`, `GET|DELETE auth/me`
- Resumes (candidate): `POST|GET resumes`, `DELETE resumes/{id}`
- Interviews (candidate): `POST interviews`, `GET interviews[/{id}|/compare]`, `POST interviews/{id}/consent|start|pause|resume|answer|transcribe|analyze-frame|recording|complete`, `GET interviews/{id}/media`, `WS interviews/ws/{id}`, `GET interviews/{id}/report.pdf`, `DELETE interviews/{id}`, `GET interviews/health/providers`
- Analytics & Goals: `GET analytics/me[/summary.pdf|/export.csv]`, `GET|POST|PATCH|DELETE goals[/{id}]`; recruiter: `GET recruiter/candidates[/{id}|/{id}/analytics]`, `GET recruiter/sessions|compare|compare.pdf|export.csv`, `POST recruiter/assign`, `POST|GET|DELETE templates[/{id}]`
- Notifications: `GET notifications`, `POST notifications/{id}/read`, `GET|PUT notifications/preferences`
- Admin: `GET|POST admin/users`, `PATCH admin/users/{id}`, `GET admin/analytics|interviews|audit|errors`, `GET|PUT admin/settings/{platform|ai|notifications}`, `POST admin/reminders/run|tokens/cleanup`
- Public: `GET health`, `GET rubric`

## Security
SHA-256 pre-hashed bcrypt passwords (no 72-byte silent truncation), JWT with `jti` revocation + refresh-token rotation/reuse detection, IP sliding-window rate limiting + per-email brute-force lockout, HTTP security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`), RBAC dependency per route + frontend `<RequireRole>` guards, ownership checks (404 not 403 to avoid enumeration), PDF-only/size-limited uploads, recording/behavioural consent enforced server-side, audit log, persistent `SECRET_KEY` in `.env`.
