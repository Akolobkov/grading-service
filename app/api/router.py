from fastapi import APIRouter

from app.api import health, submissions, analytics, recommendations

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(submissions.router)
api_router.include_router(analytics.router)
api_router.include_router(recommendations.router)