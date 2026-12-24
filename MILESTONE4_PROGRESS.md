# SmartHire AI — Milestone 4 Progress Checklist

**Branch:** `deva-harshini`
**Current Migration Head:** `e7b1c4f25678` (`alembic/versions/2026_12_23_e7b1c4f25678_milestone4_analytics_indexes_and_recruiter_requests.py`)

---

## Part 1 of 4: Backend Analytics Engine & Genuine Pending Recruiter Requests — COMPLETE

### Database & Migration
- [x] `backend/app/users/models.py`: Added `recruiter_approval_requested` (indexed `Boolean`, default `false`) and `recruiter_requested_at` (`DateTime(timezone=True)`).
- [x] `backend/app/candidate/models.py`: Added analytics composite indexes on `interview_sessions` (`(user_id, status, created_at)`, `(status, evaluation_status, score)`, `(category, difficulty)`) and `resumes` (`(user_id, status, created_at)`).
- [x] `backend/alembic/versions/2026_12_23_e7b1c4f25678_milestone4_analytics_indexes_and_recruiter_requests.py`: Clean `upgrade()` and `downgrade()` verified against `test_migrations.py`.

### Genuine Pending Recruiter Requests
- [x] `backend/app/auth/schemas.py`, `service.py`, `router.py`: Added `request_recruiter_access: bool = False` on `RegisterRequest` while preserving `extra="forbid"` and guaranteeing public registration always assigns only `["candidate"]` (`test_registration_roles.py` verified).
- [x] `backend/app/users/schemas.py`: Exposed `recruiter_approval_requested` and `recruiter_requested_at` on `UserRead` (auto-suppressed once user holds `recruiter` role).
- [x] `backend/app/candidate/router.py`: Added `POST /api/v1/candidate/recruiter-request` for authenticated candidates requesting recruiter review.
- [x] `backend/app/admin/service.py`, `router.py`, `repository.py`: Auto-clear `recruiter_approval_requested` when `recruiter` role is granted; added `POST /api/v1/admin/users/{user_id}/recruiter-request/dismiss` and `?pending_recruiter=true|false` filter on `GET /api/v1/admin/users`.

### Candidate Analytics (`GET /api/v1/candidate/analytics`)
- [x] `backend/app/candidate/analytics_service.py`: PostgreSQL-backed aggregation computing:
  - Total, completed, active (`in_progress`), evaluated, and unevaluated session counts; resume counts; practice duration.
  - Average, best, latest, and delta assessment scores strictly excluding unevaluated/0-answer (`score IS NULL`) sessions.
  - Chronological `performance_trends`, 4-pillar `competency_breakdown` preserving `30/25/30/15` weights (never treating unavailable `confidence` as zero), `skill_performance` from answered questions, `category_breakdown`, `difficulty_breakdown`.
  - Spoken `speech_trends` (WPM, filler rate, clarity, grammar, completeness where measurements exist; pronunciation marked `"unavailable"`).
  - Deterministic, evidence-based `recommendations` grounded in real PostgreSQL measurements.

### Recruiter Analytics (`GET /api/v1/recruiter/analytics`, `/recruiter/stats`, `/recruiter/candidates`)
- [x] `backend/app/recruiter/repository.py`, `schemas.py`, `router.py`:
  - Replaced N+1 queries in `list_candidates` with SQL aggregate subqueries and server-side filtering (`q`, `status`, `min_score`, `has_completed_interview`, `category`, `difficulty`, `sort_by`).
  - Added `GET /api/v1/recruiter/analytics` with pool metrics, comparable 4-pillar competency benchmarks, category/difficulty breakdowns, ranked `candidate_comparisons`, and explicit non-hiring privacy notice for optional camera/audio indicators.
  - Enforced candidate-only scope on `GET /api/v1/recruiter/candidates/{candidate_id}` (non-candidate accounts return `404`).

### Admin Analytics (`GET /api/v1/admin/analytics`, `/admin/stats`)
- [x] `backend/app/admin/repository.py`, `schemas.py`, `router.py`:
  - Enriched `GET /api/v1/admin/stats` with `pending_recruiter_requests`, `completed_interviews`, `evaluated_interviews`, and `average_platform_score`.
  - Added `GET /api/v1/admin/analytics` with `user_metrics`, `interview_metrics`, `resume_metrics`, SQL `GROUP BY` `category_distribution` and `difficulty_distribution`, PostgreSQL `date_trunc('day', ...)` `activity_trends`, and real `pending_recruiters` list.

---

