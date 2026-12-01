# SmartHire AI — Combined Milestones 1 and 2

This package uses the Milestone 2 project as the integrated codebase. It includes the Milestone 1 authentication, roles, resume management and database foundation, plus Milestone 2 resume analysis, interview templates, question generation, interview sessions, recording and review modules.

## Important setup notes

- Local `.env` files and local SQLite databases are intentionally not included. Copy settings from `backend/.env.example` to `backend/.env`, and from `frontend/.env.example` to `frontend/.env` if needed.
- Do not commit `.env`, uploaded resumes/recordings, virtual environments, `node_modules`, or local database files.
- Back up your existing `backend/smarthire.db` before running the updated application. The project creates tables at startup; this package does not include a database migration system.
- Optional OpenAI integration is configured through `OPENAI_API_KEY`; the built-in engine is used when it is empty.

## Validation status

The ZIP structures and source changes were inspected and compared. The Milestone 2 archive includes the Milestone 1 source files and extends the app routes, resume analysis, schemas, frontend pages, and tests. Runtime tests and frontend build were not rerun in this packaging environment because Python dependencies are not installed here and outbound package installation is unavailable. Run `pip install -r requirements-dev.txt`, `pytest -q`, `npm ci`, and `npm run build` locally before pushing.
