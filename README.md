# SmartHire AI — AI-Powered Mock Interview & Candidate Assessment Platform

SmartHire AI is a full-stack mock interview simulation and candidate evaluation platform built with **Django REST Framework**, **PostgreSQL**, **React + Vite + Tailwind CSS**, **Groq API (LLM + Whisper STT)**, **MediaPipe FaceLandmarker**, and **OpenCV**.

---

## Project Status & Milestones

- **Milestone 1 — Core Setup, Auth & Database (Completed)**
  - Role-Based Access Control (`candidate`, `recruiter`, `admin`) with custom `User`, `CandidateProfile`, and `RecruiterProfile` models.
  - JWT Authentication (`SimpleJWT`) with token refresh and refresh-token blacklisting on logout.
  - Google OAuth2 sign-in endpoints (`GOOGLE_OAUTH_CLIENT_ID` optional), profile editing, and password change endpoints.
  - PostgreSQL relational schema and React Router protected routes.
- **Milestone 2 — Resume Parsing & Interview Engine (Completed)**
  - PDF resume upload (5 MB limit, text extraction via `pypdf`).
  - AI resume intelligence via Groq LLM (`openai/gpt-oss-120b` with fallback models and offline regex fallback) extracting executive summary, categorized skills (`technical`, `languages`, `frameworks`, `databases`, `tools`, `soft_skills`), work experience, education, detected technologies, and recommended target roles.
  - Dynamic AI interview question generation across **Technical**, **HR**, **Behavioral**, **Aptitude**, and **Mixed** rounds with **Easy / Medium / Hard** difficulty levels and expected rubric key points.
  - Hardware webcam/mic pre-check and interactive timed Interview Room with live video+audio recording.
- **Milestone 3 — Speech Analysis, AI Vision Monitoring & Scoring Engine (Completed)**
  - **Speech-to-Text & Communication Analysis**: Live Web Speech API captions + server-side **Groq Whisper** (`whisper-large-v3-turbo` / `whisper-large-v3`) transcription, speaking pace (WPM), filler-word & repetition detection, grammar checking, pronunciation evaluation, and clarity scoring.
  - **Emotion Recognition & Eye-Contact Tracking**: Real-time browser face/gaze/blendshape monitoring (`@mediapipe/tasks-vision` FaceLandmarker served locally from `frontend/public/mediapipe/`) with server-side **OpenCV** (`opencv-python-headless`) Haar-cascade frame fallback and session timeline aggregation.
  - **Weighted Rubric Scoring & Feedback Report**: Multi-factor scoring engine generating strengths, weaknesses, improvement suggestions, practice recommendations, learning resources, per-question critiques, and downloadable JSON / printable PDF reports.
- **Milestone 4 — Analytics, Reporting, Notifications, Testing & Deployment (Completed)**
  - **Skill Analytics & Weak-Area Prediction** (`/analytics`): Cross-session score trajectory, skill-wise averages, round-type performance breakdown, and automated lowest-metric weak-area prediction.
  - **Recruiter Enterprise Suite** (`/dashboard` + `/recruiter/templates`): Candidate ranking metrics (`#1`, `#2`...), side-by-side candidate comparison, role-specific `InterviewTemplate` builder, live candidate session monitor, and direct access to candidate evaluation reports.
  - **Notifications, Reminders & Exportable Reports**: Real-time in-app notification center (`/api/notifications/`), interview practice reminder scheduler, Django email dispatch (console locally, SMTP-ready via `.env`), and JSON / CSV / Printable PDF report downloads.
  - **Deployment & DevOps**: `backend/Dockerfile`, `frontend/Dockerfile` + Nginx reverse proxy, `docker-compose.yml` (PostgreSQL 16 + Gunicorn + Nginx), `.github/workflows/ci.yml` CI pipeline, `render.yaml`, and `backend/.env.example`.

---

## Scoring Formula & Performance Rubric

Every evaluated session computes scores across four weighted categories in `backend/services/scoring_service.py`:

$$\text{Overall Score} = (\text{Communication} \times 0.30) + (\text{Confidence} \times 0.25) + (\text{Technical Relevance} \times 0.30) + (\text{Professionalism} \times 0.15)$$

| Score Range | Performance Rating |
|---|---|
| `90 - 100` | Excellent |
| `75 - 89` | Good |
| `60 - 74` | Average |
| `40 - 59` | Needs Improvement |
| `< 40` | Poor |

---

## Tech Stack

- **Backend**: Python 3.12, Django 6.1, Django REST Framework, SimpleJWT, PostgreSQL (`psycopg`), `pypdf`, `openai` (Groq client + Whisper), `opencv-python-headless`, `numpy`
- **Frontend**: React 19, Vite 8, Tailwind CSS v4, Axios, React Router v7, `@mediapipe/tasks-vision`, `lucide-react`, `oxlint`

---

## Repository Structure

