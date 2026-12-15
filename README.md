<div align="center">
  <img src="docs/assets/readme/hero-banner.svg" alt="SmartHire AI — Prepare smarter. Interview better." width="100%" />

  <br /><br />

  <p>
    <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12" />
    <img src="https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
    <img src="https://img.shields.io/badge/React-18.3-61DAFB?style=for-the-badge&logo=react&logoColor=172033" alt="React 18" />
    <img src="https://img.shields.io/badge/TypeScript-5.x-3178C6?style=for-the-badge&logo=typescript&logoColor=white" alt="TypeScript" />
    <img src="https://img.shields.io/badge/PostgreSQL-16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white" alt="PostgreSQL 16" />
    <img src="https://img.shields.io/badge/Redis-7-DC382D?style=for-the-badge&logo=redis&logoColor=white" alt="Redis 7" />
    <img src="https://img.shields.io/badge/Ollama-Qwen%202.5-172033?style=for-the-badge" alt="Ollama Qwen 2.5" />
    <img src="https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="Docker Compose" />
  </p>

  <h3>
    <a href="#product-overview">Overview</a> •
    <a href="#product-demonstration">Demo</a> •
    <a href="#three-role-based-workspaces">Workspaces</a> •
    <a href="#meet-hiro--interactive-onboarding-mascot">Meet Hiro</a> •
    <a href="#system-architecture">Architecture</a> •
    <a href="#verified-testing-and-performance-benchmarks">Benchmarks</a> •
    <a href="#docker-installation-and-quick-start-guide">Quick Start</a>
  </h3>
</div>

---

## Product Overview

**SmartHire AI** is a local-first, full-stack **AI Interview Intelligence & Candidate Skill Evaluation Platform** built with **FastAPI**, **React 18**, **PostgreSQL 16**, **Redis 7**, **Ollama (Qwen 2.5)**, and **Faster-Whisper**.

Designed around the **Career Studio** visual identity (`#FFFDF5` warm cream, `#3454D1` cobalt blue, `#FBE477` butter yellow, `#C4B5FD` lavender, `#172033` dark ink), SmartHire AI helps candidates practice realistic mock interviews with structured resume intelligence, spoken/typed answer evaluation, and personalized improvement roadmaps — while giving recruiters consent-gated candidate comparison tools and giving administrators full platform observability.

> **Practice Decision-Support Notice:** SmartHire AI is engineered for interview preparation and structured coaching. Visual behavioral indicators (observable gaze, framing, and lighting checks via OpenCV/MediaPipe) are strictly approximate practice observations — never measures of emotion, personality, honesty, or hiring suitability — and are excluded entirely unless explicit behavioral consent is granted.

---

## Product Demonstration

<div align="center">
  <img src="docs/assets/readme/smarthire-demo.gif" alt="SmartHire AI End-to-End Product Walkthrough" width="90%" />
  <br />
  <sub>End-to-end walkthrough: Career Studio Landing → Simplified Demo Login → Hiro Onboarding → Resume Intelligence → Interview Room → Evaluation Dashboard → Recruiter & Admin Workspaces</sub>
</div>

<details>
<summary><strong>View Landing Page & Simplified Demo Access Screenshots</strong></summary>
<br />

| Career Studio Landing Page | Simplified Login & Demo Workspaces |
| :---: | :---: |
| <img src="docs/assets/readme/01-landing.png" alt="Landing Page" width="100%" /> | <img src="docs/assets/readme/02-login.png" alt="Login Page with Demo Workspaces" width="100%" /> |

</details>

---

## Key Features

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>Resume Intelligence & Extraction</h3>
      <ul>
        <li>Layout-aware PDF parsing (<code>PyMuPDF</code> + <code>Tesseract</code> OCR fallback for scanned PDFs)</li>
        <li>Strict separation of verified extracted facts vs. AI-synthesized insights</li>
        <li>Structured skills, education, work experience, projects, certifications, and interview focus areas</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>Adaptive Voice & Text Interview Room</h3>
      <ul>
        <li>Technical, HR, Behavioral, and Aptitude modes across Easy, Medium, and Hard difficulty</li>
        <li>Browser Web Speech TTS + Faster-Whisper (<code>tiny</code> int8 CPU) transcription + text input fallback</li>
        <li>Live countdown timer, pause/resume, explicit recording/behavioral consent gate, and distraction-free UI</li>
      </ul>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>19-Point Rubric Evaluation & Reports</h3>
      <ul>
        <li>Weighted scoring: Communication (30%), Confidence Signals (25%), Technical (30%), Professionalism (15%)</li>
        <li>Transparent missing-data handling with provisional flags and adjusted weight coverage</li>
        <li>Question-wise AI evidence, improved answer examples, learning resources, and ReportLab PDF exports</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>Analytics, Weak-Area Prediction & Goals</h3>
      <ul>
        <li>Historical score trends, skill averages, and performance breakdowns by type and difficulty</li>
        <li>Observed weak-area detection paired with resume-derived targeted practice launches</li>
        <li>Candidate-defined improvement goals and scheduled reminder notifications</li>
      </ul>
    </td>
  </tr>
