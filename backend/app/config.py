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
    llm_provider: str = "ollama"  # ollama | openai_compat | none
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b"
    openai_compat_base_url: str = ""  # e.g. https://api.groq.com/openai/v1
    openai_compat_api_key: str = ""
    openai_compat_model: str = "llama-3.1-8b-instant"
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
    storage_backend: str = "local"  # local | supabase | s3
    media_retention_days: int = 90
    s3_bucket: str = ""
    s3_region: str = ""
    supabase_url: str = ""
    supabase_service_key: str = ""
    supabase_storage_bucket: str = "smarthire-media"
    environment: str = "development"  # development | production
    demo_login_enabled: bool = False  # explicit dev-only toggle; disabled by default in production
    trusted_hosts: str = "*"  # comma-separated allowed Host headers in production
    db_pool_size: int = 10
    db_max_overflow: int = 20
    pronunciation_provider: str = "whisper"  # whisper | wav2vec2
    wav2vec2_model: str = "facebook/wav2vec2-base-960h"
    languagetool_url: str = ""  # optional self-hosted LanguageTool HTTP endpoint, e.g. http://languagetool:8010/v2/check
    max_ai_concurrency: int = 2
    ai_queue_timeout_seconds: float = 8.0
    firebase_credentials_path: str = ""
    firebase_credentials_json: str = ""
    firebase_use_adc: bool = False
    firebase_api_key: str = ""
    firebase_auth_domain: str = ""
    firebase_project_id: str = ""
    firebase_storage_bucket: str = ""
    firebase_messaging_sender_id: str = ""
    firebase_app_id: str = ""
    firebase_vapid_key: str = ""


settings = Settings()
if not settings.secret_key:
    settings.secret_key = secrets.token_urlsafe(48)
