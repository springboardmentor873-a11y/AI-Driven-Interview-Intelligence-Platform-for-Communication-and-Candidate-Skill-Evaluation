"""Creates backend/.env for running on this computer, the first time only."""
import secrets
from pathlib import Path

env = Path(__file__).resolve().parent.parent / ".env"
if not env.exists():
    env.write_text(
        "# Settings for running SmartHire AI on this computer.\n"
        "ENVIRONMENT=development\n"
        "APP_URL=http://localhost:8000\n"
        "CORS_ORIGINS=http://localhost:8000\n"
        f"JWT_SECRET={secrets.token_urlsafe(48)}\n"
        "DATABASE_URL=sqlite:///./smarthire.db\n"
        "STORAGE_BACKEND=local\n"
        "UPLOAD_DIR=./uploads\n"
        "SEED_DEMO=true\n"
        "ALLOW_RECRUITER_SIGNUP=true\n"
        "RUN_SCHEDULER=true\n"
        "\n"
        "# Optional: paste a free Groq key (https://console.groq.com/keys) after the = sign\n"
        "# for AI-written questions, AI grading and Whisper transcription. Then restart.\n"
        "GROQ_API_KEY=\n",
        encoding="utf-8",
    )
    print("Created settings file backend\\.env")
