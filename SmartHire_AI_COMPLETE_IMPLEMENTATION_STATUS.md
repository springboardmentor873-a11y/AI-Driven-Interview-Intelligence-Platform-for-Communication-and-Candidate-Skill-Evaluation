# SmartHire AI – Complete Implementation Status & Technical Audit

**Audit Date:** 2026-12-12  
**Repository:** `AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation`  
**Audit Scope:** Full read-only inspection of backend, frontend, database schema/migrations, AI/ML pipelines, authentication/RBAC, test suites, and architecture alignment.

---

## 1. Executive Summary

SmartHire AI is a working local full-stack application built on **React 19 + Vite 7** and **Django 6.1 + Django REST Framework 3.18 + Simple JWT + PostgreSQL**, with local **faster-whisper**, **MediaPipe FaceLandmarker**, **OpenCV**, **pronouncing (CMUdict)**, and **Google Gemini (`google-genai`)** with deterministic local fallbacks.

- **Core Candidate workflow** (registration, JWT/Google login, PDF resume upload & skill/education/experience extraction, 4-track interview generation, Text & Voice interview room, MediaRecorder chunked upload & playback, local Whisper transcription, MediaPipe iris gaze & blendshape analysis, rubric-weighted scoring, analytics, and report downloads) is **implemented and verified by automated tests**.
- **Recruiter & Admin portals** (three-portal login with backend role verification, Candidate comparison, template CRUD, session inspection, user/recruiter management, Admin-only Recruiter account creation, configurable `PlatformSettings`, and `ActivityLog`) are **implemented and verified by automated tests**.
- **Key gaps vs. architecture diagram**: FastAPI is **not** used (backend is pure Django REST Framework); Redis caching, AWS S3/Cloudinary cloud media storage, SendGrid/SES email delivery, FCM push notifications, GitHub OAuth, DeepFace/CNN emotion models, real-time browser iris tracking, and CI/CD / cloud deployment (Docker, Vercel, AWS) are **not implemented** (or are local/in-app equivalents).

---

## 2. Project Overview

SmartHire AI is an AI-powered mock interview and candidate assessment platform supporting three distinct roles:
1. **Candidate (`CANDIDATE`)**: Upload PDF resumes, extract structured profile/skill data, generate and attend Technical/HR/Behavioral/Aptitude mock interviews via Text or Voice + Webcam, inspect post-interview speech/gaze/assessment reports, track historical trends, and download reports.
2. **Recruiter (`RECRUITER`)**: View candidate analytics and skill summaries, compare candidates side-by-side, create/edit/delete custom interview templates, and inspect candidate interview sessions and assessments.
3. **Admin (`ADMIN`)**: Monitor platform overview metrics and `ActivityLog` audit trails, search/filter users, create Recruiter accounts (`POST /api/auth/admin/users/`), toggle roles/active status, and configure platform/AI defaults (`PlatformSettings`).

---

## 3. Actual Technology Stack

Verified directly from `frontend/package.json`, `backend/requirements.txt`, and `backend/config/settings.py`:

