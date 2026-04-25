"""
Database seeding utility for SIRA.

Populates PostgreSQL with a small set of realistic sample data useful for
development and integration testing:
  - 3 venues
  - 5 papers (with full-text search vectors)
  - 4 authors
  - paper_author associations
  - 1 demo user (password: "changeme")

Usage:
    python scripts/seed_db.py [--database-url postgresql+asyncpg://...]
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import os
import uuid
from datetime import datetime, timezone

from passlib.context import CryptContext
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger(__name__)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# ─────────────────────────────────────────────
# Seed data
# ─────────────────────────────────────────────
VENUES = [
    {"name": "NeurIPS", "abbreviation": "NeurIPS", "venue_type": "conference", "publisher": "NeurIPS Foundation"},
    {"name": "ICML", "abbreviation": "ICML", "venue_type": "conference", "publisher": "PMLR"},
    {"name": "arXiv Preprints", "abbreviation": "arXiv", "venue_type": "preprint", "publisher": "Cornell University"},
]

AUTHORS = [
    {"name": "Alice Researcher", "email": "alice@example.edu", "orcid": "0000-0001-0001-0001", "affiliations": ["MIT"], "h_index": 12},
    {"name": "Bob Scientist", "email": "bob@example.edu", "orcid": "0000-0001-0002-0002", "affiliations": ["Stanford"], "h_index": 8},
    {"name": "Carol Engineer", "email": "carol@example.edu", "orcid": "0000-0001-0003-0003", "affiliations": ["CMU"], "h_index": 5},
    {"name": "Dave Analyst", "email": "dave@example.edu", "orcid": None, "affiliations": ["Oxford"], "h_index": 3},
]

PAPERS = [
    {
        "title": "Attention Is All You Need",
        "abstract": "We propose a new simple network architecture, the Transformer, based solely on attention mechanisms.",
        "source": "arxiv",
        "doi": "10.48550/arXiv.1706.03762",
        "arxiv_id": "1706.03762",
        "citation_count": 90000,
        "published_date": datetime(2017, 6, 12, tzinfo=timezone.utc),
        "venue_idx": 2,  # arXiv
        "author_idxs": [0, 1],
    },
    {
        "title": "BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding",
        "abstract": "We introduce BERT, a new language representation model designed to pre-train deep bidirectional representations.",
        "source": "arxiv",
        "doi": "10.48550/arXiv.1810.04805",
        "arxiv_id": "1810.04805",
        "citation_count": 60000,
        "published_date": datetime(2018, 10, 11, tzinfo=timezone.utc),
        "venue_idx": 2,
        "author_idxs": [1, 2],
    },
    {
        "title": "SciBERT: A Pretrained Language Model for Scientific Text",
        "abstract": "We release SciBERT, a pretrained language model based on BERT to address the lack of high-quality, large-scale labelled scientific data.",
        "source": "arxiv",
        "doi": "10.48550/arXiv.1903.10676",
        "arxiv_id": "1903.10676",
        "citation_count": 3000,
        "published_date": datetime(2019, 3, 26, tzinfo=timezone.utc),
        "venue_idx": 2,
        "author_idxs": [2, 3],
    },
    {
        "title": "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks",
        "abstract": "We explore a general-purpose fine-tuning recipe for retrieval-augmented generation (RAG).",
        "source": "neurips",
        "doi": None,
        "arxiv_id": "2005.11401",
        "citation_count": 5000,
        "published_date": datetime(2020, 5, 22, tzinfo=timezone.utc),
        "venue_idx": 0,  # NeurIPS
        "author_idxs": [0, 3],
    },
    {
        "title": "Knowledge Graphs and Their Applications in Research Discovery",
        "abstract": "A survey of knowledge graph construction techniques and their applications in academic research discovery systems.",
        "source": "icml",
        "doi": None,
        "arxiv_id": None,
        "citation_count": 120,
        "published_date": datetime(2022, 7, 1, tzinfo=timezone.utc),
        "venue_idx": 1,  # ICML
        "author_idxs": [1, 2, 3],
    },
]

DEMO_USER = {
    "email": "demo@sira.dev",
    "name": "Demo User",
    "password": "changeme",
}


# ─────────────────────────────────────────────
# Seeding logic
# ─────────────────────────────────────────────
async def seed(database_url: str) -> None:
    engine = create_async_engine(database_url, echo=False)
    Session = async_sessionmaker(engine, expire_on_commit=False)

    async with Session() as session:
        async with session.begin():
            # Venues
            venue_ids: list[str] = []
            for v in VENUES:
                vid = str(uuid.uuid4())
                venue_ids.append(vid)
                await session.execute(
                    text(
                        """
                        INSERT INTO venues (id, name, abbreviation, venue_type, publisher)
                        VALUES (:id, :name, :abbreviation, :venue_type, :publisher)
                        ON CONFLICT (name) DO NOTHING
                        """
                    ),
                    {**v, "id": vid},
                )
            log.info("Seeded %d venues", len(VENUES))

            # Re-fetch actual venue IDs (in case of ON CONFLICT DO NOTHING)
            rows = await session.execute(text("SELECT id, name FROM venues ORDER BY created_at"))
            venue_map = {row.name: str(row.id) for row in rows}

            # Authors
            author_ids: list[str] = []
            for a in AUTHORS:
                aid = str(uuid.uuid4())
                author_ids.append(aid)
                await session.execute(
                    text(
                        """
                        INSERT INTO authors (id, name, email, orcid, affiliations, h_index)
                        VALUES (:id, :name, :email, :orcid, :affiliations::jsonb, :h_index)
                        ON CONFLICT (orcid) DO NOTHING
                        """
                    ),
                    {
                        "id": aid,
                        "name": a["name"],
                        "email": a["email"],
                        "orcid": a["orcid"],
                        "affiliations": str(a["affiliations"]).replace("'", '"'),
                        "h_index": a["h_index"],
                    },
                )
            log.info("Seeded %d authors", len(AUTHORS))

            # Re-fetch author IDs
            rows = await session.execute(text("SELECT id, name FROM authors ORDER BY created_at"))
            author_map = {row.name: str(row.id) for row in rows}

            # Papers + paper_authors
            for p in PAPERS:
                pid = str(uuid.uuid4())
                venue_name = VENUES[p["venue_idx"]]["name"]
                vid = venue_map.get(venue_name)
                await session.execute(
                    text(
                        """
                        INSERT INTO papers
                            (id, title, abstract, source, doi, arxiv_id, citation_count,
                             published_date, venue_id)
                        VALUES
                            (:id, :title, :abstract, :source, :doi, :arxiv_id,
                             :citation_count, :published_date, :venue_id)
                        ON CONFLICT DO NOTHING
                        """
                    ),
                    {
                        "id": pid,
                        "title": p["title"],
                        "abstract": p["abstract"],
                        "source": p["source"],
                        "doi": p["doi"],
                        "arxiv_id": p["arxiv_id"],
                        "citation_count": p["citation_count"],
                        "published_date": p["published_date"],
                        "venue_id": vid,
                    },
                )
                for pos, aidx in enumerate(p["author_idxs"]):
                    author_name = AUTHORS[aidx]["name"]
                    aid = author_map.get(author_name)
                    if aid:
                        await session.execute(
                            text(
                                """
                                INSERT INTO paper_authors (paper_id, author_id, author_position)
                                VALUES (:paper_id, :author_id, :pos)
                                ON CONFLICT DO NOTHING
                                """
                            ),
                            {"paper_id": pid, "author_id": aid, "pos": pos},
                        )
            log.info("Seeded %d papers", len(PAPERS))

            # Demo user
            hashed = pwd_context.hash(DEMO_USER["password"])
            await session.execute(
                text(
                    """
                    INSERT INTO users (id, email, name, hashed_password)
                    VALUES (:id, :email, :name, :hashed_password)
                    ON CONFLICT (email) DO NOTHING
                    """
                ),
                {
                    "id": str(uuid.uuid4()),
                    "email": DEMO_USER["email"],
                    "name": DEMO_USER["name"],
                    "hashed_password": hashed,
                },
            )
            log.info("Seeded demo user: %s", DEMO_USER["email"])

    await engine.dispose()
    log.info("Seeding complete.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed SIRA PostgreSQL database")
    default_url = os.getenv(
        "DATABASE_URL",
        "postgresql+asyncpg://sira:sira_dev_password@localhost:5432/sira",
    )
    parser.add_argument("--database-url", default=default_url)
    args = parser.parse_args()
    asyncio.run(seed(args.database_url))


if __name__ == "__main__":
    main()
