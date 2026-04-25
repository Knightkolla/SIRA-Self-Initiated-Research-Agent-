"""
Unit tests for VectorSearchService.
All Qdrant and Redis calls are mocked.
"""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, call

import pytest

# ---------------------------------------------------------------------------
# Helpers / fixtures
# ---------------------------------------------------------------------------

VECTOR_DIM = 768
SAMPLE_VECTOR = [0.1] * VECTOR_DIM


def _make_qdrant_hit(id_: str = "paper-1", score: float = 0.9, payload: dict = None):
    hit = MagicMock()
    hit.id = id_
    hit.score = score
    hit.payload = payload or {"title": "Test Paper"}
    return hit


def _make_qdrant_client(hits=None):
    client = MagicMock()
    client.search.return_value = hits if hits is not None else [_make_qdrant_hit()]
    client.upsert = MagicMock()
    client.delete = MagicMock()
    client.get_collection = MagicMock()
    client.create_collection = MagicMock()
    return client


def _make_redis_client(cached_value=None):
    redis = AsyncMock()
    redis.get.return_value = (
        json.dumps(cached_value) if cached_value is not None else None
    )
    redis.set = AsyncMock(return_value=True)
    return redis


async def _dummy_embed(text: str):
    return SAMPLE_VECTOR


def _make_service(qdrant=None, redis=None, embed_fn=_dummy_embed, cache_ttl=300):
    from services.vector_search import VectorSearchService

    return VectorSearchService(
        qdrant_client=qdrant,
        redis_client=redis,
        embedding_fn=embed_fn,
        cache_ttl=cache_ttl,
    )


# ---------------------------------------------------------------------------
# Tests: search (text query)
# ---------------------------------------------------------------------------


class TestSearch:
    @pytest.mark.asyncio
    async def test_search_returns_results_from_qdrant(self):
        qdrant = _make_qdrant_client()
        svc = _make_service(qdrant=qdrant)

        results = await svc.search("deep learning", collection="papers", top_k=5)

        assert len(results) == 1
        assert results[0]["id"] == "paper-1"
        qdrant.search.assert_called_once()

    @pytest.mark.asyncio
    async def test_search_passes_top_k_to_qdrant(self):
        qdrant = _make_qdrant_client()
        svc = _make_service(qdrant=qdrant)

        await svc.search("query", collection="papers", top_k=20)

        call_kwargs = qdrant.search.call_args.kwargs
        assert call_kwargs["limit"] == 20

    @pytest.mark.asyncio
    async def test_search_passes_filters_to_qdrant(self):
        qdrant = _make_qdrant_client()
        svc = _make_service(qdrant=qdrant)

        await svc.search(
            "query",
            collection="papers",
            top_k=5,
            filters={"venue": "NeurIPS"},
        )

        call_kwargs = qdrant.search.call_args.kwargs
        assert "query_filter" in call_kwargs

    @pytest.mark.asyncio
    async def test_search_score_threshold_filters_low_scores(self):
        hits = [
            _make_qdrant_hit("p1", score=0.9),
            _make_qdrant_hit("p2", score=0.3),
        ]
        qdrant = _make_qdrant_client(hits=hits)
        svc = _make_service(qdrant=qdrant)

        results = await svc.search(
            "query", collection="papers", top_k=10, score_threshold=0.5
        )

        ids = [r["id"] for r in results]
        assert "p1" in ids
        assert "p2" not in ids

    @pytest.mark.asyncio
    async def test_search_returns_empty_without_qdrant(self):
        svc = _make_service(qdrant=None)
        results = await svc.search("query", collection="papers")
        assert results == []

    @pytest.mark.asyncio
    async def test_search_returns_empty_without_embed_fn(self):
        qdrant = _make_qdrant_client()
        svc = _make_service(qdrant=qdrant, embed_fn=None)
        results = await svc.search("query", collection="papers")
        assert results == []


# ---------------------------------------------------------------------------
# Tests: search_by_vector
# ---------------------------------------------------------------------------