## Remaining Parts (Not Started — Next Tasks)
- [ ] **Part 2 of 4**: Frontend integration & analytics/recruiter-request UI (wire `CandidateAnalytics`, `RecruiterAnalytics`, `AdminAnalytics`, `Auth.jsx` `request_recruiter_access`, `RecruiterApproval.jsx`, `AdminDashboard.jsx` pending recruiter queue).
- [ ] **Part 3 of 4**: Notifications / reminders / interview templates (if included in Part 3 scope).
- [ ] **Part 4 of 4**: Final full-stack verification, Docker/build check, and deployment readiness.


---

## Part 2 of 4 — Frontend Analytics, Recruiter & Admin Dashboards (Completed)

- [x] **Part 2 of 4**: Candidate Dashboard & Analytics, Recruiter Dashboard & Directory, Genuine Recruiter Approval UI, and Admin Dashboard & Activity Visualizations.

### Files Modified / Added in Part 2
- Backend filter support: `backend/app/candidate/analytics_service.py`, `backend/app/candidate/router.py`, `backend/tests/test_milestone4_analytics.py`
- Frontend API & charts: `frontend/src/lib/api.js`, `frontend/src/components/Charts.jsx`
- Candidate workspace: `frontend/src/pages/Dashboard.jsx`, `frontend/src/pages/Analytics.jsx`
- Recruiter & Auth flows: `frontend/src/pages/RecruiterDashboard.jsx`, `frontend/src/pages/CandidateDirectory.jsx`, `frontend/src/pages/RecruiterApproval.jsx`, `frontend/src/context/AuthContext.jsx`, `frontend/src/pages/Auth.jsx`
- Admin governance: `frontend/src/pages/AdminDashboard.jsx`
- Frontend tests: `frontend/src/pages/__tests__/Analytics.test.jsx`, `frontend/src/pages/__tests__/RecruiterDashboard.test.jsx`, `frontend/src/pages/__tests__/AdminDashboard.test.jsx`

### Part 2 Verification Summary
- Frontend Vitest suite (`npm --prefix frontend test`): **6 test files passed, 26 tests passed** (`Analytics`, `RecruiterDashboard`, `AdminDashboard`, `CandidateDirectory`, `Report`, `Interview`).
- Frontend production build (`npm --prefix frontend run build`): **Passed** (`1660 modules transformed`).
- Backend analytics integration suite (`pytest tests/test_milestone4_analytics.py -v`): **3 passed** (PostgreSQL-backed tests covering `days`/`category`/`difficulty` filters, `None` confidence exclusion, recruiter 403 RBAC, and genuine pending recruiter requests).
- Rebuilt Docker API (`docker compose up --build -d api`) and verified live HTTP endpoints (`/api/v1/candidate/analytics`, `/api/v1/candidate/recruiter-request`, 403 on recruiter/admin endpoints for candidates); cleaned temporary test record afterward.
- User-facing copy check across `frontend/src/pages` and `frontend/src/components` (excluding `__tests__`): zero occurrences of `PostgreSQL`, `FastAPI`, `Gemini`, `JSONB`, `Session ID`, or `UUID`.

### Remaining Milestone 4 Scope
- Part 3 of 4: Candidate/recruiter UX polish, notifications/export/workflows if scoped in Part 3.
- Part 4 of 4: Final full-stack verification, Docker/build check, and deployment readiness.


---

## Part 3 of 4 — PDF Reports, Persistent Notifications, Scheduled Reminders & Email Delivery (Completed)

- [x] **Part 3 of 4**: Multi-page A4 PDF assessment reports, persistent in-app notifications with deduplication, timezone-aware interview reminders with lightweight background scheduling, SMTP email delivery support, and password reset UI.
- **Current Migration Head:** `f8c2e5a96789` (`alembic/versions/2026_12_24_f8c2e5a96789_milestone4_notifications_and_reminders.py`)

### Implemented Modules & Modified Files
- **PDF Assessment Reports**:
  - Added `reportlab>=4.0.0` to `backend/requirements.txt` and created `backend/app/candidate/pdf_report_service.py` (A4 layout, SmartHire AI branding, page chrome/numbers, four-pillar scores & coverage, question-by-question feedback keeping typed answers & spoken transcripts separate, explicit `Unavailable` indicators, zero UUID/DB/AI-provider exposure, safe ASCII filename).
  - Added `GET /api/v1/candidate/interviews/{interview_id}/report/pdf` (`backend/app/candidate/router.py`) and `GET /api/v1/recruiter/candidates/{candidate_id}/interviews/{interview_id}/report/pdf` (`backend/app/recruiter/router.py`).
  - Wired `Download PDF` controls in `frontend/src/pages/Report.jsx`, `frontend/src/pages/CandidateDirectory.jsx`, and `frontend/src/lib/api.js`.