```text
InterviewAI/
├── backend/
│   ├── config/             # Django settings, root URLs, WSGI/ASGI
│   ├── users/              # CustomUser, Candidate/Recruiter profiles, JWT & Google OAuth2
│   ├── resumes/            # PDF resume upload, text extraction & AI intelligence
│   ├── interviews/         # InterviewSession, InterviewQuestion, InterviewEvaluation APIs
│   ├── services/
│   │   ├── ai_service.py       # Groq LLM resume parsing & dynamic question generation
│   │   ├── speech_service.py   # Groq Whisper STT, WPM, filler words & grammar evaluation
│   │   ├── vision_service.py   # OpenCV Haar-cascade frame analysis & telemetry aggregator
│   │   └── scoring_service.py  # Weighted rubric scoring & AI feedback engine
│   ├── requirements.txt
│   └── manage.py
└── frontend/
    ├── public/mediapipe/   # Local WASM runtime and face_landmarker.task model
    └── src/
        ├── api.js                  # Axios client with automatic JWT refresh interceptor
        ├── utils/interviewMonitor.js # MediaPipe FaceLandmarker eye-contact & emotion tracker
        ├── components/Navbar.jsx
        └── pages/
            ├── Login.jsx
            ├── Register.jsx
            ├── Profile.jsx
            ├── Dashboard.jsx
            ├── ResumeUpload.jsx
            ├── InterviewSetup.jsx
            ├── InterviewRoom.jsx
            └── InterviewReport.jsx
```

---

## Local Setup & Running

### 1. Backend Setup (`backend/`)

1. Create and activate the virtual environment, then install dependencies:
   ```powershell
   python -m venv backend\.venv
   .\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
   ```
2. Configure `backend/.env` with PostgreSQL and API credentials:
   ```env
   DB_NAME=smarthire_ai
   DB_USER=postgres
   DB_PASSWORD=<your-postgres-password>
   DB_HOST=localhost
   DB_PORT=5432

   GROQ_API_KEY=<your-groq-api-key>
   # Optional: OpenAI fallback if GROQ_API_KEY is not set
   OPENAI_API_KEY=your_openai_api_key_here
   # Optional: enable live Google OAuth2 sign-in button
   # GOOGLE_OAUTH_CLIENT_ID=<your-google-oauth-client-id>
   ```
3. Run database migrations and start the Django development server:
   ```powershell
   .\backend\.venv\Scripts\python.exe backend\manage.py migrate
   .\backend\.venv\Scripts\python.exe backend\manage.py runserver 8000
   ```

### 2. Frontend Setup (`frontend/`)

1. Install packages and ensure MediaPipe WASM runtime files are present in `frontend/public/mediapipe/wasm/`:
   ```powershell
   npm --prefix frontend install
   ```
2. Start the Vite development server:
   ```powershell
   npm --prefix frontend run dev
   ```
   Open [http://localhost:5173](http://localhost:5173) in your browser and allow webcam and microphone access when prompted for mock interview sessions.

---

## Core API Endpoints

### Authentication & Accounts (`/api/auth/`)
- `POST /api/auth/register/` — Register candidate or recruiter account
- `POST /api/auth/login/` — Obtain JWT `access` & `refresh` tokens
- `POST /api/auth/token/refresh/` — Refresh access token
- `GET /api/auth/oauth/google/config/` — Check Google OAuth2 configuration
- `POST /api/auth/oauth/google/` — Sign in using Google OAuth2 token
- `GET` / `PATCH /api/auth/me/` — Retrieve or update user profile
- `POST /api/auth/change-password/` — Update authenticated user password
- `POST /api/auth/logout/` — Blacklist refresh token

### Resumes (`/api/resumes/`)
- `GET` / `POST /api/resumes/` — List candidate resumes or upload & auto-parse PDF resume
- `GET` / `DELETE /api/resumes/<id>/` — Retrieve or delete a resume
- `POST /api/resumes/<id>/parse/` — Re-run AI intelligence & skill extraction

### Interviews, Monitoring & Evaluation (`/api/interviews/`)
- `GET` / `POST /api/interviews/sessions/` — List sessions or generate a new AI interview session
- `GET` / `DELETE /api/interviews/sessions/<id>/` — Fetch session details or delete session
- `POST /api/interviews/sessions/<session_id>/questions/<question_id>/transcribe/` — Transcribe question audio via Groq Whisper and run speech diagnostics
- `POST /api/interviews/sessions/<session_id>/questions/<question_id>/answer/` — Submit question answer/transcript
- `POST /api/interviews/sessions/<id>/telemetry/` — Record MediaPipe telemetry batch and/or analyze webcam frame via OpenCV
- `POST /api/interviews/sessions/<id>/recording/` — Upload full interview video/audio recording
- `POST /api/interviews/sessions/<id>/complete/` — Mark session completed (and trigger evaluation)
- `POST /api/interviews/sessions/<id>/evaluate/` — Run Milestone 3 AI scoring & feedback evaluation
- `GET /api/interviews/sessions/<id>/evaluation/` — Retrieve full AI Assessment Report

---

## Verification & Testing

- **Backend Tests** (`users`, `resumes`, `interviews`, `notifications`):
  ```powershell
  .\backend\.venv\Scripts\python.exe backend\manage.py test users resumes interviews notifications
  ```
- **Frontend Lint & Production Build**:
  ```powershell
  npm --prefix frontend run lint
  npm --prefix frontend run build
  ```

---

## Docker Compose & Cloud Deployment

1. Copy `backend/.env.example` to `backend/.env` and configure `GROQ_API_KEY`, `SECRET_KEY`, and PostgreSQL credentials (optionally add `EMAIL_HOST*` for SMTP emails).
2. Build and launch PostgreSQL + Django/Gunicorn + React/Nginx:
   ```powershell
   docker compose up --build
   ```
   - Frontend: **http://localhost:5173**
   - Backend API: **http://localhost:8000**
3. **CI/CD**: `.github/workflows/ci.yml` runs Django backend tests against PostgreSQL 16 plus frontend `oxlint` and `vite build` on every push/PR.
4. **Render Blueprint**: `render.yaml` configures PostgreSQL + Gunicorn + WhiteNoise static serving for one-click cloud deployment.