| Layer | Actual Technology & Version Constraint | Notes |
|---|---|---|
| **Frontend** | React `^19.1.1`, React DOM `^19.1.1`, Vite `^7.1.5`, `@vitejs/plugin-react` `^5.0.4` | Single-page React app (`frontend/src/App.jsx`, `styles.css`, `components/`). |
| **Frontend Testing** | Vitest `^5.1.1`, `@testing-library/react` `^16.3.3`, `@testing-library/user-event` `^14.6.13`, `@testing-library/jest-dom` `^8.0.0`, `jsdom` `^31.0.1` | Mocked `fetch` & browser media APIs in `App.test.jsx`. |
| **Backend Framework** | Python 3.13, Django `>=6.1,<6.2`, Django REST Framework `>=3.18,<4`, `django-cors-headers >=4.9,<5` | **Django REST Framework only** (FastAPI from the diagram is not present). |
| **Authentication** | `djangorestframework-simplejwt >=5.5,<6`, Google Identity Services (GIS) + `google-auth` token verification via `httpx` | JWT (`Bearer`), automatic refresh/retry on `401`, Google ID token verification. |
| **Database & ORM** | PostgreSQL (`django.db.backends.postgresql`, `psycopg[binary] >=3.3,<4`), Django ORM | Tests use `config.test_settings` (in-memory SQLite). |
| **AI / LLM** | `google-genai >=2.0,<3`, `pydantic >=2.12,<3` | Default model setting: `gemini-3.5-flash-lite` (`GEMINI_MODEL` env), plus deterministic local fallback. |
| **Speech Processing** | `faster-whisper >=1.1,<2`, PyAV (`av`), `pronouncing >=0.2,<1` (CMUdict), Browser Web Speech API (`SpeechRecognition`) | Local Whisper (`base`, `cpu`, `int8`) + optional OpenAI Whisper endpoint; browser `SpeechRecognition` for live voice drafts. |
| **Computer Vision** | `mediapipe >=0.10,<2`, `opencv-python-headless >=4.9,<6` | Backend post-interview 478-point `FaceLandmarker` + blendshapes; browser local framing/skin-chrominance indicator only. |
| **Document Parsing** | `pypdf >=5.0,<7` | PDF text extraction on uploaded resumes. |
| **Media Storage** | Local filesystem (`MEDIA_ROOT = backend/media/`) | No S3/Cloudinary integration. |

---

## 4. Complete Project Structure

```text
AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/
├── backend/
│   ├── apps/
│   │   ├── accounts/
│   │   │   ├── management/commands/create_dev_role_accounts.py
│   │   │   ├── migrations/ (0001_initial .. 0007_resume_extracted_certifications_and_more)
│   │   │   ├── admin.py, models.py, permissions.py, serializers.py, services.py, tests.py, urls.py, views.py
│   │   ├── interviews/
│   │   │   ├── migrations/ (0001_initial .. 0010_activitylog_platformsettings)
│   │   │   ├── admin.py, assessment_service.py, domains.py, models.py, pronunciation_service.py,
│   │   │   │   serializers.py, templates_service.py, tests.py, tests_live_gemini.py,
│   │   │   │   transcription_service.py, urls.py, video_analysis_service.py, views.py
│   │   └── ai_services.py
│   ├── config/ (settings.py, test_settings.py, urls.py, asgi.py, wsgi.py)
│   ├── media/ (interviews/, resumes/)
│   ├── manage.py, requirements.txt, .env.example, api_test.http
├── frontend/
│   ├── src/
│   │   ├── components/ (AnswerInputPanel.jsx, LiveMonitoringPanel.jsx)
│   │   ├── test/ (setup.js)
│   │   ├── App.jsx, App.test.jsx, main.jsx, styles.css
│   ├── index.html, package.json, vite.config.js
└── README.md, SmartHire_AI.md, MILESTONE_2_COMPLETION_REPORT.md
```

---

## 5. Backend Implementation Status

- **Django Apps**: `apps.accounts` (users, auth, OAuth, resumes) and `apps.interviews` (sessions, questions, answers, recordings, transcription, video analysis, assessments, feedback, analytics, notifications, templates, admin settings/activity).
- **AI Orchestration**: `backend/apps/ai_services.py` provides structured Pydantic-validated Gemini calls (`google.genai`) and deterministic fallbacks gated by explicit user `ai_consent` and `GEMINI_API_KEY`.
- **Health**: `python manage.py check` reports `System check identified no issues (0 silenced).`

---

## 6. Frontend Implementation Status

- **Architecture**: Monolithic SPA in `frontend/src/App.jsx` (~5,200 lines) with extracted interview-room subcomponents `AnswerInputPanel.jsx` and `LiveMonitoringPanel.jsx`, styled via `frontend/src/styles.css`.
- **Navigation**: Role-specific sidebars (`Candidate`, `Recruiter`, `Admin`) driven by `profile.role` returned from `/api/auth/profile/`.
- **Build**: `vite build` bundles cleanly into `frontend/dist/`.

---

## 7. Authentication and RBAC

