<div align="center">

# 🚀 SmartHire AI
### AI-Powered Mock Interview & Candidate Assessment Platform

[![FastAPI](https://img.shields.io/badge/FastAPI-0.110.0-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12%20%7C%203.13-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16.0-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00?style=for-the-badge&logo=sqlalchemy&logoColor=white)](https://www.sqlalchemy.org/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-3.4-38B2AC?style=for-the-badge&logo=tailwind-css&logoColor=white)](https://tailwindcss.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](https://opensource.org/licenses/MIT)

<p align="center">
  <b>SmartHire AI</b> is an enterprise-grade platform designed to revolutionize technical hiring and candidate preparation. Powered by modern speech recognition, natural language analysis, and real-time behavioral rubric evaluation, SmartHire AI simulates high-stakes technical interviews, scores responses against the STAR methodology, and provides recruiters and candidates with actionable assessment intelligence.
</p>

[Explore Features](#-core-features) •
[Architecture](#-system-architecture) •
[Quick Start](#-quick-start) •
[Demo Accounts](#-demo-accounts) •
[API Documentation](#-api-endpoints)

</div>

---

## 🌟 Core Features

### 🎙️ 1. Interactive AI Mock Interview Simulation
* **Real-Time Speech Transcription:** Powered by browser-native **Web Speech API** (`SpeechRecognition` / `webkitSpeechRecognition`), transcribing spoken responses into text with sub-second latency.
* **Speaking Cadence (WPM) Meter:** Calculates real-time **Words Per Minute** against the executive target range of 120–155 WPM (identifying rushing, hesitations, or dragging cadence).
* **Vocal Filler Detection:** Pattern matching for filler words (`"um"`, `"uh"`, `"like"`, `"you know"`, `"actually"`, `"basically"`) with real-time feedback to improve vocal confidence.
* **STAR Rubric Evaluation:** Parses candidate responses for the 4 core narrative pillars: **Situation**, **Task**, **Action**, and **Result**, rewarding quantifiable business impact.

### 📊 2. Candidate Assessment Report
* **Composite Scoring Matrix:** Aggregates behavioral depth, technical vocabulary, cadence, and vocal clarity into an objective score out of 100.
* **AI Coaching Feedback:** Automatically identifies top candidate strengths, areas for improvement, and customized preparation recommendations.
* **Question-by-Question Breakdown:** Full transcript playback with individual scores and speech metrics.
* **One-Click Export:** Built-in printer/PDF export formatting for recruiter sharing.

### 📄 3. Candidate Resume Management Portal
* **Direct File Upload:** Multipart file uploads supporting `.pdf` and `.docx` up to 5MB with SHA-256 collision-resistant unique file naming.
* **Active Resume Spotlight:** Designates primary resumes used for tailoring mock interview prompts.
* **CRUD Operations:** Candidates can securely preview, download, and delete uploaded resumes.

### 📚 4. Curated Practice Question Bank
* Curated interview questions covering:
  * **Behavioral (STAR Method)**
  * **Technical (Frontend, Backend, Full Stack)**
  * **System Design & Distributed Systems**
  * **Situational & Conflict Resolution**
* Dynamic filtering by category, target role, difficulty, and instant keyword search.

### 🛡️ 5. Role-Based Access Control (RBAC) & Security
* **Three Dedicated Roles:**
  * **Candidate:** Manage personal profile, upload resumes, conduct mock interviews, view assessment history.
  * **Recruiter:** Search candidate directory, view candidate profiles, download permitted candidate resumes.
  * **Admin:** Platform-wide oversight, monitor active/suspended accounts, toggle user access states.
* **Security Standards:** Password hashing with **Bcrypt** (`salt rounds=12`), signed stateless **JWT (HS256)** tokens, and database-backed session revocation.

### ⚡ 6. Dual Database Engine with Zero-Latency Fallback
* Configured for **PostgreSQL** with production connection pooling (`pool_size=10`, `max_overflow=20`, `pool_pre_ping=True`).
* Built-in **intelligent fallback to SQLite** (`sqlite:///./smarthire.db`) if local PostgreSQL service is offline, ensuring the platform runs without setup delays.
* **Auto-Seeding:** Automatically seeds demo users and practice questions on first launch.

---

## 🏛️ System Architecture

```mermaid
flowchart TD
    subgraph Client ["Client Layer (Google Stitch AI UI)"]
        Landing["Landing Page (/)"]
        AuthUI["Login / Register (/login, /register)"]
        CandDash["Candidate Dashboard (/candidate-dashboard)"]
        MockInt["Live Mock Interview (/live-mock-interview)"]
        SpeechAPI["Browser Web Speech API (Audio -> Text)"]
        ReportUI["Assessment Report (/candidate-assessment-report)"]
        RecDash["Recruiter Dashboard (/recruiter-dashboard)"]
        AdminDash["Admin Dashboard (/admin-dashboard)"]
    end

    subgraph Server ["FastAPI Application Backend (port 8000)"]
        WebRoutes["Web Portal Router (HTML + Injected JS)"]
        AuthRouter["Auth Router (/api/v1/auth)"]
        UserRouter["User & RBAC Router (/api/v1/users)"]
        ResumeRouter["Resume Router (/api/v1/resumes)"]
        InterviewRouter["Interview Router (/api/v1/interviews)"]
        AIService["AI Interview Evaluation Service (Cadence, Fillers, STAR)"]
    end

    subgraph Storage ["Database & Storage Layer"]
        DB[(PostgreSQL / SQLite Dual Engine)]
        FileStore[Local File System (/uploads/resumes)]
    end

    SpeechAPI -->|Live Speech Stream| MockInt
    MockInt -->|Submit Transcript| InterviewRouter
    InterviewRouter --> AIService
    AIService --> DB
    CandDash --> WebRoutes
    AuthUI --> AuthRouter
    AuthRouter --> DB
    ResumeRouter --> FileStore
    ResumeRouter --> DB
    UserRouter --> DB
    ReportUI --> InterviewRouter
```

---

## 💻 Tech Stack

| Component | Technology | Description |
| :--- | :--- | :--- |
| **Backend Framework** | [FastAPI](https://fastapi.tiangolo.com/) | High-performance asynchronous REST API framework |
| **Language** | [Python 3.11+](https://www.python.org/) | Modern Python with type annotations & Pydantic v2 |
| **ORM & Database** | [SQLAlchemy 2.0](https://www.sqlalchemy.org/) | Object-Relational Mapping with connection pooling |
| **Database Engines** | [PostgreSQL](https://www.postgresql.org/) / SQLite | Dual production & resilient fallback database support |
| **Migrations** | [Alembic](https://alembic.sqlalchemy.org/) | Database version control and migration tracking |
| **Authentication** | [PyJWT](https://pyjwt.readthedocs.io/) & [Bcrypt](https://pypi.org/project/bcrypt/) | Stateless JWT tokens and salted password hashing |
| **Speech Engine** | [Web Speech API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Speech_API) | Client-side zero-latency speech-to-text recognition |
| **Frontend Design** | Google Stitch AI Design System | Tailwind CSS, Plus Jakarta Sans, Google Material Symbols |

---

## 📁 Project Structure

```text
stitch_smarthire_ai_design_system/
├── backend/
│   ├── app/
│   │   ├── api/v1/                 # API router mounting
│   │   ├── core/                   # Security, JWT, config & RBAC dependencies
│   │   ├── database/               # Engine setup, sessionmaker & auto-seeding
│   │   ├── middleware/             # Pure ASGI request logging middleware
│   │   ├── models/                 # SQLAlchemy models (User, Resume, Session, Interview)
│   │   ├── routes/                 # REST API endpoints (auth, users, resumes, interviews)
│   │   ├── schemas/                # Pydantic validation & response schemas
│   │   ├── services/               # AI evaluation & file upload services
│   │   ├── utils/                  # Helper utilities
│   │   ├── main.py                 # FastAPI application instance & lifespan
│   │   └── web_routes.py           # Web portal server & reactive JS injection
│   ├── uploads/resumes/            # Secure local resume storage
│   ├── test_login_jwt.py           # Authentication test suite
│   ├── test_rbac.py                # RBAC security test suite
│   ├── test_interview_workflows.py # AI interview workflow test suite
│   ├── requirements.txt            # Python dependencies
│   └── .env                        # Environment configuration
├── stitch_smarthire_ai_design_system/ # 16 Google Stitch AI UI screens
├── run_server.bat                  # One-click Windows server launcher
├── verify_platform.ps1             # End-to-end platform verification script
├── .gitignore                      # Git exclusion rules
└── README.md                       # Repository documentation
```

---

## ⚡ Quick Start

### 1. Prerequisites
* **Python 3.11+** installed ([python.org](https://www.python.org/downloads/))
* **Git** installed ([git-scm.com](https://git-scm.com/))

### 2. Clone the Repository
```bash
git clone https://github.com/your-username/smarthire-ai.git
cd smarthire-ai
```

### 3. Setup Python Virtual Environment
```bash
# Navigate to backend directory
cd backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
.\venv\Scripts\activate
# On Linux / macOS:
source venv/bin/activate

# Install required dependencies
pip install -r requirements.txt
```

### 4. Configure Environment Variables
A pre-configured `.env` is available in `backend/.env`. You can adjust settings as needed:
```env
PROJECT_NAME="SmartHire AI Backend"
API_V1_STR=/api/v1
SECRET_KEY=smarthire_ai_super_secret_jwt_key_change_in_production_2026
ACCESS_TOKEN_EXPIRE_MINUTES=1440

# Default SQLite (zero configuration):
DATABASE_URL=sqlite:///./smarthire.db

# Or toggle to PostgreSQL:
# DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5432/smarthire_ai
```

### 5. Launch the Platform
#### Option A: One-Click Windows Launcher
Double-click `run_server.bat` in the root folder, or run:
```cmd
run_server.bat
```

#### Option B: Terminal Command
```bash
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open your browser at **[http://127.0.0.1:8000](http://127.0.0.1:8000)**.

---

## 👥 Demo Accounts

The application automatically seeds the following ready-to-test demo accounts:

| Role | Email | Password | Access Highlights |
| :--- | :--- | :--- | :--- |
| **🎓 Candidate** | `candidate@smarthire.ai` | `CandidatePass123!` | Mock Interviews, Resume Upload, Question Bank, Assessment Report |
| **💼 Recruiter** | `recruiter@techcorp.com` | `RecruiterPass123!` | Candidate Search, Candidate Profiles, Resume Downloads |
| **🛡️ Admin** | `admin@smarthire.ai` | `AdminPass123!` | User Directory, Activate/Suspend Accounts, System Stats |

> **Tip:** On the [Login Page](http://127.0.0.1:8000/login), use the **1-Click Quick Demo Sign-In** toolbar at the top of the form for instant authentication.

---

## 🔌 API Endpoints

Interactive Swagger UI documentation is available at **[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)**.

### Authentication (`/api/v1/auth`)
* `POST /api/v1/auth/register` — Register Candidate or Recruiter account
* `POST /api/v1/auth/login` — Authenticate credentials & issue JWT token
* `POST /api/v1/auth/logout` — Revoke token and terminate session
* `GET  /api/v1/auth/me` — Retrieve active session profile

### Mock Interviews & AI Scoring (`/api/v1/interviews`)
* `GET  /api/v1/interviews/practice-questions` — Filter questions by category and role
* `POST /api/v1/interviews/sessions/start` — Start a new mock interview session
* `POST /api/v1/interviews/sessions/{id}/submit-answer` — Evaluate speech transcript (WPM, fillers, STAR rubric)
* `POST /api/v1/interviews/sessions/{id}/complete` — Finalize interview & generate composite report
* `GET  /api/v1/interviews/sessions/{id}/report` — Retrieve comprehensive evaluation report
* `GET  /api/v1/interviews/my-history` — Retrieve candidate's past interview sessions

### Resume Management (`/api/v1/resumes`)
* `POST   /api/v1/resumes/upload` — Upload `.pdf` or `.docx` resume (max 5MB)
* `GET    /api/v1/resumes/my-resumes` — List all resumes belonging to the candidate
* `GET    /api/v1/resumes/download/{id}` — Securely download a resume file
* `DELETE /api/v1/resumes/{id}` — Delete a candidate resume

### Users & Administration (`/api/v1/users`)
* `GET   /api/v1/users/me` — Get current user details
* `PUT   /api/v1/users/me` — Update account profile
* `GET   /api/v1/users/candidates` — Search candidates (Recruiter/Admin only)
* `GET   /api/v1/users/admin/stats` — Platform user & resume statistics (Admin only)
* `GET   /api/v1/users/admin/users` — List platform users (Admin only)
* `PATCH /api/v1/users/admin/users/{id}/status` — Activate or suspend a user account (Admin only)

---

## 🧪 Testing

The repository contains automated test suites verifying all platform layers:

```bash
cd backend

# Run JWT authentication test suite
python test_login_jwt.py

# Run Role-Based Access Control (RBAC) test suite
python test_rbac.py

# Run Mock Interview & AI evaluation test suite
python test_interview_workflows.py

# Or run the platform-wide PowerShell probe:
powershell -ExecutionPolicy Bypass -File ../verify_platform.ps1
```

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

<div align="center">
  Developed for <b>SmartHire AI</b> • AI-Powered Interview Intelligence Platform
</div>

