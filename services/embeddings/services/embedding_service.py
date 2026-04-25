"""
EmbeddingService: orchestrates embedding generation, Qdrant storage, and Redis caching.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

import numpy as np
import structlog

from models.model_manager import ModelManager, text_hash

logger = structlog.get_logger()


class EmbeddingService:
    """
    High-level service that wraps ModelManager with:
    - Redis caching (key: <model_name>:<text_hash>)
    - Qdrant vector storage / retrieval
    """

    def __init__(
        self,
        model_manager: ModelManager,
        qdrant_client=None,
        redis_client=None,
        qdrant_collection: str = "papers",
        cache_ttl: int = 86400,
    ):
        self._mm = model_manager
        self._qdrant = qdrant_client
        self._redis = redis_client
        self._collection = qdrant_collection
        self._cache_ttl = cache_ttl

    # ------------------------------------------------------------------
    # Embedding generation
    # ------------------------------------------------------------------

    async def generate(
        self, text: str, model_name: str = "scibert"
    ) -> np.ndarray:
        """Generate (or retrieve from cache) a single embedding."""
        cached = await self._cache_get(model_name, text)
        if cached is not None:
            return cached

        embedding = self._mm.embed(text, model_name=model_name)
        await self._cache_set(model_name, text, embedding)
        return embedding

    async def generate_batch(
        self, texts: List[str], model_name: str = "scibert"
    ) -> List[np.ndarray]:
        """Generate embeddings for a batch of texts, using cache where possible."""
        results: List[Optional[np.ndarray]] = [None] * len(texts)
        uncached_indices: List[int] = []
        uncached_texts: List[str] = []

        for i, text in enumerate(texts):
            cached = await self._cache_get(model_name, text)
            if cached is not None:
                results[i] = cached
            else:
                uncached_indices.append(i)
                uncached_texts.append(text)

        if uncached_texts:
            new_embeddings = self._mm.embed_batch(uncached_texts, model_name=model_name)
            for idx, embedding in zip(uncached_indices, new_embeddings):
                results[idx] = embedding
                await self._cache_set(model_name, texts[idx], embedding)

        return results  # type: ignore[return-value]

    # ------------------------------------------------------------------
    # Qdrant operations
    # ------------------------------------------------------------------

    async def store_embedding(
        self,
        paper_id: str,
        text: str,
        metadata: Dict[str, Any],
        model_name: str = "scibert",
    ) -> bool:
        """Store a paper embedding in Qdrant."""
        if self._qdrant is None:
            logger.warning("Qdrant client not configured; skipping store")
            return False

        embedding = await self.generate(text, model_name=model_name)
        version = self._mm.get_model_version(model_name)

        from qdrant_client.models import PointStruct

        point = PointStruct(
            id=paper_id,
            vector=embedding.tolist(),
            payload={**metadata, "model_version": version, "model_name": model_name},
        )
        self._qdrant.upsert(collection_name=self._collection, points=[point])
        logger.info("Stored embedding", paper_id=paper_id, model=model_name)
        return True

    async def search_similar(
        self,
        query_text: str,
        top_k: int = 10,
        model_name: str = "scibert",
        score_threshold: float = 0.0,
    ) -> List[Dict[str, Any]]:
        """Search for similar papers in Qdrant."""
        if self._qdrant is None:
            logger.warning("Qdrant client not configured; returning empty results")
            return []

        query_embedding = await self.generate(query_text, model_name=model_name)
        hits = self._qdrant.search(
            collection_name=self._collection,
            query_vector=query_embedding.tolist(),
            limit=top_k,
            score_threshold=score_threshold,
        )
        return [
            {"id": hit.id, "score": hit.score, "metadata": hit.payload}
            for hit in hits
        ]

    # ------------------------------------------------------------------
    # Redis cache helpers
    # ------------------------------------------------------------------

    def _cache_key(self, model_name: str, text: str) -> str:
        return f"{model_name}:{text_hash(text)}"

    async def _cache_get(
        self, model_name: str, text: str
    ) -> Optional[np.ndarray]:
        if self._redis is None:
            return None
        try:
            key = self._cache_key(model_name, text)
            raw = await self._redis.get(key)
            if raw is not None:
                return np.array(json.loads(raw), dtype=np.float32)
        except Exception as exc:
            logger.warning("Redis cache get failed", error=str(exc))
        return None

    async def _cache_set(
        self, model_name: str, text: str, embedding: np.ndarray
    ) -> None:
        if self._redis is None:
            return
        try:
            key = self._cache_key(model_name, text)
            await self._redis.set(
                key, json.dumps(embedding.tolist()), ex=self._cache_ttl
            )
        except Exception as exc:
            logger.warning("Redis cache set failed", error=str(exc))
