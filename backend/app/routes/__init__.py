from fastapi import APIRouter
from app.routes.auth import router as auth_router
from app.routes.users import router as users_router
from app.routes.resumes import router as resumes_router
from app.routes.interviews import router as interviews_router
from app.routes.notifications import router as notifications_router
from app.routes.jobs import router as jobs_router
from app.routes.feedback import router as feedback_router
from app.routes.admin_analytics import router as admin_analytics_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(resumes_router)
api_router.include_router(interviews_router)
api_router.include_router(notifications_router)
api_router.include_router(jobs_router)
api_router.include_router(feedback_router)
api_router.include_router(admin_analytics_router)

__all__ = ["api_router"]
