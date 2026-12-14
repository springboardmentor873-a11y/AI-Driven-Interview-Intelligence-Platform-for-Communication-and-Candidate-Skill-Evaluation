# SmartHire AI — AI-Driven Interview Intelligence Platform

SmartHire AI is a full-stack interview preparation and candidate evaluation platform built with **React (Vite)**, **Django REST Framework**, and **PostgreSQL**. It combines resume-tailored interview generation, multi-role workflows (Candidate, Recruiter, Admin), live browser audio/video recording, offline speech transcription, facial/gaze analysis, and weighted communication and skill assessment.

---

## Key Features Implemented (Up to Milestone 3)

### 1. Authentication, RBAC & Multi-Role Portals
- **Role-Based Access Control (RBAC):** Dedicated dashboards and protected routes for **Candidate**, **Recruiter**, and **Admin** accounts.
- **JWT Authentication:** Registration, login (username or email), token refresh with automatic client-side retry/deduplication, and profile management (`GET`/`PATCH /api/auth/profile/`).
- **Google OAuth2 (Optional):** Sign-in via Google Identity Services (`POST /api/auth/oauth/google/`) when `GOOGLE_OAUTH_CLIENT_ID` is configured.

### 2. Resume Management & Profile Extraction
- **PDF Upload & Validation:** Candidates can upload, list, download, and delete structurally validated PDF resumes (up to 10 MB) with real-time upload progress tracking.
- **Profile Extraction:** Extracts contact info, skills, qualifications, work experience, certifications, and project summaries. Uses deterministic local parsing by default, or **Gemini Developer API** when the candidate explicitly grants AI consent.

### 3. Tailored Interview Room & Session Controls
- **Customizable Interview Setup:** Select resume, target role, interview type (`TECHNICAL`, `HR`, `BEHAVIORAL`, `APTITUDE`), difficulty (`Beginner` / `EASY`, `Intermediate` / `MEDIUM`, `Advanced` / `HARD`), technical domain, optional time limit, interview templates, and **custom number of questions (`1–10`)** via preset pills (`3`, `5`, `7`, `10`) or custom stepper/number input.
- **Session Lifecycle:** Start, pause, resume, abandon, or delete interview sessions; track elapsed/remaining time; navigate between questions; and submit text or voice-transcribed answers (`SpeechRecognition` live dictation + editing).
- **Audio/Video Recording:** Optional browser camera/microphone preview with chunked recording upload (up to 250 MB), private playback, download, and deletion.

### 4. Speech Transcription, Pronunciation & Communication Metrics (Milestone 3)
- **Offline Speech-to-Text:** `POST /api/interviews/<id>/transcript/` transcribes uploaded interview recordings locally using `faster-whisper` (`SPEECH_TRANSCRIPTION_PROVIDER=local`, `WHISPER_MODEL=base`, `WHISPER_DEVICE=cpu`, `WHISPER_COMPUTE_TYPE=int8` by default). External OpenAI Whisper (`SPEECH_TRANSCRIPTION_PROVIDER=openai`) is never called unless `ai_consent: true` is provided.
- **Spoken Clarity & Communication Analysis:** Updates the linked answer with the transcript, computes a practice-only spoken clarity/pronunciation indicator (using Whisper word-level acoustic probabilities and CMUdict lexical coverage), and recalculates deterministic communication metrics (word count, filler words, grammar indicators, response completeness, and words per minute from recorded duration).

### 5. Eye-Gaze Tracking & Facial Expression Analysis (Milestone 3)
- **Live Browser Framing:** Opt-in `FaceDetector` sampling during live sessions tracks approximate face presence, frame centering, multiple-face counts, and low-lighting counts without storing raw video frames.
- **Post-Interview Video Analysis:** `POST /api/interviews/<id>/analyze-video/` runs local **MediaPipe `FaceLandmarker`** (478 landmarks + 52 ARKit blendshapes; auto-downloads `face_landmarker.task` to `~/.cache/smarthire/` on first use) to measure iris-landmark eye-gaze centering and coarse facial expression distribution (`neutral`, `positive_smile`, `focused`, `surprised_or_alert`, `tense_or_concerned`).
- *Note: All behavioral and gaze metrics are labeled as practice indicators only and are not definitive psychological or hiring judgments.*

