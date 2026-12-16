import asyncio
import json
import logging
import time
import uuid
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import text, update

from . import providers
from .config import settings
from .database import Base, SessionLocal, engine
from .models import Answer, InterviewSession, User, utcnow
from .pipeline import rubric
from .pipeline.jobs import Worker
from .routers import admin, analytics, auth, interviews, jobs, recruiter, recruiter_tools, resumes, share, verify
from .security import hash_password
from .services import storage
from .services.llm import llm
from .services.notify import notify


class JsonFormatter(logging.Formatter):
    def format(self, r: logging.LogRecord) -> str:
        d = {"ts": self.formatTime(r), "level": r.levelname, "logger": r.name, "msg": r.getMessage()}
        for k in ("request_id", "path", "status", "ms", "method"):
            if hasattr(r, k):
                d[k] = getattr(r, k)
        if r.exc_info:
            d["exc"] = self.formatException(r.exc_info)
        return json.dumps(d)


_handler = logging.StreamHandler()
_handler.setFormatter(JsonFormatter() if settings.is_production else logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
logging.basicConfig(level=logging.INFO, handlers=[_handler], force=True)
log = logging.getLogger("smarthire")

if settings.sentry_dsn:
    try:
        import sentry_sdk

        sentry_sdk.init(dsn=settings.sentry_dsn, traces_sample_rate=0.1, environment=settings.environment,
                        send_default_pii=False)  # type: ignore[call-arg]
    except ImportError:
        log.warning("SENTRY_DSN set but sentry-sdk is not installed")


def check_production() -> None:
    problems = settings.production_problems()
    if settings.is_production and problems:
        raise RuntimeError("Refusing to start in production:\n - " + "\n - ".join(problems))
    for p in problems:
        log.warning("Not production ready: %s", p)


def migrate() -> None:
    if not settings.run_migrations:
        return
    ini = Path(__file__).resolve().parent.parent / "alembic.ini"
    if ini.exists():
        from alembic import command
        from alembic.config import Config

        cfg = Config(str(ini))
        cfg.set_main_option("script_location", str(ini.parent / "migrations"))
        command.upgrade(cfg, "head")
    else:  # fallback for minimal installs
        Base.metadata.create_all(bind=engine)


def seed() -> None:
    from sqlalchemy.exc import IntegrityError

    try:
        _seed()
    except IntegrityError:  # another worker seeded first
        pass


def _seed() -> None:
    with SessionLocal() as db:
        if not db.query(User).filter(User.role == "admin").first():
            db.add(User(email=settings.admin_email.lower(), name=settings.admin_name, role="admin",
                        hashed_password=hash_password(settings.admin_password), consent_at=utcnow()))
            log.info("Created first admin %s", settings.admin_email)
        if settings.seed_demo and not settings.is_production:
            for email, name, role, pw in [("recruiter@smarthire.ai", "Kunal Bose", "recruiter", "Recruiter@123"),
                                          ("candidate@smarthire.ai", "Riya Sharma", "candidate", "Candidate@123")]:
                if not db.query(User).filter(User.email == email).first():
                    db.add(User(email=email, name=name, role=role, hashed_password=hash_password(pw), consent_at=utcnow()))
        db.commit()


def send_due_reminders() -> int:
    """Idempotent across workers: a reminder is sent only by the worker whose UPDATE claims it."""
    sent = 0
    with SessionLocal() as db:
        soon = utcnow() + timedelta(minutes=30)
        due = (db.query(InterviewSession.id).filter(
            InterviewSession.status == "scheduled", InterviewSession.reminder_sent.is_(False),
            InterviewSession.scheduled_at.isnot(None), InterviewSession.scheduled_at <= soon).all())
        for (sid,) in due:
            res = db.execute(update(InterviewSession).where(InterviewSession.id == sid, InterviewSession.reminder_sent.is_(False))
                             .values(reminder_sent=True))
            claimed = int(getattr(res, "rowcount", 0) or 0)
            db.commit()
            if not claimed:
                continue
            s = db.get(InterviewSession, sid)
            if s is None:
                continue
            u = db.get(User, s.user_id)
            if u and u.is_active:
                notify(db, u, f"Reminder: '{s.title}' starts soon",
                       f"Your interview is scheduled for {s.scheduled_at:%d %b %Y, %H:%M} UTC. Check your camera and microphone beforehand.",
                       "reminder", f"/interview/{s.id}", email=True)
                sent += 1
    return sent


def apply_retention() -> int:
    """Deletes raw audio and video after the retention period; scores and transcripts stay."""
    removed = 0
    with SessionLocal() as db:
        cut_audio = utcnow() - timedelta(days=settings.retention_audio_days)
        for a in db.query(Answer).filter(Answer.audio_path.isnot(None), Answer.created_at < cut_audio).limit(500):
            storage.delete(a.audio_path)
            a.audio_path = None
            removed += 1
        cut_rec = utcnow() - timedelta(days=settings.retention_recording_days)
        for s in db.query(InterviewSession).filter(InterviewSession.recording_path.isnot(None),
                                                   InterviewSession.created_at < cut_rec).limit(200):
            storage.delete(s.recording_path)
            s.recording_path = None
            removed += 1
        db.commit()
    return removed


async def scheduler() -> None:
    last_retention = 0.0
    while True:
        try:
            await asyncio.to_thread(send_due_reminders)
            if time.time() - last_retention > 3600:
                n = await asyncio.to_thread(apply_retention)
                if n:
                    log.info("Retention removed %s media files", n)
                last_retention = time.time()
        except Exception as exc:
            log.warning("Scheduler error: %s", exc)
        await asyncio.sleep(60)


@asynccontextmanager
async def lifespan(app: FastAPI):
    check_production()
    if storage.using_s3():
        storage.check()
    else:
        Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    migrate()
    seed()
    with SessionLocal() as db:
        rubric.ensure_rubric(db)
        from . import trust

        trust.seal_unsealed(db)
    if settings.seed_demo and not settings.is_production:
        from .seed import seed_if_empty

        seed_if_empty()
    from .pipeline import backfill

    backfill.run_once()
    providers.warm_up()
    worker = None
    if settings.run_worker:
        worker = Worker()
        worker.start(settings.worker_concurrency)
    log.info("Started: env=%s ai=%s (%s) whisper=%s storage=%s", settings.environment, llm.provider(), llm.model_name(),
             llm.whisper_available, settings.storage_backend)
    task = asyncio.create_task(scheduler()) if settings.run_scheduler else None
    yield
    if task:
        task.cancel()
    if worker:
        worker.stop()


app = FastAPI(title=f"{settings.app_name} API", version="1.1.0", lifespan=lifespan,
              description="Mock interview practice and evidence-based candidate assessment",
              docs_url=None if settings.is_production else "/docs", redoc_url=None,
              openapi_url=None if settings.is_production else "/openapi.json")
app.add_middleware(GZipMiddleware, minimum_size=1024)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_list, allow_credentials="*" not in settings.cors_list,
                   allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["Authorization", "Content-Type", "X-Requested-With"])

