"""
Database configuration and connection management for all data stores:
  - PostgreSQL  (SQLAlchemy async)
  - Redis       (connection pool)
  - Qdrant      (vector DB client)
  - Neo4j       (graph DB driver)
"""
from __future__ import annotations

from typing import AsyncGenerator, Optional

import redis.asyncio as aioredis
import structlog
from neo4j import AsyncGraphDatabase, AsyncDriver
from qdrant_client import AsyncQdrantClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from .config import settings

logger = structlog.get_logger()

# ─────────────────────────────────────────────
# PostgreSQL
# ─────────────────────────────────────────────
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    pool_pre_ping=True,
    pool_recycle=300,
    pool_size=10,
    max_overflow=20,
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency – yields an async DB session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


# ─────────────────────────────────────────────
# Redis
# ─────────────────────────────────────────────
_redis_pool: Optional[aioredis.ConnectionPool] = None
_redis_client: Optional[aioredis.Redis] = None


def get_redis_client() -> aioredis.Redis:
    """Return the shared Redis client (must call init_redis first)."""
    if _redis_client is None:
        raise RuntimeError("Redis not initialised – call init_redis() first")
    return _redis_client


async def init_redis() -> None:
    global _redis_pool, _redis_client
    _redis_pool = aioredis.ConnectionPool.from_url(
        settings.REDIS_URL,
        max_connections=settings.REDIS_MAX_CONNECTIONS,
        decode_responses=True,
    )
    _redis_client = aioredis.Redis(connection_pool=_redis_pool)
    await _redis_client.ping()
    logger.info("Redis connection established", url=settings.REDIS_URL)


async def close_redis() -> None:
    global _redis_pool, _redis_client
    if _redis_client:
        await _redis_client.aclose()
        _redis_client = None
    if _redis_pool:
        await _redis_pool.aclose()
        _redis_pool = None


# ─────────────────────────────────────────────
# Qdrant
# ─────────────────────────────────────────────
_qdrant_client: Optional[AsyncQdrantClient] = None


def get_qdrant_client() -> AsyncQdrantClient:
    if _qdrant_client is None:
        raise RuntimeError("Qdrant not initialised – call init_qdrant() first")
    return _qdrant_client


async def init_qdrant() -> None:
    global _qdrant_client
    _qdrant_client = AsyncQdrantClient(
        url=settings.QDRANT_URL,
        api_key=settings.QDRANT_API_KEY,
    )
    # Verify connectivity
    await _qdrant_client.get_collections()
    logger.info("Qdrant connection established", url=settings.QDRANT_URL)


async def close_qdrant() -> None:
    global _qdrant_client
    if _qdrant_client:
        await _qdrant_client.close()
        _qdrant_client = None


# ─────────────────────────────────────────────
# Neo4j
# ─────────────────────────────────────────────
_neo4j_driver: Optional[AsyncDriver] = None


def get_neo4j_driver() -> AsyncDriver:
    if _neo4j_driver is None:
        raise RuntimeError("Neo4j not initialised – call init_neo4j() first")
    return _neo4j_driver


async def init_neo4j() -> None:
    global _neo4j_driver
    _neo4j_driver = AsyncGraphDatabase.driver(
        settings.NEO4J_URL,
        auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
        max_connection_pool_size=settings.NEO4J_MAX_CONNECTION_POOL_SIZE,
    )
    await _neo4j_driver.verify_connectivity()
    logger.info("Neo4j connection established", url=settings.NEO4J_URL)


async def close_neo4j() -> None:
    global _neo4j_driver
    if _neo4j_driver:
        await _neo4j_driver.close()
        _neo4j_driver = None


# ─────────────────────────────────────────────
# Unified init / teardown
# ─────────────────────────────────────────────
async def init_db() -> None:
    """Initialise all database connections (called at app startup)."""
    # PostgreSQL
    try:
        async with engine.begin() as conn:
            await conn.execute(text("SELECT 1"))
        logger.info("PostgreSQL connection established")
    except Exception as exc:
        logger.error("Failed to connect to PostgreSQL", error=str(exc))
        raise

    # Redis
    try:
        await init_redis()
    except Exception as exc:
        logger.error("Failed to connect to Redis", error=str(exc))
        raise

    # Qdrant (non-fatal – embeddings service may not be running locally)
    try:
        await init_qdrant()
    except Exception as exc:
        logger.warning("Qdrant unavailable at startup", error=str(exc))

    # Neo4j (non-fatal – gap-analyzer may not be running locally)
    try:
        await init_neo4j()
    except Exception as exc:
        logger.warning("Neo4j unavailable at startup", error=str(exc))


async def close_db() -> None:
    """Close all database connections (called at app shutdown)."""
    await close_redis()
    await close_qdrant()
    await close_neo4j()
    await engine.dispose()
    logger.info("All database connections closed")
