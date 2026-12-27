import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, Request, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.database import engine, get_db, Base, init_db, check_db_connection
from app.routes import api_router
from app.web_routes import router as web_router
from app.middleware.logging_middleware import RequestLoggingMiddleware

# Configure structured logging
log_level = getattr(logging, (settings.LOG_LEVEL or "INFO").upper(), logging.INFO)
logging.basicConfig(
    level=log_level,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("smarthire_ai")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application Lifespan Event:
    Initializes database tables on startup (warn if default SECRET_KEY is used in production)
    and handles graceful cleanup on shutdown.
    """
    logger.info(f"Starting {settings.PROJECT_NAME} (env={settings.ENVIRONMENT})...")
    if settings.ENVIRONMENT.lower() == "production" and "change_in_production" in settings.SECRET_KEY:
        logger.warning("SECURITY WARNING: Default SECRET_KEY detected in production! Set a strong random SECRET_KEY env var.")
    init_db()
    yield
    logger.info(f"Shutting down {settings.PROJECT_NAME}...")


# FastAPI Application Instance
app = FastAPI(
    title=settings.PROJECT_NAME,
    description="SmartHire AI Backend – AI-Powered Mock Interview & Candidate Assessment Platform.",
    version="1.0.0",
    docs_url="/docs" if settings.ENABLE_DOCS else None,
    redoc_url="/redoc" if settings.ENABLE_DOCS else None,
    lifespan=lifespan,
)


# Global Unhandled Exception Handler (never leak internal stack traces to clients)
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception(f"Unhandled error on {request.method} {request.url.path}: {exc}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An unexpected server error occurred. Please try again later."},
    )


# Custom Request Logging Middleware
app.add_middleware(RequestLoggingMiddleware)

# Cross-Origin Resource Sharing (CORS) Middleware
allowed_origins = [o for o in settings.CORS_ORIGINS if o != "*"] if settings.ENVIRONMENT.lower() == "production" else settings.CORS_ORIGINS
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)

# Mount all Milestone 1 API routes (/api/v1/auth, /api/v1/users, /api/v1/resumes)
app.include_router(api_router, prefix=settings.API_V1_STR)

# Mount Frontend Website Routes (Serves Google Stitch AI UI screens directly)
app.include_router(web_router)


# ==========================================
# Health Check & Service Status Endpoints
# ==========================================

@app.get("/api/status", tags=["Health & Status"])
def api_service_status():
    """Service status endpoint: General service health and API version."""
    return {
        "status": "online",
        "project": settings.PROJECT_NAME,
        "version": "1.0.0",
        "milestone": "Milestone 1 (PostgreSQL, Auth, RBAC, Profiles, Resumes)",
        "docs_url": "/docs",
        "redoc_url": "/redoc",
    }


@app.get("/health", tags=["Health & Status"])
def health_check():
    """
    Database Health Check Endpoint:
    Pings the configured PostgreSQL database, tests latency, and returns connection status.
    """
    db_health = check_db_connection()
    is_healthy = db_health["status"] == "connected"

    return {
        "api_status": "healthy" if is_healthy else "degraded",
        "database": db_health,
    }
