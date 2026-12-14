
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI
from sqlalchemy import text

from app.database import engine, Base

# Import all models so SQLAlchemy registers their tables
from app.models import (
    User,
    Resume,
    UserSession,
    PasswordReset,
    ResumeSkill,
    Job,
    InterviewSession,
    Application
)

# Import routers
from app.routes.auth_routes import router as auth_router
from app.routes.resume_routes import router as resume_router
from app.routes.resume_ai_routes import router as resume_ai_router
from app.routes.interview_ai_routes import router as interview_ai_router
from app.routes.jobs_routes import router as jobs_router
from app.routes.interview_sessions_routes import router as interview_sessions_router
from app.routes.applications_routes import router as applications_router
from app.routes.users import router as users_router
from app.routes.admin_recruiters import router as admin_recruiters_router
from app.routes.admin_activity_routes import router as admin_activity_router
from app.routes.admin_analytics_routes import router as admin_analytics_router


app = FastAPI(
    title="SmartHire AI",
    description="AI-Driven Interview Intelligence Platform",
    version="1.0.0"
)


# Create database tables if they do not exist
@app.on_event("startup")
def create_database_tables():
    Base.metadata.create_all(bind=engine)


# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

# Register API Routers
app.include_router(auth_router)
app.include_router(resume_router)
app.include_router(resume_ai_router)
app.include_router(interview_ai_router)
app.include_router(jobs_router)
app.include_router(interview_sessions_router)
app.include_router(applications_router)
app.include_router(users_router)
app.include_router(admin_recruiters_router)
app.include_router(admin_activity_router)
app.include_router(admin_analytics_router)

@app.get("/models-check")
def models_check():
    return {
        "tables": list(Base.metadata.tables.keys()),
        "status": "Models registered successfully"
    }


@app.get("/")
def home():
    return {
        "message": "Welcome to SmartHire AI Backend!",
        "status": "Running Successfully"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/db-check")
def database_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "message": "PostgreSQL connected successfully!",
            "database": "smarthire_ai",
            "status": "connected"
        }

    except Exception:
        return {
            "message": "Database connection failed",
            "status": "disconnected"
        }

