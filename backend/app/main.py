import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.auth.email import SmtpEmailSender, UnconfiguredEmailSender
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.rate_limit import RateLimiter
from app.db.session import create_engine, create_session_factory
from app.notifications.scheduler import run_reminder_scheduler_loop


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Manage application database resources and lightweight background scheduler."""

    settings = get_settings()
    engine = create_engine(settings)

    app.state.engine = engine
    app.state.session_factory = create_session_factory(engine)

    stop_event = asyncio.Event()
    scheduler_task: asyncio.Task[None] | None = None
    if settings.environment != "test":
        scheduler_task = asyncio.create_task(
            run_reminder_scheduler_loop(app, stop_event=stop_event)
        )

    try:
        yield
    finally:
        stop_event.set()
        if scheduler_task is not None:
            scheduler_task.cancel()
            with suppress(asyncio.CancelledError, TimeoutError):
                await asyncio.wait_for(scheduler_task, timeout=3.0)
        await engine.dispose()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""

    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else "/openapi.json",
    )

    # Application state
    app.state.rate_limiter = RateLimiter()
    app.state.email_sender = (
        SmtpEmailSender(settings) if settings.smtp_configured else UnconfiguredEmailSender()
    )

    # Register exception handlers
    register_exception_handlers(app)

    # Configure CORS
    if settings.cors_origin_list:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origin_list,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PATCH", "DELETE"],
            allow_headers=["Authorization", "Content-Type"],
        )

    # Register API routes
    app.include_router(api_router, prefix="/api/v1")

    return app


app = create_app()
