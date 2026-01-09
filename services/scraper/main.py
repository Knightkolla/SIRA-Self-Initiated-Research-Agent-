"""
SIRA Scraper Service - Academic paper discovery and ingestion
"""
from fastapi import FastAPI
from contextlib import asynccontextmanager
import structlog

from core.config import settings
from core.database import init_db
from api.routes import router as api_router

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    # Startup
    logger.info("Starting SIRA Scraper Service")
    init_db()
    yield
    # Shutdown
    logger.info("Shutting down SIRA Scraper Service")


app = FastAPI(
    title="SIRA Scraper Service",
    description="Academic paper discovery and ingestion service",
    version=settings.VERSION,
    lifespan=lifespan,
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
)

# Include API routes
app.include_router(api_router, prefix="/api/v1", tags=["scraper"])


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": settings.SERVICE_NAME,
        "version": settings.VERSION
    }


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "SIRA Scraper Service",
        "version": settings.VERSION,
        "docs": "/docs" if settings.DEBUG else "Documentation disabled in production"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8001,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower()
    )