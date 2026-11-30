# SmartHire AI

SmartHire AI is an AI-powered mock interview and candidate assessment platform that helps candidates practise interviews tailored to their skills, projects, and target roles, then review feedback on their performance.

## Features

- **User authentication and role-based workspaces** for candidates, recruiters, and .
- **Resume upload and analysis** to identify skills, projects, and experience that can inform interview practice.
- **Personalized mock interviews** with configurable role, interview track, difficulty, and question count.
- **Answer review and evaluation** with an assessment summary, competency feedback, strengths, improvement areas, and preparation recommendations.
- **Interview history and performance views** to revisit completed practice sessions.

## Milestones

### Milestone 1 — Authentication and Platform Foundation
Implemented the foundational application structure, account authentication, role-specific access, backend APIs, and database integration. This milestone established the Candidate, Recruiter, and Admin workspaces and the platform's core data persistence.

### Milestone 2 — Candidate Interview and Assessment Workflow
Implemented the candidate-facing workflow for resume upload and analysis, personalized interview generation, saving interview responses, submission, evaluation, and viewing assessment feedback and interview history.

## Candidate Workflow

1. Upload a resume and review the extracted skills and profile analysis.
2. Select a target role, interview track, difficulty, and number of questions.
3. Start the mock interview and save responses as you progress.
4. Review your responses before submitting.
5. View your assessment report and recommendations after evaluation.

## Screenshots

### Resume Upload
Upload a resume to begin personalization.

![Resume upload](screenshots/resume-upload-empty.png)

### Resume Analysis
Review the resume's extracted skills and profile analysis, then proceed to interview practice.

![Resume analysis](screenshots/resume-analysis.png)

### Interview Setup
Choose the target job role, interview type, difficulty, and number of questions.

![Interview setup](screenshots/interview-setup.png)

### Mock Interview
Answer questions, track progress, and save responses during the session.

![Mock interview](screenshots/interview-session.png)

### Assessment Report
Review the completed assessment and personalized feedback.

![Assessment report](screenshots/assessment-report.png)

## Tech Stack

- **Frontend:** React, Vite
- **Backend:** FastAPI, Python
- **Database:** PostgreSQL
- **Database migrations:** Alembic
- **Authentication:** JWT-based authentication
- **AI-powered question generation and evaluation:** Integrated AI service

## Requirements

- Git
- Docker Desktop
- Node.js and npm

## Run Locally

### 1. Clone the repository

```bash
git clone <repository-url>
cd AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation
```

### 2. Start the backend and database

```bash
cd backend
docker compose up -d db api
```

Check that the backend is running:

```bash
curl -s http://127.0.0.1:8000/api/v1/health
```

### 3. Start the frontend

Open a **new terminal** at the repository root:

```bash
cd frontend
npm install
npm run dev
```

Open the application at **http://localhost:5173**.

## Stop the Application

From the `backend` directory:

```bash
docker compose down
```

## Repository Structure

```text
.
├── backend/       # FastAPI backend and Docker configuration
├── frontend/      # React frontend
└── README.md
```

## Notes

- Start Docker Desktop before running the backend containers.
- The frontend and backend run separately; keep both running while using the application.
- Configuration secrets should be kept out of version control.
