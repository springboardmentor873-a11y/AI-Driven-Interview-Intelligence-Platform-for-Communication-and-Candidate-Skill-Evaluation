# SmartHire AI

### AI-Driven Interview Intelligence Platform for Communication and Candidate Skill Evaluation

<p align="center">
  An intelligent platform that combines AI-powered resume analysis, personalized interview generation, candidate answer evaluation, and interview performance insights.
</p>

<p align="center">
  <b>Developed as an Internship Project at Infosys</b>
</p>

---

## Overview

**SmartHire AI** is an AI-powered interview preparation and candidate evaluation platform designed to make interview practice more structured, personalized, and informative.

The platform uses Artificial Intelligence to analyze candidate resumes, extract relevant skills, generate personalized interview questions, evaluate submitted answers, and provide performance-based feedback.

It also includes audio and video recording analysis to provide additional communication-related indicators and helps candidates understand their strengths and areas that need improvement.

SmartHire AI provides separate role-based experiences for Candidates, Recruiters, and Administrators.

**Project Status:** Under Development – Integration, Testing and Deployment Activities

---

## 🌐 Live Demo

**SmartHire AI – AI-Powered Interview Intelligence Platform**

- **Live Frontend:** https://smarthire-ai-frontend-orcin.vercel.app/
- **Backend API:** https://smart-hire-ai-backend-wsof.onrender.com
- **API Documentation (Swagger):** https://smart-hire-ai-backend-wsof.onrender.com/docs

The frontend is hosted on Vercel, and the backend API is hosted on Render.



## Key Features

### 1. User Authentication and Role Management
- User registration and login.
- JWT-based authentication.
- Secure password hashing.
- Role-based access control.
- Separate dashboards for Candidates, Recruiters, and Administrators.

### 2. AI-Powered Resume Analysis
- Resume upload in PDF format.
- Resume text extraction.
- AI-based skill extraction.
- Identification and categorization of candidate skills.
- Resume-based information for personalized interview preparation.

### 3. AI Interview Question Generation
- AI-powered interview question generation.
- Technical, behavioral, and mixed interview types.
- Easy, medium, and hard difficulty levels.
- Configurable question count from 1 to 20.
- AI-generated questions based on interview configuration.

### 4. Interview Session Management
- Creation and management of interview sessions.
- Question-by-question interview interface.
- Typed answer submission.
- Spoken transcript support where available.
- Answer storage and session status management.
- Interview history.

### 5. AI-Based Answer Evaluation
- AI-powered candidate answer evaluation.
- Overall performance scoring.
- Category-wise evaluation.
- Question-level feedback.
- Identification of strengths and improvement areas.
- Personalized AI-generated recommendations.

### 6. Audio and Video Analysis
- Interview recording upload.
- Audio processing using FFmpeg.
- Speech duration and silence analysis.
- Pause count and pause duration analysis.
- Filler-word indicators where transcript data is available.
- Video frame processing using OpenCV and MediaPipe.
- Face visibility and approximate face-position stability indicators.

*Note: Audio and video indicators are supportive observations. They do not independently establish confidence, personality, emotion, or definitive eye contact.*

### 7. Recruiter Module
- Recruiter dashboard.
- Access to available candidate interview information.
- Review of candidate interview sessions and performance reports.

### 8. Admin Module
- Admin dashboard.
- User management.
- Recruiter management.
- Platform activity monitoring.
- Platform analytics.

### 9. Performance Reports
- Overall interview performance summary.
- Category-wise scores.
- Strengths and improvement areas.
- AI recommendations.
- Downloadable interview reports in PDF format.

---

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React.js, TypeScript |
| Styling | Tailwind CSS |
| Build Tool | Vite |
| Backend | Python, FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| AI Integration | Google Gemini API, Groq API |
| Authentication | JWT |
| Password Security | Bcrypt |
| Resume Processing | PDF text extraction |
| Audio Processing | FFmpeg |
| Video Processing | OpenCV, MediaPipe |
| Data Visualization | Recharts |
| PDF Reports | jsPDF, jsPDF-AutoTable |
| API Documentation | Swagger UI |
| Version Control | Git, GitHub |
| Frontend Hosting Target | Vercel |
| Backend Hosting Target | Render |

---

## System Architecture

SmartHire AI follows a frontend-backend architecture in which the frontend communicates with the backend through REST APIs.

