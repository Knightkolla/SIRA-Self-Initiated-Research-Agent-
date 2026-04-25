"""
Rate limiting middleware using the shared Redis connection pool.
Uses a sliding-window counter keyed by client IP.
"""
from __future__ import annotations

import structlog
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from core.config import settings

logger = structlog.get_logger()

# Paths that bypass rate limiting
_EXEMPT_PATHS = frozenset(["/health", "/", "/docs", "/redoc", "/openapi.json", "/api/v1/health"])


def _get_redis():
    """Thin wrapper around get_redis_client – exists so tests can patch it."""
    from core.database import get_redis_client  # lazy import avoids heavy deps at module load

    return get_redis_client()


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Sliding-window rate limiter backed by Redis."""

    async def dispatch(self, request: Request, call_next):
        if request.url.path in _EXEMPT_PATHS:
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        key = f"rate_limit:{client_ip}"

        try:
            redis = _get_redis()
            current = await redis.get(key)

            if current is None:
                await redis.setex(key, settings.RATE_LIMIT_WINDOW, 1)
            elif int(current) >= settings.RATE_LIMIT_REQUESTS:
                ttl = await redis.ttl(key)
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": "Rate limit exceeded. Please try again later.",
                        "retry_after": ttl,
                    },
                    headers={"Retry-After": str(ttl)},
                )
            else:
                await redis.incr(key)

        except RuntimeError:
            # Redis not yet initialised (e.g. during startup) – allow request
            logger.debug("Redis not ready, skipping rate limit check")
        except Exception as exc:
            logger.warning("Rate limiting error, allowing request", error=str(exc))

        return await call_next(request)
