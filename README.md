# SmartHire AI — AI-Driven Interview Intelligence Platform for Communication and Candidate Skill Evaluation

[![Django](https://img.shields.io/badge/Django-6.1-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![DRF](https://img.shields.io/badge/Django%20REST%20Framework-3.18-A30000)](https://www.django-rest-framework.org/)
[![React](https://img.shields.io/badge/React-19.1-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-7.1-646CFF?logo=vite&logoColor=white)](https://vitejs.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Redis](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)](https://redis.io/)
[![Celery](https://img.shields.io/badge/Celery-5.4%20%2B%20Beat-37814A?logo=celery&logoColor=white)](https://docs.celeryq.dev/)
[![Docker](https://img.shields.io/badge/Docker%20Compose-Production-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![Vercel](https://img.shields.io/badge/Frontend-Vercel-000000?logo=vercel&logoColor=white)](https://siva-smarthire.vercel.app)
[![AWS EC2](https://img.shields.io/badge/Backend-AWS%20EC2%20%2B%20SSM-FF9900?logo=amazonaws&logoColor=white)](https://sivadp-smarthire-api.duckdns.org/health/)

**SmartHire AI** is a full-stack, production-deployed AI mock interview and candidate skill-evaluation platform built with **React (Vite)**, **Django REST Framework**, **PostgreSQL**, **Redis**, **Celery & Celery Beat**, **Google Gemini**, **faster-whisper**, and **MediaPipe**. It supports end-to-end interview workflows across **Candidate**, **Recruiter**, and **Admin** roles—combining resume parsing, tailored question generation, live browser iris/eye-gaze tracking, offline speech transcription, facial/blendshape analysis, weighted rubric scoring, PDF/HTML/JSON reporting, in-app notifications, and asynchronous Gmail SMTP candidate email reminders.

---

## Table of Contents

1. [Live Deployment](#live-deployment)
2. [Project Overview](#project-overview)
3. [Implemented Features](#implemented-features)
4. [System Architecture](#system-architecture)
5. [Technology Stack](#technology-stack)
6. [Project Structure](#project-structure)
7. [Installation & Local Setup](#installation--local-setup)
8. [API Documentation](#api-documentation)
9. [AI Evaluation Pipeline](#ai-evaluation-pipeline)
10. [Email Notification & Reminder Architecture](#email-notification--reminder-architecture)
11. [Cloud Deployment & CI/CD](#cloud-deployment--cicd)
12. [Testing & Quality Assurance](#testing--quality-assurance)
13. [Security & Privacy Controls](#security--privacy-controls)
14. [Contributors & Acknowledgements](#contributors--acknowledgements)
15. [Known Limitations & Future Enhancements](#known-limitations--future-enhancements)

---

## Live Deployment

| Component | URL / Endpoint | Hosting & Role |
| --- | --- | --- |
| **Public Web App (SPA)** | https://siva-smarthire.vercel.app | **Vercel** — Primary public React/Vite frontend calling the production API over HTTPS |
| **Production Backend API** | https://sivadp-smarthire-api.duckdns.org | **AWS EC2 (`ap-south-1`)** — Caddy HTTPS reverse proxy → Gunicorn/Django + Celery + PostgreSQL + Redis |
| **Liveness Probe** | https://sivadp-smarthire-api.duckdns.org/health/ | Returns `HTTP 200` `{"status": "ok", "database": "ok"}` |
| **Readiness Probe** | https://sivadp-smarthire-api.duckdns.org/health/ready/ | Returns `HTTP 200` `{"status": "ok", "database": "ok", "redis": "ok"}` |

> **Frontend Hosting Note:** The public user-facing SPA is served from **Vercel** (`https://siva-smarthire.vercel.app`). A containerized `frontend` (Nginx) service is also defined in `docker-compose.yml` on EC2 (port `8080`) for self-contained Docker Compose deployments.

---

## Project Overview

### Problem Statement & Motivation
Technical candidates often lack structured, objective feedback on both *what* they say (technical depth, completeness, relevance) and *how* they communicate (clarity, filler words, speaking pace, eye contact, and framing). Meanwhile, recruiters need consistent rubric-based evaluations and session visibility without manual screening overhead.

### Objectives & Target Users
- **Candidates:** Upload PDF resumes, practice tailored interviews (Technical, HR, Behavioral, Aptitude), schedule sessions, receive live iris/framing feedback, review AI/heuristic evaluations, and export PDF/HTML/JSON reports.
- **Recruiters:** Compare candidates, manage reusable interview templates, monitor ongoing/completed candidate sessions, and download candidate assessment PDFs.
- **Administrators:** Manage users and roles, inspect platform-wide analytics and activity logs, and configure global AI provider settings.

---

## Implemented Features

### Verified & Production-Ready
- **Authentication & RBAC:** JWT login/register, token refresh with client-side deduplication, server-side refresh token blacklisting on logout (`SimpleJWT`), optional Google OAuth2 sign-in (`POST /api/auth/oauth/google/`), and strict `Candidate` / `Recruiter` / `Admin` permissions.
- **Resume Management & Parsing:** Structurally validated PDF uploads (up to `10 MB`) with upload progress, text extraction (`pypdf`), and deterministic or Gemini-assisted extraction of skills, experience, education, certifications, and project summaries.
- **Tailored Interview Room:** Dynamic question generation (`1–10` questions), difficulty levels (`EASY` / `MEDIUM` / `HARD`), domain customization, templates, session timer, pause/resume/abandon controls, and optional **Interview Scheduling** (`scheduled_at` with UTC normalization and future-date validation).
- **Live Browser Iris & Framing Tracking:** Client-side MediaPipe `@mediapipe/tasks-vision` `FaceLandmarker` (`LiveEyeTrackingWidget`) reusing the active webcam stream to display real-time gaze direction (`Looking at screen`, `Looking left/right/down`, `Eyes not detected`) without storing raw video frames.
- **Recording & Asynchronous Media Pipeline:** Chunked/full audio-video recording upload (up to `250 MB`), Celery + Redis background processing (`run_transcription_task`, `run_video_analysis_task`) with `TaskStatus` tracking.
- **Speech Transcription & Communication Metrics:** Local offline `faster-whisper` transcription, silence/corruption detection, spoken clarity/pronunciation scoring (`pronouncing` CMUdict + acoustic confidence), filler-word detection, grammar checks, and WPM calculation.
- **Post-Interview Video Analysis:** OpenCV + MediaPipe `FaceLandmarker` (`478` landmarks + `52` ARKit blendshapes) measuring face visibility, iris gaze centering, and coarse expression distribution.
- **Weighted Assessment & Exportable Reports:** `0.30 × Communication + 0.25 × Confidence + 0.30 × Technical + 0.15 × Professionalism` scoring, analytics trends, and **HTML, JSON, and PDF (`fpdf2`)** report downloads for candidates and recruiters.
- **In-App Notification Centre & Email Reminders:** Notification bell with unread badge, dropdown, full history page, mark-read / mark-all-read / dismiss, candidate-only Gmail SMTP lifecycle emails (scheduling, rescheduling, cancellation, completion, assessment ready, reminders), email reminder opt-in/out preferences, and Celery Beat periodic schedules.

### Environment-Dependent / Partial Items
- **Google OAuth Browser Sign-In:** Implemented and unit-tested with mocked Google tokens; live browser sign-in requires valid `GOOGLE_OAUTH_CLIENT_ID` / `VITE_GOOGLE_CLIENT_ID` for the target origin.
- **Live Gmail SMTP & Beat Execution:** Implemented, unit-tested (`console`/`locmem`), and concurrency-tested in CI (`postgres:16-alpine` + `redis:7-alpine`); actual live email delivery depends on `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, and `DEFAULT_FROM_EMAIL` configured in EC2 `.env.prod`.

---

## System Architecture

### 1. Overall System Architecture

```mermaid
flowchart TB
    User["Candidate / Recruiter / Admin Browser"] -->|HTTPS| Vercel["Vercel SPA (React 19 + Vite)"]
    Vercel -->|REST API + JWT over HTTPS| Caddy["Caddy 2 Reverse Proxy (DuckDNS TLS)"]
    Caddy --> Django["Django 6.1 + DRF + Gunicorn"]
    Django --> Postgres[("PostgreSQL 16")]
    Django --> Redis[("Redis 7 Broker & Result Store")]
    Django -->|Enqueue Tasks| CeleryWorker["Celery Worker (Whisper + MediaPipe + Email)"]
    CeleryBeat["Celery Beat Scheduler"] -->|Periodic Tasks| Redis
    Redis --> CeleryWorker
    CeleryWorker --> Postgres
    CeleryWorker -->|Optional Consent| Gemini["Google Gemini API"]
    CeleryWorker -->|Candidate-Only TLS 587| Gmail["Gmail SMTP (smtp.gmail.com)"]
```

### 2. AI Interview Processing Pipeline

```mermaid
flowchart LR
    A["PDF Resume Upload"] --> B["Skill & Profile Extraction"]
    B --> C["Interview Generation (1-10 Qs)"]
    C --> D["Live Interview Room (Webcam + Mic + Iris Widget)"]
    D --> E["Answer Submission & Media Upload"]
    E --> F["Celery: Whisper STT & Speech Metrics"]
    E --> G["Celery: MediaPipe Face & Gaze Analysis"]
    F --> H["Weighted Assessment Engine"]
    G --> H
    H --> I["PDF / HTML / JSON Report + Notifications"]
```

### 3. Audio Transcription & Video Analysis Pipeline

```mermaid
flowchart TD
    Rec["Uploaded Recording (.webm / .mp4)"] --> Split{"Celery Tasks"}
    Split --> Audio["PyAV Audio Decode (16kHz Mono PCM)"]
    Audio --> Silence{"Silence / Corruption Guard"}
    Silence -->|Valid Speech| Whisper["faster-whisper (Local CPU int8)"]
    Whisper --> Comm["Communication + Pronunciation Metrics"]
    Split --> Video["OpenCV Frame Sampling"]
    Video --> MP["MediaPipe FaceLandmarker (478 Landmarks + 52 Blendshapes)"]
    MP --> Beh["Eye Contact, Face Visibility & Expression Metrics"]
    Comm --> Score["InterviewAssessment & Feedback"]
    Beh --> Score
```

### 4. Celery, Redis & Celery Beat Background Task Architecture

```mermaid
flowchart LR
    Beat["Celery Beat (Single Instance)"] -->|"*/15 min"| UpTask["send_upcoming_interview_reminders"]
    Beat -->|"*/30 min"| PendTask["send_pending_assessment_reminders"]
    API["Django Views"] -->|".delay()"| TransTask["run_transcription_task"]
    API -->|".delay()"| VidTask["run_video_analysis_task"]
    Notif["notification_service.py"] -->|".delay() (Candidate Only)"| EmailTask["send_notification_email_task"]
    UpTask --> Redis[("Redis 7")]
    PendTask --> Redis
    TransTask --> Redis
    VidTask --> Redis
    EmailTask --> Redis
    Redis --> Worker["Celery Worker (--concurrency=2)"]
    Worker --> PG[("PostgreSQL (select_for_update Row Lock)")]
```

### 5. Production Deployment Architecture

```mermaid
flowchart TB
    subgraph Client
        Browser["User Browser"]
    end
    subgraph VercelCloud["Vercel Edge Network"]
        SPA["React Production Bundle"]
    end
    subgraph AWS["AWS EC2 (ap-south-1) — Docker Compose"]
        Caddy["caddy:2 (80/443 Auto TLS)"]
        Backend["backend (Gunicorn :8000)"]
        Worker["celery (Worker)"]
        Beat["celery-beat (Scheduler)"]
        DB[("db (postgres:16-alpine)")]
        Redis[("redis:7-alpine")]
        Media[("media_data Volume")]
    end
    Browser -->|HTTPS| SPA
    SPA -->|HTTPS API| Caddy
    Caddy --> Backend
    Backend --> DB
    Backend --> Redis
    Backend --> Media
    Worker --> DB
    Worker --> Redis
    Worker --> Media
    Beat --> DB
    Beat --> Redis
```

### 6. GitHub Actions CI/CD Pipeline

```mermaid
flowchart LR
    Push["Push to myfork/SivaDP"] --> J1["Validate Backend Checks & Tests (SQLite)"]
    Push --> J2["Validate Frontend Tests (Vitest) & Vite Build"]
    Push --> J3["Validate PostgreSQL Concurrency Tests (postgres:16 + redis:7)"]
    J1 --> Deploy["Deploy SmartHire AI to EC2 (AWS OIDC + SSM)"]
    J2 --> Deploy
    J3 --> Deploy
    Deploy --> Health["Verify /health/ & /health/ready/"]
```

---

## Technology Stack

| Layer | Technologies & Versions |
| --- | --- |
| **Frontend** | React `19.1`, React Router `7.18`, Vite `7.1`, `@mediapipe/tasks-vision` `^1.5.0`, `@sentry/react` `^11.29.0` |
| **Frontend Testing** | Vitest `5.1.1`, Testing Library (`@testing-library/react` `16.3.3`, `user-event` `14.6.13`), `jsdom` `31.0.1` |
| **Backend** | Python `3.13`, Django `>=6.1,<6.2`, Django REST Framework `>=3.18,<4`, SimpleJWT `>=5.5,<6`, Gunicorn `>=23,<24`, WhiteNoise `>=6.8,<7` |
| **Database & Broker** | PostgreSQL `16` (`psycopg[binary] >=3.3,<4`), Redis `7` (`redis >=6.1,<7`), Celery `>=5.4,<6` + Celery Beat |
| **AI & Media** | `google-genai >=2.0,<3`, `faster-whisper >=1.1,<2`, `mediapipe >=0.10,<2`, `opencv-python-headless >=4.9,<6`, `pronouncing >=0.2,<1`, `pypdf >=5.0,<7`, `fpdf2 ==2.8.8` |
| **Infrastructure & CI/CD** | Docker & Docker Compose, Caddy 2 (HTTPS), Nginx, AWS EC2, AWS SSM, GitHub Actions (OIDC), Vercel |

---

## Project Structure

```text
.
├── .github/workflows/
│   ├── ci.yml                         # Main branch CI (PostgreSQL + Redis + Frontend)
│   ├── deploy-prepare.yml             # Pre-deployment workflow checks
│   └── deploy.yml                     # SivaDP CI + PostgreSQL concurrency + AWS OIDC/SSM deploy
├── backend/
│   ├── apps/
│   │   ├── accounts/                  # Custom User, JWT/Google OAuth, RBAC, Resumes, Migrations (0001-0008)
│   │   ├── interviews/                # Interviews, Questions, Answers, Whisper, MediaPipe, Assessments, Notifications, Migrations (0001-0013)
│   │   │   ├── templates/emails/      # notification.html & notification.txt
│   │   │   ├── assessment_service.py  # Weighted rubric evaluation & feedback
│   │   │   ├── notification_service.py# Idempotent notifications, row locking, candidate-only email dispatch
│   │   │   ├── pronunciation_service.py
│   │   │   ├── storage_service.py     # Local / optional S3 media storage
│   │   │   ├── tasks.py               # Celery Beat reminders & async email task
│   │   │   ├── transcription_service.py
│   │   │   ├── video_analysis_service.py
│   │   │   └── tests.py               # Unit, integration, SMTP, & PostgreSQL concurrency tests
│   │   └── ai_services.py             # Gemini integration & deterministic local fallbacks
│   ├── config/                        # settings.py, test_settings.py, celery.py, urls.py, wsgi.py
│   ├── Dockerfile
│   ├── entrypoint.sh
│   ├── gunicorn.conf.py
│   ├── manage.py
│   └── requirements.txt
├── docs/                              # Phase 1-3 engineering & audit reports
├── frontend/
│   ├── public/mediapipe/              # FaceLandmarker model & WASM assets
│   ├── src/
│   │   ├── components/                # LiveEyeTrackingWidget, NotificationCentre, AnswerInputPanel, UI primitives
│   │   ├── context/                   # AuthContext
│   │   ├── hooks/                     # useInterviewMedia, useLiveTranscription
│   │   ├── pages/                     # LoginPortal, CandidateDashboard, RecruiterDashboard, AdminDashboard
│   │   ├── services/api.js            # Authenticated fetch, JWT refresh deduplication, upload progress
│   │   ├── App.jsx & App.test.jsx
│   │   └── styles.css
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── package.json
│   └── vite.config.js
├── smarthire-caddy/Caddyfile          # DuckDNS automatic HTTPS reverse proxy
├── .env.prod.example                  # Production Docker Compose env template (placeholders only)
├── docker-compose.yml                 # db, redis, backend, celery, celery-beat, frontend, caddy
├── GEMINI.md                          # Workspace engineering & deployment rules
└── README.md
```

---

## Installation & Local Setup

### Prerequisites
- Python `3.13`
- Node.js `22+` and `npm`
- PostgreSQL `16` and Redis `7` (or Docker Compose)

### 1. Clone & Configure Environment

```powershell
git clone https://github.com/SIVADP18/SmartHire-AI.git
cd SmartHire-AI
```

Create `backend/.env` from `backend/.env.example` (never commit real secrets):

```dotenv
SECRET_KEY=replace-with-a-random-django-secret
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173

DB_NAME=smarthire_db
DB_USER=your_postgres_user
DB_PASSWORD=your_postgres_password
DB_HOST=localhost
DB_PORT=5432

GEMINI_API_KEY=
GEMINI_MODEL=gemini-3.5-flash-lite
AI_DETERMINISTIC_FALLBACK=True

SPEECH_TRANSCRIPTION_PROVIDER=local
WHISPER_MODEL=base
WHISPER_DEVICE=cpu
WHISPER_COMPUTE_TYPE=int8

EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_USE_SSL=False
EMAIL_HOST_USER=
EMAIL_HOST_PASSWORD=
DEFAULT_FROM_EMAIL=noreply@smarthire.local
EMAIL_TIMEOUT=10
```

### 2. Backend, Celery Worker & Celery Beat

```powershell
py -3.13 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
cd backend
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

In separate terminals (from `backend/` with `venv` activated):

```powershell
# Celery worker
celery -A config worker -l info

# Celery Beat scheduler (run only one instance)
celery -A config beat -l info
```

### 3. Frontend (React + Vite)

```powershell
cd frontend
npm install
npm run dev
```

### 4. Docker Compose (Full Stack)

```bash
cp .env.prod.example .env.prod
# Fill secrets in .env.prod
docker compose --env-file .env.prod up -d --build
```

---

## API Documentation

All API routes are prefixed with `/api`. Protected endpoints require `Authorization: Bearer <access_token>`.

| Group | Method | Endpoint | Description |
| --- | --- | --- | --- |
| **Auth & Users** | `POST` | `/auth/register/`, `/auth/login/`, `/auth/logout/` | Account registration, JWT issuance, refresh token blacklisting |
| | `POST` | `/auth/token/refresh/`, `/auth/oauth/google/` | Access token refresh & Google OAuth2 ID-token login |
| | `GET`, `PATCH` | `/auth/profile/` | View/update authenticated user profile |
| **Resumes** | `GET`, `POST` | `/auth/resumes/` | List or upload PDF resume (`multipart/form-data`, max 10 MB) |
| | `POST` | `/auth/resumes/<id>/extract-skills/` | Parse skills, experience & education (`ai_consent` optional) |
| **Interviews** | `GET`, `POST` | `/interviews/`, `/interviews/generate/` | List interviews or generate `1–10` questions (`scheduled_at` optional) |
| | `GET`, `PATCH`, `DELETE` | `/interviews/<id>/` | Retrieve, reschedule (`scheduled_at`), or delete interview |
| | `POST` | `/interviews/<id>/start\|pause\|resume\|abandon/` | Session lifecycle state transitions |
| | `POST` | `/interviews/questions/<id>/answer/` | Submit text or voice-transcribed answer |
| **Media & AI** | `POST`, `GET` | `/interviews/<id>/recording/`, `/recording/chunk/` | Upload/stream full or chunked session recording |
| | `POST`, `GET` | `/interviews/<id>/transcript/` | Trigger/fetch `faster-whisper` STT & communication metrics |
| | `POST` | `/interviews/<id>/analyze-video/` | Trigger MediaPipe iris gaze & facial blendshape analysis |
| | `GET` | `/interviews/<id>/assessment/`, `/status/` | Weighted scores, feedback & pipeline task status |
| | `GET` | `/interviews/<id>/report/?format=pdf\|json\|html` | Download candidate/recruiter evaluation report |
| **Analytics & Alerts** | `GET` | `/interviews/analytics/` | Candidate score trends & summaries |
| | `GET`, `POST`, `DELETE` | `/interviews/notifications/`, `/unread-count/`, `/read/`, `/preferences/` | In-app notifications, mark-read/dismiss & email opt-in |
| **Recruiter & Admin** | `GET` | `/interviews/recruiter/candidates/`, `/sessions/` | Recruiter candidate comparison & session monitor |
| | `GET`, `PATCH` | `/auth/admin/users/`, `/interviews/admin/overview\|settings\|activity/` | Admin user, platform & settings management |
| **Health** | `GET` | `/health/`, `/health/ready/` | Liveness (DB) & readiness (DB + Redis) probes |

---

## AI Evaluation Pipeline

1. **Consent-Gated Cloud AI:** External Gemini calls (`google-genai`) only execute when the user explicitly opts in (`ai_consent: true`). Otherwise, deterministic local fallbacks handle resume extraction, question generation, and answer evaluation.
2. **Weighted Assessment Formula:**
   $$\text{Overall Score} = 0.30 \times \text{Communication} + 0.25 \times \text{Confidence} + 0.30 \times \text{Technical} + 0.15 \times \text{Professionalism}$$
3. **Practice-Only Behavioral Indicators:** Both live browser iris tracking and post-interview MediaPipe blendshape metrics are explicitly presented as practice indicators rather than psychological or hiring verdicts.

---

## Email Notification & Reminder Architecture

- **Transport:** Gmail SMTP (`smtp.gmail.com:587`, `EMAIL_USE_TLS=True`, `EMAIL_TIMEOUT=10`) configured via environment variables (`EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`).
- **Candidate-Only Policy:** `_can_send_candidate_email` enforces `recipient.role == User.Role.CANDIDATE`; Admin and Recruiter accounts receive in-app notifications only.
- **Lifecycle Events:** Scheduling confirmation, rescheduling updates, cancellation, completion, assessment availability, upcoming interview reminders (`*/15` min via Celery Beat), and pending assessment reminders (`*/30` min via Celery Beat).
- **Idempotency & Isolation:** `create_notification(..., deduplicate=True)` acquires a PostgreSQL row lock (`select_for_update()`) on the parent `Interview` inside `transaction.atomic()` before checking existing notifications, preventing duplicate records or duplicate emails on task retries. All email delivery runs asynchronously via `send_notification_email_task` with try/except isolation so SMTP errors never break core workflows.

---

## Cloud Deployment & CI/CD

- **Frontend:** Deployed on **Vercel** (`https://siva-smarthire.vercel.app`).
- **Backend & Workers:** Deployed on **AWS EC2 (`ap-south-1`)** via Docker Compose (`db`, `redis`, `backend`, `celery`, `celery-beat`, `frontend`, `caddy`) with Caddy 2 automatic HTTPS on `sivadp-smarthire-api.duckdns.org`.
- **Zero-Static-Secret CI/CD:** Pushing to `SivaDP` triggers `.github/workflows/deploy.yml`, which runs backend tests, frontend Vitest + Vite build, and PostgreSQL 16 + Redis 7 concurrency tests before authenticating to AWS via **GitHub Actions OIDC** and deploying via **AWS Systems Manager (SSM)** without storing long-lived AWS keys.

---

## Testing & Quality Assurance

| Check | Command / Environment | Latest Verified Result |
| --- | --- | --- |
| **Django Migrations** | `manage.py makemigrations --check --dry-run` | `No changes detected` |
| **Django System Check** | `manage.py check --settings=config.test_settings` | `0 issues (0 silenced)` |
| **Backend Unit & API Suite** | `manage.py test --settings=config.test_settings` | `123` tests: `116` passed, `7` PostgreSQL-only skipped under SQLite, `0` failures |
| **PostgreSQL Concurrency Suite** | GitHub Actions (`postgres:16-alpine` + `redis:7-alpine`) | `6` `TransactionTestCase` tests passed (`0` deadlocks, `0` failures) |
| **Frontend Unit Suite** | `npm --prefix frontend test -- --run` | `4` files, `37` tests passed, `0` failures |
| **Frontend Production Build** | `npm --prefix frontend run build` | `218` modules transformed (`dist/` built cleanly) |
| **Real Media Pipeline** | Isolated run on `interview-75.mp4` (`157.89s`) | `faster-whisper` (`815` chars) & MediaPipe `FaceLandmarker` (`90%` face, `100%` eye contact) verified |
| **Production Probes** | `GET /health/` & `GET /health/ready/` | `HTTP 200` (`database: ok`, `redis: ok`) |

---

## Security & Privacy Controls

- **Authentication:** Short-lived JWT access tokens + rotating/blacklisted refresh tokens + optional Google OAuth2 ID-token verification.
- **Authorization & Isolation:** Strict role permissions (`IsCandidate`, `IsRecruiterOrAdmin`, `IsAdminUser`) and object-level ownership filtering across resumes, interviews, recordings, reports, and notifications.
- **API & Transport Security:** DRF rate throttling (`anon`, `user`, `login`, `register`, `sensitive`), `DEBUG=False` in production, HSTS, secure cookies, proxy TLS headers, CORS allowlisting, and CSRF trusted origins.
- **File & Secret Safety:** PDF magic-byte/size validation (`10 MB`), recording upload limits (`250 MB`), `.env*` excluded from Git, and credentials never returned in API responses or logs.

---

## Contributors & Acknowledgements

- **Primary Developer & Maintainer:** `SIVADP18`
- **Mentor / Base Repository:** `springboardmentor873-a11y`
- Developed as part of the **SmartHire AI** academic and industry mentorship project.

---

## Known Limitations & Future Enhancements

- **Live Browser E2E & Google OAuth:** Browser OAuth and live Vercel-to-EC2 UI walkthroughs require an interactive browser session with origin-authorized Google OAuth client IDs.
- **Production SMTP Credentials:** Live Gmail delivery on EC2 requires `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` (Gmail App Password), and `DEFAULT_FROM_EMAIL` to be populated in EC2 `.env.prod`.
- **Single-Node Docker Host:** Current EC2 deployment runs on a single Docker Compose host; horizontal scaling would add managed PostgreSQL/Redis and S3 media storage (`USE_S3_STORAGE=True`, already supported in `settings.py`).
