# SmartHire AI

SmartHire AI is a mock interview practice app built with React, Vite, Tailwind CSS, Django REST Framework, and PostgreSQL.

## Features

- Candidate, recruiter, and admin accounts with JWT login. Admins can create recruiter accounts.
- Private PDF resume upload and reading, with optional Gemini enrichment.
- HR, technical, behavioral, and aptitude questions from a question bank or Gemini. Each question has a server-checked two-minute timer.
- Editable browser speech-to-text, a typing option, and live word, filler, and pace counters.
- Interview reports with score explanations, feedback, and a practice plan. Candidates can delete an interview and its saved answers, recordings, and assessment from Practice history.

## Local setup

Use Python 3.12, Node.js 20.19+ on the 20.x line or Node.js 22.12+, npm, and PostgreSQL. In pgAdmin, create the login role `smarthire_user` with a password and create a database named `smarthire` owned by that role.

From the repository root, set up the backend in PowerShell.

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Fill in `backend/.env` with your local settings, then run these commands from `backend`.

```powershell
python manage.py migrate
python manage.py runserver
```

Run `python manage.py createsuperuser` from `backend` if you want an admin account. The API runs at `http://127.0.0.1:8000/api/`.

In a second PowerShell window, open `frontend` and run `npm ci`. Set the API URL in `frontend/.env.local`.

```dotenv
VITE_API_BASE_URL=http://127.0.0.1:8000/api
```

Run `npm run dev` and open `http://localhost:5173` in Chrome or Edge. Grant camera and microphone access on the interview permission screen.

### Environment variables

- `DJANGO_SECRET_KEY` is your private Django key. `DJANGO_DEBUG` and `DJANGO_ALLOWED_HOSTS` control the local Django environment.
- `DB_NAME`, `DB_USER`, and `DB_PASSWORD` match your PostgreSQL database and login. `DB_HOST` and `DB_PORT` default to `127.0.0.1` and `5432`.
- `FRONTEND_ORIGIN` is your browser app’s origin. It defaults to `http://localhost:5173`.
- `GEMINI_API_KEY` and `GEMINI_MODEL` enable optional Gemini assistance. Leave both empty for basic analysis and question-bank interviews.
- `VITE_API_BASE_URL` points the frontend to the API.

## How the scores work

1. Communication (30%) uses pace, filler rate, recognition confidence, answer length, and grammar where available.
2. Confidence indicator (25%) uses first-word delay, speaking continuity, and experimental camera signals when available.
3. Technical relevance (30%) combines keyword coverage and available Gemini rubric judgments. Unanswered questions earn zero here.
4. Professionalism (15%) uses time left, answer structure, a small language checklist, and the share of questions answered.
5. Missing signals are left out and the remaining weights are rescaled. The report shows the original and applied weights.
6. Python calculates the overall score to one decimal. Rating bands start at 90 for Excellent, 75 for Good, 60 for Average, and 40 for Needs improvement. Lower scores are Poor.

## Camera and microphone

Experimental camera analysis is opt-in and runs on the device. It estimates looking toward the camera and visible expression movements. The app sends only per-question numeric summaries with the answer. The camera video stays on the device.

Browser speech recognition may use the browser’s speech service. You can edit the transcript or type your answer. Where speech recognition is unsupported, the room offers optional voice recording.

## Main API endpoints

- Authentication and dashboard use `POST /api/auth/register/`, `POST /api/auth/token/`, and `GET /api/dashboard/`.
- Resumes use `GET` and `POST /api/resumes/`, plus `GET` and `DELETE /api/resumes/<id>/`.
- Interviews use `GET` and `POST /api/interviews/`, plus `GET` and `DELETE /api/interviews/<id>/`.
- The interview’s `/start/`, `/answers/`, and `/complete/` subpaths accept `POST`. The `/api/interviews/<id>/questions/<question_id>/` path accepts `POST` on its `start/` and `skip/` subpaths.
- Assessments use `POST /api/interviews/<id>/assess/` and `GET /api/interviews/<id>/assessment/`.

## Tests

Django’s test runner needs permission to create a separate PostgreSQL test database. In pgAdmin, run this as a database administrator for the local development role.

```sql
ALTER USER smarthire_user CREATEDB;
```

```powershell
# In backend with the virtual environment active
python manage.py check
python manage.py test

# In frontend
npm run build
npm run lint
node --test tests/assessment.test.js tests/faceMetrics.test.js
```

## Troubleshooting

- Database login fails. Check the role, database, and password in `backend/.env`, and confirm PostgreSQL is running.
- The browser cannot reach the API. Check `VITE_API_BASE_URL` and start Django. For a CORS error, match `FRONTEND_ORIGIN` to the URL in the browser address bar and restart Django.
- The microphone or camera is blocked. Open the browser’s site permissions, allow access, and retry.
- The interview uses Basic analysis or the question bank. Check the optional Gemini settings if you expected AI assistance.

## Security and fairness

- Keep environment files private. Candidates can access only their own interview data, and grading criteria stay on the server.
- Use scores for practice only. Camera estimates are experimental and play no role in hiring decisions.