</table>

---

## Three Role-Based Workspaces

SmartHire AI enforces strict server-side and route-level **Role-Based Access Control (RBAC)** across three dedicated workspaces:

### 1. Candidate Workspace (Dashboard, Resumes, Interview Room & Results)

Candidates manage resumes, launch personalized mock interviews, track historical score trends, and export PDF evaluation reports.

| Candidate Dashboard | Resume Intelligence |
| :---: | :---: |
| <img src="docs/assets/readme/03-candidate-dashboard.png" alt="Candidate Dashboard" width="100%" /> | <img src="docs/assets/readme/04-resume-intelligence.png" alt="Resume Intelligence" width="100%" /> |

| Active Interview Room | Evaluation Results & Feedback |
| :---: | :---: |
| <img src="docs/assets/readme/05-interview-room.png" alt="Interview Room" width="100%" /> | <img src="docs/assets/readme/06-results-feedback.png" alt="Results and Feedback" width="100%" /> |

<details>
<summary><strong>View Candidate Performance Analytics & Weak-Area Prediction</strong></summary>
<br />
<img src="docs/assets/readme/07-performance-analytics.png" alt="Candidate Performance Analytics" width="100%" />
</details>

### 2. Recruiter Workspace (Enterprise Sidebar)

Organized into 7 dedicated sidebar sections (**Overview**, **Candidates**, **Interviews**, **Candidate Comparison**, **Interview Templates**, **Reports**, **Settings**). Recruiters can only inspect candidates and sessions explicitly shared by the candidate.

<img src="docs/assets/readme/08-recruiter-workspace.png" alt="Recruiter Workspace" width="100%" />

### 3. Admin Console (Platform Management)

Organized into 8 dedicated sidebar sections (**Overview**, **User Management**, **Interview Monitoring**, **AI Configuration**, **System Health**, **Notifications**, **Audit Logs**, **Settings**) with progressive disclosure for advanced JSON settings and live PostgreSQL/Redis health checks.

<img src="docs/assets/readme/09-admin-console.png" alt="Admin Console" width="100%" />

---

## Meet Hiro — Interactive Onboarding Mascot

<table>
  <tr>
    <td width="160" align="center" valign="middle">
      <img src="frontend/public/mascot/hiro-waving.png" alt="Hiro — SmartHire Career Companion" width="130" />
    </td>
    <td valign="middle">
      <p>
        <strong>Hiro</strong> is SmartHire AI's supportive career companion, rendered from clean transparent character assets with Framer Motion flight paths, spotlight highlights, keyboard navigation (<code>ArrowRight</code>, <code>ArrowLeft</code>, <code>Escape</code>), and <code>prefers-reduced-motion</code> support.
      </p>
      <ul>
        <li><strong>Automatic New-User Onboarding:</strong> Launches automatically on first registration or first OAuth sign-in, isolated per user via <code>smarthire_tour_done_u_&lt;id&gt;</code>.</li>
        <li><strong>Role-Specific Tours:</strong> Guides Candidates across Dashboard, Resumes, Interview Room (pre-interview setup only), and Results; guides Recruiters and Admins through their respective sidebar workspaces.</li>
        <li><strong>Returning-User Welcome:</strong> Brief ~3.5s personalized greeting on login that auto-dismisses and never interrupts active interviews.</li>
      </ul>
    </td>
  </tr>
</table>

<div align="center">
  <img src="docs/assets/readme/10-hiro-onboarding.png" alt="Hiro Floating Guided Onboarding Tour" width="90%" />
</div>

---

