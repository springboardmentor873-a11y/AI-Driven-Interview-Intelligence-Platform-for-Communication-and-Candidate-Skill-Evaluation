# Milestone 4: Analytics, testing and deployment

Milestone 4 turns the saved interview scores into dashboards, reports and notifications, and puts the platform
online. This page is filled in day by day.

## Overview

### What the SRS asked for, and where it is

| SRS deliverable (Milestone 4) | Status | Where |
|---|---|---|
| Analytics dashboard (performance tracking, skill-wise analytics, weak-area prediction, trends, ranking) | Candidate side done | `apps/analytics` (Day 1), `/analytics` page (Day 2) |
| Performance visualizations | Candidate charts done | `components/analytics` (Day 2) |
| Recruiter analytics (candidate reports, comparison, monitoring) | Done | `/recruiter/analytics`, `/recruiter/candidates/:id` (Day 3) |
| Admin analytics (platform-wide stats, activity, AI settings) | Done | `/admin/analytics` (Day 4) |
| Downloadable reports and performance summaries | Done | `apps/reports` (Day 5) |
| Notifications (reminders, session alerts, email) | Done | `apps/notifications` (Day 6) |
| Testing and validation, production setup, CI | Planned | Day 7 |
| Cloud deployment on AWS, end-to-end demo | Planned | Day 8 |

### Tests

- Backend: `python -m pytest` in `backend`.
- Frontend: `npm test` in `frontend` (chart maths and wording live in `src/utils/analytics.js`).

## Day 1: candidate analytics API

### What it gives the candidate page

