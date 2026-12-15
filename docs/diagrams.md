# SmartHire AI — Architecture & Workflow Diagrams

## 1. System Architecture
```mermaid
flowchart LR
  UI["React + Vite + Tailwind UI\n(:5173)"] -->|/api proxy| API["FastAPI Modular Monolith\n(:8000)"]
  API --> Auth["Auth & RBAC\nJWT + Refresh + OAuth2"]
  API --> Res["Resume Parser\nPyMuPDF + nlp.py"]
  API --> Int["Interview Engine\nquestions.py + interviews.py"]
  API --> Eval["Scoring & Reports\nevaluation.py + reports.py"]
  API --> DB[("SQLite / PostgreSQL\nAlembic 0001-0003")]
  API --> Media["Local Media Storage\n(./media)"]
  Int -.->|optional| Ollama["Ollama (qwen2.5:7b)"]
  Int -.->|optional| Whisper["Faster-Whisper"]
  Auth -.->|optional| OAuth["Google / GitHub OAuth2"]
  Auth -.->|optional| SMTP["SMTP Email"]
```

## 2. Database ER Diagram
```mermaid
erDiagram
  users ||--o{ resumes : owns
  users ||--o{ interviews : takes
  users ||--o{ interview_templates : creates
  users ||--o{ notifications : receives
  users ||--o{ refresh_tokens : holds
  users ||--o{ password_reset_tokens : requests
  users ||--o{ email_verification_tokens : verifies
  resumes |o--o{ interviews : tailors
  interview_templates |o--o{ interviews : configures
  interviews ||--o{ turns : contains
  interviews ||--o| evaluations : produces

  users {
    int id PK
    string email UK
    string role
    string auth_provider
    bool email_verified
    bool is_active
  }
  revoked_tokens {
    string jti PK
    datetime expires_at
  }
  refresh_tokens {
    int id PK
    int user_id FK
    string token_hash UK
    string family_id
    datetime expires_at
    datetime revoked_at
  }
```

## 3. Authentication & Session Workflow
```mermaid
sequenceDiagram
  participant U as User (Browser)
  participant F as React Frontend
  participant B as FastAPI Backend
  participant DB as Database

  U->>F: Sign In / Register / OAuth2
  F->>B: POST /api/auth/login (or OAuth callback)
  B->>DB: Verify credentials + check lockout
  B-->>F: access_token (JWT) + refresh_token
  F->>B: API request (Bearer access_token)
  alt 401 Unauthorized
    F->>B: POST /api/auth/refresh (refresh_token)
    B->>DB: Rotate refresh_token (revoke family on reuse)
    B-->>F: New access_token + refresh_token
  end
  U->>F: Logout
  F->>B: POST /api/auth/logout
  B->>DB: Store jti in revoked_tokens + revoke refresh_token
```

## 4. Resume Management Workflow
```mermaid
flowchart TD
  A["Upload PDF (< 10MB)"] --> B{"Valid %PDF &\nextractable text?"}
  B -- No --> C["415 / 422 Error"]
  B -- Yes --> D["nlp.parse_resume(): sections, 6 skill categories,\neducation, experience, projects, certs, achievements"]
  D --> E{"Ollama available?"}
  E -- Yes --> F["Merge verified LLM structured profile"]
  E -- No --> G["Generate extractive basic_summary"]
  F --> H["Store in resumes.parsed (JSON)"]
  G --> H
  H --> I["Feed into questions.generate()"]
```

## 5. Interview Workflow
```mermaid
flowchart LR
  S1["POST /api/interviews\n(Create + Resume/Template)"] --> S2["POST /consent\n(acknowledge limitations*)"]
  S2 --> S3["POST /start\n(Timer starts)"]
  S3 --> S4["POST /answer\n(Metrics + Adaptive Difficulty)"]
  S4 -->|more questions| S4
  S4 -->|done| S5["POST /complete\n(Rubric 30/25/30/15)"]
  S5 --> S6["GET /report.pdf"]
```
