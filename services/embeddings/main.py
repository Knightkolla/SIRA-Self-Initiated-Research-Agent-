"""
SIRA Embeddings Service - Scientific text embedding generation
"""
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core.config import settings
from models.model_manager import ModelManager
from services.embedding_service import EmbeddingService
from api.routes import router as embeddings_router, get_embedding_service

logger = structlog.get_logger()

# Module-level service instance (populated during lifespan startup)
_embedding_service: EmbeddingService | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: initialise models and external clients."""
    global _embedding_service

    logger.info("Starting SIRA Embeddings Service", device=settings.DEVICE)

    # Build ModelManager (lazy – models load on first use)
    model_manager = ModelManager(device=settings.DEVICE)

    # Optional Qdrant client
    qdrant_client = None
    try:
        from qdrant_client import QdrantClient

        qdrant_client = QdrantClient(url=settings.QDRANT_URL)
        logger.info("Qdrant client connected", url=settings.QDRANT_URL)
    except Exception as exc:
        logger.warning("Qdrant unavailable; vector storage disabled", error=str(exc))

    # Optional Redis client
    redis_client = None
    try:
        import redis.asyncio as aioredis

        redis_client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        await redis_client.ping()
        logger.info("Redis client connected", url=settings.REDIS_URL)
    except Exception as exc:
        logger.warning("Redis unavailable; caching disabled", error=str(exc))

    _embedding_service = EmbeddingService(
        model_manager=model_manager,
        qdrant_client=qdrant_client,
        redis_client=redis_client,
        qdrant_collection=settings.QDRANT_COLLECTION,
        cache_ttl=settings.CACHE_TTL,
    )

    # Wire dependency override so routes receive the real service
    app.dependency_overrides[get_embedding_service] = lambda: _embedding_service

    yield

    logger.info("Shutting down SIRA Embeddings Service")
    if redis_client:
        await redis_client.aclose()


app = FastAPI(
    title="SIRA Embeddings Service",
    description="Scientific text embedding generation service",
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

app.include_router(embeddings_router, prefix="/embeddings", tags=["embeddings"])


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": settings.SERVICE_NAME,
        "version": settings.VERSION,
        "device": settings.DEVICE,
    }


@app.get("/")
async def root():
    return {
        "message": "SIRA Embeddings Service",
        "version": settings.VERSION,
        "docs": "/docs" if settings.DEBUG else "Documentation disabled in production",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8003,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower(),
    )
