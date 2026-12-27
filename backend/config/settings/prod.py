"""Production settings (Milestone 4, Day 7). Use with DJANGO_SETTINGS_MODULE=config.settings.prod.

Unlike development, these settings refuse to start when something unsafe is missing, so a mistake shows up when you
deploy instead of as a security hole later. Everything is read from environment variables (see .env.prod.example).
"""
import os

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403
from .base import BASE_DIR, DATABASES, MIDDLEWARE  # noqa: F401  (named so it is clear what is changed below)


def _env(name, default=""):
    return os.getenv(name, default).strip()


def _flag(name, default):
    return _env(name, "true" if default else "false").lower() in ("1", "true", "yes", "on")


def _list(name):
    return [item.strip() for item in _env(name).split(",") if item.strip()]


# --- things that must be set properly, or the server does not start ---------------------------------------------------
DEBUG = False

_problems = []
SECRET_KEY = _env("DJANGO_SECRET_KEY")
if len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 12 or SECRET_KEY.lower().startswith(("dev", "change", "insecure", "secret", "example")):
    _problems.append(
        "DJANGO_SECRET_KEY must be a long random value (at least 50 characters). It signs every login token, so anyone who knows it "
        'can sign in as anyone. Make one with: python -c "import secrets; print(secrets.token_urlsafe(64))"'
    )
ALLOWED_HOSTS = _list("DJANGO_ALLOWED_HOSTS")
if not ALLOWED_HOSTS or "*" in ALLOWED_HOSTS:
    _problems.append("DJANGO_ALLOWED_HOSTS must list the real address(es) of the site, like smarthire.example.com. A bare * is not accepted.")
if not _env("DB_NAME"):
    _problems.append("DB_NAME (with DB_USER, DB_PASSWORD, DB_HOST) must be set. Production uses PostgreSQL, never the SQLite file.")
if _problems:
    raise ImproperlyConfigured("The production settings are not safe to start with:\n - " + "\n - ".join(_problems))

# --- addresses -------------------------------------------------------------------------------------------------------
# With the bundled nginx the app and the API share one address, so no cross-site access is needed unless you add some.
CORS_ALLOWED_ORIGINS = _list("CORS_ORIGINS")
CSRF_TRUSTED_ORIGINS = _list("CSRF_TRUSTED_ORIGINS")

# --- https and browser safety ----------------------------------------------------------------------------------------
_secure = _flag("DJANGO_SECURE_SSL", True)
if _secure:
    # The load balancer or nginx in front handles https and says so in this header
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(_env("DJANGO_HSTS_SECONDS", "31536000"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = _flag("DJANGO_HSTS_SUBDOMAINS", False)
    SECURE_HSTS_PRELOAD = _flag("DJANGO_HSTS_PRELOAD", False)
    # These two are choices, not mistakes: they also lock every other subdomain to https, and "preload" is very hard to
    # undo. They stay off until you turn them on with DJANGO_HSTS_SUBDOMAINS / DJANGO_HSTS_PRELOAD, so do not warn about them.
    SILENCED_SYSTEM_CHECKS = (["security.W005"] if not SECURE_HSTS_INCLUDE_SUBDOMAINS else []) + (["security.W021"] if not SECURE_HSTS_PRELOAD else [])
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"

# --- database --------------------------------------------------------------------------------------------------------
DATABASES["default"]["CONN_MAX_AGE"] = 60            # keep connections for a minute instead of reconnecting on every request
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True    # and check one is still alive before using it
DATABASES["default"].setdefault("OPTIONS", {})["connect_timeout"] = 10
if _env("DB_SSLMODE"):
    DATABASES["default"]["OPTIONS"]["sslmode"] = _env("DB_SSLMODE")

# --- static files and cache ------------------------------------------------------------------------------------------
STATIC_ROOT = BASE_DIR / "staticfiles"
MIDDLEWARE = list(MIDDLEWARE)
MIDDLEWARE.insert(MIDDLEWARE.index("django.middleware.security.SecurityMiddleware") + 1, "whitenoise.middleware.WhiteNoiseMiddleware")
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
# The login, AI and report rate limits count requests in the cache. The default cache is private to each server process,
# so with several workers every limit would be several times too generous. The database cache is shared by all of them.
CACHES = {"default": {"BACKEND": "django.core.cache.backends.db.DatabaseCache", "LOCATION": "django_cache"}}

# --- logs (to the console, where Docker and the cloud collect them) -------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": _env("LOG_LEVEL", "INFO").upper()},
    "loggers": {
        "django.request": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "django.security": {"handlers": ["console"], "level": "WARNING", "propagate": False},
    },
}

# --- error monitoring (only when SENTRY_DSN is set) -----------------------------------------------------------------
from config.sentry import init_sentry  # noqa: E402

SENTRY_ENABLED = init_sentry(
    _env("SENTRY_DSN"), environment=_env("SENTRY_ENVIRONMENT", "production"), release=_env("APP_VERSION", "unknown"),
    traces_sample_rate=float(_env("SENTRY_TRACES_SAMPLE_RATE", "0") or 0),
)