### 6. Weighted Assessment, Analytics & Reporting (Milestone 3)
- **Weighted Assessment Engine:** Computes overall scores using `0.30 × Communication + 0.25 × Confidence + 0.30 × Technical + 0.15 × Professionalism` (`GET /api/interviews/<id>/assessment/`) along with pipeline stage status (`GET /api/interviews/<id>/status/`).
- **Candidate Analytics & Notifications:** Score trends and breakdown via `GET /api/interviews/analytics/`, plus in-app notifications (`/api/interviews/notifications/`, optional SMTP via `EMAIL_HOST`).
- **Downloadable Reports:** Export interview evaluation reports as HTML or JSON (`GET /api/interviews/<id>/report/?format=json`).
- **Recruiter & Admin Tools:**
  - **Recruiter:** Candidate comparison, interview template CRUD (`/api/interviews/templates/`), and session monitoring (`/api/interviews/recruiter/...`).
  - **Admin:** User/role management (`/api/auth/admin/users/`), platform overview, global settings, and activity logs (`/api/interviews/admin/...`).

---

## Project Structure

```text
.
├── backend/
│   ├── apps/
│   │   ├── accounts/          # Users, JWT/Google OAuth, RBAC, resumes & profile extraction
│   │   ├── interviews/        # Interviews, questions, answers, Whisper, MediaPipe, assessments, reports
│   │   └── ai_services.py     # Gemini integration & deterministic local fallbacks
│   ├── config/                # Django settings, test_settings (SQLite), URLs, WSGI/ASGI
│   ├── manage.py
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/        # AnswerInputPanel, LiveMonitoringPanel, ProtectedRoute, UI primitives
│   │   ├── context/           # AuthContext
│   │   ├── hooks/             # useInterviewMedia, useLiveTranscription
│   │   ├── pages/             # LoginPortal, CandidateDashboard, RecruiterDashboard, AdminDashboard
│   │   ├── services/          # API client with JWT refresh & upload progress
│   │   ├── styles/            # Theme tokens
│   │   ├── App.jsx
│   │   ├── App.test.jsx
│   │   └── styles.css
│   ├── package.json
│   └── vite.config.js
├── README.md
└── SmartHire_AI.md
```

---

## Local Development Setup

### Prerequisites
- Python (compatible with Django in `backend/requirements.txt`)
- Node.js and npm
- PostgreSQL

### 1. Configure Backend Environment (`backend/.env`)
Create a PostgreSQL database and user, then create `backend/.env` (see `backend/.env.example` for placeholders; never commit `.env`):

```dotenv
SECRET_KEY=replace-with-a-long-random-secret
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
DB_NAME=smarthire_db
DB_USER=your_postgres_user
DB_PASSWORD=your_postgres_password
DB_HOST=localhost
DB_PORT=5432

GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_TIMEOUT_MS=30000
AI_DETERMINISTIC_FALLBACK=True

SPEECH_TRANSCRIPTION_PROVIDER=local
WHISPER_MODEL=base
WHISPER_DEVICE=cpu
WHISPER_COMPUTE_TYPE=int8
```

Optional integrations:
- `GOOGLE_OAUTH_CLIENT_ID` for Google Sign-In.
- `OPENAI_API_KEY` when `SPEECH_TRANSCRIPTION_PROVIDER=openai` (requires `ai_consent: true`).
- `EMAIL_HOST` / SMTP settings for email notifications.

### 2. Start the Backend

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
cd backend
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

The API will be available at `http://127.0.0.1:8000/`.

### 3. Start the Frontend

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the Vite URL printed in the terminal (default `http://127.0.0.1:5173/`). To override the API base URL, set `VITE_API_BASE_URL=http://localhost:8000/api` in `frontend/.env.local`.

---

## Privacy, Consent & AI Fallback Policy