## End-to-End Interview Workflow

1. **Authentication & Onboarding:** Candidate signs in (Email/Password, Google/GitHub OAuth2, or dev-only Demo Workspace) and completes Hiro's interactive tour.
2. **Resume Upload & Grounding:** Candidate uploads a PDF resume (`<= 10 MB`). `PyMuPDF` (with `Tesseract` OCR fallback) extracts text, builds grounded factual records, and optionally synthesizes interview focus areas via Ollama.
3. **Configuration & Consent Gate:** Candidate selects Interview Type, Domain, Difficulty, Question Count, Duration, and optional Resume/Template — then explicitly configures **Recording Consent** and **Behavioral Indicator Consent**.
4. **Adaptive Session:** Questions are generated via Ollama (`qwen2.5:1.5b` / `qwen2.5:7b`) or labeled `template` fallback. Candidate answers via voice dictation, Faster-Whisper upload, or text input.
5. **19-Point Evaluation & Coaching:** Backend computes deterministic NLP/timing metrics, runs Pydantic-validated Ollama turn evaluation, normalizes available category weights, and generates a downloadable **ReportLab PDF** report and personalized practice goals.

---

## AI Intelligence and Evaluation Pipeline

| Component | Implementation | Fallback Behavior |
| :--- | :--- | :--- |
| **LLM Questioning & Turn Judge** | **Ollama** (`qwen2.5:1.5b` / `qwen2.5:7b`) with strict Pydantic `TurnJudgeOut` schema & score calibration (`_calibrate_score`) | Labeled `source: template` question bank; unmeasured AI criteria marked `Unmeasured` and excluded from weight denominator |
| **Speech-to-Text (STT)** | **Faster-Whisper** (`tiny`, `int8` CPU-optimized) via `/api/interviews/{id}/transcribe` + Web Speech API | HTTP `503` if STT unavailable -> candidate uses browser dictation or text input; speech-only metrics marked `Inapplicable` for typed mode |
| **NLP & Speech Metrics** | Deterministic filler-word frequency, speaking pace (WPM), keyword relevance, response completeness, time management (`nlp.py`) | Speech pace/fillers/confidence computed **only** when `input_mode == "spoken"` |
| **Grammar Analysis** | Optional local **LanguageTool** integration (`nlp.py`) | Gracefully marked `Unmeasured` when LanguageTool/Java is absent in slim containers |
| **Observable Behavioral Signals** | **OpenCV** Haar-cascade / **MediaPipe** frame sampler (`vision.py`, 5s interval) | Strictly optional & consent-gated; handles poor lighting / no face; never infers emotion or hiring suitability |
| **Resume Extraction** | Layout-aware `PyMuPDF` + `Tesseract` OCR + hybrid LLM/extractive pipeline (`resumes.py`) | Rule-based layout parser with `facts=rule-based` / `insights=rule-based` source badges |

---

## System Architecture

```mermaid
flowchart LR
    subgraph Client["Frontend — React 18 + Vite + Tailwind (Career Studio)"]
        UI["Candidate / Recruiter / Admin Workspaces"]
        Tour["Hiro Floating Guided Tour & Welcome"]
        Media["Webcam & Mic (Consent-Gated)"]
    end

    subgraph Gateway["Backend Modular Monolith — FastAPI (Python 3.12)"]
        Auth["Auth & RBAC Router<br/>(JWT + Refresh Rotation + OAuth2)"]
        Resumes["Resumes Router<br/>(PyMuPDF + Tesseract OCR)"]
        Interview["Interviews & WS Router<br/>(Session + Adaptive Q&A)"]
        Eval["Evaluation & Rubric Engine<br/>(19 Criteria + ReportLab PDF)"]
        Analytics["Analytics, Goals & Admin Router"]
    end

    subgraph Data["Persistence & Cache"]
        PG[("PostgreSQL 16<br/>(15 Tables, Alembic)")]
        RD[("Redis 7<br/>(Rate Limit + Cache)")]
        FS["Local Media Volume"]
    end

    subgraph AI["Local Free AI Services"]
        OL["Ollama (Qwen 2.5)<br/>Questions + Turn Judge + Insights"]
        FW["Faster-Whisper (int8 CPU)<br/>Speech Transcription"]
        CV["OpenCV / MediaPipe<br/>Observable Frame Signals"]
    end

    UI -->|REST + WebSocket| Gateway
    Media -->|5s Frame Sample + Audio| Interview
    Auth --> PG
    Auth --> RD
    Resumes --> PG
    Resumes --> OL
    Interview --> PG
    Interview --> FS
    Interview --> OL
    Interview --> FW
    Interview --> CV
    Eval --> PG
    Analytics --> PG
    Analytics --> RD
```

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18.3, TypeScript, Vite 5.4, Tailwind CSS, Framer Motion, Recharts, Lucide Icons |
| **Backend** | Python 3.12, FastAPI, SQLAlchemy 2.x, Alembic, Pydantic v2, ReportLab, PyMuPDF, Tesseract OCR |
| **AI / ML (100% Free & Local)** | Ollama (`qwen2.5:1.5b` / `qwen2.5:7b`), Faster-Whisper (`tiny` int8), OpenCV, MediaPipe |
| **Database & Cache** | PostgreSQL 16, Redis 7 (with in-memory fallback for local dev) |
| **Testing & DevOps** | Pytest, Vitest + React Testing Library, Playwright E2E, Docker Compose, GitHub Actions CI |

