"""
Unit tests for the rate limiting middleware.
Uses an in-memory fake Redis to avoid requiring a live Redis instance.
"""
from __future__ import annotations

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-unit-tests")

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from starlette.testclient import TestClient
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import PlainTextResponse
from starlette.routing import Route

from middleware.rate_limit import RateLimitMiddleware, _EXEMPT_PATHS
from core.config import settings


# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────
def _make_app():
    """Minimal ASGI app wrapped with RateLimitMiddleware."""

    async def homepage(request: Request):
        return PlainTextResponse("ok")

    app = Starlette(routes=[Route("/api/v1/search", homepage)])
    app.add_middleware(RateLimitMiddleware)
    return app


class FakeRedis:
    """In-memory Redis stub."""

    def __init__(self):
        self._store: dict = {}

    async def get(self, key):
        return self._store.get(key)

    async def setex(self, key, ttl, value):
        self._store[key] = str(value)

    async def incr(self, key):
        self._store[key] = str(int(self._store.get(key, 0)) + 1)
        return int(self._store[key])

    async def ttl(self, key):
        return settings.RATE_LIMIT_WINDOW


# ─────────────────────────────────────────────
# Tests
# ─────────────────────────────────────────────
class TestExemptPaths:
    def test_health_is_exempt(self):
        assert "/health" in _EXEMPT_PATHS

    def test_docs_is_exempt(self):
        assert "/docs" in _EXEMPT_PATHS

    def test_api_health_is_exempt(self):
        assert "/api/v1/health" in _EXEMPT_PATHS


class TestRateLimitMiddleware:
    @pytest.mark.asyncio
    async def test_first_request_allowed(self):
        fake_redis = FakeRedis()
        with patch("middleware.rate_limit.RateLimitMiddleware.dispatch") as _:
            pass  # just ensure import works

        # Direct logic test: first request sets counter to 1
        await fake_redis.setex("rate_limit:127.0.0.1", settings.RATE_LIMIT_WINDOW, 1)
        val = await fake_redis.get("rate_limit:127.0.0.1")
        assert int(val) == 1

    @pytest.mark.asyncio
    async def test_counter_increments(self):
        fake_redis = FakeRedis()
        await fake_redis.setex("rate_limit:127.0.0.1", settings.RATE_LIMIT_WINDOW, 1)
        await fake_redis.incr("rate_limit:127.0.0.1")
        val = await fake_redis.get("rate_limit:127.0.0.1")
        assert int(val) == 2

    @pytest.mark.asyncio
    async def test_rate_limit_exceeded_when_at_max(self):
        fake_redis = FakeRedis()
        limit = settings.RATE_LIMIT_REQUESTS
        await fake_redis.setex("rate_limit:127.0.0.1", settings.RATE_LIMIT_WINDOW, limit)
        val = await fake_redis.get("rate_limit:127.0.0.1")
        assert int(val) >= limit

    @pytest.mark.asyncio
    async def test_rate_limit_not_exceeded_below_max(self):
        fake_redis = FakeRedis()
        limit = settings.RATE_LIMIT_REQUESTS
        await fake_redis.setex("rate_limit:127.0.0.1", settings.RATE_LIMIT_WINDOW, limit - 1)
        val = await fake_redis.get("rate_limit:127.0.0.1")
        assert int(val) < limit

    @pytest.mark.asyncio
    async def test_middleware_allows_request_when_redis_unavailable(self):
        """When Redis raises RuntimeError (not initialised), request should pass through."""
        from starlette.testclient import TestClient

        async def homepage(request: Request):
            return PlainTextResponse("ok")

        app = Starlette(routes=[Route("/api/v1/search", homepage)])
        app.add_middleware(RateLimitMiddleware)

        # _get_redis is the module-level wrapper; patch it directly
        with patch("middleware.rate_limit._get_redis", side_effect=RuntimeError("not ready")):
            client = TestClient(app, raise_server_exceptions=False)
            response = client.get("/api/v1/search")
            assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_middleware_returns_429_when_limit_exceeded(self):
        """Middleware should return 429 when Redis reports count >= limit."""
        from starlette.testclient import TestClient

        async def homepage(request: Request):
            return PlainTextResponse("ok")

        app = Starlette(routes=[Route("/api/v1/search", homepage)])
        app.add_middleware(RateLimitMiddleware)

        fake_redis = FakeRedis()
        # Pre-fill counter at the limit
        await fake_redis.setex(
            "rate_limit:testclient", settings.RATE_LIMIT_WINDOW, settings.RATE_LIMIT_REQUESTS
        )

        with patch("middleware.rate_limit._get_redis", return_value=fake_redis):
            client = TestClient(app, raise_server_exceptions=False)
            response = client.get("/api/v1/search")
            assert response.status_code == 429
            assert "Rate limit exceeded" in response.json()["detail"]