class TestSearchByVector:
    @pytest.mark.asyncio
    async def test_search_by_vector_calls_qdrant_with_correct_params(self):
        qdrant = _make_qdrant_client()
        svc = _make_service(qdrant=qdrant)

        await svc.search_by_vector(
            vector=SAMPLE_VECTOR, collection="paper_embeddings", top_k=7
        )

        call_kwargs = qdrant.search.call_args.kwargs
        assert call_kwargs["collection_name"] == "paper_embeddings"
        assert call_kwargs["query_vector"] == SAMPLE_VECTOR
        assert call_kwargs["limit"] == 7

    @pytest.mark.asyncio
    async def test_search_by_vector_applies_filters(self):
        qdrant = _make_qdrant_client()
        svc = _make_service(qdrant=qdrant)

        await svc.search_by_vector(
            vector=SAMPLE_VECTOR,
            collection="papers",
            top_k=5,
            filters={"year": 2023},
        )

        call_kwargs = qdrant.search.call_args.kwargs
        assert "query_filter" in call_kwargs

    @pytest.mark.asyncio
    async def test_search_by_vector_returns_empty_without_qdrant(self):
        svc = _make_service(qdrant=None)
        results = await svc.search_by_vector(SAMPLE_VECTOR, collection="papers")
        assert results == []


# ---------------------------------------------------------------------------
# Tests: cache behaviour
# ---------------------------------------------------------------------------


class TestCacheBehaviour:
    @pytest.mark.asyncio
    async def test_cache_miss_calls_qdrant_and_stores_result(self):
        qdrant = _make_qdrant_client()
        redis = _make_redis_client(cached_value=None)
        svc = _make_service(qdrant=qdrant, redis=redis)

        await svc.search("new query", collection="papers", top_k=5)

        qdrant.search.assert_called_once()
        redis.set.assert_called_once()

    @pytest.mark.asyncio
    async def test_cache_hit_returns_cached_results_without_calling_qdrant(self):
        cached_results = [{"id": "cached-1", "score": 0.8, "metadata": {}}]
        qdrant = _make_qdrant_client()
        redis = _make_redis_client(cached_value=cached_results)
        svc = _make_service(qdrant=qdrant, redis=redis)

        results = await svc.search("cached query", collection="papers", top_k=5)

        qdrant.search.assert_not_called()
        assert results == cached_results

    @pytest.mark.asyncio
    async def test_cache_key_format(self):
        """Cache key must follow search:<collection>:<query_hash>:<top_k> pattern."""
        from services.vector_search import VectorSearchService

        key = VectorSearchService._search_cache_key("hello world", "papers", 10)
        parts = key.split(":")
        assert parts[0] == "search"
        assert parts[1] == "papers"
        assert len(parts[2]) == 16  # 16-char hex hash
        assert parts[3] == "10"

    @pytest.mark.asyncio
    async def test_cache_ttl_is_used_on_set(self):
        qdrant = _make_qdrant_client()
        redis = _make_redis_client(cached_value=None)
        svc = _make_service(qdrant=qdrant, redis=redis, cache_ttl=600)

        await svc.search("query", collection="papers", top_k=5)

        _, set_kwargs = redis.set.call_args
        assert set_kwargs.get("ex") == 600


# ---------------------------------------------------------------------------
# Tests: upsert_vectors
# ---------------------------------------------------------------------------


class TestUpsertVectors:
    @pytest.mark.asyncio
    async def test_upsert_vectors_calls_qdrant_upsert(self):
        qdrant = _make_qdrant_client()
        svc = _make_service(qdrant=qdrant)

        points = [
            {"id": "p1", "vector": SAMPLE_VECTOR, "payload": {"title": "Paper 1"}},
            {"id": "p2", "vector": SAMPLE_VECTOR, "payload": {"title": "Paper 2"}},
        ]
        result = await svc.upsert_vectors(points, collection="papers")

        assert result is True
        qdrant.upsert.assert_called_once()
        call_kwargs = qdrant.upsert.call_args.kwargs
        assert call_kwargs["collection_name"] == "papers"
        assert len(call_kwargs["points"]) == 2

    @pytest.mark.asyncio
    async def test_upsert_returns_false_without_qdrant(self):
        svc = _make_service(qdrant=None)
        result = await svc.upsert_vectors(
            [{"id": "p1", "vector": SAMPLE_VECTOR}], collection="papers"
        )
        assert result is False