---

## Engineering and Security Highlights

- **Password Security:** Passwords are pre-hashed with SHA-256 before `bcrypt` (preventing 72-byte silent truncation), with per-email brute-force lockout and IP sliding-window rate limiting.
- **Session & Token Lifecycle:** Stateless JWT access tokens with `jti` revocation (`revoked_tokens`), rotating opaque refresh tokens with family reuse detection (`refresh_tokens`), and admin-triggered expired token cleanup.
- **Role-Based Access Control:** Public self-registration creates `candidate` accounts exclusively. Recruiter access uses an admin-reviewed request workflow (`POST /api/auth/recruiter-request`), and Admin accounts are created only by existing administrators or `python -m app.create_admin`.
- **Dev-Only Demo Workspaces:** One-click **Candidate Demo**, **Recruiter Demo**, and **Admin Demo** buttons on `/login` authenticate via `POST /api/auth/demo-login`, which is strictly gated by `DEMO_LOGIN_ENABLED=true` and `ENVIRONMENT != production` (disabled by default in production; zero privileged passwords stored in frontend code or bundles).
- **Security Headers & Ownership Isolation:** Enforces `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, and `Permissions-Policy`. Cross-account resource lookups return `404` to prevent ID enumeration, and account deletion cascades across DB rows and stored media.

---

## Database and API Overview

<details>
<summary><strong>Database Schema (15 PostgreSQL Tables via Alembic <code>0001</code>–<code>0004</code>)</strong></summary>

- `users`, `revoked_tokens`, `refresh_tokens`, `password_reset_tokens`, `email_verification_tokens`
- `resumes` (structured `parsed` JSON), `interview_templates`, `interviews` (with `assigned_by_id` and scheduled timestamps), `turns`, `evaluations` (with `rubric_version`)
- `candidate_goals`, `notification_preferences`, `notifications`, `audit_logs`, `platform_settings`

</details>

<details>
<summary><strong>REST & WebSocket API Endpoints (<code>/api</code>, OpenAPI at <code>/docs</code>)</strong></summary>

- **Auth & Sessions:** `POST /api/auth/register|login|refresh|logout|forgot-password|reset-password|verify-email|resend-verification|demo-login|recruiter-request`, `GET /api/auth/demo-status|me|sessions|oauth/{providers|{provider}/login|{provider}/callback}`, `DELETE /api/auth/me|sessions/{id}`
- **Resumes:** `POST|GET /api/resumes`, `DELETE /api/resumes/{id}`
- **Interviews:** `POST /api/interviews`, `GET /api/interviews[/{id}|/compare|/health/providers]`, `POST /api/interviews/{id}/consent|start|pause|resume|answer|transcribe|analyze-frame|recording|complete`, `GET /api/interviews/{id}/media|report.pdf`, `WS /api/interviews/ws/{id}`, `DELETE /api/interviews/{id}`
- **Analytics, Goals & Templates:** `GET /api/analytics/me[/summary.pdf|/export.csv]`, `GET|POST|PATCH|DELETE /api/goals[/{id}]`, `POST|GET|DELETE /api/templates[/{id}]`
- **Recruiter & Admin:** `GET /api/recruiter/candidates[/{id}|/{id}/analytics]|sessions|compare|compare.pdf|export.csv`, `POST /api/recruiter/assign`, `GET|POST /api/admin/users`, `PATCH /api/admin/users/{id}`, `GET /api/admin/analytics|interviews|audit|errors`, `GET|PUT /api/admin/settings/{platform|ai|notifications}`, `POST /api/admin/reminders/run|tokens/cleanup`
- **Notifications & Public:** `GET /api/notifications`, `POST /api/notifications/{id}/read`, `GET|PUT /api/notifications/preferences`, `GET /api/health`, `GET /api/rubric`

</details>

---

## Verified Testing and Performance Benchmarks

All results below were observed directly against the local repository and Docker Compose stack (see [TESTING.md](TESTING.md) for full details):

| Check | Scope & Environment | Verified Result |
| :--- | :--- | :--- |
| **Backend Regression Suite** | `pytest -q` (PostgreSQL / FastAPI TestClient) | **44 passed** in `51.69s` (Milestone 1–4 auth, RBAC, resumes, interviews, scoring, goals, notifications, PDF/CSV exports) |
| **Frontend Unit Tests** | `npm test` (Vitest + React Testing Library) | **2 passed** (`app.test.tsx`) |
| **Production Frontend Build** | `tsc && vite build` inside Docker | **Passed** (`2554 modules transformed`, `11.78s`) |
| **Playwright E2E Workflow** | `npm run test:e2e` against live Docker stack | **1 passed** (`1.7m`) — registration, role guard, PDF upload, interview Q&A, evaluation & results |
| **Enterprise & Demo UI Suite** | Playwright verification across all 3 roles + mobile | **Passed** (`PAGE_ERRORS: 0`, 7 Recruiter + 8 Admin sidebar sections, 5-step Hiro tours, zero secrets in bundle) |
| **M3 Speech & Live AI Benchmark** | Faster-Whisper `tiny` + live Ollama (`qwen2.5:1.5b`) | WER `0.118` (clean) / `0.0` (filler); `0/8` LLM fallbacks on 8-case suite (MAE `10.74`, avg `28.92s`); `20/20` concurrent rubric HTTP `200` in `0.597s` |
| **Unseen Resume + OCR Benchmark** | 5 unseen resumes + scanned image-only PDF | **45/45 (100%)** deterministic accuracy; Tesseract OCR `188` chars on scanned PDF; `3/3` live LLM insights |

---

## Docker Installation and Quick-Start Guide

### Option A: Full Stack with Docker Compose (Recommended)

```bash
# 1. Configure environment variables
cp .env.example .env
# Edit .env and set SECRET_KEY, POSTGRES_PASSWORD, and optional OAuth/SMTP/DEMO_LOGIN_ENABLED=true