- **Explicit Consent:** Before sending data to Gemini, the UI asks for explicit consent (`ai_consent: true`). If declined, the backend uses deterministic local logic for resume extraction, question generation, and heuristic answer feedback (marked in API responses).
- **Backend-Only Keys:** `GEMINI_API_KEY` and `OPENAI_API_KEY` are stored strictly on the backend and never exposed to the frontend.
- **Model & Quota Notes:** Check [Google AI Studio pricing](https://ai.google.dev/gemini-api/docs/pricing) and [rate limits](https://aistudio.google.com/rate-limit?timeRange=last-28-days) before relying on a specific `GEMINI_MODEL`. Review Google's [Gemini API Additional Terms](https://ai.google.dev/gemini-api/docs/terms) regarding unpaid services and regional restrictions (EEA/Switzerland/UK).

---

## API Endpoints Overview

All paths are prefixed with `/api`. Authenticated endpoints require `Authorization: Bearer <access-token>`.

### Authentication, Users & Resumes (`/api/auth/...`)
| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/auth/register/` | Register an account |
| `POST` | `/auth/login/` | Obtain JWT access and refresh tokens |
| `POST` | `/auth/token/refresh/` | Refresh an access token |
| `POST` | `/auth/oauth/google/` | Google OAuth2 ID-token login |
| `GET`, `PATCH` | `/auth/profile/` | View or update authenticated user profile |
| `GET`, `POST` | `/auth/resumes/` | List or upload PDF resumes (`multipart/form-data`) |
| `GET`, `DELETE` | `/auth/resumes/<id>/` | Retrieve or delete a resume |
| `GET` | `/auth/resumes/<id>/download/` | Download a resume |
| `POST` | `/auth/resumes/<id>/extract-skills/` | Extract and store skills/profile (`ai_consent` supported) |
| `GET`, `PATCH` | `/auth/admin/users/`, `/auth/admin/users/<id>/` | Admin user & role management |

### Interviews, Recordings, AI & Analytics (`/api/interviews/...`)
| Method | Path | Purpose |
| --- | --- | --- |
| `GET`, `POST` | `/interviews/` | List or create interviews |
| `POST` | `/interviews/generate/` | Generate tailored interview (`total_questions`: `1–10`, `ai_consent` supported) |
| `GET`, `DELETE` | `/interviews/<id>/` | Retrieve or delete an interview |
| `POST` | `/interviews/<id>/start/` | Start an interview session |
| `POST` | `/interviews/<id>/pause/` | Pause an active session |
| `POST` | `/interviews/<id>/resume/` | Resume a paused session |
| `POST` | `/interviews/<id>/abandon/` | Abandon an unfinished session |
| `GET`, `POST` | `/interviews/<id>/questions/` | List or add interview questions |
| `POST` | `/interviews/questions/<id>/answer/` | Submit an answer (`ai_consent` supported) |
| `POST`, `GET` | `/interviews/<id>/recording/`, `/interviews/<id>/recording/chunk/` | Upload full or chunked recording (up to 250 MB) |
| `GET` | `/interviews/<id>/recording/download/` | Download session recording |
| `POST`, `GET` | `/interviews/<id>/transcript/` | Run Whisper transcription & communication metrics |
| `POST` | `/interviews/<id>/analyze-video/` | Run MediaPipe iris gaze & facial expression analysis |
| `GET`, `POST` | `/interviews/<id>/behavioral/` | Retrieve or store behavioral/live framing metrics |
| `GET` | `/interviews/<id>/assessment/` | Weighted assessment, feedback & pipeline stages |
| `GET` | `/interviews/<id>/status/` | Check interview processing status |
| `GET` | `/interviews/<id>/report/` | Download HTML report (`?format=json` for JSON) |
| `GET` | `/interviews/analytics/` | Candidate dashboard analytics & score trends |
| `GET`, `POST` | `/interviews/notifications/`, `/interviews/notifications/read/` | In-app notifications |
| `GET`, `POST` | `/interviews/domains/`, `/interviews/templates/` | Technical domains & interview templates |
| `GET` | `/interviews/recruiter/candidates/`, `/interviews/recruiter/sessions/` | Recruiter candidate & session views |
| `GET`, `PATCH` | `/interviews/admin/overview/`, `/interviews/admin/settings/`, `/interviews/admin/activity/` | Admin overview, settings & activity logs |

---

## Testing & Verification

### Backend Tests (SQLite Test Settings)
From `backend/` (does not modify your PostgreSQL database; provider calls are mocked):

```powershell
python manage.py test --settings=config.test_settings
```

### Frontend Tests & Production Build
From `frontend/`:

```powershell
npm test -- --run
npm run build
```

---

## Known Local Dependencies & Limitations

- **Local Offline Whisper:** Requires `faster-whisper` (plus `av` and `numpy`) when `SPEECH_TRANSCRIPTION_PROVIDER=local`.
- **MediaPipe Video Analysis:** Requires `mediapipe` and `opencv-python-headless` and runs post-interview on uploaded recordings (live browser tracking estimates framing only).
- **Optional External Services:** Google OAuth2 (`GOOGLE_OAUTH_CLIENT_ID`) and SMTP notifications (`EMAIL_HOST`) are gracefully disabled when unconfigured.
