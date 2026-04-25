"""
Health check route.
"""
from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import text

from core.database import AsyncSessionLocal, get_redis_client

router = APIRouter()


@router.get("")
async def health():
    """Detailed health check: verifies DB and Redis connectivity."""
    checks: dict = {}

    # PostgreSQL
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
        checks["postgres"] = "ok"
    except Exception as exc:
        checks["postgres"] = f"error: {exc}"

    # Redis
    try:
        redis = get_redis_client()
        await redis.ping()
        checks["redis"] = "ok"
    except Exception as exc:
        checks["redis"] = f"error: {exc}"

    overall = "healthy" if all(v == "ok" for v in checks.values()) else "degraded"
    return {"status": overall, "service": "api-gateway", "checks": checks}
