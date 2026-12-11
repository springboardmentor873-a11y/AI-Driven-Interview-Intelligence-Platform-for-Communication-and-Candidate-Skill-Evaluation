# Deployment and verification

The application uses a static React frontend, a FastAPI backend, Supabase and Gemini. Email delivery is an optional separate process. Docker files are provided; a successful local build is not evidence of a cloud deployment.

## Database

Apply migrations in numeric order in Supabase SQL Editor. Existing installations through 007 need:

1. `supabase/migrations/008_resume_analysis.sql` — private, server-written resume analysis.
2. `supabase/migrations/009_email_delivery.sql` — opted-in reminder claims and delivery state.

These migrations run in transactions and should be applied once. Do not rerun earlier migrations against existing tables. Back up production data first.

## Local development

From the project folder, run `npm ci`, then `npm run dev`. In a second terminal, change to `backend`, activate `.venv`, install `requirements.txt`, then run `python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000`.

Frontend configuration belongs in `.env.local`, copied from `.env.example`. Server secrets belong only in `backend/.env`, copied from its example. Never put Gemini, SMTP or service-role secrets in `VITE_` variables. Restart the backend after changes. Frontend variables are embedded at build time.

## Docker

With Docker installed, run `docker compose --env-file .env.local up --build -d` from the project root. Open http://localhost:8080. Add that exact origin to `FRONTEND_ORIGINS` in `backend/.env`. Backend requests use the public URL in `VITE_API_URL`, not an internal Docker service name. Set the Supabase Site URL and permitted auth redirect URLs for the chosen frontend address.

For production, place the frontend and API behind HTTPS on your hosting provider. Set `VITE_API_URL` to the HTTPS API origin, rebuild the frontend, and set `FRONTEND_ORIGINS` to the exact frontend origin. Microphone and camera require HTTPS, except localhost. Use the host's secret store for backend configuration. Exposed Compose ports bind to loopback by default; configure your reverse proxy explicitly.

The backend uses one process because generation throttles are currently in-memory. Before horizontal scaling, use shared rate limiting and durable job coordination. Gemini and Supabase quotas remain external limits. Keep dependency/security updates and database backups in the host's maintenance process.

## Optional reminder email

Configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM`, and any required `SMTP_USERNAME`/`SMTP_PASSWORD` in the backend environment. Port 587 uses verified STARTTLS. Set `SMTP_IMPLICIT_TLS=true` for an implicit-TLS service (usually port 465). Set `PUBLIC_APP_URL` to the frontend HTTPS address. Set `EMAIL_DELIVERY_ENABLED=true` only when ready to deliver real messages.

Run `python -m app.email_worker` in the backend directory, or `docker compose --env-file .env.local --profile email up -d email-worker`. The worker polls each minute. Users must enable Practice reminders or Session updates in Settings. Only confirmed-email accounts, unread due notifications from the last 24 hours, and matching preferences qualify. It retries up to three times with ten-minute leases. SMTP can accept a message before a process crashes, so a retry can produce a duplicate; this is not exactly-once delivery. No interview answers are emailed. Read or delete a reminder to stop future claims (a message already claimed may still be sent).

## Acceptance checks before release

- Run frontend tests and production build, plus backend pytest.
- Create candidate and evaluator test accounts; an admin must explicitly assign the candidate. Verify an unassigned evaluator cannot read their sessions/reports.
- Upload a text PDF, analyze it, review/edit resume context, start all four interview types and each difficulty, save/reopen answers, finish and generate feedback.
- In a supported browser, explicitly grant microphone access; verify live text, recorder playback, Gemini transcription, and save/reopen observations. Revoke permission and verify typed answers remain usable.
- Opt into camera monitoring; verify indicators, stop controls and cleanup after leaving the page. Test on real hardware with low lighting and multiple faces. Camera estimates are never emotional or hiring assessments.
- Generate a report, inspect every answer's feedback, compare matching sessions and print a PDF. Confirm it survives refresh.
- Configure a verified SMTP sender and send a reminder to an account you control. Confirm opt-out behavior and delivery status in the database.
- Test password recovery and configured OAuth providers with production redirect URLs. Provider buttons remain disabled until configured.
- Test narrow screens, keyboard navigation and reduced motion. Verify no horizontal page overflow.

## Explicit limitations

Scanned resume OCR, validated phoneme-level pronunciation scoring, emotion/confidence inference, and employment ranking are not implemented. Speech recognition is browser-dependent; recording transcription is the fallback. Camera direction approximates head position, not eye contact or attention. Current scoring uses 40% answer relevance, 40% communication, and 20% organization; it intentionally differs from the PDF's proposed confidence-based formula. Speech-derived fluency only participates when usable saved observations exist. Predictions of future performance are not presented as facts.