- **Persistent Notifications & Scheduler**:
  - Created `backend/app/notifications/{models.py,schemas.py,repository.py,service.py,scheduler.py,router.py}` and registered `app.notifications.models` in `backend/app/db/registry.py`.
  - Enforced `(user_id, dedupe_key)` uniqueness constraint + PostgreSQL `ON CONFLICT DO NOTHING` deduplication, strict `user_id` ownership, unread counts, `POST /notifications/{id}/read`, `POST /notifications/read-all`.
  - Integrated triggers into `backend/app/candidate/router.py` (`assessment_completed`, `evaluation_failed` + auto-mark-read on retry success), `backend/app/admin/{service.py,router.py}` (`recruiter_approved`, `recruiter_rejected`, `account_alert`), and `backend/app/auth/service.py` (`account_alert` on password change/reset).
  - Added `InterviewReminder` CRUD (`/reminders`, `/reminders/{id}`, `/reminders/{id}/cancel`) with IANA `ZoneInfo` timezone validation, UTC persistence, and lightweight asyncio lifespan scheduler + on-read `FOR UPDATE SKIP LOCKED` due-reminder promotion in `backend/app/main.py` & `scheduler.py`.
- **Email & Password Recovery UI**:
  - Added `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_FROM_NAME`, `SMTP_USE_TLS`, `SMTP_USE_SSL` to `backend/app/core/config.py`, `backend/.env.example`, and `SmtpEmailSender` / `UnconfiguredEmailSender` in `backend/app/auth/email.py`.
  - Added `frontend/src/components/NotificationBell.jsx` (in `Layout.jsx`), `frontend/src/pages/Reminders.jsx` (`/app/reminders`), `frontend/src/pages/ResetPassword.jsx` (`/reset-password`), and URL prefill support in `frontend/src/pages/Interview.jsx` & `frontend/src/App.jsx`.

### Part 3 Verification Summary
- Backend focused suite (`pytest tests/test_milestone4_part3.py tests/test_milestone4_analytics.py tests/db/test_migrations.py tests/test_admin.py -v`): **48 passed** (PostgreSQL test DB; `SmtpEmailSender` tested with monkeypatched `smtplib.SMTP`; real unconfigured email fallback tested honestly).
- Frontend Vitest suite (`npm --prefix frontend test`): **8 test files passed, 30 tests passed** (includes `NotificationBell.test.jsx`, `Reminders.test.jsx`, and `Report.test.jsx` PDF download test).
- Frontend production build (`npm --prefix frontend run build`): **Passed** (`1663 modules transformed`).
- Rebuilt Docker API (`docker compose up --build -d api`): **Running** (`reportlab 5.2.0` confirmed inside container), applied Alembic migration `f8c2e5a96789 (head)` cleanly on dev PostgreSQL, verified live HTTP register/login -> interview submit -> 3-page PDF download -> notifications/read -> reminders CRUD -> temp user cleanup (`DELETE 1`).
- User-facing copy check across `frontend/src/pages` and `frontend/src/components` (excluding `__tests__`): zero occurrences of `PostgreSQL`, `FastAPI`, `Gemini`, `JSONB`, `Session ID`, `UUID`, or `SMTP`.

