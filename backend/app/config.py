import secrets
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "sqlite:///./smarthire.db"  # PDF §7: PostgreSQL (prod), SQLite (dev)
    secret_key: str = ""  # set SECRET_KEY in prod; random per-process if empty (dev only)
    access_token_minutes: int = 60
    refresh_token_days: int = 7
    frontend_url: str = "http://127.0.0.1:5173"
    backend_url: str = "http://127.0.0.1:8000"
    google_client_id: str = ""
    google_client_secret: str = ""
    github_client_id: str = ""
    github_client_secret: str = ""
    auto_create_tables: bool = False  # dev convenience only; prod uses Alembic
    cors_origins: str = "http://localhost:5173"
    media_dir: str = "./media"
    llm_provider: str = "ollama"  # ollama | none
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b"
    llm_timeout_seconds: float = 60
    stt_provider: str = "faster-whisper"  # faster-whisper | none
    whisper_model: str = "base"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "no-reply@smarthire.local"
    redis_url: str = ""
    reminder_interval_seconds: int = 60
    max_upload_mb: int = 10
    environment: str = "development"  # development | production
    demo_login_enabled: bool = False  # explicit dev-only toggle; disabled by default in production


settings = Settings()
if not settings.secret_key:
    settings.secret_key = secrets.token_urlsafe(48)