| Feature | Status | Evidence / Files | Remaining Work |
|---|---|---|---|
| **Candidate Registration** | **Fully Implemented** | `RegisterView` & `RegisterSerializer` (`apps/accounts/views.py`, `serializers.py`); ignores client-supplied `role`, always creates `CANDIDATE`. | None. |
| **Email/Username + Password Login (JWT)** | **Fully Implemented** | `EmailOrUsernameTokenObtainPairView` (`POST /api/auth/login/`), `TokenRefreshView` (`POST /api/auth/token/refresh/`). | None. |
| **Three-Portal Login & Role Verification** | **Fully Implemented** | `App.jsx` (`selectedLoginRole`, `handleAuthSubmit` verifies `GET /api/auth/profile/` role matches selected portal before storing tokens). | None. |
| **Google OAuth2 / GIS** | **Implemented (Env-Dependent)** | `GoogleOAuthView` (`/api/auth/oauth/google/`), GIS `useEffect` in `App.jsx` (including `selectedLoginRole` re-render fix). | Requires valid `GOOGLE_OAUTH_CLIENT_ID` & authorized origin in Google Cloud Console for live popup sign-in. |
| **RBAC Permissions** | **Fully Implemented** | `IsCandidate`, `IsRecruiter`, `IsPlatformAdmin`, `IsRecruiterOrAdmin` (`apps/accounts/permissions.py`); `UserProfileSerializer` marks `role` read-only. | None. |
| **Admin-Only Recruiter Creation** | **Fully Implemented** | `AdminCreateRecruiterSerializer` + `AdminUserListView.post` (`POST /api/auth/admin/users/`), `ActivityLog` entry `admin_recruiter_created`, Admin UI form. | None. |
| **Dev-Only Role Account Seeder** | **Fully Implemented** | `create_dev_role_accounts.py` (`DEBUG=True` guard, `getpass`/env passwords, idempotent). | None. |
| **Forgot Password / Email Reset** | **Not Implemented** | No password-reset API or UI flow exists. | Add SMTP-backed reset flow if needed. |

---

## 8. Candidate Features

| Feature | Status | Evidence / Files |
|---|---|---|
| **Candidate Dashboard & Analytics** | **Fully Implemented** | `CandidateAnalyticsView` (`GET /api/interviews/analytics/`), `App.jsx` Overview (totals, averages, trend chart, `category_averages`, `top_skills`, `weak_areas`, `recommendations`). |
| **Profile Management** | **Fully Implemented** | `ProfileView` (`GET`/`PATCH /api/auth/profile/`). |
| **PDF Resume Upload, Download & Delete** | **Fully Implemented** | `ResumeListCreateView`, `ResumeDetailView`, `ResumeDownloadView`, `ResumeSerializer` (10 MB & `%PDF-` header validation). |
| **Resume Parsing & Extraction** | **Fully Implemented** | `ResumeSkillsView` (`POST /api/auth/resumes/<id>/extract-skills/`), `apps/accounts/services.py` (PyPDF + Gemini/fallback skills, technologies, education, certifications, experience, projects, summary) + UI categorization (`categorizeTechnologies`). |
| **Interview Generation & Session Lifecycle** | **Fully Implemented** | `GenerateInterviewView`, `StartInterviewView`, `PauseInterviewView`, `ResumeInterviewView`, `AbandonInterviewView`, `InterviewDetailView`, `AnswerCreateView`. |
| **Text & Voice Answer Modes** | **Fully Implemented** | `AnswerInputPanel.jsx` (multiline draft persistence, Web Speech API `SpeechRecognition` live transcript, edit/clear confirmation, duplicate-submit guard). |
| **Recording Upload, Chunking, Playback & Download** | **Fully Implemented** | `InterviewRecordingView`, `InterviewRecordingChunkView`, `InterviewRecordingDownloadView`, `App.jsx` (`MediaRecorder`, progress, retry). |
| **Reports & Notifications** | **Fully Implemented** | `InterviewReportDownloadView` (`/api/interviews/<id>/report/`, JSON & text), `NotificationListView`, `NotificationReadView`. |

---

## 9. Recruiter Features

