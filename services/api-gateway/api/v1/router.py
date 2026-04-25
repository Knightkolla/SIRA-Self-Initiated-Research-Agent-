"""
API v1 router
"""
from fastapi import APIRouter

from api.v1 import auth, health, papers

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["authentication"])
api_router.include_router(papers.router, prefix="/papers", tags=["papers"])
api_router.include_router(health.router, prefix="/health", tags=["health"])


@api_router.get("/status", tags=["meta"])
async def api_status():
    """API status endpoint."""
    return {"status": "operational", "version": "1.0.0", "api_version": "v1"}