CSP = ("default-src 'self'; "
       "script-src 'self' 'wasm-unsafe-eval' https://accounts.google.com/gsi/client; "
       "style-src 'self' 'unsafe-inline' https://accounts.google.com/gsi/style; "
       "font-src 'self'; img-src 'self' data: blob: https:; media-src 'self' blob:; "
       "connect-src 'self' https://storage.googleapis.com https://accounts.google.com/gsi/; "
       "frame-src https://accounts.google.com/gsi/; worker-src 'self' blob:; object-src 'none'; base-uri 'self'; "
       "form-action 'self'; frame-ancestors 'none'")


@app.middleware("http")
async def security_and_logging(request: Request, call_next):
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
    start = time.perf_counter()
    response = await call_next(request)
    ms = round((time.perf_counter() - start) * 1000, 1)
    h = response.headers
    h["X-Request-ID"] = rid
    h["X-Content-Type-Options"] = "nosniff"
    h["X-Frame-Options"] = "DENY"
    h["Referrer-Policy"] = "strict-origin-when-cross-origin"
    h["Permissions-Policy"] = "camera=(self), microphone=(self), geolocation=(), payment=()"
    h["Cross-Origin-Opener-Policy"] = "same-origin-allow-popups"
    if request.url.path.startswith("/api/"):
        h["Cache-Control"] = "no-store"
    else:
        h["Content-Security-Policy"] = CSP
    if settings.is_production:
        h["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if request.url.path.startswith("/api/") and request.url.path not in ("/api/health", "/api/ready"):
        log.info("request", extra={"request_id": rid, "method": request.method, "path": request.url.path,
                                   "status": response.status_code, "ms": ms})
    return response


for r in (auth.router, resumes.router, interviews.router, jobs.router, share.router, analytics.router, recruiter.router,
          recruiter_tools.router, admin.router, verify.router):
    app.include_router(r)


@app.get("/api/health")
def health():
    """Liveness: the process is up."""
    return {"status": "ok"}


@app.get("/api/ready")
def ready():
    """Readiness: database and storage reachable."""
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
        store = storage.check()
    except Exception as exc:
        log.warning("Readiness failed: %s", exc)
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return {"status": "ok", "storage": store, "providers": providers.status()}


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log.exception("Unhandled error on %s", request.url.path)
    return JSONResponse({"detail": "Something went wrong on the server. Please try again."}, status_code=500)


# Serve the built React app when it is copied into ./static (single-container deployment)
STATIC = Path(__file__).resolve().parent.parent / "static"
if STATIC.exists():
    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if full_path.startswith("api/"):
            return JSONResponse({"detail": "Not found"}, status_code=404)
        f = (STATIC / full_path).resolve()
        if full_path and f.is_file() and STATIC in f.parents:
            resp = FileResponse(f)
            if "/assets/" in f.as_posix():
                resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
            return resp
        resp = FileResponse(STATIC / "index.html")
        resp.headers["Cache-Control"] = "no-cache"
        return resp
