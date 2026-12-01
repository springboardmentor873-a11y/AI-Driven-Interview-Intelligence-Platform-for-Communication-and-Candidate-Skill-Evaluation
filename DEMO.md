# Milestone 1 demo (about 5 minutes)

## Setup
Backend: `cd backend`, activate venv, `uvicorn app.main:app --reload`
Frontend: `cd frontend`, `npm run dev`  ->  http://localhost:5173

## Script
1. **Register** at /register as a *candidate* (e.g. Priya). Show the role-based dashboard.
2. **Resumes** -> upload a PDF -> it becomes *Primary*. Upload a second one -> *Make primary* switches it. Try a .txt file -> error message. Download and delete one.
3. **Profile** -> change name, change password.
4. Open a private window, register as a *recruiter* -> **Candidates** -> *View resumes* -> *Download*. Show the Resumes link is absent for recruiters.
5. Log in as admin (`admin@smarthire.ai` / password from `.env`) -> **Users** -> *Disable* the candidate -> the candidate can no longer log in.
6. Open http://localhost:8000/docs -> show the endpoints and the lock icon (JWT).
7. Show the database: tables were created from `models.py` (open `smarthire.db` in the SQLite extension, or `psql` if on Postgres). Point out the already-finalized interview / assessment tables.
8. Terminal: `cd backend && pytest -q` -> 17 passed.
9. Optional: `python scripts/demo_api.py` prints the whole flow, including the failure cases.

## Talking points
- Stack matches the spec: React + Tailwind + Axios, FastAPI, PostgreSQL (SQLite for dev), JWT + OAuth2, Docker.
- Security: bcrypt, typed JWTs, auto refresh, RBAC, upload validation, ownership checks.
- Schema for all 10 modules is already in place; later milestones only add APIs and UI.

## Not in Milestone 1 (by plan)
AI skill extraction (M2), interview generation (M2), speech / emotion / eye tracking (M3), analytics and reports (M4), cloud deployment (M4).
Google login needs your own Google credentials in `.env` (see `.env.example`); without them the button is hidden.

---

# Milestone 2 demo (about 7 minutes)

Use Chrome or Edge (camera + microphone). Backend and frontend running as before. Use a **text-based** PDF resume (not a scan).

1. **Resume analysis**: log in as a candidate -> My resumes -> upload a PDF -> **Analyse skills**. Show skills by category, experience level, education with CGPA, projects, summary and the suggested interview domain.
2. **Templates**: in a private window log in as a recruiter -> Templates -> create "Backend screening" (HR, easy, 4 questions).
3. **Interview generation**: candidate -> Interviews -> New interview. Generate a *technical / medium* interview and point out the first question is about a project from the resume and the rest follow the resume skills. Generate again with *aptitude*, a different *domain*, or the recruiter's template to show the difference.
4. **Interview room**: Enable camera and microphone (speak: the mic bar moves) -> Start interview. Show the REC indicator, per-question countdown, Next question, and that the timer auto-advances at 0:00 -> Finish interview (upload progress).
5. **Review**: Load video recording and audio recording and play them. Per-question answer times are listed.
6. **Recruiter view**: recruiter -> Sessions -> open the candidate's session -> play the recording. A second candidate account cannot open it (404).
7. **Swagger** at /docs: POST /api/interviews, POST /api/interviews/{id}/recordings, POST /api/resumes/{id}/analyze.
8. **Database**: tables `interview_sessions`, `questions`, `answers` now hold data, and `resumes.parsed_data` holds the extracted JSON.
9. **Tests**: `cd backend && pytest -q` -> 32 passed.
10. **Optional**: set `OPENAI_API_KEY` in `backend/.env`, restart, re-run Analyse; the panel footer changes to "Analysed by OpenAI".

Talking points: works offline with the rule-based engine and upgrades to OpenAI with one key; precise skill matching; every recording is validated (file signature, size) and only the owner, recruiters and admins can open it.

Not in Milestone 2 (by plan): speech-to-text, filler words, emotion and eye tracking, scoring, feedback (Milestone 3); dashboards, reports, email notifications, cloud deployment (Milestone 4). Interrupted interviews (tab closed mid-session) can't be resumed; they can be ended from the session page.
