"""
Qdrant collection initialisation script.

Creates the required vector collections for SIRA:
  - paper_embeddings   : SciBERT / BGE embeddings for papers (768-dim)
  - user_preferences   : User preference vectors (768-dim)
  - query_embeddings   : Cached query embeddings (768-dim)

Usage:
    python scripts/init_qdrant.py [--url http://localhost:6333]
"""
from __future__ import annotations

import argparse
import asyncio
import logging

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import (
    Distance,
    HnswConfigDiff,
    OptimizersConfigDiff,
    VectorParams,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger(__name__)

# Collection definitions: name → (vector_size, distance_metric)
COLLECTIONS: dict[str, tuple[int, Distance]] = {
    "paper_embeddings": (768, Distance.COSINE),
    "user_preferences": (768, Distance.COSINE),
    "query_embeddings": (768, Distance.COSINE),
}

# HNSW index config – tuned for recall/speed balance
HNSW_CONFIG = HnswConfigDiff(m=16, ef_construct=100)
OPTIMIZERS_CONFIG = OptimizersConfigDiff(default_segment_number=2)


async def init_collections(url: str, api_key: str | None = None) -> None:
    client = AsyncQdrantClient(url=url, api_key=api_key)

    existing = {c.name for c in (await client.get_collections()).collections}
    log.info("Existing collections: %s", existing)

    for name, (size, distance) in COLLECTIONS.items():
        if name in existing:
            log.info("Collection '%s' already exists – skipping", name)
            continue

        await client.create_collection(
            collection_name=name,
            vectors_config=VectorParams(size=size, distance=distance),
            hnsw_config=HNSW_CONFIG,
            optimizers_config=OPTIMIZERS_CONFIG,
        )
        log.info("Created collection '%s' (dim=%d, metric=%s)", name, size, distance)

    await client.close()
    log.info("Qdrant initialisation complete.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialise Qdrant collections for SIRA")
    parser.add_argument("--url", default="http://localhost:6333", help="Qdrant base URL")
    parser.add_argument("--api-key", default=None, help="Qdrant API key (optional)")
    args = parser.parse_args()
    asyncio.run(init_collections(args.url, args.api_key))


if __name__ == "__main__":
    main()
