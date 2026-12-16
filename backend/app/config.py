from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SECRET = "change-this-secret-in-production"
DEFAULT_ADMIN_PASSWORD = "Admin@123"


class Settings(BaseSettings):
    """All configuration comes from environment variables (or a .env file)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "SmartHire AI"
    environment: str = "development"  # development | production
    app_url: str = "http://localhost:5173"  # public URL of the web app, used in emails

    # Database: SQLite for development, PostgreSQL in production
    database_url: str = "sqlite:///./smarthire.db"
    run_migrations: bool = True

    # Auth
    jwt_secret: str = DEFAULT_SECRET
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60 * 12
    allow_recruiter_signup: bool = False
    google_client_id: str | None = None
    max_failed_logins: int = 5
    lockout_minutes: int = 15
    reset_token_minutes: int = 30

    # AI providers. "auto" picks the first configured: OpenAI, Anthropic, then Groq (free tier).
    llm_provider: str = "auto"  # auto | openai | anthropic | groq | offline
    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    whisper_model: str = "whisper-1"
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-sonnet-5-5"
    groq_api_key: str | None = None
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_model: str = "openai/gpt-oss-120b"
    groq_whisper_model: str = "whisper-large-v3-turbo"
    llm_timeout_sec: int = 45
    llm_judge_runs: int = 2            # consistency check: independent scoring runs per answer
    llm_judge_temperature: float = 0.2
    ollama_url: str | None = None      # e.g. http://ollama:11434
    ollama_model: str = "llama3.1:8b"

    # Speech to text. Order of providers to try; "browser" is the live transcript sent by the client.
    stt_order: str = "local,hosted,browser"
    whisper_local_model: str = "base.en"   # faster-whisper model size (tiny.en, base.en, small.en, ...)
    whisper_local_device: str = "cpu"
    whisper_local_compute_type: str = "int8"
    whisper_download: bool = True          # allow downloading the local model on first use

    # Background processing
    run_worker: bool = True                # run a pipeline worker thread inside the API process
    worker_concurrency: int = 1
    job_max_attempts: int = 3

    # Consent and sharing
    consent_version: str = "2026-12"
    share_link_max_days: int = 30

    # Feature flags (beyond-spec features; all default on)
    feature_preflight: bool = True
    feature_resumable_upload: bool = True
    feature_followups: bool = True
    feature_replay: bool = True
    feature_retry_diff: bool = True
    feature_jd_bank: bool = True
    feature_calibration: bool = True
    feature_overrides: bool = True
    feature_share_links: bool = True
    feature_command_palette: bool = True
    feature_live_status: bool = True
    feature_deepface: bool = False         # needs requirements-vision.txt (TensorFlow, ~1 GB)
    feature_receipts: bool = True          # receipts_v1: unverified lines, heat strip, timeline markers, focus mode
    feature_trust: bool = True             # trust_v1: hash-chained audit log checks, signed reports, /verify

    # Report signing (Ed25519). Base64 of the 32-byte private key; never stored in the database.
    # Generate one with: python -m app.trust keygen. In development a key file is created if this is empty.
    signing_private_key: str = ""
    signing_key_file: str = "./.signing-key"

    # File storage: "local" disk, or "s3" for any S3-compatible store (Cloudflare R2, AWS S3, Backblaze B2)
    storage_backend: str = "local"
    upload_dir: str = "./uploads"
    s3_bucket: str | None = None
    s3_endpoint_url: str | None = None
    s3_region: str = "auto"
    s3_access_key_id: str | None = None
    s3_secret_access_key: str | None = None
    max_upload_mb: int = 50
    allow_local_storage: bool = False

    # Data retention (DPDP Act 2023 / GDPR storage limitation)
    retention_audio_days: int = 30
    retention_recording_days: int = 90

    # CORS and proxy
    cors_origins: str = "http://localhost:5173,http://localhost:3000,http://localhost:8080"
    trust_proxy: bool = True

    # Rate limits (requests per window, per client IP)
    rate_limit_auth: str = "10/60"     # login, register, password reset
    rate_limit_ai: str = "40/60"       # answer scoring, uploads

    # Email. If smtp_host is empty, emails are logged instead of sent.
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str = "SmartHire AI <no-reply@smarthire.local>"
    smtp_use_ssl: bool = False

    # First admin and demo data
    seed_demo: bool = True
    admin_email: str = "admin@smarthire.ai"
    admin_password: str = DEFAULT_ADMIN_PASSWORD
    admin_name: str = "Meghna Pillai"

    # Company / legal
    company_name: str = "SmartHire AI"
    support_email: str = "support@smarthire.local"
    grievance_officer: str = "Grievance Officer"

    sentry_dsn: str | None = None
    run_scheduler: bool = True

    @property
    def feature_flags(self) -> dict[str, bool]:
        return {k[len("feature_"):]: bool(v) for k, v in self.model_dump().items() if k.startswith("feature_")}

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def setup_checklist(self) -> list[dict]:
        """Readiness as short items for the admin Setup pill. Required items gate production; the rest improve it."""
        def item(key: str, label: str, ok: bool, fix: str, required: bool = True) -> dict:
            return {"key": key, "label": label, "ok": ok, "fix": fix, "required": required}
        return [
            item("signing", "Signing key", not self.feature_trust or bool(self.signing_private_key), "python -m app.trust keygen"),
            item("jwt", "Session secret", self.jwt_secret != DEFAULT_SECRET and len(self.jwt_secret) >= 32, "JWT_SECRET, 32+ random characters"),
            item("admin", "Admin password", self.admin_password != DEFAULT_ADMIN_PASSWORD, "ADMIN_PASSWORD"),
            item("demo", "Demo accounts off", not self.seed_demo, "SEED_DEMO=false"),
            item("db", "PostgreSQL", not self.database_url.startswith("sqlite"), "DATABASE_URL=postgresql://..."),
            item("storage", "Object storage", self.storage_backend != "local" or self.allow_local_storage, "STORAGE_BACKEND=s3"),
            item("llm", "Language model", bool(self.groq_api_key or self.openai_api_key or self.anthropic_api_key or self.ollama_url),
                 "GROQ_API_KEY (free)", required=False),
            item("email", "Email delivery", bool(self.smtp_host), "SMTP_HOST", required=False),
        ]

    def production_problems(self) -> list[str]:
        """Settings that must be fixed before running in production."""
        p = []
        if self.feature_trust and not self.signing_private_key:
            p.append("SIGNING_PRIVATE_KEY is not set. Generate one with: python -m app.trust keygen")
        if self.jwt_secret == DEFAULT_SECRET or len(self.jwt_secret) < 32:
            p.append("JWT_SECRET must be a random string of at least 32 characters")
        if self.admin_password == DEFAULT_ADMIN_PASSWORD:
            p.append("ADMIN_PASSWORD must be changed from the default")
        if self.seed_demo:
            p.append("SEED_DEMO must be false (demo accounts have public passwords)")
        if self.database_url.startswith("sqlite"):
            p.append("DATABASE_URL must point to PostgreSQL (SQLite is single-server and loses data on redeploy)")
        if self.storage_backend == "local" and not self.allow_local_storage:
            p.append("STORAGE_BACKEND should be s3 (local disk is wiped on most cloud redeploys); set ALLOW_LOCAL_STORAGE=true to override")
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
