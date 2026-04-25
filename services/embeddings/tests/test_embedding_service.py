"""
Unit tests for EmbeddingService.
All external calls (Qdrant, Redis, ModelManager) are mocked.
"""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pytest

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_model_manager(dim: int = 768) -> MagicMock:
    mm = MagicMock()
    mm.embed.return_value = np.ones(dim, dtype=np.float32)
    mm.embed_batch.side_effect = lambda texts, **kw: [
        np.ones(dim, dtype=np.float32) for _ in texts
    ]
    mm.get_model_version.return_value = "scibert-1.0.0"
    return mm


def _make_qdrant_client() -> MagicMock:
    client = MagicMock()
    client.upsert = MagicMock()
    hit = MagicMock()
    hit.id = "paper-123"
    hit.score = 0.95
    hit.payload = {"title": "Test Paper"}
    client.search.return_value = [hit]
    return client


def _make_redis_client(cached_value=None) -> AsyncMock:
    redis = AsyncMock()
    redis.get.return_value = (
        json.dumps(np.ones(768, dtype=np.float32).tolist())
        if cached_value
        else None
    )
    redis.set = AsyncMock(return_value=True)
    return redis


# ---------------------------------------------------------------------------
# Tests: store_embedding
# ---------------------------------------------------------------------------


class TestStoreEmbedding:
    @pytest.mark.asyncio
    async def test_store_calls_qdrant_upsert(self):
        from services.embedding_service import EmbeddingService

        mm = _make_model_manager()
        qdrant = _make_qdrant_client()
        svc = EmbeddingService(
            model_manager=mm, qdrant_client=qdrant, redis_client=None
        )

        result = await svc.store_embedding(
            paper_id="paper-1",
            text="deep learning",
            metadata={"title": "DL Paper"},
        )

        assert result is True
        qdrant.upsert.assert_called_once()
        call_kwargs = qdrant.upsert.call_args
        assert call_kwargs.kwargs["collection_name"] == "papers"
        points = call_kwargs.kwargs["points"]
        assert len(points) == 1
        assert points[0].id == "paper-1"

    @pytest.mark.asyncio
    async def test_store_returns_false_without_qdrant(self):
        from services.embedding_service import EmbeddingService

        mm = _make_model_manager()
        svc = EmbeddingService(
            model_manager=mm, qdrant_client=None, redis_client=None
        )

        result = await svc.store_embedding(
            paper_id="paper-1", text="some text", metadata={}
        )
        assert result is False

    @pytest.mark.asyncio
    async def test_store_includes_model_version_in_payload(self):
        from services.embedding_service import EmbeddingService

        mm = _make_model_manager()
        qdrant = _make_qdrant_client()
        svc = EmbeddingService(
            model_manager=mm, qdrant_client=qdrant, redis_client=None
        )

        await svc.store_embedding(
            paper_id="paper-2",
            text="neural networks",
            metadata={"title": "NN Paper"},
            model_name="scibert",
        )

        points = qdrant.upsert.call_args.kwargs["points"]
        assert "model_version" in points[0].payload
        assert "model_name" in points[0].payload


# ---------------------------------------------------------------------------
# Tests: search_similar
# ---------------------------------------------------------------------------


class TestSearchSimilar:
    @pytest.mark.asyncio
    async def test_search_returns_results(self):
        from services.embedding_service import EmbeddingService

        mm = _make_model_manager()
        qdrant = _make_qdrant_client()
        svc = EmbeddingService(
            model_manager=mm, qdrant_client=qdrant, redis_client=None
        )

        results = await svc.search_similar("transformer models", top_k=5)

        assert len(results) == 1
        assert results[0]["id"] == "paper-123"
        assert results[0]["score"] == 0.95
        assert results[0]["metadata"]["title"] == "Test Paper"

    @pytest.mark.asyncio
    async def test_search_returns_empty_without_qdrant(self):
        from services.embedding_service import EmbeddingService

        mm = _make_model_manager()
        svc = EmbeddingService(
            model_manager=mm, qdrant_client=None, redis_client=None
        )

        results = await svc.search_similar("query text")
        assert results == []

    @pytest.mark.asyncio
    async def test_search_passes_top_k_to_qdrant(self):
        from services.embedding_service import EmbeddingService

        mm = _make_model_manager()
        qdrant = _make_qdrant_client()
        svc = EmbeddingService(
            model_manager=mm, qdrant_client=qdrant, redis_client=None
        )

        await svc.search_similar("query", top_k=20)
        call_kwargs = qdrant.search.call_args.kwargs
        assert call_kwargs["limit"] == 20


# ---------------------------------------------------------------------------
# Tests: cache behaviour
# ---------------------------------------------------------------------------


class TestCacheBehaviour:
    @pytest.mark.asyncio
    async def test_cache_miss_calls_model_and_stores(self):
        from services.embedding_service import EmbeddingService

        mm = _make_model_manager()
        redis = _make_redis_client(cached_value=False)
        svc = EmbeddingService(
            model_manager=mm, qdrant_client=None, redis_client=redis
        )

        await svc.generate("new text", model_name="scibert")

        mm.embed.assert_called_once_with("new text", model_name="scibert")
        redis.set.assert_called_once()

    @pytest.mark.asyncio
    async def test_cache_hit_skips_model(self):
        from services.embedding_service import EmbeddingService

        mm = _make_model_manager()
        redis = _make_redis_client(cached_value=True)
        svc = EmbeddingService(
            model_manager=mm, qdrant_client=None, redis_client=redis
        )

        result = await svc.generate("cached text", model_name="scibert")

        mm.embed.assert_not_called()
        assert isinstance(result, np.ndarray)
        assert result.shape == (768,)

    @pytest.mark.asyncio
    async def test_batch_partial_cache(self):
        from services.embedding_service import EmbeddingService

        mm = _make_model_manager()
        redis = AsyncMock()
        # First text cached, second not
        redis.get.side_effect = [
            json.dumps(np.ones(768, dtype=np.float32).tolist()),
            None,
        ]
        redis.set = AsyncMock(return_value=True)

        svc = EmbeddingService(
            model_manager=mm, qdrant_client=None, redis_client=redis
        )

        results = await svc.generate_batch(
            ["cached text", "uncached text"], model_name="scibert"
        )

        assert len(results) == 2
        # Model should only be called for the uncached text
        mm.embed_batch.assert_called_once_with(
            ["uncached text"], model_name="scibert"
        )

    @pytest.mark.asyncio
    async def test_redis_failure_does_not_crash(self):
        from services.embedding_service import EmbeddingService

        mm = _make_model_manager()
        redis = AsyncMock()
        redis.get.side_effect = Exception("Redis connection error")
        redis.set.side_effect = Exception("Redis connection error")

        svc = EmbeddingService(
            model_manager=mm, qdrant_client=None, redis_client=redis
        )

        # Should not raise; falls back to model
        result = await svc.generate("some text", model_name="scibert")
        assert isinstance(result, np.ndarray)