### Outstanding Configuration Requirements (External Email Delivery)
- **External email delivery is BLOCKED** in the current environment until real SMTP server credentials are provided in `backend/.env` (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_FROM_NAME`, `SMTP_USE_TLS`, `SMTP_USE_SSL`). In-app notifications and reminder scheduling continue operating normally while SMTP is unconfigured.

### Remaining Milestone 4 Scope
- **Part 4 of 4**: Final full-stack verification, Docker/build check, and deployment readiness.


---

## Part 4 of 4 — Final Integration, Reliability Hardening, CI/CD & Cloud Readiness (Completed)

- [x] **Part 4 of 4**: Complete backend/frontend verification, scheduler shutdown fix, Gemini timeout budget & prompt-injection fencing, GitHub Actions CI, Render/Vercel/Docker production configurations, live end-to-end latency verification, and updated root `readme.md` + Faculty Demonstration Guide.

### Defects Fixed & Hardening in Part 4
- **Uvicorn Shutdown/Reload Deadlock Fix**: Removed `with suppress(asyncio.CancelledError)` around `asyncio.sleep` in `backend/app/notifications/scheduler.py` and added an explicit `stop_event` + bounded `asyncio.wait_for(..., timeout=3.0)` in `backend/app/main.py`, eliminating `Waiting for application shutdown.` hangs during reloads/shutdowns.
- **AI Submission Timeout & Prompt-Injection Hardening**:
  - Updated `backend/app/ai/gemini.py` to enforce a single bounded deadline across model failovers (preventing stacked 90s+ waits), wrap untrusted candidate text inside `<candidate_untrusted_content>` tags with anti-injection directives, and clamp/recompute scores strictly server-side.
  - Increased `submitInterview` / `evaluateInterview` client timeout from `90000`ms to `120000`ms in `frontend/src/lib/api.js`.
  - Forwarded `GEMINI_MODEL` and `SMTP_*` variables into `backend/docker-compose.yml`.
- **Deterministic Regression Suite**: Updated `test_candidate_can_generate_and_complete_interview` in `backend/tests/test_candidate_milestone2.py` to mock `GeminiService._run_generate_content` cleanly (eliminating transient external Gemini 503 flakiness in CI) and added `test_prompt_injection_fencing_and_empty_answer_clamping` in `backend/tests/test_milestone4_part3.py`.

### Added Deployment & CI/CD Files
- `.github/workflows/ci.yml`: Automated PostgreSQL 16 + Alembic + Pytest + Ruff backend job and Node 20 Vitest + Vite build frontend job on `deva-harshini` and `main`.
- `backend/Dockerfile.prod` & `backend/docker-compose.prod.yml`: Non-root production container running `alembic upgrade head` + single-worker `uvicorn --proxy-headers` with persistent volumes and healthchecks.
- `render.yaml` & `frontend/vercel.json`: Declarative Render API/static blueprint and Vercel SPA routing + security/media `Permissions-Policy` headers.
- `readme.md`: Updated across Milestones 1–4 with architecture, setup, testing, cloud evaluation, known limitations, and Faculty Demonstration Guide.

### Final Post-Edit Verification Results
- **Complete Backend Pytest (`pytest -q`, isolated `smarthire_test` DB)**: **333 passed** in `105.73s` (0 failed, 0 skipped).
- **Milestone 4 Ruff Lint (`ruff check ...`)**: **All checks passed** (`0` errors on all Milestone 4 modules & tests; baseline pre-existing repository-wide Ruff findings remain isolated to earlier files).
- **Frontend Vitest (`npm --prefix frontend test`)**: **8 test files passed, 30 tests passed** in `2.50s` (component/unit tests using mocked API clients).
- **Frontend Production Build (`npm --prefix frontend run build`)**: **Passed** (`1663 modules transformed` in `2.19s`).
- **Docker Builds & Live Health**: `backend-api-1` (`Up`, `healthy`, `/api/v1/health/ready -> {"status":"ready"}`) and `Dockerfile.prod` (`smarthire-api-prod-verify`) built cleanly; existing dev PostgreSQL preserved (`34` users, `10` resumes, `32` interviews).
- **Live Docker + PostgreSQL + Live Gemini API Latencies**: `/health` `3.9ms`, `/health/ready` `3.3ms`, `/auth/register` `68.3ms`, `/auth/login` `49.5ms`, `/auth/refresh` `7.3ms` (`403` on bad Origin), resume upload+Gemini parse `1963.5ms` (`gemini-3.5-flash-lite`), interview generate `4364.9ms` (`gemini-3.5-flash-lite`), MediaPipe frame `1044.8ms` (synthetic JPEG `face_not_detected`; post-revoke upload blocked `403`), live submit+eval `5445.9ms` (`google_gemini`, idempotent re-submit `8.2ms`), analytics `11.7ms`, PDF report `42.3ms` (`10194` bytes, `3` pages), notifications `9.8ms`.

### Blocked / Manual Steps Requiring Credentials or Approval
1. **Public Cloud Deployment**: No live URL deployed yet — requires user approval for persistent-disk hosting (~$7/mo Render Starter or S3/R2 storage) and cloud account tokens (`Render` / `Vercel` / `Neon`).
2. **External Outbound Email**: Blocked until SMTP credentials (`SMTP_HOST`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`) are set.
3. **Real-Human Mic & Webcam Over HTTPS**: Synthetic media and container MediaPipe initialization are verified; live human microphone accuracy and camera gaze over public HTTPS must be validated manually in browser post-deploy.
4. **Live Google OAuth Sign-In**: Blocked without a `GOOGLE_CLIENT_ID` configured in `backend/.env` & `frontend/.env`.
