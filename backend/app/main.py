import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.auth.email import create_email_sender
from app.core.config import Settings, get_settings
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


def _mount_frontend_spa(app: FastAPI, settings: Settings) -> None:
    """Serve built Vite SPA assets in unified single-container cloud deployments."""
    raw_dir = settings.static_dist_dir.strip()
    if not raw_dir:
        return
    dist_dir = Path(raw_dir).resolve()
    index_html = dist_dir / "index.html"
    if not dist_dir.is_dir() or not index_html.is_file():
        return

    assets_dir = dist_dir / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="spa-assets")

    @app.api_route("/{full_path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    async def serve_spa(full_path: str) -> FileResponse:
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        if full_path:
            target = (dist_dir / full_path).resolve()
            if target.is_relative_to(dist_dir) and target.is_file():
                return FileResponse(target)
        return FileResponse(
            index_html,
            headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
        )


def _configure_app_logging(settings: Settings) -> None:
    """Ensure sanitized app.* diagnostics appear in container logs without breaking pytest."""
    if settings.environment == "test":
        return
    app_logger = logging.getLogger("app")
    if not app_logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")
        )
        app_logger.addHandler(handler)
    app_logger.setLevel(logging.INFO)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""

    settings = get_settings()
    _configure_app_logging(settings)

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
    app.state.email_sender = create_email_sender(settings)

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

    # Allow Google Identity Services popups/postMessage on served document pages
    @app.middleware("http")
    async def add_coop_header(request: Request, call_next):
        response = await call_next(request)
        if not request.url.path.startswith("/api/"):
            content_type = response.headers.get("content-type", "")
            if content_type.startswith("text/html") or not content_type:
                response.headers.setdefault(
                    "Cross-Origin-Opener-Policy", "same-origin-allow-popups"
                )
        return response

    # Register API routes before SPA fallback
    app.include_router(api_router, prefix="/api/v1")
    _mount_frontend_spa(app, settings)

    return app


app = create_app()
