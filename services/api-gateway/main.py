"""
SIRA API Gateway - Main FastAPI application
"""
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware

from api.v1.router import api_router
from core.config import settings
from core.database import close_db, init_db
from middleware.logging import LoggingMiddleware
from middleware.rate_limit import RateLimitMiddleware

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: initialise and tear down all connections."""
    logger.info("Starting SIRA API Gateway")
    await init_db()
    yield
    logger.info("Shutting down SIRA API Gateway")
    await close_db()


app = FastAPI(
    title="SIRA API Gateway",
    description=(
        "Self-Initiated Research Agent – API Gateway.\n\n"
        "Provides authentication, paper search, and proxying to downstream services."
    ),
    version="1.0.0",
    lifespan=lifespan,
    # Always expose OpenAPI docs (restrict via NGINX in production)
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# ── Middleware (applied in reverse order) ──────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_HOSTS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=settings.ALLOWED_HOSTS,
)

app.add_middleware(RateLimitMiddleware)
app.add_middleware(LoggingMiddleware)

# ── Routes ─────────────────────────────────────────────────────────────────
app.include_router(api_router, prefix="/api/v1")


@app.get("/health", tags=["health"])
async def root_health():
    """Lightweight liveness probe (no DB calls)."""
    return {"status": "healthy", "service": "api-gateway"}


@app.get("/", tags=["meta"])
async def root():
    return {
        "message": "SIRA API Gateway",
        "version": "1.0.0",
        "docs": "/docs",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower(),
    )