| Feature | Status | Evidence / Files |
|---|---|---|
| **Recruiter Dashboard & Candidate Overview** | **Fully Implemented** | `RecruiterCandidateListView` (`GET /api/interviews/recruiter/candidates/`), `App.jsx` `recruiter-overview`. |
| **Candidate Comparison** | **Fully Implemented** | Multi-select comparison table (`latest_score`, `average_score`, `category_scores`, `skills`) + side-by-side chart in `recruiter-compare`. |
| **Interview Templates (Create / Edit / Delete)** | **Fully Implemented** | `InterviewTemplateListView` (`GET`/`POST`), `InterviewTemplateDetailView` (`PATCH`/`DELETE /api/interviews/templates/<id>/`), `recruiter-templates` UI. |
| **Session Monitoring & Inspection** | **Fully Implemented** | `RecruiterSessionListView` (`GET /api/interviews/recruiter/sessions/`), `RecruiterInterviewDetailView` (`GET /api/interviews/recruiter/interviews/<id>/` with questions, answers, assessment, feedback). |
| **Scope Note** | **Partially Scoped** | Recruiters currently view all `CANDIDATE` users on the platform; there is no per-job or per-recruiter candidate assignment/tenant filter. |

---

## 10. Admin Features

| Feature | Status | Evidence / Files |
|---|---|---|
| **Admin Overview & Platform Analytics** | **Fully Implemented** | `AdminPlatformOverviewView` (`GET /api/interviews/admin/overview/`), `admin-overview` UI. |
| **User Search, Filter, Role & Active Toggle** | **Fully Implemented** | `AdminUserListView`, `AdminUserDetailView` (`PATCH /api/auth/admin/users/<id>/`), `admin-users` search/role filter UI. |
| **Create Recruiter Account** | **Fully Implemented** | `AdminCreateRecruiterSerializer` + `AdminUserListView.post` (`POST /api/auth/admin/users/`) + `"Create Recruiter Account"` form in `admin-users`. |
| **Platform & AI Settings** | **Fully Implemented** | `PlatformSettings` singleton + `AdminPlatformSettingsView` (`GET`/`PATCH /api/interviews/admin/settings/`) + `admin-config` form (never exposes API keys). |
| **System Activity Logs** | **Fully Implemented** | `ActivityLog` model + `AdminActivityLogView` (`GET /api/interviews/admin/activity/`) logging template, settings, and user/recruiter mutations. |

---

## 11. AI-Powered Interview System

- **Question Generation (`GenerateInterviewView`, `apps/ai_services.py`)**: Supports `TECHNICAL`, `HR`, `BEHAVIORAL`, and `APTITUDE` types; `EASY`/`MEDIUM`/`HARD` difficulties; resume skills, domain (`domains.py`), and custom templates (`templates_service.py`).
- **Gemini vs. Fallback**: Uses `google.genai` when `GEMINI_API_KEY` is configured and `ai_consent` is granted; otherwise runs deterministic local generation/evaluation (`AI_DETERMINISTIC_FALLBACK`) and explicitly tags `generation_source` / `evaluation_source` (`"gemini"` vs `"fallback"`).
- **Live Gemini Test**: `tests_live_gemini.py` exists and is skipped by default unless `RUN_LIVE_GEMINI_TESTS` is enabled.

---

## 12. Speech and Computer Vision Analysis

