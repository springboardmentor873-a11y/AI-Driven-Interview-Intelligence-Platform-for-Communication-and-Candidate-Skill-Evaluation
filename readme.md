# SmartHire AI — AI-Driven Interview Intelligence Platform

**SmartHire AI** is a full-stack interview preparation, mock assessment, and candidate evaluation platform built for final-year engineering demonstrations and real-world career readiness. It combines structured PDF/DOCX resume intelligence, personalized mock interviews, optional speech and visual presentation insights, four-pillar weighted scoring, analytics dashboards, A4 PDF reporting, and persistent notifications/reminders.

---

## Key Capabilities & Milestones

### Milestone 1 — Core Foundation & Role-Based Security
- User registration, email/password login, and optional Google Sign-In (`POST /api/v1/auth/google`).
- Password security via **Argon2id**, **HS256 JWT** access tokens, **HttpOnly** rotating refresh-token cookies with reuse detection, and CSRF origin verification.
- Database-backed role-based access control (**Candidate**, **Recruiter**, **Admin**), in-process rate limiting, account suspension, and password recovery token storage.

### Milestone 2 — Resume Intelligence & AI Interview Engine
- Secure **PDF and DOCX** resume upload with magic-byte/MIME validation, persistent storage outside ephemeral temp directories, text extraction, and scanned-PDF detection.
- Structured extraction of personal info, education, experience, projects, and technical skills, paired with Gemini AI profile analysis and deterministic fallback.
- Personalized mock interview generation (`Technical`, `Behavioral`, `HR`, `Mixed` across `Beginner`, `Intermediate`, `Advanced`), autosaved answers, idempotent session submission, and question-by-question feedback with benchmark answers.

### Milestone 3 — Speech Analysis, Optional Webcam Insights & Four-Pillar Scoring
- Browser `MediaRecorder` per-question audio capture, validation, Gemini transcription, contextual filler-word detection (`um`, `uh`, `like`, etc.), speaking pace (WPM), clarity, and grammar feedback. Pronunciation scoring is explicitly marked unavailable rather than fabricated.
- Optional 3-second interval webcam framing analysis via **MediaPipe Face Landmarker + OpenCV** checking face visibility, poor lighting, multiple faces, obstruction, eye-contact alignment, and observable presentation cues. Visual signals are never used to infer psychological emotion, honesty, or hiring/rejection decisions.
- Explicit monitoring consent with immediate revocation (stopping tracks, recorders, frame sampling, and uploads while preserving written-only mode) and strict separation between typed answers and spoken transcripts.
- Weighted four-pillar scoring engine (**Communication 30%**, **Confidence 25%**, **Technical Relevance 30%**, **Professionalism 15%**) that never treats unavailable metrics as zero and transparently reports effective renormalized weights and coverage.

### Milestone 4 — Analytics, PDF Reports, Notifications, Reminders & Deployment Readiness
- **Candidate Analytics**: Server-aggregated score trends, 4-pillar and per-skill breakdowns, track/difficulty comparisons, speech delivery trends, date/track/difficulty filters, and evidence-based recommendations (`GET /api/v1/candidate/analytics`).
- **Recruiter Pipeline & Directory**: Candidate discovery with SQL aggregation, server-side search/filters/sorting, competency benchmarks, and candidate assessment/PDF access without exposing private monitoring media (`GET /api/v1/recruiter/*`).
- **Admin Governance & Genuine Recruiter Requests**: Platform KPIs, 7/14/30-day activity charts, user role/status controls, and an explicit queue for accounts that requested recruiter access (`POST /api/v1/candidate/recruiter-request`, approve/dismiss controls).
- **Multi-Page A4 PDF Assessment Reports**: ReportLab-generated A4 PDF exports (`GET /api/v1/candidate/interviews/{id}/report/pdf` and recruiter equivalent) with pagination, full-width question cards, coverage disclosures, and sanitized filenames.
- **Persistent Notifications & Timezone-Aware Reminders**: PostgreSQL-backed notifications with `(user_id, dedupe_key)` deduplication, unread counts, and mark-read endpoints, plus interview practice reminders (`ZoneInfo` timezones) promoted by a lightweight FastAPI lifespan scheduler.
- **CI/CD & Production Blueprint**: GitHub Actions CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)), production Docker image ([`backend/Dockerfile.prod`](backend/Dockerfile.prod)), Render Blueprint ([`render.yaml`](render.yaml)), and Vercel SPA config ([`frontend/vercel.json`](frontend/vercel.json)).

