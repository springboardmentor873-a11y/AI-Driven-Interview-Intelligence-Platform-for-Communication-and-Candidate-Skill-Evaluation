# SmartHire AI

### AI-Powered Interview Intelligence & Candidate Skill Evaluation Platform

\<p align="center">
&#x20; An intelligent interview preparation and candidate assessment platform designed to help candidates practise interviews, evaluate their skills, and improve their interview readiness through AI.
\</p>

\<p align="center">
&#x20; \<img src="[https://img.shields.io/badge/Project-SmartHire%20AI-6366F1?style=for-the-badge](https://img.shields.io/badge/Project-SmartHire%20AI-6366F1?style=for-the-badge)" />
&#x20; \<img src="[https://img.shields.io/badge/Frontend-React-61DAFB?style=for-the-badge&logo=react&logoColor=black](https://img.shields.io/badge/Frontend-React-61DAFB?style=for-the-badge\&logo=react\&logoColor=black)" />
&#x20; \<img src="[https://img.shields.io/badge/Backend-FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white](https://img.shields.io/badge/Backend-FastAPI-009688?style=for-the-badge\&logo=fastapi\&logoColor=white)" />
&#x20; \<img src="[https://img.shields.io/badge/Database-PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white](https://img.shields.io/badge/Database-PostgreSQL-4169E1?style=for-the-badge\&logo=postgresql\&logoColor=white)" />
&#x20; \<img src="[https://img.shields.io/badge/AI-Groq-FF6B35?style=for-the-badge](https://img.shields.io/badge/AI-Groq-FF6B35?style=for-the-badge)" />
\</p>

---

## 📌 Overview

SmartHire AI is an AI-driven interview intelligence platform that helps candidates prepare for job interviews through resume analysis, personalized interview question generation, interactive interview sessions, and AI-powered performance evaluation.

The platform combines resume intelligence, speech analysis, interview assessment, and performance analytics to provide candidates with a structured interview preparation experience.

It provides role-based access for candidates, recruiters, and administrators.

## ✨ Key Features

### 📄 1. AI Resume Analysis

- Upload resumes in PDF and DOCX formats.
- Extract resume text automatically.
- Identify technical and professional skills.
- Extract education and experience information.
- Identify technologies mentioned in resumes.
- Generate structured resume analysis.

### 🧠 2. AI-Powered Interview Generation

- Generate interview questions using AI.
- Support multiple interview categories:
  - Technical
  - HR
  - Behavioral
  - Aptitude
- Choose interview difficulty:
  - Beginner
  - Intermediate
  - Advanced
- Support domain-specific interview preparation.
- Generate questions using resume information when available.

### 🎯 3. Interactive Interview Sessions

- Dedicated interview room.
- Dynamically generated interview questions.
- Submit answers question by question.
- Webcam and microphone integration.
- Record interview sessions.
- Store interview session information and submitted answers.
- View previous interview sessions.

### 🎙️ 4. Speech and Communication Analysis

- Speech-to-text transcription using AI.
- Filler-word detection.
- Analyze recorded interview responses.
- Use speech evidence as part of interview assessment.

### 👁️ 5. Behavioral and Visual Analysis

- Facial landmark detection.
- Eye-contact tracking.
- Emotion recognition integration.

### 📊 6. AI-Based Interview Evaluation

- Evaluate interview responses.
- Calculate overall interview performance.
- Provide score breakdowns:

| Evaluation Category |   Weight |
| ------------------- | -------: |
| Communication       |      30% |
| Confidence          |      25% |
| Technical Relevance |      30% |
| Professionalism     |      15% |
| **Total**           | **100%** |

- Generate AI-based feedback.
- Identify strengths and weaknesses.
- Provide improvement suggestions and practice recommendations.

### 📈 7. Performance Analytics

- Candidate performance dashboard.
- Interview score history.
- Performance score breakdown.
- Interview performance summaries.
- Track evaluated interview results.

### 📑 8. Interview Reports

- Downloadable interview performance reports in PDF format.
- Interview details and evaluation results.
- AI-generated feedback and improvement suggestions.

### 🔐 9. Authentication and Role-Based Access

- User registration and login.
- Email OTP verification.
- JWT-based authentication.
- Google OAuth integration.
- Password recovery and reset.
- Protected API endpoints.
- Role-based access control for candidates, recruiters, and administrators.

### 🛡️ 10. Administration

- User management.
- Activate and deactivate user accounts.
- Monitor platform activity.
- View platform analytics.
- Manage platform configuration settings.
- Configure supported resume upload settings.

---

## 🛠️ Technology Stack