| Capability | Classification | Actual Implementation Details |
|---|---|---|
| **Webcam & Microphone Capture + MediaRecorder** | **Fully Implemented** | `App.jsx` (`navigator.mediaDevices.getUserMedia`, camera/mic toggles, mute/pause/resume, chunked upload, playback). |
| **Live Browser Speech-to-Text** | **Fully Implemented (Browser-Dependent)** | `AnswerInputPanel.jsx` uses Web Speech API (`SpeechRecognition` / `webkitSpeechRecognition`) with unsupported-browser fallback. |
| **Post-Interview Speech-to-Text (Whisper)** | **Fully Implemented** | `transcription_service.py` decodes audio via `av` (`16 kHz` mono) and runs local `faster-whisper` (`WhisperModel`) with word timestamps; optional OpenAI endpoint. |
| **Communication Metrics (WPM, Fillers, Grammar, Clarity, Completeness)** | **Fully Implemented** | `assessment_service.py` (`analyze_communication`, `count_filler_words`) using transcript + audio duration for WPM. |
| **Pronunciation / Spoken Clarity Indicator** | **Fully Implemented (Practice Indicator)** | `pronunciation_service.py` (`evaluate_spoken_clarity`) combines Whisper word probabilities (`0.65`) and `pronouncing` CMUdict lexical coverage (`0.35`). |
| **Post-Interview Eye-Gaze & Facial Expression** | **Fully Implemented (Post-Interview)** | `video_analysis_service.py` runs MediaPipe 478-point `FaceLandmarker` (iris landmarks `468`, `473` normalized against eye corners/lids) + 52 ARKit blendshapes; excludes dark/missing-face frames; returns `UNAVAILABLE` if no valid samples. |
| **Live Real-Time Browser Eye-Gaze / Emotion** | **Planned / Not Implemented** | `LiveMonitoringPanel.jsx` only runs local `FaceDetector` / YCbCr framing indicators and explicitly marks live iris gaze as `Unavailable live (post-interview MediaPipe)`. |
| **DeepFace / CNN Emotion & Full-Body Posture** | **Planned / Not Implemented** | `deepface` is not in `requirements.txt` and not called; facial expression uses MediaPipe blendshapes only. |

---

## 13. Assessment and Scoring Engine

Verified in `backend/apps/interviews/assessment_service.py` (`recompute_assessment`):
- **Proposed vs. Actual Weights**: **Exact match** (`"0.30*communication + 0.25*confidence + 0.30*technical + 0.15*professionalism"`):
  - `Communication`: **30%** (`calculate_communication_score`: clarity, grammar, filler rate, WPM pace, completeness, optional pronunciation).
  - `Confidence`: **25%** (`calculate_confidence_score`: derived from MediaPipe iris/expression behavioral evidence; returns `None` / `Unavailable` when framing-only or missing, never fabricating from face centering alone).
  - `Technical Relevance`: **30%** (`calculate_technical_score`: Gemini rubric evaluation with `ai_consent` or deterministic keyword/criteria fallback).
  - `Professionalism`: **15%** (`calculate_professionalism_score`: answer structure and time-management heuristics).
- **Overall Score & Rating**: Calculated only when all 4 category scores are non-null (`missing_data` empty). Ratings: `>=90` Excellent, `>=75` Good, `>=60` Average, `>=40` Needs Improvement, `<40` Poor. Stored in `InterviewAssessment` and `AssessmentFeedback` and displayed across Candidate, Recruiter, and Admin dashboards.

---

## 14. Database and Storage

- **PostgreSQL**: Configured in `backend/config/settings.py` via `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`.
- **Models**:
  - `accounts`: `User`, `Resume` (`0001`–`0007`, all applied `[X]`).
  - `interviews`: `Interview`, `Question`, `Answer`, `InterviewTranscript`, `CommunicationMetrics`, `BehavioralMetrics`, `InterviewAssessment`, `AssessmentFeedback`, `Notification`, `InterviewTemplate`, `PlatformSettings`, `ActivityLog` (`0001`–`0010`, all applied `[X]`).
- **Media Storage**: Local disk (`backend/media/resumes/`, `backend/media/interviews/`). No S3/Cloudinary.
- **Redis**: Not installed or configured.

---

## 15. API Endpoint Inventory

