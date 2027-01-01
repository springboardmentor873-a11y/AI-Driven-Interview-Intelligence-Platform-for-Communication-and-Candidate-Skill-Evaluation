---
description: Persistent SmartHire AI development, testing, and AWS EC2 deployment workflow rules
---

# SmartHire AI — Persistent Engineering & Deployment Rules

## 1. Codebase & Architecture Discipline
1. **Understand before editing:** Always inspect the existing Django (`backend/`), React (`frontend/`), Docker (`docker-compose.yml`), and GitHub Actions (`.github/workflows/`) files before modifying code.
2. **Minimal, necessary changes:** Make only the changes required for the task. Do not refactor unrelated modules or add speculative features.
3. **Zero invention:** Never invent project files, API endpoints, environment variables, model fields, or test results. Verify exact names in the codebase first.

## 2. Mandatory Pre-Commit Validation
Before committing any change, run the project's actual test and build checks and fix every failure:
- **Backend Django checks & tests (must run from `backend/` so test discovery finds all apps):**
  - `Push-Location backend; ..\venv\Scripts\python.exe manage.py check --settings=config.test_settings; Pop-Location`
  - `Push-Location backend; ..\venv\Scripts\python.exe manage.py test --settings=config.test_settings; Pop-Location`
- **Frontend unit tests & production build:**
  - `npm --prefix frontend test -- --run`
  - `npm --prefix frontend run build`

## 3. Git & Production Deployment Rules
- **Remote safety:** **NEVER push to `origin`** (mentor repository).
- **Approved target:** Push **only** to `myfork` (`https://github.com/SIVADP18/SmartHire-AI.git`), branch `SivaDP`:
  ```powershell
  git push myfork SivaDP
  ```
- **Preserve production state:**
  - Never delete, overwrite, or expose `.env.prod` on EC2.
  - Never run `docker compose down` or delete Docker/PostgreSQL volumes.
  - Never run `git reset --hard` on local or EC2 repositories.
  - Never recreate the EC2 instance or create paid AWS resources.
  - Ask the user for explicit approval before any destructive or production database operation.

## 4. Post-Push Monitoring & Production Verification
After pushing to `myfork/SivaDP`:
1. **Monitor GitHub Actions** using GitHub CLI (`$gh = "$env:ProgramFiles\GitHub CLI\gh.exe"`):
   - List runs: `& $gh run list --repo SIVADP18/SmartHire-AI --branch SivaDP --limit 3`
   - Watch run: `& $gh run watch <RUN_ID> --repo SIVADP18/SmartHire-AI --exit-status`
   - On failure: inspect `& $gh run view <RUN_ID> --repo SIVADP18/SmartHire-AI --log-failed` and fix the root cause.
2. **Verify live production health:**
   - Check `https://sivadp-smarthire-api.duckdns.org/health/` → must return `HTTP 200` and `{"status": "ok", "database": "ok"}`.
3. **Report accurately:**
   - Always report the exact commit hash, GitHub Actions run ID/status, and live endpoint verification result.
   - Never claim success without running and observing the verification checks.