| Layer             | Technologies                            |
| ----------------- | --------------------------------------- |
| Frontend          | React, TypeScript, Vite                 |
| Styling           | Tailwind CSS                            |
| Backend           | Python, FastAPI                         |
| Database          | PostgreSQL                              |
| ORM               | SQLAlchemy                              |
| AI Integration    | Groq API, Google Gemini integration     |
| Speech Processing | Groq Whisper                            |
| Computer Vision   | OpenCV, MediaPipe, DeepFace integration |
| Authentication    | JWT, Email OTP, Google OAuth            |
| Resume Processing | PDF and DOCX parsing                    |
| Reports           | ReportLab                               |
| Version Control   | Git and GitHub                          |

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    A[Users] --> B[React Frontend]
    B --> C[FastAPI Backend]

    C --> D[Authentication and RBAC]
    C --> E[Resume Processing]

    E --> F[AI Resume Analysis]
    F --> G[AI Interview Generation]

    G --> H[Interview Sessions]
    H --> I[Speech and Behavioral Analysis]

    I --> J[AI Scoring and Evaluation]

    J --> K[Performance Analytics]
    J --> L[PDF Reports]

    C --> M[PostgreSQL Database]
```

---

## 📂 Project Structure

```text
SmartHire-AI/
│
├── backend/
│   │
│   ├── app/
│   │   ├── core/
│   │   ├── db/
│   │   ├── models/
│   │   ├── routes/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── main.py
│   │
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   │
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   ├── pages/
│   │   ├── services/
│   │   └── main.tsx
│   │
│   ├── package.json
│   └── .env.example
│
└── README.md
```

---

## ⚙️ Installation and Setup

### Prerequisites

- Python 3.12
- Node.js and npm
- PostgreSQL
- Git
- Required AI API credentials

### 1. Clone the Repository

```bash
git clone https://github.com/springboardmentor873-a11y/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation.git

cd AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation
```

### 2. Backend Setup

```bash
cd backend

python -m venv .venv
```

Activate the virtual environment.

**Windows PowerShell:**

```powershell
.venv\Scripts\Activate.ps1
```

**Git Bash:**

```bash
source .venv/Scripts/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure backend environment variables using `backend/.env.example`.

### 3. Frontend Setup

Open another terminal:

```bash
cd frontend

npm install
```

Configure frontend environment variables using `frontend/.env.example`.

### 4. Database Configuration

- Install and configure PostgreSQL.
- Create the required project database.
- Configure the database connection in the backend environment file.
- Ensure the database is available before starting the backend.

### 5. Run the Backend

From the `backend` directory:

```bash
python -m uvicorn app.main:app --reload
```

Backend URL:

```text
http://127.0.0.1:8000
```

### 6. Run the Frontend

From the `frontend` directory:

```bash
npm run dev
```

Open the local frontend URL displayed by Vite.

### 7. API Documentation

FastAPI provides interactive API documentation at:

```text
http://127.0.0.1:8000/docs
```

---

## 🗺️ Development Roadmap

SmartHire AI has been developed according to four project milestones.

| Milestone | Scope                                                                      | Status      |
| --------- | -------------------------------------------------------------------------- | ----------- |
| M1        | Project foundation, authentication, database, and resume management        | ✅ Completed |
| M2        | Resume analysis, AI interview generation, and interview session management | ✅ Completed |
| M3        | Speech processing, behavioral analysis, eye tracking, and scoring          | ✅ Completed |
| M4        | Analytics, reporting, testing preparation, and deployment preparation      | ✅ Completed |

### 🧪 Live Testing and Deployment

**Development milestone implementation is complete. The project is now moving into its live testing, final verification, and deployment phase.**

The following activities require further work or verification:

- Emotion recognition verification on the college lab system.
- Final verification of performance visualizations.
- Implementation and testing of notifications and email alerts.
- End-to-end live testing and validation.
- Cloud deployment and production testing.

**Note:** Milestone completion represents the development progress. It does not mean that every feature has passed final live testing or that cloud deployment has already been completed.

---

## 🔒 Security and Configuration

- Never commit API keys, database passwords, JWT secrets, or private environment files.
- Use `.env` files for local configuration.
- Keep uploaded resumes and personal information protected.
- Configure production credentials separately from development credentials.
- Use secure environment variables when deploying the application.
- Never expose sensitive credentials in public repositories.

---

## 🚀 Deployment

The planned cloud deployment architecture is:

| Component | Hosting Platform        |
| --------- | ----------------------- |
| Frontend  | Vercel                  |
| Backend   | Render                  |
| Database  | Cloud-hosted PostgreSQL |

Deployment and production configuration will be completed as part of the live testing and release process.

---

## 🎯 Project Objective

The objective of SmartHire AI is to develop an intelligent interview assessment ecosystem that combines resume intelligence, AI-generated interviews, speech analysis, behavioral indicators, performance scoring, and personalized improvement feedback.

---

## 👨‍💻 Development

SmartHire AI is an evolving project. Its features are implemented and verified incrementally according to the defined project milestones.

Built with Python, React, PostgreSQL, and AI technologies.

---

\<p align="center">   \<strong>SmartHire AI — Prepare Smarter. Perform Better.\</strong> \</p>
