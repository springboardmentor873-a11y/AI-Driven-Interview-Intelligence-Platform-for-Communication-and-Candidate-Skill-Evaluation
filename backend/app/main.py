
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.db.database import engine, Base

# Import models
from app.models.user import User
from app.models.email_otp import EmailOTP
from app.models.resume import Resume
from app.models.activity_log import ActivityLog
from app.models.platform_setting import PlatformSetting

from app.models.interview import InterviewSession, InterviewAnswer
from app.models.interview_evaluation import InterviewEvaluation
from app.models.interview_recording import InterviewRecording
from app.models.recruiter_candidate_assignment import (
    RecruiterCandidateAssignment,
)

from app.models.interview_template import InterviewTemplate
from app.models.notification import Notification

# Import routers
from app.routes.auth import router as auth_router
from app.routes.resumes import router as resumes_router
from app.routes.interviews import router as interviews_router
from app.routes.speech import router as speech_router
from app.routes.recordings import router as recordings_router
from app.routes.emotion import router as emotion_router
from app.routes.admin import router as admin_router
from app.routes.interview_templates import router as interview_templates_router
from app.routes.notifications import router as notifications_router
app = FastAPI(
    title="SmartHire AI",
    description="AI-powered recruitment platform",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://smarthire-frontend-ebon.vercel.app",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def create_database_tables():
    Base.metadata.create_all(bind=engine)


# Register routers
app.include_router(auth_router)
app.include_router(resumes_router)
app.include_router(interviews_router)
app.include_router(speech_router)
app.include_router(recordings_router)
app.include_router(emotion_router)
app.include_router(admin_router)
app.include_router(interview_templates_router)
app.include_router(notifications_router)


@app.get("/")
def home():
    return {"message": "Welcome to SmartHire AI API"}


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "application": "SmartHire AI",
        "message": "Backend is running successfully"
    }


@app.get("/api/db-check")
def database_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "success",
            "database": "PostgreSQL",
            "message": "Database connected successfully"
        }

    except Exception as error:
        return {
            "status": "error",
            "message": str(error)
        }
