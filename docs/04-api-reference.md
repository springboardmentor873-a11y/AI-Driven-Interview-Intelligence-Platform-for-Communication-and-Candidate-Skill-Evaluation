# 4. API reference (Milestone 1)
Interactive docs: http://localhost:8000/docs

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | /api/auth/register | public | Create candidate / recruiter account, returns tokens |
| POST | /api/auth/login | public | Log in, returns tokens |
| POST | /api/auth/refresh | public | Exchange refresh token for new tokens |
| GET | /api/auth/me | any user | Current user |
| PATCH | /api/auth/me | any user | Update name |
| POST | /api/auth/change-password | any user | Change password |
| GET | /api/auth/providers | public | Which OAuth providers are enabled |
| GET | /api/auth/google/login, /callback | public | Google OAuth2 flow |
| GET | /api/users | admin | List all users |
| PATCH | /api/users/{id}/active?is_active= | admin | Enable / disable user |
| GET | /api/users/candidates | recruiter, admin | List candidates |
| POST | /api/resumes | candidate | Upload PDF (multipart `file`) |
| GET | /api/resumes | candidate | Own resumes |
| PATCH | /api/resumes/{id}/active | candidate | Make primary |
| DELETE | /api/resumes/{id} | candidate | Delete |
| GET | /api/resumes/{id}/download | owner, recruiter, admin | Download PDF |
| GET | /api/resumes/candidate/{user_id} | recruiter, admin | A candidate's resumes |
| GET | /api/health | public | Health check |

## Milestone 2 additions

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | /api/resumes/{id}/analyze | candidate (owner) | Extract skills, experience, education, projects, summary; saved in `parsed_data` |
| GET | /api/templates | any user | List interview templates |
| POST | /api/templates | recruiter, admin | Create template (type, difficulty, domain, questions, minutes) |
| DELETE | /api/templates/{id} | creator, admin | Delete template |
| GET | /api/interviews/options | any user | Interview types, difficulties, domains |
| POST | /api/interviews | candidate | Generate an interview (custom or from `template_id`), uses the primary resume |
| GET | /api/interviews | any user | Candidate: own sessions. Recruiter/admin: all (`?candidate_id=`) |
| GET | /api/interviews/{id} | owner, recruiter, admin | Session with questions and answers |
| POST | /api/interviews/{id}/start | candidate (owner) | scheduled -> in_progress |
| PUT | /api/interviews/{id}/questions/{qid}/answer | candidate (owner) | Save answer duration (and transcript, used from Milestone 3) |
| POST | /api/interviews/{id}/recordings | candidate (owner) | Upload `video` and/or `audio` (webm/mp4/ogg, max 150 MB) |
| GET | /api/interviews/{id}/recording/{kind} | owner, recruiter, admin | Download a recording (`kind` = video or audio) |
| POST | /api/interviews/{id}/complete | candidate (owner) | in_progress -> completed |
| DELETE | /api/interviews/{id} | candidate (owner) | Delete session and recordings |
