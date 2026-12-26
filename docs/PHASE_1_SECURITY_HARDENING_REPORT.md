# SmartHire AI — Phase 1: Production Security Hardening Report

**Date:** 2026-12-26  
**Scope:** Django production security settings, DRF rate limiting, JWT refresh token blacklisting & rotation, RBAC/IDOR verification, historical incomplete assessments investigation, and environment validation.

---

## 1. Issues Identified
1. **`manage.py check --deploy` flagged 6 issues:** `DEBUG=True`, `ALLOWED_HOSTS=[]`, and missing `SECURE_HSTS_SECONDS`, `SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, and `CSRF_COOKIE_SECURE`.
2. **No DRF API rate limiting:** `DEFAULT_THROTTLE_CLASSES` and `DEFAULT_THROTTLE_RATES` were unset.
3. **No server-side JWT logout invalidation:** `rest_framework_simplejwt.token_blacklist` was not installed, there was no `/api/auth/logout/` endpoint, and refresh tokens were not rotated/blacklisted.
4. **No production environment validation:** Missing `SECRET_KEY`, `ALLOWED_HOSTS`, or DB credentials in `DEBUG=False` were not caught at startup.
5. **Historical incomplete assessments:** 6 completed interviews in PostgreSQL (`id`: 1, 52, 59, 60, 61, 65) had `overall_score=NULL` due to missing `communication` and/or `confidence` inputs from pre-automation sessions.

---

## 2. Files Modified
- [backend/config/settings.py](file:///c:/Users/sivad/Documents/GitHub/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/backend/config/settings.py)
- [backend/config/test_settings.py](file:///c:/Users/sivad/Documents/GitHub/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/backend/config/test_settings.py)
- [backend/apps/accounts/views.py](file:///c:/Users/sivad/Documents/GitHub/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/backend/apps/accounts/views.py)
- [backend/apps/accounts/urls.py](file:///c:/Users/sivad/Documents/GitHub/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/backend/apps/accounts/urls.py)
- [backend/apps/interviews/views.py](file:///c:/Users/sivad/Documents/GitHub/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/backend/apps/interviews/views.py)
- [backend/apps/accounts/tests.py](file:///c:/Users/sivad/Documents/GitHub/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/backend/apps/accounts/tests.py)
- [backend/.env.example](file:///c:/Users/sivad/Documents/GitHub/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/backend/.env.example)
- [frontend/src/services/api.js](file:///c:/Users/sivad/Documents/GitHub/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/frontend/src/services/api.js) (1-line update to persist rotated `refresh` tokens)

---

## 3. Changes Implemented
- **Production Security Settings (`settings.py`):**
  - Added startup validation (`ImproperlyConfigured`) when `DEBUG=False` (excluding test runs) for `SECRET_KEY`, `ALLOWED_HOSTS`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD`.
  - Enabled `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS=31536000`, `SECURE_HSTS_INCLUDE_SUBDOMAINS`, `SECURE_HSTS_PRELOAD`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SESSION_COOKIE_HTTPONLY=True`, `SECURE_CONTENT_TYPE_NOSNIFF=True`, `X_FRAME_OPTIONS="DENY"`, and `SECURE_PROXY_SSL_HEADER` automatically when `DEBUG=False` (all overridable via env vars, and disabled in `DEBUG=True` and `test_settings.py` so local dev/tests work seamlessly).
  - Loaded `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS` from environment variables.
- **DRF Rate Limiting (`settings.py`, `accounts/views.py`, `interviews/views.py`):**
  - Configured `AnonRateThrottle` (`60/minute`), `UserRateThrottle` (`300/minute`), and `ScopedRateThrottle` (`login`: `15/minute`, `register`: `10/minute`, `sensitive`: `30/minute`).
  - Applied `throttle_scope` to login, OAuth, registration, admin user management, interview generation, transcription, and video analysis views.
- **JWT Blacklist & Logout (`settings.py`, `accounts/views.py`, `accounts/urls.py`, `api.js`):**
  - Added `rest_framework_simplejwt.token_blacklist` to `INSTALLED_APPS`.
  - Configured `SIMPLE_JWT` with `ACCESS_TOKEN_LIFETIME=30m`, `REFRESH_TOKEN_LIFETIME=7d`, `ROTATE_REFRESH_TOKENS=True`, and `BLACKLIST_AFTER_ROTATION=True`.
  - Added `POST /api/auth/logout/` (`LogoutView`) to validate and blacklist the submitted refresh token (handling missing, invalid, and expired tokens with `400`). *Note: Existing short-lived access tokens expire naturally; logout invalidates the refresh token immediately.*
  - Updated `refreshAccessToken()` in `frontend/src/services/api.js` to store rotated `data.refresh` tokens.
- **Historical Incomplete Assessments:**
  - Inspected all 6 records (`id` 1, 52, 59, 60, 61, 65). Each genuinely lacks `communication` and/or `confidence` metrics from before the automated pipeline; preserved untouched without fabricating scores.

---

## 4. Security Improvements
- Eliminated all 6 `manage.py check --deploy` warnings under production flags.
- Added brute-force and abuse protection via DRF throttling.
- Enabled server-side refresh token revocation on logout and refresh rotation.
- Verified IDOR protection and RBAC isolation across Candidate, Recruiter, and Admin roles via automated tests.

---

## 5. Database Migrations
- Applied `token_blacklist` migrations (`0001` through `0013`) to PostgreSQL via `python manage.py migrate token_blacklist`.

---

## 6. Tests Executed & 7. Test Results
- **Backend Test Suite (`..\venv\Scripts\python.exe manage.py test --settings=config.test_settings`):**
  - **93 tests** ran in `8.096s` — **`OK (skipped=1)`** (including 5 new `Phase1SecurityHardeningTests`: JWT logout blacklist, refresh rotation blacklist, login 429 rate limiting, IDOR/RBAC isolation, and production security flag defaults).
- **Django Deploy Check (`DEBUG=False`, `ALLOWED_HOSTS=smarthire.example.com`, `manage.py check --deploy --settings=config.settings`):**
  - **`System check identified no issues (0 silenced).`**
- **Frontend Tests (`npm test -- --run`):**
  - **3 test files, 29 tests passed** in `24.84s`.
- **Frontend Production Build (`npm run build`):**
  - **Passed** (`vite build` in `2.80s`).

---

## 8. Remaining Security Concerns (Outside Phase 1 Scope)
- Local disk media storage (`USE_S3_STORAGE=False`) and localhost SMTP (`EMAIL_HOST=localhost`) until production cloud credentials are configured.
- Containerization (`Dockerfile`, `docker-compose.yml`), `gunicorn`/`whitenoise`, `/health/` endpoint, and CI/CD (planned for Phase 2 / Deployment).
- Existing short-lived JWT access tokens (30 min) remain valid until expiry after logout; only refresh tokens are blacklisted server-side.

---

## 9. Environment Variables Required (Production)
See [backend/.env.example](file:///c:/Users/sivad/Documents/GitHub/AI-Driven-Interview-Intelligence-Platform-for-Communication-and-Candidate-Skill-Evaluation/backend/.env.example) for the full list:
- Core: `SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`
- Origins & HTTPS: `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS`, `SECURE_HSTS_INCLUDE_SUBDOMAINS`, `SECURE_HSTS_PRELOAD`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `USE_X_FORWARDED_PROTO`
- JWT & Throttling: `JWT_ACCESS_MINUTES`, `JWT_REFRESH_DAYS`, `THROTTLE_ANON_RATE`, `THROTTLE_USER_RATE`, `THROTTLE_LOGIN_RATE`, `THROTTLE_REGISTER_RATE`, `THROTTLE_SENSITIVE_RATE`

---

## 10. Commands to Run Locally
1. **Start Redis (Docker):** `docker start smarthire-redis`
2. **Celery Worker:** `.\venv\Scripts\Activate.ps1; cd backend; celery -A config worker -l info --pool=solo`
3. **Django Backend:** `.\venv\Scripts\Activate.ps1; cd backend; python manage.py migrate; python manage.py runserver 127.0.0.1:8000`
4. **React Frontend:** `cd frontend; npm run dev`

---

## Final Status Summary
- **FIXED:** Production HTTPS/HSTS/cookie settings (`check --deploy` = 0 issues), environment variable validation, DRF rate limiting (`anon`, `user`, `login`, `register`, `sensitive`), JWT refresh token blacklisting & rotation (`POST /api/auth/logout/`), `token_blacklist` migrations, RBAC/IDOR test coverage, and `.env.example` documentation.
- **PARTIALLY FIXED:** Logout invalidation (refresh tokens are blacklisted immediately; short-lived access tokens expire naturally in 30m).
- **OPEN (Next Phases):** Dockerfiles / `docker-compose.yml`, `gunicorn` / `whitenoise`, `/health/` endpoint, CI/CD, and cloud S3/SMTP configuration.
- **Phase 1 Complete:** **YES** — ready to proceed to Phase 2 (Containerization & Deployment) when you are ready.