- **Accounts (`/api/auth/`)**: `register/` (`POST`), `login/` (`POST`), `token/refresh/` (`POST`), `profile/` (`GET`, `PATCH`), `oauth/google/` (`GET`, `POST`), `admin/users/` (`GET`, `POST`), `admin/users/<pk>/` (`PATCH`), `resumes/` (`GET`, `POST`), `resumes/<pk>/` (`GET`, `DELETE`), `resumes/<pk>/download/` (`GET`), `resumes/<pk>/extract-skills/` (`POST`).
- **Interviews (`/api/interviews/`)**: `""` (`GET`, `POST`), `generate/` (`POST`), `domains/` (`GET`), `templates/` (`GET`, `POST`), `templates/<pk>/` (`PATCH`, `DELETE`), `analytics/` (`GET`), `notifications/` (`GET`), `notifications/read/` (`POST`), `admin/overview/` (`GET`), `admin/settings/` (`GET`, `PATCH`), `admin/activity/` (`GET`), `recruiter/candidates/` (`GET`), `recruiter/sessions/` (`GET`), `recruiter/interviews/<pk>/` (`GET`), `<pk>/` (`GET`, `DELETE`), `<pk>/start|pause|resume|abandon/` (`POST`), `<pk>/recording/` (`POST`), `<pk>/recording/chunk/` (`POST`), `<pk>/recording/download/` (`GET`), `<pk>/transcript/` (`GET`, `POST`, `PATCH`), `<pk>/behavioral/` (`GET`, `POST`), `<pk>/analyze-video/` (`POST`), `<pk>/assessment/` (`GET`), `<pk>/report/` (`GET`), `<pk>/questions/` (`GET`, `POST`), `questions/<pk>/answer/` (`POST`).

---

## 16. Frontend-Backend Integration

- All Candidate, Recruiter, and Admin navigation items in `App.jsx` are wired to real Django REST endpoints with loading/error states, JWT refresh/retry on `401`, and role-based route rendering.
- No dead placeholder buttons were found in the audited dashboards; unconfigured optional services (e.g., Gemini API key, Google OAuth Client ID, live browser iris tracking) surface explicit status/limitation messages rather than fake results.

---

## 17. Testing and Verification Results

Executed directly during this audit on 2026-12-12:

| Check / Suite | Command | Result |
|---|---|---|
| **Django System Check** | `python manage.py check` (against PostgreSQL) | **Passed** — `System check identified no issues (0 silenced).` |
| **Database Migrations** | `python manage.py showmigrations` (against PostgreSQL) | **Passed** — All migrations applied (`[X]`). |
| **Full Backend Test Suite** | `python manage.py test --settings=config.test_settings` | **`Ran 82 tests in 43.772s` — `OK (skipped=1)`** (81 passed, 0 failed, 1 skipped optional live Gemini test). |
| **Frontend Vitest Suite** | `npm test -- --run` (in `frontend/`) | **`17 passed (17)`** in `src/App.test.jsx` (`23.29s`). |
| **Frontend Production Build** | `npm run build` (in `frontend/`) | **Passed** — `vite build` succeeded in `1.24s` (`dist/assets/index-BGzi_CEn.js` `345.04 kB`). |

*Note:* Vitest tests run with mocked `fetch` and mocked browser `MediaDevices`/`SpeechRecognition`/`google` APIs in `jsdom`; Django tests run against SQLite test DB with mocked `cv2`/`FaceLandmarker` for controlled landmark fixtures. Live browser recording + live Gemini + live Google OAuth popup require manual verification with `.env` credentials.

---

## 18. Security and Code Quality

- **Strengths**: JWT auth + refresh rotation, server-side `IsPlatformAdmin` / `IsRecruiterOrAdmin` / `IsCandidate` enforcement, read-only `role` on profile/public registration, explicit `ai_consent` gating before external Gemini/OpenAI calls, no secrets exposed in API responses or frontend code, `DEBUG=True` guard on `create_dev_role_accounts`.
- **Technical Debt**:
  - `frontend/src/App.jsx` is large (~5,200 lines) and handles state, API calls, and multiple role views in one file.
  - Some older UI/analytics functions rely on client-side state transitions without React Router URLs.
  - `PlatformSettings` stores `ai_provider` / `gemini_model` / limits in DB, while `ai_services.py` still primarily reads `settings.GEMINI_MODEL` and `settings.AI_DETERMINISTIC_FALLBACK` from env unless wired to `PlatformSettings`.

---

## 19. Architecture vs. Actual Implementation