# ---------------------------------------------------------------------------
# Tests: ensure_collection
# ---------------------------------------------------------------------------


class TestEnsureCollection:
    @pytest.mark.asyncio
    async def test_ensure_collection_creates_when_not_exists(self):
        qdrant = _make_qdrant_client()
        # Simulate collection not found
        qdrant.get_collection.side_effect = Exception("Collection not found")
        svc = _make_service(qdrant=qdrant)

        created = await svc.ensure_collection(
            collection="new_collection", vector_size=768
        )

        assert created is True
        qdrant.create_collection.assert_called_once()
        call_kwargs = qdrant.create_collection.call_args.kwargs
        assert call_kwargs["collection_name"] == "new_collection"
        # HNSW config should be applied
        hnsw = call_kwargs["hnsw_config"]
        assert hnsw.m == 16
        assert hnsw.ef_construct == 100

    @pytest.mark.asyncio
    async def test_ensure_collection_skips_when_already_exists(self):
        qdrant = _make_qdrant_client()
        # get_collection succeeds → collection exists
        qdrant.get_collection.return_value = MagicMock()
        svc = _make_service(qdrant=qdrant)

        created = await svc.ensure_collection(
            collection="existing_collection", vector_size=768
        )

        assert created is False
        qdrant.create_collection.assert_not_called()

    @pytest.mark.asyncio
    async def test_ensure_collection_returns_false_without_qdrant(self):
        svc = _make_service(qdrant=None)
        result = await svc.ensure_collection("col", vector_size=768)
        assert result is False


# ---------------------------------------------------------------------------
# Tests: post-processing helpers
# ---------------------------------------------------------------------------


class TestPostProcessing:
    def test_filter_by_score_removes_below_threshold(self):
        from services.vector_search import VectorSearchService

        results = [
            {"id": "a", "score": 0.9, "metadata": {}},
            {"id": "b", "score": 0.4, "metadata": {}},
            {"id": "c", "score": 0.6, "metadata": {}},
        ]
        filtered = VectorSearchService._filter_by_score(results, threshold=0.5)
        ids = [r["id"] for r in filtered]
        assert "a" in ids
        assert "c" in ids
        assert "b" not in ids

    def test_deduplicate_keeps_highest_score(self):
        from services.vector_search import VectorSearchService

        results = [
            {"id": "a", "score": 0.7, "metadata": {}},
            {"id": "a", "score": 0.9, "metadata": {}},
            {"id": "b", "score": 0.5, "metadata": {}},
        ]
        deduped = VectorSearchService._deduplicate(results)
        assert len(deduped) == 2
        a_result = next(r for r in deduped if r["id"] == "a")
        assert a_result["score"] == 0.9

    def test_normalize_scores_range(self):
        from services.vector_search import VectorSearchService

        results = [
            {"id": "a", "score": 0.2, "metadata": {}},
            {"id": "b", "score": 0.6, "metadata": {}},
            {"id": "c", "score": 1.0, "metadata": {}},
        ]
        normalized = VectorSearchService._normalize_scores(results)
        scores = [r["score"] for r in normalized]
        assert min(scores) == pytest.approx(0.0)
        assert max(scores) == pytest.approx(1.0)

    def test_normalize_scores_single_result(self):
        from services.vector_search import VectorSearchService

        results = [{"id": "a", "score": 0.5, "metadata": {}}]
        normalized = VectorSearchService._normalize_scores(results)
        assert normalized[0]["score"] == 1.0
