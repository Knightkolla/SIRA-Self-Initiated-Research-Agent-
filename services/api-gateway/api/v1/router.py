"""
API v1 router - Main API routes
"""
from fastapi import APIRouter

api_router = APIRouter()


@api_router.get("/status")
async def api_status():
    """API status endpoint"""
    return {
        "status": "operational",
        "version": "1.0.0",
        "api_version": "v1"
    }


# TODO: Add route imports when other endpoints are implemented
# from .endpoints import auth, search, papers, reports
# api_router.include_router(auth.router, prefix="/auth", tags=["authentication"])
# api_router.include_router(search.router, prefix="/search", tags=["search"])
# api_router.include_router(papers.router, prefix="/papers", tags=["papers"])
# api_router.include_router(reports.router, prefix="/reports", tags=["reports"])