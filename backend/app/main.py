import asyncio
import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from sqlalchemy import text
from .cache import redis_ping
from .config import settings
from .db import Base, SessionLocal, engine
from .rubric import PARAMS, WEIGHTS
from .routers import analytics, auth, interviews, resumes
from .security import cleanup_expired_tokens

if settings.environment == "production":
    logging.basicConfig(
        level=logging.INFO,
        format='{"time":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","message":"%(message)s"}',
    )


async def _reminder_loop():
    while True:
        await asyncio.sleep(max(15, settings.reminder_interval_seconds))
        try:
            with SessionLocal() as db:
                analytics.process_reminders(db)
        except Exception:
            pass


@asynccontextmanager
async def lifespan(app):
    if settings.auto_create_tables: Base.metadata.create_all(engine)  # dev only; use `alembic upgrade head` in prod
    os.makedirs(settings.media_dir, exist_ok=True)
    try:
        with SessionLocal() as db:
            cleanup_expired_tokens(db)
    except Exception:
        pass
    task = asyncio.create_task(_reminder_loop()) if settings.reminder_interval_seconds > 0 else None
    try:
        yield
    finally:
        if task:
            task.cancel()


app = FastAPI(title="SmartHire AI", version="0.1.0", lifespan=lifespan)
_trusted = [h.strip() for h in settings.trusted_hosts.split(",") if h.strip()]
if _trusted and _trusted != ["*"]:
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=_trusted)
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.cors_origins.split(",")], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(self), microphone=(self)")
    if settings.environment == "production":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


for r in (auth.router, resumes.router, interviews.router, analytics.router): app.include_router(r)


@app.get("/api/health")
def health(): return {"status": "ok"}


@app.get("/api/ready")
def ready():
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(503, f"Database unavailable: {exc}") from exc
    redis_status = "disabled"
    if settings.redis_url:
        if not redis_ping():
            raise HTTPException(503, "Redis unavailable")
        redis_status = "ok"
    return {"status": "ready", "database": "ok", "redis": redis_status, "environment": settings.environment}


@app.get("/api/rubric")
def rubric():
    return {"weights_percent": WEIGHTS, "parameters": PARAMS, "source": "SmartHire AI spec PDF section 7",
            "bands": {"Excellent": "90-100", "Good": "75-89", "Average": "60-74", "Needs Improvement": "40-59", "Poor": "<40"}}
