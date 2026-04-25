"""
SIRA Ranking Engine - Multi-factor paper relevance scoring
"""
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core.config import settings
from services.feature_extractor import FeatureExtractor
from services.ranker import PaperRanker
from api.routes import router as ranking_router, get_ranker, get_feature_extractor

logger = structlog.get_logger()

_ranker: PaperRanker | None = None
_feature_extractor: FeatureExtractor | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: initialise ranking services."""
    global _ranker, _feature_extractor

    logger.info("Starting SIRA Ranking Engine", version=settings.VERSION)

    _feature_extractor = FeatureExtractor(
        recency_decay_days=settings.RECENCY_DECAY_DAYS,
        default_venue_prestige=settings.DEFAULT_VENUE_PRESTIGE,
    )

    _ranker = PaperRanker(
        model_path=settings.MODEL_PATH,
        ab_test_enabled=settings.AB_TEST_ENABLED,
        ab_test_split=settings.AB_TEST_SPLIT,
        recency_decay_days=settings.RECENCY_DECAY_DAYS,
        default_venue_prestige=settings.DEFAULT_VENUE_PRESTIGE,
    )

    app.dependency_overrides[get_ranker] = lambda: _ranker
    app.dependency_overrides[get_feature_extractor] = lambda: _feature_extractor

    logger.info("Ranking Engine ready", model_loaded=_ranker._model is not None)

    yield

    logger.info("Shutting down SIRA Ranking Engine")


app = FastAPI(
    title="SIRA Ranking Engine",
    description="Multi-factor paper relevance scoring service",
    version=settings.VERSION,
    lifespan=lifespan,
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ranking_router, prefix="/rank", tags=["ranking"])


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": settings.SERVICE_NAME,
        "version": settings.VERSION,
    }


@app.get("/")
async def root():
    return {
        "message": "SIRA Ranking Engine",
        "version": settings.VERSION,
        "docs": "/docs" if settings.DEBUG else "Documentation disabled in production",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8004,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower(),
    )