---

## Architecture Overview

```
React 18 + Vite 6 + Tailwind CSS (Vercel / Static Host)
        │  HTTPS / REST JSON / Multipart / PDF Blob
        ▼
FastAPI + Uvicorn (Docker Container — Render / VPS)
 ├── Auth & RBAC       (/api/v1/auth, /users, /admin)
 ├── Candidate Engine  (/api/v1/candidate/* — Resumes, Interviews, Speech, Vision, Analytics, PDF)
 ├── Recruiter Console (/api/v1/recruiter/* — Discovery, Analytics, Candidate PDFs)
 ├── Notifications     (/api/v1/notifications, /reminders + asyncio lifespan scheduler)
 ├── AI & Media        (Google Gemini GenAI SDK + MediaPipe Face Landmarker + OpenCV + ReportLab)
 └── Storage & DB      (PostgreSQL 16 via SQLAlchemy 2.0 Async + Alembic + persistent /srv/uploads)
```

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, Vite 6, React Router 6, Tailwind CSS, Axios, Lucide Icons, Custom SVG Charts |
| **Backend** | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 (Async), Alembic, Argon2-cffi, PyJWT |
| **AI & Media** | Google GenAI SDK (`gemini-3.5-flash-lite` / fallback), MediaPipe, OpenCV Headless, NumPy |
| **Documents & Reporting** | `pypdf`, `python-docx`, `reportlab` (A4 multi-page PDF generation) |
| **Database & Runtime** | PostgreSQL 16, Docker & Docker Compose, Uvicorn |
| **Testing & CI** | Pytest, pytest-asyncio, Ruff, Vitest, Testing Library, GitHub Actions |

---

## Local Setup (Clone to Running)

### 1. Prerequisites
- Docker & Docker Compose
- Node.js 20+ and npm
- Python 3.12+ (for local tests or running CLI tools outside Docker)

### 2. Configure Environment Variables
```bash
cd backend
cp .env.example .env
```
Edit `backend/.env` and set required values:
- `POSTGRES_PASSWORD`: URL-safe alphanumeric password
- `JWT_SECRET_KEY`: Random 32+ character secret (`openssl rand -hex 32`)
- `CORS_ORIGINS=http://localhost:5173` and `FRONTEND_URL=http://localhost:5173`
- `COOKIE_SECURE=false` (for local HTTP development)
- `GEMINI_API_KEY`: Optional live Google AI Studio key (if omitted, deterministic heuristic fallbacks remain transparently labeled)
- `GOOGLE_CLIENT_ID`: Optional Google OAuth 2.0 Web Client ID
- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`: Optional SMTP credentials for outbound password-reset & reminder emails

Configure frontend environment:
```bash
cd ../frontend
cp .env.example .env
```
Ensure `VITE_API_BASE_URL=http://localhost:8000/api/v1` (and `VITE_GOOGLE_CLIENT_ID` if Google Sign-In is enabled).

### 3. Start PostgreSQL, Run Migrations & Boot Backend API
```bash
cd ../backend
docker compose up --build -d
```
Wait for `migrate` to exit `0` and `api` to become healthy at `http://localhost:8000/api/v1/health/ready`.

(Optional) Create an administrator account inside the database:
```bash
docker compose exec api python -m app.cli create-admin --email admin@example.com --name "Platform Admin"
```

