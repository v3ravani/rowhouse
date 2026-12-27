"""API v1 router registry."""

from fastapi import APIRouter

from app.api.v1.ai import router as ai_router
from app.api.v1.analytics import router as analytics_router
from app.api.v1.cleaning import router as cleaning_router
from app.api.v1.datasets import router as datasets_router
from app.api.v1.exports import router as exports_router
from app.api.v1.health import router as health_router
from app.api.v1.projects import router as projects_router

api_router = APIRouter()
api_router.include_router(health_router, tags=["health"])
api_router.include_router(projects_router, tags=["projects"])
api_router.include_router(datasets_router, tags=["datasets"])
api_router.include_router(analytics_router, tags=["analytics"])
api_router.include_router(cleaning_router, tags=["cleaning"])
api_router.include_router(ai_router, tags=["ai"])
api_router.include_router(exports_router, tags=["exports"])
