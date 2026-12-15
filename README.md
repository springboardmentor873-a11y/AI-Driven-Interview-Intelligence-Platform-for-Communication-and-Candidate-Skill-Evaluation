# SmartHire AI

AI-powered mock interview and candidate assessment platform (spec: *SmartHire AI*, 14-page PDF).

**Status: Backend (FastAPI + Alembic `0001`-`0003`) and Frontend (React + Vite + Tailwind) implemented and running locally. See [docs/wireframes.md](docs/wireframes.md), [docs/diagrams.md](docs/diagrams.md), and `PROGRESS.md`.**

## Quick start (local, no Docker)
```bash
# Terminal 1 (Backend)
cd backend
python -m venv .venv && .\.venv\Scripts\activate
pip install -r requirements-dev.txt
cp ../.env.example .env          # set SECRET_KEY
alembic upgrade head              # SQLite by default; or PostgreSQL via DATABASE_URL
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 (Frontend)
cd frontend
npm install
npm run dev                       # http://127.0.0.1:5173/
```
## Docker (Postgres + API, optional Ollama)
```bash
cp .env.example .env   # set SECRET_KEY and POSTGRES_PASSWORD
docker compose up --build                 # api + postgres + redis
docker compose --profile ai up --build    # + Ollama; then: docker compose exec ollama ollama pull qwen2.5:1.5b
```
> Docker files are written but **not executed in the authoring environment** (no Docker daemon) - see TESTING.md.

## AI providers (free / open-source, no paid API required)
| Capability | Provider | If unavailable |
|---|---|---|
| Question generation, follow-ups, LLM judging, summaries | Ollama (Qwen 2.5) via `LLM_PROVIDER` | template question bank (labelled `source: template`), measurable metrics only, report states which parameters were not measured |
| Transcription | Faster-Whisper (`requirements-ai.txt`) | HTTP 503 -> client uses text input / browser speech recognition |
| Grammar | LanguageTool (optional) | grammar parameter left unmeasured |

Facial/eye signals are accepted only with explicit consent, are described as *behavioural indicators, not measures of emotion, competence or confidence*, and are excluded from scoring when consent is withheld.

## Roles
Candidate (self-register) | Recruiter and Admin (created by an admin). Recruiters see only sessions a candidate explicitly shared.