### 4. Start the Frontend Development Server
```bash
cd ../frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

---

## Testing Instructions

All backend automated tests run against the **isolated** `smarthire_test` PostgreSQL database (`TEST_DATABASE_URL`, never modifying development data).

### Backend Lint & Full Test Suite
```bash
cd backend
MPLCONFIGDIR=/tmp/mplconfig .venv/bin/pytest -q
.venv/bin/ruff check app/notifications app/candidate/analytics_service.py app/candidate/pdf_report_service.py app/auth/email.py app/admin app/main.py app/recruiter tests/test_milestone4_*.py tests/db/test_migrations.py
```

### Frontend Unit/Component Tests & Production Build
```bash
cd frontend
npm test
npm run build
```

---

## Cloud Deployment Architecture & Status

- **Deployment Status**: **Production configurations prepared; public live deployment BLOCKED** pending hosting account credentials (`Render` / `Vercel` / `Neon`) and approval for paid persistent-disk hosting where required.
- **Recommended Low-Cost Architecture**:
  - **Frontend**: **Vercel** or **Cloudflare Pages** (Free tier, automatic HTTPS, SPA fallback via [`frontend/vercel.json`](frontend/vercel.json)).
  - **Backend API**: **Render Docker Web Service** via [`render.yaml`](render.yaml) & [`backend/Dockerfile.prod`](backend/Dockerfile.prod) (Starter plan ~\$7/mo recommended for 512MB+ RAM needed by OpenCV/MediaPipe, long request timeouts for AI grading, continuous background reminder scheduler, and 5 GB persistent disk mounted at `/srv/uploads`).
  - **PostgreSQL 16**: **Neon** / **Supabase** Free Tier or **Render Managed PostgreSQL** (`ssl=require`, automated backups).
- **Production Security Checklist**: Set `ENVIRONMENT=production`, `COOKIE_SECURE=true`, `COOKIE_SAMESITE=none` (for cross-origin Vercel + Render domains), exact `CORS_ORIGINS` and `FRONTEND_URL`, and `VITE_API_BASE_URL` pointing to the `https://` API URL. Notice microphone/webcam APIs require HTTPS in production browsers (`localhost` is allowed in dev).

---

## Milestone 3 Application Previews

| Assessment & 4-Pillar Scores | Speech & Visual Observations |
|---|---|
| ![Overall Assessment](images/m31.png) | ![Speech & Visual Insights](images/m32.png) |

| Question-by-Question Assessment | Preparation Roadmap |
|---|---|
| ![Question Breakdown](images/m33.png) | ![Preparation Roadmap](images/m34.png) |

---

## Faculty Demonstration Guide

Follow this 5–7 minute walkthrough during evaluation:

1. **Candidate Onboarding & Resume Intelligence (1 min)**:
   - Register/sign in at `/auth/candidate`, navigate to **Resume & Skills** (`/app/resume`), upload a real PDF/DOCX resume, and inspect extracted technical skills, structured sections, and profile summary.
2. **Mock Interview & Consent Controls (2 min)**:
   - Launch **Start Mock Interview** directly from the Resume page or `/app/interview`, grant monitoring consent (or demonstrate **Continue Without Monitoring** written-only mode), verify live webcam/mic permission checks if available, answer a question, demonstrate **Revoke Consent** stopping media tracks cleanly, and click **Final Review & Submit**.
3. **Assessment Report, Four Pillars & A4 PDF Export (1.5 min)**:
   - Review `/app/report` highlighting overall score, **30% / 25% / 30% / 15%** pillar weights, coverage renormalization when confidence is unavailable, separate typed vs spoken transcripts, and click **Download PDF** to open the multi-page A4 report.
4. **Performance Analytics, Reminders & Notifications (1 min)**:
   - Open `/app/analytics` to show score trendlines, competency/skill breakdowns, track filters, and recommendations.
   - Open the top-right **Notification Bell** (`NotificationBell`) showing completion alerts, then open `/app/reminders` to schedule/edit/cancel a timezone-aware practice reminder.
5. **Recruiter & Admin Governance (1 min)**:
   - Register a recruiter request on `/auth/recruiter`, sign in as Admin (`/admin`) to view platform activity charts and approve the pending recruiter request, then inspect Candidate Directory (`/recruiter/candidates`) to view candidate reports & PDF downloads without exposing raw media.

---

## Known Limitations

- **External Email Delivery**: Disabled by default (`UnconfiguredEmailSender`) until real SMTP relay credentials (`SMTP_HOST`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`) are configured in `backend/.env`. Password reset links and notification emails do not transmit externally while unconfigured; in-app notifications continue operating normally.
- **Pronunciation Scoring**: Reported explicitly as `Unavailable` because the speech pipeline does not measure phoneme-level acoustic pronunciation accuracy.
- **Audio/Webcam Live Verification Boundary**: Automated CI tests verify API validation, MediaPipe initialization, dark/blank/obstruction frames, and browser `MediaRecorder`/consent state using synthetic/mocked media inputs; natural speech quality and real camera gaze alignment over HTTPS require manual testing with physical hardware.
- **Free-Tier Hosting Trade-Offs**: Free PaaS tiers (e.g., Render Free) sleep after 15 minutes of inactivity and lack persistent disks; production resume persistence and background reminder scheduling require either a persistent disk plan (~$7/mo) or S3/R2 object storage.
