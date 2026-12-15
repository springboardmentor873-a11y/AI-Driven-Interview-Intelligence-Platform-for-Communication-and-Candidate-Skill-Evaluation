# SmartHire AI — UI Wireframes

## 1. Authentication (`/login`, `/forgot-password`, `/reset-password`, `/verify-email`)
```
+--------------------------------------------------+
|                  [SmartHire AI]                  |
|      Mock Interview & Assessment Platform        |
+--------------------------------------------------+
|  [ Sign In ]  |  [ Create Account ]              |
|                                                  |
|  Email:     [ you@example.com                 ]  |
|  Password:  [ ***************** ] Forgot?        |
|                                                  |
|  [                Sign In                     ]  |
|                                                  |
|  ------------- Or continue with ---------------  |
|  [    Google    ]      [    GitHub    ]          |
+--------------------------------------------------+
```

## 2. Candidate Dashboard (`/`)
```
+-------------------------------------------------------------------+
| SmartHire AI | Dashboard | Resumes | Interview Room | Results | 🔔|
+-------------------------------------------------------------------+
| LLM: Connected / Template Fallback   |  STT: Whisper / Browser    |
| [ Completed: N ]   [ Avg Overall: XX ]   [ Improvement: +X.X ]    |
|                                                                   |
| +-- Overall Score Trend ------+  +-- Skill Parameter Averages --+ |
| |  (Recharts LineChart)       |  |  (Recharts BarChart)         | |
| +-----------------------------+  +------------------------------+ |
| +-- Weak-Area Predictions (when >= 3 sessions) -----------------+ |
+-------------------------------------------------------------------+
```

## 3. Resumes & Structured Profile Analysis (`/resumes`)
```
+-------------------------------------------------------------------+
| Resumes & Profile Analysis                 [ Upload PDF Resume ]  |
+-------------------------------------------------------------------+
| resume.pdf  •  ~X yr(s) experience  •  Source: rule-based | llm   |
| +-- Professional Summary (100-150 words) -----------------------+ |
| +-- Technical Skills (6 category cards with skill tags) --------+ |
| +-- Work Experience ----------+  +-- Education -----------------+ |
| +-- Projects (objective, implementation, outcomes, tech tags) --+ |
| +-- Certifications -----------+  +-- Achievements --------------+ |
| +-- Core Strengths -----------+  +-- Interview Focus Areas -----+ |
+-------------------------------------------------------------------+
```

## 4. Interview Room (`/interview`)
```
+-------------------------------------------------------------------+
| Step 1: Setup (Type, Domain, Difficulty, Questions, Resume/Tpl)   |
| Step 2: Consent Gate (Recording, Behavioural, Share, Ack*)        |
| Step 3: Active Room                                               |
|   [ Question X of N | Difficulty ]               [ 19:42 ]        |
|   Question text...                               [ Read Aloud ]   |
|   [ Voice Dictation ]                                             |
|   [ Answer Textarea ...                                        ]  |
|   (Optional Behavioural Sliders if consented)                     |
|   [ End & Evaluate Early ]                    [ Submit Answer ]   |
+-------------------------------------------------------------------+
```

## 5. Results & PDF Report (`/results`)
```
+-------------------------+-----------------------------------------+
| Session List            | Technical Interview — Backend           |
|  #4 • technical  82/100 | [ PDF Report ] [ Delete ]               |
|  #3 • hr         76/100 | [Overall: 82] [Band: Good] [Coverage]   |
|                         | AI Coach Summary (narrative)            |
|                         | Category Breakdown (4 cards)            |
|                         | Strengths | Areas to Improve            |
|                         | Improvement Suggestions | Practice      |
|                         | Learning Resources                      |
+-------------------------+-----------------------------------------+
```

## 6. Recruiter (`/recruiter`) & Admin (`/admin`)
```
Recruiter: [ Shared Candidates (click -> analytics) ] | [ Compare IDs ]
           [ Interview Templates (+ Create) ]        | [ Session Monitor ]

Admin:     [ Users by Role ] [ Interviews by Status ] [ Platform Avg ]
           [ Provision User + User Table (Enable/Disable) ] | [ Audit Log ]
           [ Clean Expired Tokens ] [ Run Scheduled Reminders ]
```