# 2. Start PostgreSQL, Redis, FastAPI backend, React frontend, and Ollama
docker compose --profile ai up -d --build

# 3. Pull the local Qwen 2.5 model (one-time)
docker compose exec ollama ollama pull qwen2.5:1.5b
```

Access the application at **http://127.0.0.1:5173** and interactive OpenAPI docs at **http://127.0.0.1:8000/docs**.

### Option B: Local Development (Without Docker)

<details>
<summary><strong>Run Backend (Uvicorn) & Frontend (Vite) Locally</strong></summary>

```bash
# Terminal 1 — Backend
cd backend
python -m venv .venv
.\.venv\Scripts\activate          # Windows (or `source .venv/bin/activate` on Linux/macOS)
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 — Frontend
cd frontend
npm install
npm run dev                       # http://127.0.0.1:5173
```

</details>

---

## Environment Configuration

Copy [`.env.example`](.env.example) to `.env` (never commit `.env`):

| Variable | Default / Example | Purpose |
| :--- | :--- | :--- |
| `SECRET_KEY` | *(required in prod)* | JWT signing key (`python -c "import secrets;print(secrets.token_urlsafe(48))"`) |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `smarthire` | PostgreSQL credentials |
| `ENVIRONMENT` / `DEMO_LOGIN_ENABLED` | `development` / `false` | Set `DEMO_LOGIN_ENABLED=true` in local dev only to enable one-click Demo Workspaces |
| `LLM_PROVIDER` / `OLLAMA_URL` / `OLLAMA_MODEL` | `ollama` / `qwen2.5:7b` | Local LLM inference (`qwen2.5:1.5b` recommended for 8 GB CPU laptops) |
| `STT_PROVIDER` / `WHISPER_MODEL` | `faster-whisper` / `base` | Local CPU speech-to-text transcription |
| `GOOGLE_CLIENT_ID` / `GITHUB_CLIENT_ID` | *(optional)* | OAuth2 login providers |
| `SMTP_HOST` / `SMTP_USER` / `SMTP_PASSWORD` | `smtp.gmail.com:587` | Email verification, password reset & interview reminders |

---

## Project Directory Structure

```text
SmartHire-Workspace/
├── .github/workflows/ci.yml       # Automated CI pipeline
├── .env.example                   # Sanitized environment template
├── docker-compose.yml             # Dev/demo stack (db, redis, api, frontend, ollama)
├── docker-compose.prod.yml        # Production compose overrides
├── docs/
│   ├── assets/readme/             # Hero SVG banner, screenshots & demo GIF
│   ├── diagrams.md                # System, ER & workflow Mermaid diagrams
│   └── wireframes.md              # UI wireframe specifications
├── backend/
│   ├── app/
│   │   ├── routers/               # auth, resumes, interviews, analytics
│   │   ├── evaluation.py          # 19-point evaluation orchestrator
│   │   ├── rubric.py              # Weighted scoring & rating bands
│   │   ├── nlp.py                 # Speech metrics, fillers, pace, grammar
│   │   ├── vision.py              # Consent-gated OpenCV/MediaPipe signals
│   │   ├── questions.py           # Adaptive AI + template question engine
│   │   ├── providers.py           # Ollama & Faster-Whisper adapters
│   │   ├── reports.py             # ReportLab PDF & CSV exports
│   │   ├── security.py            # Hashing, JWT/refresh rotation, rate limits
│   │   └── models.py              # SQLAlchemy ORM models
│   ├── migrations/                # Alembic migrations 0001..0004
│   └── tests/                     # 44 Pytest regression & validation tests
└── frontend/
    ├── public/brand/ & mascot/    # Official SmartHire logo & Hiro character assets
    ├── e2e/smarthire.spec.ts      # Playwright E2E test suite
    └── src/
        ├── components/            # BrandLogo, Layout, GuidedTour, HiroStage, ReturningWelcome
        └── pages/                 # Landing, Login, Dashboard, Resumes, InterviewRoom, Results, Recruiter, Admin
