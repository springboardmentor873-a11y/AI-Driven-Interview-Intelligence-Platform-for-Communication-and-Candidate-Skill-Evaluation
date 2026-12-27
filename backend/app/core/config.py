import secrets
from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "SmartHire AI"
    environment: Literal["development", "test", "production"] = "development"
    static_dist_dir: str = ""
    demo_mode: bool = False
    registration_mode: Literal["auto", "open", "invite_only", "closed"] = "auto"
    demo_allowed_emails: str = ""
    demo_invite_code: SecretStr = SecretStr("")

    database_url: SecretStr
    db_pool_size: int = 5
    db_max_overflow: int = 10
    db_pool_recycle_seconds: int = Field(300, ge=30, le=3600)
    db_ssl_mode: Literal["auto", "require", "disable"] = "auto"
    db_echo: bool = False

    cors_origins: str = ""
    frontend_url: str = "http://localhost:5173"

    # --- Google OAuth ---
    google_client_id: str = ""
    google_certs_url: str = "https://www.googleapis.com/oauth2/v3/certs"
    google_auth_timeout_seconds: float = Field(10.0, ge=2.0, le=30.0)

    # --- Google Gemini AI ---
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_timeout_seconds: int = Field(45, ge=5, le=180)

    # --- Document & Resume Storage ---
    storage_backend: Literal["local", "supabase"] = "local"
    resume_upload_dir: str = "uploads/resumes"
    max_resume_file_size_mb: int = Field(10, ge=1, le=50)
    supabase_url: str = ""
    supabase_secret_key: SecretStr = SecretStr("")
    supabase_storage_bucket: str = "resumes"
    supabase_storage_timeout_seconds: int = Field(30, ge=5, le=120)

    # --- Milestone 3: Speech & AI Monitoring ---
    max_audio_file_size_mb: int = Field(15, ge=1, le=50)
    max_audio_duration_seconds: int = Field(300, ge=10, le=1800)
    gemini_audio_timeout_seconds: int = Field(45, ge=5, le=180)
    max_video_frame_size_mb: int = Field(2, ge=1, le=10)
    face_landmarker_model_path: str = "app/ai/assets/face_landmarker.task"

    # --- Milestone 4: Outbound Email (Brevo HTTPS / SMTP) ---
    email_provider: Literal["auto", "brevo", "smtp", "none"] = "auto"
    brevo_api_key: SecretStr = SecretStr("")
    brevo_from_email: str = ""
    brevo_from_name: str = "SmartHire AI"
    brevo_timeout_seconds: float = Field(15.0, ge=1.0, le=60.0)
    smtp_host: str = ""
    smtp_port: int = Field(587, ge=1, le=65535)
    smtp_username: str = ""
    smtp_password: SecretStr = SecretStr("")
    smtp_from_email: str = ""
    smtp_from_name: str = "SmartHire AI"
    smtp_use_tls: bool = True
    smtp_use_ssl: bool = False

    # --- JWT access tokens (algorithm is fixed to HS256 in code, never configurable) ---
    jwt_secret_key: SecretStr
    jwt_issuer: str = "smarthire-ai"
    jwt_audience: str = "smarthire-ai-api"
    access_token_ttl_minutes: int = Field(15, ge=1, le=60)

    # --- Refresh sessions ---
    refresh_token_ttl_days: int = Field(7, ge=1, le=90)
    session_absolute_ttl_days: int = Field(30, ge=1, le=365)
    refresh_grace_seconds: int = Field(10, ge=0, le=60)
    refresh_cookie_name: str = "refresh_token"
    cookie_secure: bool = True  # secure by default; set COOKIE_SECURE=false for local HTTP dev
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    # --- Passwords and lockout ---
    argon2_time_cost: int = Field(3, ge=1)
    argon2_memory_cost_kib: int = Field(65536, ge=8192)
    argon2_parallelism: int = Field(4, ge=1)
    max_failed_logins: int = Field(5, ge=3, le=20)
    lockout_minutes: int = Field(15, ge=1, le=1440)
    password_reset_ttl_minutes: int = Field(30, ge=5, le=120)

    # --- Rate limits: max requests per minute per client IP, per endpoint group ---
    rate_limit_register: int = Field(5, ge=1)
    rate_limit_login: int = Field(10, ge=1)
    rate_limit_refresh: int = Field(30, ge=1)
    rate_limit_password: int = Field(5, ge=1)

    @field_validator("database_url")
    @classmethod
    def _require_asyncpg_url(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().startswith("postgresql+asyncpg://"):
            raise ValueError("DATABASE_URL must start with 'postgresql+asyncpg://'")
        return value

    @field_validator("jwt_secret_key")
    @classmethod
    def _require_strong_secret(cls, value: SecretStr) -> SecretStr:
        secret = value.get_secret_value()
        if len(secret) < 32 or "REPLACE_WITH" in secret:
            raise ValueError("JWT_SECRET_KEY must be a random value of at least 32 characters")
        return value

    @field_validator("google_client_id", mode="before")
    @classmethod
    def _normalize_google_client_id(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {"'", '"'}:
                cleaned = cleaned[1:-1].strip()
            return cleaned
        return value

    @field_validator("email_provider", mode="before")
    @classmethod
    def _normalize_email_provider(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower() or "auto"
        return value

    @field_validator("registration_mode", mode="before")
    @classmethod
    def _normalize_registration_mode(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower() or "auto"
        return value

    @field_validator("frontend_url")
    @classmethod
    def _require_http_url(cls, value: str) -> str:
        if urlsplit(value).scheme not in {"http", "https"} or not urlsplit(value).netloc:
            raise ValueError("FRONTEND_URL must be an absolute http(s) URL")
        return value.rstrip("/")

    @model_validator(mode="after")
    def _cross_field_checks(self) -> "Settings":
        if self.refresh_token_ttl_days > self.session_absolute_ttl_days:
            raise ValueError("REFRESH_TOKEN_TTL_DAYS cannot exceed SESSION_ABSOLUTE_TTL_DAYS")
        if self.cookie_samesite == "none" and not self.cookie_secure:
            raise ValueError("COOKIE_SAMESITE=none requires COOKIE_SECURE=true")
        if self.environment == "production" and not self.cookie_secure:
            raise ValueError("COOKIE_SECURE must be true in production")
        if self.storage_backend == "supabase":
            self.supabase_url = self.supabase_url.strip().rstrip("/")
            parts = urlsplit(self.supabase_url)
            if parts.scheme not in {"http", "https"} or not parts.netloc:
                raise ValueError("SUPABASE_URL must be an absolute http(s) URL")
            secret = self.supabase_secret_key.get_secret_value().strip()
            if not secret or "REPLACE_WITH" in secret or "your-secret" in secret.lower():
                raise ValueError("SUPABASE_SECRET_KEY is required when STORAGE_BACKEND=supabase")
            if not self.supabase_storage_bucket.strip():
                raise ValueError(
                    "SUPABASE_STORAGE_BUCKET is required when STORAGE_BACKEND=supabase"
                )
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def frontend_origin(self) -> str:
        parts = urlsplit(self.frontend_url)
        return f"{parts.scheme}://{parts.netloc}"

    @property
    def rate_limits(self) -> dict[str, int]:
        return {
            "register": self.rate_limit_register,
            "login": self.rate_limit_login,
            "refresh": self.rate_limit_refresh,
            "password": self.rate_limit_password,
        }

    @staticmethod
    def _is_valid_email_addr(value: str) -> bool:
        cleaned = value.strip()
        if not cleaned or any(ch.isspace() for ch in cleaned) or cleaned.count("@") != 1:
            return False
        local, domain = cleaned.split("@", 1)
        return bool(
            local and "." in domain and not domain.startswith(".") and not domain.endswith(".")
        )

    @property
    def brevo_configured(self) -> bool:
        api_key = self.brevo_api_key.get_secret_value().strip()
        if not api_key or "REPLACE_WITH" in api_key or "your-brevo" in api_key.lower():
            return False
        return self._is_valid_email_addr(self.brevo_from_email)

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host.strip() and self.smtp_from_email.strip())

    @property
    def resolved_email_provider(self) -> Literal["brevo", "smtp", "none"]:
        if self.email_provider == "none":
            return "none"
        if self.email_provider == "brevo":
            return "brevo" if self.brevo_configured else "none"
        if self.email_provider == "smtp":
            return "smtp" if self.smtp_configured else "none"
        if self.smtp_configured:
            return "smtp"
        if self.brevo_configured:
            return "brevo"
        return "none"

    @property
    def email_configured(self) -> bool:
        return self.resolved_email_provider != "none"

    @property
    def demo_allowed_email_list(self) -> list[str]:
        return [
            item.strip().lower() for item in self.demo_allowed_emails.split(",") if item.strip()
        ]

    def is_email_allowed_for_demo(self, email: str) -> bool:
        allowlist = self.demo_allowed_email_list
        if not allowlist:
            return True
        normalized = email.strip().lower()
        domain = normalized.split("@", 1)[1] if "@" in normalized else ""
        for entry in allowlist:
            if entry.startswith("@") and domain and f"@{domain}" == entry:
                return True
            if normalized == entry:
                return True
        return False

    @property
    def resolved_registration_mode(self) -> Literal["open", "invite_only", "closed"]:
        if self.registration_mode == "open":
            return "open"
        if self.registration_mode == "closed":
            return "closed"
        if self.registration_mode == "invite_only":
            return "invite_only"
        if self.is_production and self.demo_mode:
            return "invite_only" if self.has_demo_invite_code else "closed"
        return "open"

    @property
    def requires_demo_invite_code(self) -> bool:
        return self.resolved_registration_mode == "invite_only"

    @property
    def has_demo_invite_code(self) -> bool:
        return bool(self.demo_invite_code.get_secret_value().strip())

    def is_valid_demo_invite_code(self, provided_code: str | None) -> bool:
        expected = self.demo_invite_code.get_secret_value().strip()
        if not expected or not provided_code:
            return False
        return secrets.compare_digest(provided_code.strip(), expected)

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