| Diagram Component | Actual Status | Notes |
|---|---|---|
| React.js Frontend | **Implemented** | React 19 + Vite 7 (`frontend/`). |
| API Gateway & REST API (DRF / FastAPI) | **Implemented (DRF only)** | Django REST Framework; FastAPI not used. |
| Authentication Service (JWT / OAuth2) | **Implemented** | Simple JWT + Google ID token OAuth2; GitHub OAuth missing. |
| User & Role Management | **Implemented** | `CANDIDATE`, `RECRUITER`, `ADMIN`, Admin Recruiter creation, `ActivityLog`. |
| Interview, Question, ASR, Scoring, Notification Services | **Implemented** | All 5 services implemented in `apps/interviews` & `apps/ai_services.py`. |
| AI/ML (Whisper, MediaPipe, Confidence/Fillers, DeepFace) | **Partial** | Whisper + MediaPipe iris/blendshapes + filler/pace implemented; DeepFace/CNN not implemented. |
| PostgreSQL Database | **Implemented** | Active PostgreSQL schema with all migrations applied. |
| Media Storage (S3 / Cloudinary) | **Local Only** | Local `backend/media/` filesystem used instead of cloud object storage. |
| Redis Cache | **Not Implemented** | No Redis dependency or cache backend configured. |
| Email (SendGrid/SES) & Push (FCM) | **Not Implemented** | In-app `Notification` model only. |
| Deployment & CI/CD (Vercel, Docker, AWS/GCP, GitHub Actions) | **Not Implemented** | Intentionally excluded from local dev scope. |

---

## 20. Completed Features
- Candidate registration, JWT login/refresh, 3-portal login with backend role verification, Google OAuth2 backend + GIS button re-render fix.
- Admin-only Recruiter account creation (`POST /api/auth/admin/users/`), User search/filter/role/status management, `PlatformSettings`, `ActivityLog`.
- PDF resume upload/download/delete + skill/technology/education/experience/summary extraction & categorization.
- 4-track interview generation (Gemini + deterministic fallback), Text & Voice modes, MediaRecorder chunked upload/retry/playback, local Whisper STT, MediaPipe iris gaze + blendshapes, 30/25/30/15 rubric scoring, Candidate analytics & reports, Recruiter comparison/templates/session monitor.

## 21. Partially Completed Features
- **Recruiter Candidate Scoping**: Recruiters see all candidates rather than assigned job requisitions.
- **PlatformSettings Runtime Wiring**: Editable and persisted in DB, but not all interview/AI runtime paths read from `PlatformSettings` over `.env` defaults yet.
- **Live Browser Behavioral Monitoring**: Framing/face-position indicator only; genuine iris gaze runs post-interview via MediaPipe.

## 22. Missing Features
- Password reset / forgot-password flow, GitHub OAuth, Redis caching, S3/Cloudinary media storage, SendGrid/SES email & FCM push notifications, DeepFace/CNN emotion & full-body posture models, Docker & CI/CD workflows.

## 23. Bugs and Technical Debt
- Large monolithic `frontend/src/App.jsx` (~5,200 lines) should be modularized into per-role pages/hooks.
- `PlatformSettings` values should be consulted consistently in `ai_services.py` and `InterviewRecordingView`.

## 24. Recommended Development Roadmap
1. Wire `PlatformSettings` (`ai_provider`, `gemini_model`, `max_recording_mb`) directly into `ai_services.py` and upload validators.
2. Refactor `frontend/src/App.jsx` into modular `pages/` (`CandidateDashboard`, `RecruiterDashboard`, `AdminDashboard`, `InterviewRoom`, `LoginPortal`).
3. Add SMTP password-reset endpoints and optional Recruiter-to-Candidate assignment filtering.
4. When ready for staging/production: add Dockerfiles, S3/Cloudinary storage, Redis cache, and GitHub Actions CI.

## 25. Overall Project Completion Assessment
- **Local Functional Completeness (Milestones 1–4):** **~90% Complete** — All core Candidate, Recruiter, Admin, AI, Speech, Eye-Gaze, and Assessment workflows are implemented and pass `82` backend tests (`1` skipped) and `17` frontend tests + production build.
- **Cloud / Production Infrastructure (Architecture Diagram Extras):** **Not Implemented** (Docker, S3, Redis, Email/FCM, CI/CD).
