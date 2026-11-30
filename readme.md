# SmartHire AI

**AI-Driven Mock Interview & Candidate Assessment Intelligence Platform**

[![Python Version](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18.3+-61DAFB.svg?logo=react&logoColor=black)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-6.0+-646CFF.svg?logo=vite&logoColor=white)](https://vitejs.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791.svg?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0_(Async)-red.svg)](https://www.sqlalchemy.org/)
[![Google Gemini AI](https://img.shields.io/badge/Google_Gemini-3.5_Flash-8E75C2.svg?logo=google&logoColor=white)](https://ai.google.dev/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED.svg?logo=docker&logoColor=white)](https://www.docker.com/)
[![Tests](https://img.shields.io/badge/Pytest-298_Passed-brightgreen.svg)](https://docs.pytest.org/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## Executive Summary

**SmartHire AI** is an enterprise-grade, full-stack intelligence platform built to bridge the gap between candidate preparation and recruiter talent discovery. By combining real-time document parsing, generative AI question synthesis, and multi-competency evaluation rubrics, SmartHire AI transforms traditional static interview practice into a personalized, objective, and data-driven assessment workflow.

The platform provides dedicated, role-guarded workspaces for **Candidates**, **Recruiters**, and **System Administrators**:
* **Candidates** upload resumes to receive instant skill taxonomy extraction, sit for role-targeted mock interviews with live hardware-verified camera and microphone preview, and receive multi-pillar scorecards complete with model benchmark answers.
* **Recruiters** search verified talent profiles, review extracted candidate strengths and growth areas, inspect completed interview sessions, and make informed hiring determinations.
* **Administrators** govern user accounts, enforce Role-Based Access Control (RBAC), review audit trails, and monitor system health.

---

## Milestone Progress & Roadmap

| Milestone | Scope & Deliverables | Status |
| :--- | :--- | :---: |
| **Milestone 1** | **Core Foundation, Authentication & Security Architecture**<br>• Asynchronous PostgreSQL 16 schema with SQLAlchemy 2.0 & Alembic<br>• Argon2id password hashing, JWT HS256 access tokens & SHA-256 refresh token rotation<br>• Strict multi-tenant Role-Based Access Control (Candidate, Recruiter, Admin)<br>• Modern React + Vite frontend, workspace selector & authentication system<br>• 298 passing unit, integration, and security test suites | **Completed** ✅ |
| **Milestone 2** | **Resume Intelligence, AI Interview Engine & Multi-Competency Evaluation**<br>• High-fidelity PDF & DOCX resume parser with layout extraction & OCR fallback<br>• AI-driven profile intelligence: technical skill taxonomy, profile summary, strengths & gaps<br>• Google Gemini API integration with resilient heuristic synthesizer fallback<br>• Personalized mock interview generator (role, difficulty, track, question count)<br>• Interactive interview studio with webcam/audio verification and response persistence<br>• Multi-competency scorecard (Technical, Communication, Problem-Solving, Role Relevance)<br>• Detailed feedback triad, benchmark model answers, printable view & text export | **Completed** ✅ |
| **Milestone 3** | **Multimodal AI Proctoring, Real-Time Audio Synthesis & Enterprise Hiring Pipelines**<br>• Real-time speech-to-text audio stream transcription and pacing analysis<br>• Computer-vision based ambient proctoring and focus integrity metrics<br>• Custom recruiter question authoring and candidate invitation campaigns<br>• ATS integration webhooks and team calibration analytics | *Upcoming* ⏳ |

---

## Architecture Overview

SmartHire AI is engineered as a decoupled, asynchronous, high-throughput micro-architecture:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           CLIENT TIER (React 18 + Vite)                     │
│   Landing Page  •  Workspace Selector  •  Candidate Studio  •  Recruiter    │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │ REST / JSON (JWT Bearer + HttpOnly Cookie)
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         API GATEWAY & BUSINESS LOGIC (FastAPI)               │
│  ┌─────────────────────────┐  ┌───────────────────────┐  ┌───────────────┐  │
│  │    Auth & RBAC Guards   │  │   Resume Parser Svc   │  │ Gemini AI Svc │  │
│  │ (Argon2id / JWT / HMAC) │  │ (pdfplumber/docx/OCR) │  │ (Gen/Eval/FB) │  │
│  └───────────┬─────────────┘  └───────────┬───────────┘  └───────┬───────┘  │
│              │                            │                      │          │
│              └────────────────────────────┼──────────────────────┘          │
│                                           │ Asynchronous Pool (asyncpg)     │
│                                           ▼                                 │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │                   PostgreSQL 16 Relational Engine                     │  │
│  │  users • roles • user_roles • refresh_sessions • one_time_tokens      │  │
│  │  resumes • interview_sessions                                         │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Core Technology Stack

| Domain | Technologies |
| :--- | :--- |
| **Frontend SPA** | React 18, Vite 6, Tailwind CSS, Lucide Icons, Axios, React Router v6 |
| **Backend API** | Python 3.12, FastAPI 0.115, Pydantic v2, Uvicorn (ASGI) |
| **Database & ORM** | PostgreSQL 16, SQLAlchemy 2.0 (Asyncio), Alembic, asyncpg driver |
| **AI & LLM Services** | Google Gemini API (`gemini-3.5-flash-lite`, `gemini-1.5-flash`), Resilient Heuristic Synthesizer |
| **Document Processing**| `pdfplumber`, `python-docx`, `pypdf`, Tesseract OCR (`pytesseract`), Pillow |
| **Security & Cryptography**| Argon2id (`pwdlib`), JWT (`pyjwt`), HMAC-SHA256, SlowAPI Rate Limiting |
| **DevOps & Containers** | Docker, Docker Compose, Alpine Linux images |
| **Testing & Quality** | Pytest, pytest-asyncio, HTTPX, Ruff (Lint & Format), CompileAll |

---

## Detailed Milestone 2 Capabilities

### 1. Document Parsing & Resume Intelligence
* **Multi-Format Ingestion**: Supports `.pdf`, `.docx`, and `.doc` files with MIME-type and size validation (up to 10MB).
* **Deep Text & Layout Extraction**: Utilizes `pdfplumber` for structured PDF layout preservation and `python-docx` for XML document traversal.
* **Scanned PDF Fallback (OCR)**: Integrates `pytesseract` to extract machine-readable text from scanned resumes without OCR pre-processing.
* **Skill Taxonomy Classifier**: Automatically categorizes extracted proficiencies into:
  * **Languages & Core Tech**: (e.g., Python, TypeScript, Java, Go, C++)
  * **Frameworks & Libraries**: (e.g., React, FastAPI, Node.js, Django, Tailwind CSS)
  * **Databases & Storage**: (e.g., PostgreSQL, Redis, MongoDB, Elasticsearch)
  * **Cloud, DevOps & Tooling**: (e.g., Docker, Kubernetes, AWS, GCP, CI/CD, Git)
* **Candidate Profile Synthesis**: Generates an executive profile summary, identifies primary strengths, recommends target growth areas, and records contact data in structured JSON format.

### 2. Personalized AI Interview Generation
* **Role-Targeted Generation**: Supports custom job roles (e.g., *Full Stack Developer*, *Backend Engineer*, *DevOps Engineer*, *Data Analyst*, *Machine Learning Specialist*).
* **Multi-Track Focus**:
  * **Technical**: Core engineering concepts, system architecture, coding patterns, debugging.
  * **Behavioral**: Leadership, collaboration, conflict resolution, STAR methodology.
  * **System Design**: High-scale caching, data partitioning, trade-offs, concurrency.
  * **Mixed**: Balanced multi-topic evaluation simulating full interview loops.
* **Difficulty Scaling**: Adjusts question depth and evaluation standards across **Junior**, **Mid-Level**, and **Senior** tiers.
* **Grounding in Candidate Resume**: Feeds parsed skills and project experience directly into the generation context so prompts test the candidate's actual background.
* **Dynamic Resilient Fallback**: If third-party AI endpoints experience external network timeouts or quota exhaustion, an integrated heuristic synthesizer immediately generates structured, role-specific questions and benchmark answers with zero workflow disruption.

### 3. Interactive Mock Interview Studio
* **Hardware Device Integration**: Requests and verifies genuine browser permissions for camera and microphone, displaying live webcam video and responsive audio meter levels.
* **Paced Question Stepper**: Candidates navigate questions, view contextual topic badges, monitor elapsed time per question, and enter structured responses.
* **State Persistence**: Every answer is persisted to PostgreSQL via `/api/v1/candidate/interviews/{id}/answers`, ensuring progress is safe from page reloads or accidental browser exits.
* **Final Review & Submission**: Candidates review an answer completion summary before finalizing their submission for evaluation.

### 4. Multi-Competency AI Evaluation Engine
* **Four Evaluation Pillars**:
  1. **Technical Knowledge**: Architectural accuracy, conceptual grasp, correctness, and trade-off awareness.
  2. **Communication & Clarity**: Coherence, structure, precision of thought, and articulation.
  3. **Problem-Solving**: Logical decomposition, analytical reasoning, and edge-case identification.
  4. **Role Relevance**: Practical depth, commercial software awareness, and alignment with target seniority.
* **Question-Level Feedback Triad**:
  * **Individual Score**: Numerical score (1 to 10) per question.
  * **What Went Well**: Highlights strong reasoning and sound technical points.
  * **Improvement Suggestions**: Actionable coaching on missing elements or suboptimal trade-offs.
  * **Benchmark Strong Answer**: Provides an exemplary response model for every prompt to support candidate learning.
* **Zero-Answer Graceful Handling**: If a candidate submits without answers, the system avoids misleading negative labels like "Needs Improvement". Instead, it displays a neutral `Not assessed` indicator and provides clear practice guidance along with the benchmark answers.
* **Actionable Outputs**:
  * **Print-Optimized Report**: Clean print stylesheets (`@media print`) that strip sidebars, navigation, and controls for PDF export.
  * **Text Summary Export**: Instant download of a clean `.txt` scorecard without internal session IDs or UUIDs.

---

## Live End-to-End Walkthrough

Follow this step-by-step walkthrough to experience the entire application workflow:

### Step 1: Open the Application
Navigate to **`http://localhost:5173`** in your browser. You will see the SmartHire AI landing page highlighting the core platform value proposition.

### Step 2: Select a Workspace
Click **Get Started** or visit **`http://localhost:5173/workspace`**. Choose one of the three workspaces:
* **Candidate Workspace**: For mock interview practice, resume analysis, and scorecard tracking.
* **Recruiter Portal**: For talent discovery, candidate evaluations, and hiring reviews.
* **Admin Portal**: For platform configuration, user governance, and audit trails.

### Step 3: Register or Log In as a Candidate
1. Select **Candidate Workspace** (navigates to `/auth/candidate`).
2. Click **Create account**, enter your name, email, and password (at least 10 characters), and complete registration.
3. Upon registration, you are automatically logged in and redirected to your **Candidate Dashboard** (`/app`).

### Step 4: Upload and Analyze Your Resume
1. In the sidebar, click **Resume & Skills** (`/app/resume`).
2. Drag and drop or browse to upload your resume (`.pdf` or `.docx`).
3. Within seconds, the platform parses your document:
   * **Extracted Skills**: Organized into categorized pill badges (Languages, Frameworks, Databases, Tools).
   * **Profile Summary**: AI-generated assessment of your career experience.
   * **Key Strengths & Growth Areas**: Actionable bulleted takeaways.
4. Click **Start Mock Interview** directly from the top banner of your parsed resume.

### Step 5: Configure and Launch Your Mock Interview
1. In the configuration modal (or under **Mock Interview** in the sidebar):
   * Select your **Job Role** (e.g., *Full Stack Developer*, *Python Engineer*, *Data Analyst*).
   * Select your **Category Track** (*Technical*, *Behavioral*, *System Design*, or *Mixed*).
   * Choose your **Difficulty Level** (*Junior*, *Mid-Level*, or *Senior*).
   * Select your **Question Count** (e.g., 3 to 5 questions).
2. Click **Start Interview Session**. The AI engine synthesizes tailored questions grounded in your resume.

### Step 6: Conduct the Mock Interview
1. Verify that your camera preview and microphone audio meter are active.
2. Read the prompt for Question 1, compose your response in the text area, and click **Save & Next Question**.
3. Move through each question. Your answers are automatically saved to PostgreSQL in the background.
4. On the final question, click **Final Review & Submit**.
5. Confirm your submission in the modal. The system evaluates your responses against the 4-pillar rubric.

### Step 7: Review Your Assessment Report
Immediately upon submission, you are routed to **`Your Interview Assessment`** (`/app/report?id=...`):
* **Overall Score**: Visual gauge rating out of 100 with clear competency badges.
* **Competency Pillar Bars**: Technical Knowledge, Communication, Problem-Solving, and Role Relevance percentages.
* **Question-by-Question Breakdown**: Expandable cards displaying your submitted answer, score, What Went Well, Improvement Suggestions, and the **Benchmark Strong Answer**.
* **Action Tools**: Click **Print** to save/print a clean PDF report, or click **Export Summary** to download a clean text scorecard.

### Step 8: Inspect Interview History & Analytics
* Click **Interview History** (`/app/history`) to see your chronologically logged sessions, role titles, durations, scores, and status badges.
* Click **Performance** (`/app/analytics`) to view aggregate score trajectories.

### Step 9: Explore the Recruiter & Admin Portals
* **Recruiter Portal**: Log out and register an account via `/auth/recruiter`. Once approved, explore the **Candidate Directory** (`/recruiter/candidates`) to inspect candidate resumes, extracted skill trees, and interview evaluations.
* **Admin Portal**: Create an admin account via the backend CLI (see instructions below), log in, and access `/admin` to inspect all registered platform accounts, toggle account statuses, and manage role assignments.

---

## Installation & Setup Guide

### System Prerequisites
Ensure you have the following installed on your machine:
* **Docker & Docker Compose** (Recommended) or **PostgreSQL 16**
* **Python 3.12+**
* **Node.js 18+ & npm**
* **Git**

---

### Option A: Quickstart with Docker Compose (Recommended)

This single-command workflow launches PostgreSQL, runs all database migrations, and starts the FastAPI backend.

#### 1. Clone the Repository
```bash
git clone https://github.com/your-username/SmartHire-AI.git
cd SmartHire-AI
```

#### 2. Configure Backend Environment
```bash
cd backend
cp .env.example .env
```
Open `backend/.env` and update the required values:
```env
ENVIRONMENT=development
POSTGRES_USER=smarthire
POSTGRES_PASSWORD=your_secure_password
POSTGRES_DB=smarthire
POSTGRES_PORT=5433

# Database Connection Strings
DATABASE_URL=postgresql+asyncpg://smarthire:your_secure_password@localhost:5433/smarthire
TEST_DATABASE_URL=postgresql+asyncpg://smarthire:your_secure_password@localhost:5433/smarthire_test

# Authentication Signing Key (generate with: openssl rand -hex 32)
JWT_SECRET_KEY=e83921a97d8b5c4f2e1a3d6b8c9e0f1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d7e

# Google Gemini API Key (get from https://aistudio.google.com/app/apikey)
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
```

#### 3. Start Backend Services
From the `backend` directory, launch Docker Compose:
```bash
docker compose up --build -d
```
Verify all containers are healthy:
```bash
docker compose ps
```
The backend API is now running at **`http://localhost:8000`**.

#### 4. Configure & Start Frontend
In a new terminal window:
```bash
cd frontend
cp .env.example .env
```
Ensure `frontend/.env` points to the backend API:
```env
VITE_API_BASE_URL=http://localhost:8000/api/v1
```
Install dependencies and start the Vite dev server:
```bash
npm install
npm run dev
```
Open **`http://localhost:5173`** in your browser. The application is fully operational!

---

### Option B: Local Bare-Metal Development (Without Docker)

#### 1. Backend Setup
```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
pip install -r requirements-dev.txt

# Configure environment
cp .env.example .env
# Edit .env with your local PostgreSQL credentials and JWT secret

# Run database migrations
alembic upgrade head

# Seed essential system roles (candidate, recruiter, admin)
python -m app.cli seed-roles

# Start the FastAPI server
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

#### 2. Frontend Setup
In a separate terminal:
```bash
cd frontend
npm install
npm run dev
```

---

## Operator CLI & Admin Bootstrap

SmartHire AI enforces a strict zero-public-admin policy. System administrators cannot be created from public web registration forms; they must be provisioned out-of-band by an authorized operator.

From the `backend` directory (with virtual environment active):

### 1. Seed System Roles
```bash
python -m app.cli seed-roles
```
*Output: `All roles already exist.` or `Created roles: admin, candidate, recruiter`*

### 2. Create the Primary Administrator Account
```bash
python -m app.cli create-admin --email admin@smarthire.ai --full-name "System Administrator"
```
The CLI will securely prompt for the admin password without echoing characters to the terminal.

### 3. Promote an Existing User to Administrator
```bash
python -m app.cli create-admin --email existing-user@example.com --promote-existing
```

---

## API Reference

The FastAPI backend automatically serves interactive Swagger and ReDoc API specifications:
* **Interactive Swagger UI**: [http://localhost:8000/docs](http://localhost:8000/docs)
* **ReDoc OpenAPI Documentation**: [http://localhost:8000/redoc](http://localhost:8000/redoc)

### Endpoint Summary

#### Authentication & Security (`/api/v1/auth`)
| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :---: |
| `POST` | `/api/v1/auth/register` | Register new candidate or recruiter account | None |
| `POST` | `/api/v1/auth/login` | Authenticate with email/password; issues JWT & cookie | None |
| `POST` | `/api/v1/auth/google` | Verify Google ID token & sign in / register | None |
| `POST` | `/api/v1/auth/refresh` | Rotate and issue new access token using refresh cookie | Refresh Token |
| `POST` | `/api/v1/auth/logout` | Revoke active refresh session | User Token |
| `POST` | `/api/v1/auth/logout-all` | Revoke all active sessions across all devices | User Token |
| `POST` | `/api/v1/auth/password/change`| Change account password | User Token |
| `POST` | `/api/v1/auth/password/forgot`| Request one-time password reset token | None |
| `POST` | `/api/v1/auth/password/reset` | Reset password using one-time token | None |

#### Candidate Intelligence & Interviews (`/api/v1/candidate`)
| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :---: |
| `GET` | `/api/v1/candidate/stats` | Retrieve candidate dashboard statistics | Candidate / Admin |
| `GET` | `/api/v1/candidate/resumes` | List uploaded resumes for candidate | Candidate / Admin |
| `POST` | `/api/v1/candidate/resumes/upload` | Upload PDF/DOCX resume for parsing & extraction | Candidate / Admin |
| `GET` | `/api/v1/candidate/resumes/{id}/parsed` | Retrieve extracted structured skills and profile data | Candidate / Admin |
| `DELETE` | `/api/v1/candidate/resumes/{id}` | Delete uploaded resume and associated cache | Candidate / Admin |
| `POST` | `/api/v1/candidate/interviews/generate` | Generate AI questions and start mock interview session | Candidate / Admin |
| `GET` | `/api/v1/candidate/interviews` | List interview sessions for candidate | Candidate / Admin |
| `GET` | `/api/v1/candidate/interviews/{id}` | Get full interview session details and questions | Candidate / Admin |
| `POST` | `/api/v1/candidate/interviews/{id}/answers` | Save response to a specific question | Candidate / Admin |
| `POST` | `/api/v1/candidate/interviews/{id}/submit` | Submit completed interview and trigger evaluation | Candidate / Admin |
| `POST` | `/api/v1/candidate/interviews/{id}/evaluate` | Retry or trigger AI evaluation on session | Candidate / Admin |

#### Recruiter Portal (`/api/v1/recruiter`)
| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :---: |
| `GET` | `/api/v1/recruiter/dashboard` | Aggregated hiring funnel and candidate statistics | Recruiter / Admin |
| `GET` | `/api/v1/recruiter/candidates` | Search and filter candidates by skills and status | Recruiter / Admin |
| `GET` | `/api/v1/recruiter/candidates/{id}` | Inspect detailed candidate profile and resume | Recruiter / Admin |
| `GET` | `/api/v1/recruiter/candidates/{id}/interviews`| Review candidate's completed mock assessments | Recruiter / Admin |

#### Platform Administration (`/api/v1/admin`)
| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :---: |
| `GET` | `/api/v1/admin/stats` | Platform user counts, session totals, and system health | Admin |
| `GET` | `/api/v1/admin/users` | List all accounts with pagination and role filtering | Admin |
| `PATCH` | `/api/v1/admin/users/{id}/status` | Activate or suspend user account | Admin |
| `POST` | `/api/v1/admin/users/{id}/roles` | Assign or revoke roles for an account | Admin |
| `DELETE` | `/api/v1/admin/users/{id}` | Remove user account (non-last-admin safeguard) | Admin |

#### System Health (`/api/v1/health`)
| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :---: |
| `GET` | `/api/v1/health` | Lightweight service liveness probe | None |
| `GET` | `/api/v1/health/ready` | Deep readiness probe verifying database connectivity | None |

---

## Security & Privacy Architecture

SmartHire AI adheres to industry security best practices:

* **Argon2id Password Hashing**: Passwords are hashed using Argon2id with memory-hard parameters (`t=2, m=65536, p=1`), resisting GPU/ASIC cracking attempts.
* **Cryptographic Refresh Token Rotation**: Refresh tokens are cryptographically generated (32 bytes from `secrets.token_urlsafe`), hashed with SHA-256 before database insertion, and rotated on every single use. Replay attacks trigger automatic revocation of all associated sessions.
* **HttpOnly & SameSite Cookie Protection**: Refresh tokens are delivered in secure, `HttpOnly`, `SameSite=Lax` cookies, neutralizing Cross-Site Scripting (XSS) token exfiltration.
* **Strict Role-Based Authorization (RBAC)**: All endpoints are protected by route-level dependency guards enforcing authorized role membership. Candidates cannot access recruiter views, and recruiters cannot access admin controls.
* **Data Isolation**: Database queries enforce candidate ownership constraints (`user_id = auth.user.id`). Candidates can never query or modify other candidates' resumes or interview sessions.
* **Candidate-Facing Abstraction**: The candidate interface contains zero infrastructure terminology (no references to internal databases, UUIDs, or AI model providers), ensuring a clean, enterprise-grade software presentation.
* **Rate Limiting**: Authentication endpoints are shielded against brute-force attacks via sliding-window rate limiters.

---

## Automated Testing & Quality Assurance

The platform includes a comprehensive automated test suite with **298 unit, integration, and security tests**.

### Running the Test Suite
From the `backend` directory (with virtual environment active and test database accessible):
```bash
pytest tests/ -v
```

### Running Code Quality & Linting Checks
```bash
# Check code formatting with Ruff
ruff format --check .

# Run static analysis and linting
ruff check .

# Verify Python bytecode compilation
python -m compileall -q app tests

# Check dependency graph consistency
pip check
```

### Building the Production Frontend
From the `frontend` directory:
```bash
npm run build
```
*Output: `✓ built in <1s` with 0 errors and complete asset chunking.*

---

## Directory Structure

```
SmartHire-AI/
├── backend/
│   ├── alembic/                      # Database migration versions & env
│   ├── app/
│   │   ├── admin/                    # Admin service, repository, schemas, router
│   │   ├── ai/                       # Gemini integration & heuristic synthesis engine
│   │   ├── api/                      # Health checks, access guards, router aggregation
│   │   ├── auth/                     # Authentication service, JWT, cookies, schemas
│   │   ├── candidate/                # Document parser, resume service, interview engine
│   │   ├── core/                     # Configuration, clock, rate limiting, security
│   │   ├── db/                       # Engine lifecycle, session factory, base models
│   │   ├── recruiter/                # Candidate directory, review workflows, schemas
│   │   ├── users/                    # User models, role definitions, bootstrap CLI
│   │   ├── cli.py                    # Operator management CLI tool
│   │   └── main.py                   # FastAPI application factory & lifespan
│   ├── docker/                       # PostgreSQL initialization SQL scripts
│   ├── tests/                        # Comprehensive 298-test automated suite
│   ├── Dockerfile                    # Production backend container build
│   ├── docker-compose.yml            # Multi-container orchestration (DB, API, Migrate)
│   ├── pyproject.toml                # Tooling configurations (Ruff, Pytest, Coverage)
│   ├── requirements.txt              # Production runtime dependencies
│   └── requirements-dev.txt          # Development, testing, and linting dependencies
├── frontend/
│   ├── public/                       # Favicon and static public assets
│   ├── src/
│   │   ├── components/               # UI components, Layout, Navigation, Badges, Modals
│   │   ├── context/                  # AuthContext (JWT management, profile caching)
│   │   ├── lib/                      # Axios API client & status code translation
│   │   ├── pages/                    # Landing, Workspace, Auth, Dashboard, Resume,
│   │   │                             # Interview Studio, Report, History, Analytics,
│   │   │                             # Recruiter & Admin Portals
│   │   ├── App.jsx                   # Route hierarchy and role guard definitions
│   │   ├── index.css                 # Tailwind directives & @media print styles
│   │   └── main.jsx                  # React application entrypoint
│   ├── index.html                    # Application HTML template
│   ├── package.json                  # Frontend dependencies and npm scripts
│   ├── tailwind.config.js            # Tailwind typography, colors, and layout rules
│   └── vite.config.js                # Vite build and proxy configuration
├── uploads/                          # Local document storage directory (gitignored)
└── readme.md                         # Project documentation
```

---

## Contributing & Development Workflow

1. Fork the repository and create a feature branch (`git checkout -b feature/milestone-3-proctoring`).
2. Make your modifications adhering to PEP 8 / Ruff formatting standards and clean component modularity.
3. Ensure all backend tests pass (`pytest tests/`) and frontend compiles without warnings (`npm run build`).
4. Commit your changes with clear, descriptive commit messages.
5. Submit a Pull Request targeting the primary development branch.

---

## License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

---

*SmartHire AI — Engineering the Future of Technical Hiring Intelligence.*