`GET /api/analytics/candidate/` (see [API reference](api.md#analytics)) returns, in one call:

1. **Performance tracking and trends**: the overall score and the four SRS scores of every scored interview,
   oldest first, ready for a line chart.
2. **Improvement progress**: change since the first interview, direction (improving, steady, declining) and
   recent activity (interviews finished in the last 7 and 30 days).
3. **Skill-wise analytics**: the four assessment areas, results by interview type, and results by question topic.
4. **Weak-area prediction**: skills and topics to work on, ranked by risk, each with the reason and a tip.
5. **Candidate ranking metric**: an anonymous percentile among all candidates.

### How it fits together

```
Score rows (one per scored interview)  ->  apps/analytics/services.py  ->  GET /api/analytics/candidate/
                                           apps/analytics/stats.py (plain maths, no database)
```

- `stats.py` holds the maths (average, trend line, direction, percentile) on plain lists, so the recruiter and
  admin analytics on Days 3 and 4 reuse it.
- `services.py` reads the data and builds the answer in **6 database queries, however long the history is**
  (a test keeps it that way).
- No new tables and no migration: everything is calculated from the scores and answers that already exist.

### Decisions and limits

- **The prediction is a straight line, not machine learning.** It needs 3 interviews, uses the latest 6, and is
  clamped to 0-100. The page should say "trend points to", not promise a result.
- **The risk lines (60 and 75) follow the SRS rating bands**: under 60 is below "Average", under 75 is below "Good".
  They are constants at the top of `services.py`.
- **Parts that could not be measured are left out, not zeroed.** Skipped questions were already counted as 0 by the
  scoring engine, so they do lower a topic's average.
- **Question topics come from the questions** (AI-generated topics are free text, so the same topic can appear
  with slightly different names). Topics are matched ignoring upper and lower case, and a topic needs 2 answers
  before it can be called weak.
- **Ranking needs 5 candidates** with scored interviews, so a small test database never singles anyone out. It shows
  only a percentile and the cohort size.
- **Only the newest 50 interviews are charted.** `summary.scored` still counts all of them.
- The SRS also lists resume skills, but the interview answers are not tied to them, so skill-wise analytics uses
  the four scoring areas and the question topics.

## Day 2: candidate analytics page

### What the candidate sees

The page is at `/analytics` (new **Analytics** link in the navbar, and the "Performance analytics" card on the
dashboard now opens it). It shows the data of the Day 1 API:

1. **Four number cards**: average score, latest score with its rating, best score, and progress since the first
   interview.
2. **Score trend**: a line chart, oldest interview on the left. The candidate can switch the overall line and each of
   the four scores on or off. Hovering or tapping picks an interview, and the left and right arrow keys work too. The
   box under the chart shows that interview's scores. Dashed lines mark 60 and 75.
3. **Skills**: a radar of the four areas, with each area's recent average, best, latest, direction and where the
   trend points next.
4. **Where to focus**: weak skills and topics with the reason and a tip.
5. **How you compare**: the anonymous percentile and recent activity.
6. **By interview type** and **by question topic**: bars, weakest topics first.
7. **How your interviews were rated**: one bar from Excellent to Poor.

A row of buttons at the top filters everything by interview type (the page asks the API with `?type=`).

### How it fits together

- `src/utils/analytics.js` holds all the chart maths and wording (scales, line paths, radar corners, colours,
  "+12.5", "75th"). It has no React in it and is covered by unit tests.
- `src/components/analytics/` has the three drawing components: `TrendChart`, `SkillRadar` and `BarRows`.
- `src/pages/Analytics.jsx` loads the data and lays out the sections. Loading, error (with "Try again") and
  "no scored interviews yet" are each handled.
- **No chart library was added**, so there is nothing new to install and the page stays small. The charts are drawn
  as SVG.

### Decisions

- Colours use the same lines as the weak-area outlook: under 60 red, under 75 amber, 75 and above green.
- A score that could not be measured leaves a gap in its line. It is never drawn as 0.
- Accessibility: the chart can be reached and moved with the keyboard, the radar and bars have text labels, and the
  trend chart has a "View the numbers as a table" list with the same data.
- The prediction is described on the page as an estimate, not a promise.

### Checked

- Unit tests for every chart helper.
- The real page was rendered with the output of the Day 1 API for a full history, a single interview and a new
  candidate, and each of these was exercised: toggling lines, arrow keys, the type filter, the empty state, a failed
  request and "Try again". No errors were logged.
- It has not been looked at in a real browser from here, so check the layout on a phone-sized window as well.

## Day 3: recruiter analytics

### What the recruiter gets

A new **Analytics** link in the recruiter navbar (and the "Candidate reports" and "Compare candidates" cards on the
dashboard) opens `/recruiter/analytics`, with four tabs:

1. **Overview**: candidates, interviews scored, average score and completion rate; how many interviews are in
   progress, scheduled, completed and cancelled right now; the skills of the whole group on a radar; the average
   score by week; the top 5 candidates; how interviews were rated; and the results of each template.
2. **Candidates**: everyone who took an interview on the recruiter's templates, with search, a filter by interview
   type, sorting, pages of 25, and a tick box on each row to pick candidates to compare.
3. **Compare**: 2 to 4 candidates side by side, with all four skills on one radar, a table with a "Highest" tag on the
   best score in each row, and the average of all the recruiter's candidates as a reference.
4. **Sessions**: every session with its status. Interviews in progress come first with a bar for how many questions
   have been answered, and one that has been "in progress" for more than 3 hours is marked "Possibly abandoned". The
   list refreshes by itself every 15 seconds.

A click on a candidate's name opens `/recruiter/candidates/:id`, the **candidate report**: scores, the trend chart,
skills, strengths, weak areas, results by template, interview type and question topic, the candidate's place among
the recruiter's candidates, and their recent interviews. It reuses the same charts as the candidate's own page.

### Who can see what

- **A recruiter only sees interviews taken on their own templates.** That is the only link between a recruiter and a
  candidate in the platform. Practice interviews, custom interviews and other recruiters' templates are never
  included, and asking for a candidate outside this scope gives "not found", the same as for a candidate who does
  not exist. This is covered by tests on every endpoint.
- **Candidates are told.** When a candidate picks a template, the setup page now says that the recruiter who made it
  can see their scores, skills and progress for interviews on that template.
- **Recruiters do not see answers.** A report has scores and summaries, not what the candidate said.
- Admins are not part of this scope. Platform-wide analytics for admins is Day 4.

### How it fits together

```
apps/analytics/recruiter.py   scope(recruiter) -> overview, candidate_rows, candidate_report, compare, monitor_sessions
apps/analytics/services.py    the Day 1 helpers, now shared (trend, parts, topics, weak areas)
apps/analytics/stats.py       the same plain maths
```

- Every recruiter query starts from `scope()`, which is "sessions whose template was created by this recruiter".
- Query counts stay the same however many candidates there are: overview 11, candidate list 3, sessions 2,
  report 7, compare 5 (tests keep these bounds).
- The weekly trend is bucketed in Python rather than with a database date function, so it behaves the same on SQLite
  and PostgreSQL.
- In the frontend, the pieces the candidate page already had (number cards, skills panel, weak areas, rating bar,
  trend chart with switches) moved to `components/analytics` and are shared. `hooks/useApi.js` loads data, can
  refresh on a timer, and keeps the old data on screen if a refresh fails.

### Decisions and limits

- **"Completion rate" counts only finished interviews** (completed or cancelled), so an interview still in
  progress does not count against a template.
- **A place among candidates needs 3 scored candidates**, and the cohort average counts each candidate once.
- **"Possibly abandoned" is a guess** from time alone (3 hours in progress). It is a constant in `recruiter.py`.
- Comparison is limited to 4 candidates so the table and radar stay readable.
- Selected candidates for comparison are kept while the recruiter moves between the tabs, but not after a reload.
- Downloadable candidate reports are Day 5, and email alerts for new interviews are Day 6.

### Checked

- 64 new backend tests (access for every role, scope and privacy, every sort, filter and error, ties, empty data,
  query counts).
- The real React app was run against the real Django server with a seeded database (6 candidates, two recruiters,
  live, stalled, scheduled and cancelled sessions). 49 checks passed with no console errors: every tab, search,
  sort, filter, ticking and limiting candidates, comparing, removing a candidate, status filter, opening a report,
  the out-of-scope and unknown candidate pages, a candidate being turned away from the recruiter pages, and the
  privacy note on the setup page.
- It has not been looked at in a real browser from here, so check the layout, especially the tables on a narrow window.

## Day 4: admin analytics, activity log and AI settings

### What the admin gets

A new **Analytics** link in the admin navbar (and the "Platform settings" and "Platform-wide analytics" cards on the
dashboard) opens `/admin/analytics`, with three tabs:

1. **Platform overview**: users, interviews, average score and completion rate for the **whole platform**; people by
   role, who joined and who was active recently; sign-ups and interviews per week; interviews by status and type
   and how long they take; the skills of everyone on a radar; content (templates and resumes); the busiest
   recruiters and the most used templates; and a small AI summary.
2. **Activity**: a live feed of sign-ups, interviews started, finished or cancelled, resumes, templates, and **what
   admins did** (the audit log). It can be filtered by kind and refreshes by itself every 30 seconds.
3. **AI settings and usage**: switch the AI on or off, choose the model and the backup model, set the timeout and the
   AI-reviews-per-hour limit, and **test the connection**. Under it: calls, success rate and response time over 24
   hours, 7 days and 30 days; calls per day; usage and failures by feature; why calls failed; how much feedback and
   how many resumes were written by the AI and how many by the built-in rules; and the latest failures.

### What changed behind it

- **A new `apps/system` app** (one migration, `0001_initial`, run `python manage.py migrate`) with three tables:
  `SystemSettings` (one row of admin overrides), `AuditLog` (what admins did) and `AICall` (one row per AI call).
- **The AI module follows the admin's settings** (`apps/ai/gemini.py`). A blank setting means "use the server
  default", so nothing changes until an admin changes something. The key stays in the environment and is never
  shown or editable. If the settings or the log cannot be read or written, the interview carries on with the server
  defaults: a settings problem must never stop a candidate.
- **Every AI call is logged** in one place, with the feature that made it (read from the calling module, so no other
  code changed), the model, how many attempts it took, how long, and why it failed. No prompts or answers are stored.
- **The per-user AI review limit** can now be set by an admin and applies at once.
- **Admin changes to users are audited** (role changes, deactivating and reactivating accounts).

### Decisions and limits

- **Settings are read from the database on every AI call** (one small query next to a call that takes seconds). This
  means a change applies at once on every server, with no cache to go stale.
- **Only settings that are safe to change live are editable**: the AI switch, models, timeout and review limit.
  Secrets (the API key), the database and the security settings stay in the environment.
- **The audit log records admin actions, not logins or every API call**, so it stays small and readable.
- **The activity feed shows the newest 100 at most.** It is for watching the platform, not for searching history.
- **The connection test makes a real (tiny) AI call**, so it is limited to 10 per hour and uses the saved settings.
- **Admins see names and emails** of users in the feed and in the top recruiters list.

### Checked

- 98 new backend tests (access for every role, every validation rule, overrides actually used by the AI module,
  switch-off falls back, every failure reason logged, logging and settings failures never break a call, audit entries
  for each admin action, the activity feed, the AI usage windows and query counts), plus a flow test that an
  admin-set limit really returns 429. The 414 older tests still pass.
- The real React app was run against the real Django server with a seeded database (including AI call history and
  an audit entry). 48 checks passed with no console errors: every tab, the activity filters and "Show more",
  invalid values in the browser and from the server, a real save that was read back from the server, resetting to the
  defaults, the connection test, the audit trail showing the admin's own changes, and a recruiter and a candidate
  being turned away.
- A bug found this way and fixed: after saving, the page reloaded the form and the "Saved" message vanished at once.
- It has not been looked at in a real browser from here, so check the layout on a narrow window.

## Day 5: downloadable reports

### What people can download

| Who | Where | File |
|---|---|---|
| Candidate | Results page of an interview: **Download report (PDF)** | Interview report: scores, every question, speech numbers and the written feedback |
| Candidate | Performance analytics: **Download summary (PDF)** | Performance summary: trend chart, skills, strengths, weak areas with tips, results by type and topic, place among candidates |
| Recruiter | A candidate's page: **Download report (PDF)** | Candidate report, only interviews on the recruiter's templates |
| Recruiter | The same page, **PDF** beside each finished interview | Interview report with scores and measurements |
| Recruiter | Candidates tab: **Export list (CSV)** | One row per candidate (follows the search and type filter) |

The PDFs are made for paper: A4, dark text on white, the number printed next to every bar so it still reads in black
and white, and "Page X of Y" on every page.

### What changed behind it

- **A new `apps/reports` app** (no database changes) with a small PDF toolkit (`pdf.py`), the two report builders
  (`interview_report.py`, `performance_report.py`) and the CSV export. The reports are made from the same data and
  analytics the pages already show, so the numbers always agree with the screen.
- **A new dependency: `reportlab==5.1.2`** (`backend/requirements.txt`). Run `pip install -r requirements.txt`, or
  rebuild the Docker image with `docker compose up --build`.
- **The DejaVu Sans font is bundled** (about 1.4 MB, with its licence) because the backend image has no fonts.
- The browser app has one `DownloadButton` that fetches the file with the signed-in token, saves it, and shows the
  server's reason if it cannot (for example "This interview has no score yet"). Pure helpers for file names and error
  messages are in `src/utils/download.js` and tested.
- `CORS_EXPOSE_HEADERS` lets the browser read the file name the server sends.
- The admin activity feed now says what recruiters downloaded (its filter is called "Admin actions and exports").

### Who can see what (decisions)

- **Recruiters never get the written feedback or what was said.** The feedback is coaching for the candidate and can
  quote answers, so the recruiter's PDF has scores and measurements only, in line with the Day 3 rule.
- **Admins get no interview or candidate reports.** They can see that downloads happened, in the activity feed.
- **A recruiter's downloads about candidates are audited** (who, which candidate, when). A candidate's own are not.
- A missing report and one that belongs to someone else look the same (404), so ids cannot be used to find out what
  exists.
- Downloads are limited to 60 an hour per user, and sent with `no-store` so they are not kept in shared caches.

### Limits

- **Letters the font lacks are printed as `?`.** DejaVu Sans does not have Indian scripts. Names and titles written in
  Devanagari, Telugu and so on will show `?` in a PDF (the screen is not affected). Adding a Noto font per script
  would fix this at the cost of file size.
- A report needs a finished, scored interview. The button on the results page appears once the score is there. If
  the written feedback has not been created yet, the PDF says so.
- The CSV holds at most 5000 candidates.

### Checked

- 45 new backend tests (every role on every endpoint, what is and is not in each version of the report, text read
  back out of the PDFs, markup and unsupported letters in names, unfinished and unscored interviews, scope and 404s,
  audit entries, rate limit, CSV filters, spreadsheet-formula protection, accents, paging and the row cap).
- The PDFs were also looked at as images, which found and fixed a word breaking inside a tile, a heading left alone
  at the bottom of a page, and the feedback splitting across pages.
- The real React app was run against the real Django server (browser-style requests from the allowed origin, so the
  file name really has to cross CORS). 26 checks passed with no console errors: each button, the real files received
  (PDF header, size, dated names, CSV byte-order mark and contents), the type and search filters being sent, the
  failure message, no button when nothing is scored, and the audit entries seen by the admin.
- It has not been looked at in a real browser from here. Please open a downloaded PDF once and check it looks right.

## Day 6: notifications, reminders and email

### What people get

- **A bell in the navbar** for everyone: the number of unread notifications, a short list when it is opened (click one
  to open what it is about), "Mark all as read", and links to the full **Notifications** page (filter, mark read,
  delete) and the **Email settings** page.
- **Candidates** hear when their results are ready, are reminded before an interview they planned for later, are
  nudged about an interview they left open or never started, and get a gentle "keep practising" after a quiet week.
- **Recruiters** hear when a candidate finishes an interview on their template (and, if they switch it on, when one is
  scheduled or started).
- **Admins** hear when the AI service is failing.
- **Planning an interview for later is new.** The setup page has "Start now / Schedule for later". The reminders need
  a time to remind about, and `scheduled_at` existed in the database but nothing could set it. The planned time shows
  on the dashboard and in the list of open interviews.
- **Admins get an Email tab** under Platform analytics: how email is set up (the account is masked, the password is
  never shown), delivery numbers, recent problems, a **Send test email** button, and Gmail set-up steps.

### Setting up Gmail (do this in your own files, never in chat)

1. Use a Gmail account for the platform and turn on **2-Step Verification** for it.
2. In Google Account, Security, **App passwords**, create one called SmartHire. Google shows 16 letters once.
3. In `backend/.env` set `EMAIL_HOST_USER=you@gmail.com` and `EMAIL_HOST_PASSWORD=` the 16 letters without spaces.
   Set `FRONTEND_URL` and `PUBLIC_API_URL` to the real addresses of the app and the API. `.env` must never be committed.
4. Restart the backend and the scheduler, sign in as an admin, open Platform analytics, Email, and press
   **Send test email**. If it fails, the page says what to check.

Without these two settings nothing breaks: emails are printed in the backend log and notifications still appear in
the app. Gmail allows about 500 emails a day.

### Running the scheduler

Reminders and emails are made by one command that is meant to run every minute:

- **With Docker:** the new `scheduler` service in `docker-compose.yml` runs `python manage.py notifications_tick --loop 60`.
  Rebuild with `docker compose up --build`.
- **Without Docker:** in a fourth terminal, in `backend`, run `python manage.py notifications_tick --loop 60`
  (or run `python manage.py notifications_tick` once a minute from cron). `--no-email` makes notifications without sending.

If the scheduler is not running, the bell still works for results and recruiter alerts (those are made at once), but
timed reminders and all emails wait. The admin Email tab shows "Waiting to send" growing when that happens.

### What changed behind it

- **A new `apps/notifications` app** (one migration, run `python manage.py migrate`): `Notification` (with the email
  outbox fields) and `NotificationPreference`.
- **Interview changes:** an optional `scheduled_at` when creating an interview, and three small calls in the
  interview views (when one is planned, started, and scored). They are wrapped so that a problem there can never
  break an interview.
- **Emails** are rendered in `emails.py` and sent by `delivery.py`; the timed checks are in `schedule.py`.
- `useApi` can now refresh without flashing the loading state, and there is a shared `Switch` component.

### Decisions and limits

- **Emails go through an outbox**, not straight from the request, so a slow or failing mail server can never slow or
  break an interview. The price is up to a minute of delay.
- **Recruiter "started" and "scheduled" emails are off by default**, because they would be one email per interview.
  In-app alerts are always on.
- **Safety limits on email:** 10 a day per person, retries with growing pauses, gives up after 5 tries, drops anything
  older than 2 days, and stops a run early when the mail server itself is unusable.
- **Nobody can be emailed against their wishes:** every email has a one-click "Stop all emails" link and the
  `List-Unsubscribe` header, switching a choice off also cancels emails already waiting, and the link works without
  signing in because it is signed (valid for a year, rate limited).
- **Times in notifications are written in the server's time zone** (set to India Standard Time) when the notification
  is made. The pages show times in the viewer's own time zone.
- **No push or SMS.** Email and the in-app bell only.
- **Polling, not live push:** the bell asks for its number once a minute.

### Checked

- 107 new backend tests (the service and its dedupe, every event, every timed rule and its edge cases, sending and
  retrying with a controlled clock, the daily limit, error reasons, header injection and escaping, the API and its
  scoping, preferences per role, the unsubscribe links and their expiry and rate limit, the admin status and test
  endpoints, and the command including loop mode). The interview tests still pass.
- **Real email, end to end.** A real SMTP server with a login ran on this computer. The real task sent 6 emails
  through it, and the messages were read back: right recipients, text and HTML parts, working links, and the
  one-click unsubscribe header. The server was then stopped and restarted to check retries: the email was kept, retried
  after its pause and then sent, and a wrong password was recorded as a login error while the rest of the batch waited.
- **The real app against the real server:** 41 checks with no console errors: the bell and its count for a candidate,
  a recruiter and an admin, opening and reading notifications, the Notifications page (filters, mark read, delete),
  the email settings per role, planning an interview in the setup page (empty and past times refused with clear
  messages, the template alert reaching the recruiter), the stop-emails page opened with the token taken from a real
  email, the one-click header link used as a POST, and the admin Email tab including a test email that arrived and
  one with the mail server shut down.
- Two things this found and fixed while building: the browser's own pop-up check was hiding the page's clearer
  message for the time box, and an unfinished refactor left an impure call during rendering.
- **Not checked:** a real Gmail account (this needs your App Password, which stays with you), and the layout in a real
  browser.

## Day 7: production setup and CI

- `docker-compose.prod.yml`: PostgreSQL, gunicorn, scheduler and nginx.
- Production settings with security checks, health endpoints and optional Sentry.
- GitHub Actions: tests with a 95% coverage floor, deploy check, lint, build and image builds.
- `backend/scripts/perf_check.py`: response time under concurrent requests. It tests the API, not live interviews.

## Day 8: deployment and demo

Follow [deployment.md](deployment.md). Tick each item on the live site.

- [ ] Register, sign in, Google sign-in
- [x] Upload a resume and check the extracted skills
- [ ] Full interview with camera and microphone, then score and feedback
- [ ] History, analytics and PDF downloads
- [ ] Recruiter: template, candidate report, comparison, CSV
- [ ] Admin: change a role, deactivate and reactivate, AI test, test email
- [ ] Reminder notification and email arrive
- [ ] Performance check passes and CI is green

## Deployment record

- AWS EC2 (Mumbai) with an Elastic IP, DuckDNS domain and HTTPS through Caddy.
- Gemini analysis and Gmail delivery work on the live site.
- Health endpoint: 100 requests, 10 at once, 0 failed, p95 390 ms. Live interviews were not load tested.

## Known differences from the SRS

Browser speech recognition is used instead of Whisper, facial expression instead of emotion recognition, and server
disk instead of S3. Pronunciation is not measured separately and there is no Redis.