```text
                    SmartHire AI
                          |
              React + TypeScript Frontend
                          |
                     REST APIs
                          |
                  FastAPI Backend
                          |
          +---------------+---------------+
          |               |               |
      PostgreSQL       AI Services     Media Processing
          |               |               |
      SQLAlchemy      Gemini / Groq    FFmpeg
                                      OpenCV
                                      MediaPipe
                          |
                  Structured Results
                          |
             Dashboards and PDF Reports
```

### Architecture Components

- **Frontend:** Handles user interaction, dashboards, interview sessions, and reports.
- **Backend:** Manages application logic, authentication, APIs, and AI integration.
- **Database:** Stores user information, resume data, interview sessions, answers, and evaluation-related records.
- **AI Services:** Support resume skill extraction, interview question generation, and answer evaluation.
- **Media Processing:** Processes supported interview recordings and extracts measurable audio and visual indicators.

---

## Project Development Milestones

The project is organized into six major development milestones.

| Milestone | Development Focus | Status |
|---|---|---|
| 1 | Requirement Analysis and Project Planning | Completed |
| 2 | Frontend Development and UI Implementation | Implemented |
| 3 | Backend Development and Database Integration | Implemented |
| 4 | AI Integration and Interview Intelligence | Implemented; integration testing ongoing |
| 5 | Interview Sessions and Audio-Video Analysis | Core workflows implemented; validation ongoing |
| 6 | Reports, Dashboards, Testing and Deployment | Ongoing |

### Milestone 1: Requirement Analysis and Project Planning
- Identified project requirements and objectives.
- Defined Candidate, Recruiter, and Admin roles.
- Planned application workflows.
- Selected frontend, backend, database, and AI technologies.
- Designed the overall system architecture.

### Milestone 2: Frontend Development
- Established the React and TypeScript application.
- Developed role-based dashboards.
- Implemented navigation and reusable UI components.
- Created resume upload and interview configuration interfaces.
- Developed the interview room and result pages.

### Milestone 3: Backend and Database Integration
- Developed backend services using FastAPI.
- Implemented REST APIs.
- Integrated PostgreSQL using SQLAlchemy.
- Implemented JWT authentication and role-based authorization.
- Added user and interview-session management.
- Configured API documentation through Swagger UI.

### Milestone 4: AI Integration
- Integrated AI-assisted resume skill extraction.
- Implemented personalized interview question generation.
- Added technical, behavioral, and mixed question types.
- Integrated configurable interview difficulty.
- Developed AI-based candidate answer evaluation.
- Added structured feedback and improvement recommendations.

### Milestone 5: Interview and Communication Analysis
- Implemented interview session creation and management.
- Added answer submission and transcript support.
- Implemented interview recording upload.
- Integrated FFmpeg for audio processing.
- Integrated OpenCV and MediaPipe for basic video analysis.
- Added communication-related indicators and recording analysis results.

### Milestone 6: Reports, Testing and Deployment
- Developed interview result dashboards.
- Added question-wise and category-wise evaluation.
- Implemented PDF report generation.
- Developed recruiter and administrator dashboard workflows.
- Performed API and frontend development checks.
- Prepared frontend and backend deployment configurations.
- Continued end-to-end integration and validation.

---

## Project Structure

```text
SmartHire-AI/
│
├── backend/
│   ├── app/
│   │   ├── models/
│   │   ├── routes/
│   │   ├── services/
│   │   ├── assets/
│   │   ├── main.py
│   │   ├── schemas.py
│   │   └── database.py
│   │
│   ├── storage/
│   │   └── interview_recordings/
│   │
│   ├── requirements.txt
│   └── .env
│
├── frontend/
│   ├── src/
│   │   ├── api/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── assets/
│   │   └── ...
│   │
│   ├── public/
│   ├── package.json
│   └── vite.config.ts
│
├── README.md
└── .gitignore
```

*The structure above is a high-level representation. Individual files and folders may vary across project versions.*

---

## Installation and Setup

### Prerequisites

Install the following tools:

- Python
- Node.js and npm
- PostgreSQL
- Git
- FFmpeg (required for supported audio/video processing)

### 1. Clone the Repository

```bash
git clone https://github.com/rinku-15/SmartHire-AI.git

cd SmartHire-AI
```

### 2. Backend Setup

Open the backend directory:

```bash
cd backend
```

Create a virtual environment:

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure the backend environment variables in the `.env` file.

Start the backend server using the configured FastAPI entry point:

```bash
uvicorn app.main:app --reload
```

Backend URL:

```text
http://127.0.0.1:8000
```

Health Check:

```text
http://127.0.0.1:8000/health
```

### 3. Frontend Setup

Open another terminal and navigate to the frontend directory:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Start the development server:

```bash
npm run dev
```

