import ssl
from collections.abc import AsyncIterator
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from fastapi import Request
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings

CONNECT_TIMEOUT_SECONDS = 10

_LOCAL_DB_HOSTS = {"localhost", "127.0.0.1", "::1", "db", "postgres"}
_SSL_REQUIRE_VALUES = {"require", "verify-ca", "verify-full", "true", "1"}
_SSL_DISABLE_VALUES = {"disable", "false", "0"}


def prepare_asyncpg_engine_config(
    database_url: str,
    *,
    db_ssl_mode: str = "auto",
    connect_timeout: int = CONNECT_TIMEOUT_SECONDS,
) -> tuple[str, dict[str, Any]]:
    """Normalize PostgreSQL URL and build asyncpg connect_args compatible with Supabase Pooler.

    asyncpg does not accept ``sslmode=...`` or ``pgbouncer=...`` query parameters in the DSN;
    they are converted into explicit ``connect_args`` including verified TLS when connecting
    to Supabase or when SSL is requested.
    """
    parts = urlsplit(database_url)
    host = (parts.hostname or "").lower()
    port = parts.port

    raw_params = parse_qsl(parts.query, keep_blank_values=True)
    url_ssl_val = ""
    kept_params: list[tuple[str, str]] = []
    for k, v in raw_params:
        kl = k.lower()
        if kl in {"sslmode", "ssl"}:
            url_ssl_val = v.lower()
        elif kl in {"pgbouncer", "statement_cache_size"}:
            continue
        else:
            kept_params.append((k, v))

    clean_url = urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urlencode(kept_params), parts.fragment)
    )

    connect_args: dict[str, Any] = {"timeout": connect_timeout}

    is_supabase_host = host.endswith(".supabase.com") or host.endswith(".supabase.co")
    use_ssl = False
    if db_ssl_mode == "disable" or url_ssl_val in _SSL_DISABLE_VALUES:
        use_ssl = False
    elif (
        db_ssl_mode == "require"
        or url_ssl_val in _SSL_REQUIRE_VALUES
        or (db_ssl_mode == "auto" and is_supabase_host and host not in _LOCAL_DB_HOSTS)
    ):
        use_ssl = True

    if use_ssl:
        connect_args["ssl"] = ssl.create_default_context()

    # Transaction pooler (port 6543) does not support prepared statements across checkouts.
    if host.endswith(".pooler.supabase.com") and port == 6543:
        connect_args["statement_cache_size"] = 0

    return clean_url, connect_args


def create_engine(settings: Settings) -> AsyncEngine:
    clean_url, connect_args = prepare_asyncpg_engine_config(
        settings.database_url.get_secret_value(),
        db_ssl_mode=settings.db_ssl_mode,
        connect_timeout=CONNECT_TIMEOUT_SECONDS,
    )
    return create_async_engine(
        clean_url,
        echo=settings.db_echo,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_recycle=settings.db_pool_recycle_seconds,
        pool_pre_ping=True,
        connect_args=connect_args,
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """One session per request. Services commit explicitly; uncommitted work is rolled back."""
    async with request.app.state.session_factory() as session:
        yield session