```

---

## Four-Milestone Development Roadmap

- **Milestone 1 — Core Platform & Auth:** FastAPI + React + PostgreSQL + Redis, JWT + refresh token rotation, Google/GitHub OAuth2, Gmail SMTP, RBAC, and Alembic migrations.
- **Milestone 2 — AI Resume & Interview Engine:** Ollama (`Qwen 2.5`) integration, layout-aware PDF extraction + OCR, adaptive questioning, and distraction-free Interview Room with TTS/STT.
- **Milestone 3 — Multimodal Speech, Scoring & Reports:** Faster-Whisper transcription, 19-point weighted rubric with transparent missing-data handling, observable consent-gated camera signals, and ReportLab PDF reports.
- **Milestone 4 — Enterprise Dashboards & Career Studio:** Candidate analytics, weak-area prediction, goals, redesigned sidebar Recruiter & Admin workspaces, dev-only Demo Workspaces, and Hiro guided onboarding.

---

## Current Limitations and Future Enhancements

- **Grammar & Pronunciation:** `grammar_quality` reports `Unmeasured` when LanguageTool/Java is absent in slim containers; pronunciation currently uses ASR confidence as a clarity proxy rather than a dedicated phoneme-level scorer.
- **Hardware Latency:** Local CPU inference with Ollama takes ~25–60s per evaluation/resume pass depending on hardware; GPU acceleration or vLLM serving is recommended for high concurrency.
- **Hiro 3D Asset:** The landing stage uses high-resolution transparent artwork of Hiro animated with Framer Motion rather than a rigged `.glb` 3D mesh (Blender was not installed in the build environment).
- **Deployment Scope:** Verified locally with Docker Compose; public cloud deployment, managed TLS, and high-concurrency load testing are planned next steps.

---

## Developer Credits & Acknowledgement

Developed by **Banupragathi** as part of the **Infosys Springboard Internship Program** (*AI-Driven Interview Intelligence Platform for Communication and Candidate Skill Evaluation*).