Frontend URL:

```text
http://localhost:5173
```

Build the frontend for production:

```bash
npm run build
```

---

## Environment Configuration

Create a `.env` file inside the backend directory.

Example configuration:

```env
DATABASE_URL=your_postgresql_database_url

SECRET_KEY=your_secure_secret_key

GEMINI_API_KEY=your_gemini_api_key

GROQ_API_KEY=your_groq_api_key
```

**Important Security Guidelines:**
- Never commit `.env` files to GitHub.
- Never expose API keys or database passwords.
- Use secure environment variables in production.
- Configure the frontend API URL according to the deployment environment.
- Use HTTPS for production communication.

*Variable names must match the actual backend configuration.*

---

## API Documentation

SmartHire AI uses FastAPI to develop RESTful APIs.

After starting the backend server, access the interactive Swagger documentation:

**Swagger UI**

http://127.0.0.1:8000/docs

The backend API modules cover:

- Authentication
- Resume Management
- Resume AI
- Interview AI
- Interview Sessions
- User Management
- Recruiter Workflows
- Admin Dashboard and Analytics

Swagger UI can be used to inspect available endpoints, request schemas, and API responses.

---

## AI Evaluation Workflow

The AI evaluation process follows these general steps:

1. Candidate completes an interview session.
2. Candidate answers are stored against the interview questions.
3. The backend retrieves the session information.
4. Available answer data is processed by the AI evaluation service.
5. The AI generates structured evaluation feedback.
6. Results are saved and presented on the interview result page.

### Evaluation Output

- Overall performance score.
- Category-wise evaluation.
- Question-wise feedback.
- Candidate strengths.
- Areas requiring improvement.
- Personalized recommendations.

AI evaluation results should be treated as supportive feedback and reviewed in context.

---

## Testing and Validation

The following areas are included in the development testing process:

| Testing Area | Validation Focus |
|---|---|
| Authentication | Registration, login, JWT and role access |
| Resume | PDF upload and skill extraction |
| Interview Generation | Question types and difficulty levels |
| Interview Sessions | Session creation and answer storage |
| AI Evaluation | Scores and feedback generation |
| Audio Analysis | Speech, silence and pause indicators |
| Video Analysis | Face visibility and position indicators |
| Reports | PDF report generation |
| Dashboards | Candidate, Recruiter and Admin workflows |
| Deployment | API connectivity, database and environment configuration |

Some AI and media-processing workflows require further end-to-end validation in the final deployment environment.

---

## Deployment

The project uses the following hosting targets:

| Component | Hosting Platform |
|---|---|
| Frontend | Vercel |
| Backend | Render |
| Database | PostgreSQL |

### Deployment Requirements

- Configure the production frontend API URL.
- Set backend environment variables.
- Configure PostgreSQL connectivity.
- Configure CORS for the deployed frontend origin.
- Ensure required FFmpeg and computer-vision dependencies are available.
- Verify authentication, AI APIs, recording uploads, and report generation after deployment.

*Add the final live application URLs after successful production verification.*

---

## Challenges and Solutions

| Challenge | Development Approach |
|---|---|
| AI response consistency | Structured prompts and response handling |
| Missing evaluation scores | Improved handling of unavailable score values |
| Interview answer tracking | Count available typed and spoken transcript responses |
| Audio/video dependencies | Configure processing libraries and runtime assets |
| Database integration | Use SQLAlchemy with PostgreSQL |
| Role-based access | Implement JWT authentication and role checks |
| Deployment configuration | Configure environment variables, API URLs and CORS |

---

## Future Scope

The following enhancements can improve SmartHire AI further:

- Advanced speech-to-text and transcription accuracy.
- Improved grammar and vocabulary analysis.
- More comprehensive communication assessment.
- Advanced facial emotion recognition with appropriate validation.
- Eye-contact tracking and attention-related indicators.
- More detailed candidate performance analytics.
- Multilingual interview support.
- Email notifications and interview reminders.
- Improved automated testing and production monitoring.
- Enhanced AI evaluation accuracy and consistency.

These are proposed enhancements and should not be considered completed features until implemented and validated.

---

## Author

**Rinku Balai**

B.E. Computer Science & Engineering  
M.B.M. University, Jodhpur

**Internship Organization:** Infosys

**GitHub:** [@rinku-15](https://github.com/rinku-15)

**Project Repository:** [SmartHire AI](https://github.com/rinku-15/SmartHire-AI)

---

<p align="center">

**SmartHire AI**

*Making Interview Preparation Smarter with Artificial Intelligence.*

</p>
