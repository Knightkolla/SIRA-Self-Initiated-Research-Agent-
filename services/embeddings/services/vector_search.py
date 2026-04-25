"""
VectorSearchService: dedicated vector similarity search with Qdrant and Redis caching.
Supports HNSW-indexed collections, metadata filtering, score normalization, and deduplication.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Optional

import numpy as np
import structlog

logger = structlog.get_logger()

# Default HNSW configuration (design.md: m=16, ef_construct=100)
DEFAULT_HNSW_CONFIG = {"m": 16, "ef_construct": 100}
DEFAULT_CACHE_TTL = 300  # 5 minutes for search results


class VectorSearchService:
    """
    Dedicated vector search service wrapping Qdrant with:
    - Redis result caching (key: search:<collection>:<query_hash>:<top_k>)
    - HNSW collection management
    - Score normalization and result deduplication
    - Metadata filter support
    """

    def __init__(
        self,
        qdrant_client=None,
        redis_client=None,
        embedding_fn=None,
        cache_ttl: int = DEFAULT_CACHE_TTL,
    ):
        """
        Args:
            qdrant_client: Qdrant client instance.
            redis_client:  Async Redis client instance.
            embedding_fn:  Async callable (text) -> List[float] for query embedding.
            cache_ttl:     Cache TTL in seconds (default 300).
        """
        self._qdrant = qdrant_client
        self._redis = redis_client
        self._embed = embedding_fn
        self._cache_ttl = cache_ttl

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def search(
        self,
        query_text: str,
        collection: str,
        top_k: int = 10,
        filters: Optional[Dict[str, Any]] = None,
        score_threshold: float = 0.0,
    ) -> List[Dict[str, Any]]:
        """
        Search by text query. Generates embedding, checks cache, queries Qdrant.

        Returns list of dicts: {id, score, metadata}.
        """
        cache_key = self._search_cache_key(query_text, collection, top_k)
        cached = await self._cache_get(cache_key)
        if cached is not None:
            logger.debug("Search cache hit", collection=collection)
            return cached

        if self._embed is None:
            logger.warning("No embedding function configured")
            return []

        vector = await self._embed(query_text)
        results = await self.search_by_vector(
            vector=vector,
            collection=collection,
            top_k=top_k,
            filters=filters,
            score_threshold=score_threshold,
        )

        await self._cache_set(cache_key, results)
        return results

    async def search_by_vector(
        self,
        vector: List[float],
        collection: str,
        top_k: int = 10,
        filters: Optional[Dict[str, Any]] = None,
        score_threshold: float = 0.0,
    ) -> List[Dict[str, Any]]:
        """
        Search by a pre-computed vector. No caching applied here.

        Returns list of dicts: {id, score, metadata}.
        """
        if self._qdrant is None:
            logger.warning("Qdrant client not configured; returning empty results")
            return []

        qdrant_filter = self._build_filter(filters) if filters else None

        kwargs: Dict[str, Any] = {
            "collection_name": collection,
            "query_vector": vector,
            "limit": top_k,
        }
        if qdrant_filter is not None:
            kwargs["query_filter"] = qdrant_filter
        if score_threshold > 0.0:
            kwargs["score_threshold"] = score_threshold

        hits = self._qdrant.search(**kwargs)

        results = [
            {"id": hit.id, "score": hit.score, "metadata": hit.payload or {}}
            for hit in hits
        ]

        results = self._filter_by_score(results, score_threshold)
        results = self._deduplicate(results)
        results = self._normalize_scores(results)

        return results

    async def upsert_vectors(
        self,
        points: List[Dict[str, Any]],
        collection: str,
    ) -> bool:
        """
        Batch upsert vectors into a collection.

        Each point dict must have: id, vector, and optionally payload.
        """
        if self._qdrant is None:
            logger.warning("Qdrant client not configured; skipping upsert")
            return False

        from qdrant_client.models import PointStruct

        qdrant_points = [
            PointStruct(
                id=p["id"],
                vector=p["vector"],
                payload=p.get("payload", {}),
            )
            for p in points
        ]

        self._qdrant.upsert(collection_name=collection, points=qdrant_points)
        logger.info("Upserted vectors", collection=collection, count=len(points))
        return True

    async def delete_vector(self, point_id: str, collection: str) -> bool:
        """Delete a single vector by ID."""
        if self._qdrant is None:
            logger.warning("Qdrant client not configured; skipping delete")
            return False

        from qdrant_client.models import PointIdsList

        self._qdrant.delete(
            collection_name=collection,
            points_selector=PointIdsList(points=[point_id]),
        )
        logger.info("Deleted vector", collection=collection, point_id=point_id)
        return True

    async def get_collection_info(self, collection: str) -> Optional[Dict[str, Any]]:
        """Return collection stats dict or None if unavailable."""
        if self._qdrant is None:
            return None

        try:
            info = self._qdrant.get_collection(collection_name=collection)
            return {
                "name": collection,
                "vectors_count": getattr(info, "vectors_count", None),
                "points_count": getattr(info, "points_count", None),
                "status": str(getattr(info, "status", "unknown")),
            }
        except Exception as exc:
            logger.warning("Failed to get collection info", error=str(exc))
            return None

    async def ensure_collection(
        self,
        collection: str,
        vector_size: int,
        distance: str = "Cosine",
    ) -> bool:
        """
        Create collection with HNSW config if it does not already exist.
        Returns True if created, False if already existed.
        """
        if self._qdrant is None:
            logger.warning("Qdrant client not configured; skipping ensure_collection")
            return False

        try:
            self._qdrant.get_collection(collection_name=collection)
            logger.debug("Collection already exists", collection=collection)
            return False
        except Exception:
            pass  # Collection does not exist — create it

        from qdrant_client.models import Distance, HnswConfigDiff, VectorParams

        distance_map = {
            "Cosine": Distance.COSINE,
            "Dot": Distance.DOT,
            "Euclid": Distance.EUCLID,
        }
        qdrant_distance = distance_map.get(distance, Distance.COSINE)

        self._qdrant.create_collection(
            collection_name=collection,
            vectors_config=VectorParams(size=vector_size, distance=qdrant_distance),
            hnsw_config=HnswConfigDiff(
                m=DEFAULT_HNSW_CONFIG["m"],
                ef_construct=DEFAULT_HNSW_CONFIG["ef_construct"],
            ),
        )
        logger.info(
            "Created collection",
            collection=collection,
            vector_size=vector_size,
            distance=distance,
        )
        return True

    # ------------------------------------------------------------------
    # Post-processing helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _filter_by_score(
        results: List[Dict[str, Any]], threshold: float
    ) -> List[Dict[str, Any]]:
        if threshold <= 0.0:
            return results
        return [r for r in results if r["score"] >= threshold]

    @staticmethod
    def _deduplicate(results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Remove duplicate IDs, keeping the highest-scoring entry."""
        seen: Dict[str, float] = {}
        deduped: List[Dict[str, Any]] = []
        for r in results:
            rid = str(r["id"])
            if rid not in seen or r["score"] > seen[rid]:
                seen[rid] = r["score"]
                deduped = [x for x in deduped if str(x["id"]) != rid]
                deduped.append(r)
        return deduped

    @staticmethod
    def _normalize_scores(results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Min-max normalize scores to [0, 1] range."""
        if not results:
            return results
        scores = [r["score"] for r in results]
        min_s, max_s = min(scores), max(scores)
        if max_s == min_s:
            for r in results:
                r["score"] = 1.0
            return results
        for r in results:
            r["score"] = (r["score"] - min_s) / (max_s - min_s)
        return results

    @staticmethod
    def _build_filter(filters: Dict[str, Any]):
        """Convert a simple key=value dict to a Qdrant Filter object."""
        from qdrant_client.models import FieldCondition, Filter, MatchValue

        conditions = [
            FieldCondition(key=k, match=MatchValue(value=v))
            for k, v in filters.items()
        ]
        return Filter(must=conditions)

    # ------------------------------------------------------------------
    # Redis cache helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _search_cache_key(query_text: str, collection: str, top_k: int) -> str:
        query_hash = hashlib.sha256(query_text.encode()).hexdigest()[:16]
        return f"search:{collection}:{query_hash}:{top_k}"

    async def _cache_get(self, key: str) -> Optional[List[Dict[str, Any]]]:
        if self._redis is None:
            return None
        try:
            raw = await self._redis.get(key)
            if raw is not None:
                return json.loads(raw)
        except Exception as exc:
            logger.warning("Redis cache get failed", error=str(exc))
        return None

    async def _cache_set(self, key: str, results: List[Dict[str, Any]]) -> None:
        if self._redis is None:
            return
        try:
            await self._redis.set(key, json.dumps(results), ex=self._cache_ttl)
        except Exception as exc:
            logger.warning("Redis cache set failed", error=str(exc))
