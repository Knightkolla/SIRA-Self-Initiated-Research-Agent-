"""
Neo4j constraint and index initialisation script.

Creates node labels, uniqueness constraints, and indexes for SIRA's
knowledge graph:
  - Paper nodes
  - Author nodes
  - Concept nodes
  - Venue nodes
  - CITES / AUTHORED_BY / RELATED_TO relationships

Usage:
    python scripts/init_neo4j.py [--url bolt://localhost:7687]
                                  [--user neo4j]
                                  [--password sira_dev_password]
"""
from __future__ import annotations

import argparse
import asyncio
import logging

from neo4j import AsyncGraphDatabase

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger(__name__)

# Each tuple: (Cypher statement, description)
SETUP_STATEMENTS: list[tuple[str, str]] = [
    # ── Uniqueness constraints ──────────────────────────────────────────────
    (
        "CREATE CONSTRAINT paper_id IF NOT EXISTS FOR (p:Paper) REQUIRE p.id IS UNIQUE",
        "Unique constraint on Paper.id",
    ),
    (
        "CREATE CONSTRAINT paper_doi IF NOT EXISTS FOR (p:Paper) REQUIRE p.doi IS UNIQUE",
        "Unique constraint on Paper.doi",
    ),
    (
        "CREATE CONSTRAINT author_id IF NOT EXISTS FOR (a:Author) REQUIRE a.id IS UNIQUE",
        "Unique constraint on Author.id",
    ),
    (
        "CREATE CONSTRAINT author_orcid IF NOT EXISTS FOR (a:Author) REQUIRE a.orcid IS UNIQUE",
        "Unique constraint on Author.orcid",
    ),
    (
        "CREATE CONSTRAINT concept_name IF NOT EXISTS FOR (c:Concept) REQUIRE c.name IS UNIQUE",
        "Unique constraint on Concept.name",
    ),
    (
        "CREATE CONSTRAINT venue_id IF NOT EXISTS FOR (v:Venue) REQUIRE v.id IS UNIQUE",
        "Unique constraint on Venue.id",
    ),
    # ── Full-text indexes ───────────────────────────────────────────────────
    (
        """
        CREATE FULLTEXT INDEX paper_fulltext IF NOT EXISTS
        FOR (p:Paper) ON EACH [p.title, p.abstract]
        """,
        "Full-text index on Paper title + abstract",
    ),
    (
        """
        CREATE FULLTEXT INDEX author_name_fulltext IF NOT EXISTS
        FOR (a:Author) ON EACH [a.name]
        """,
        "Full-text index on Author name",
    ),
    (
        """
        CREATE FULLTEXT INDEX concept_fulltext IF NOT EXISTS
        FOR (c:Concept) ON EACH [c.name, c.description]
        """,
        "Full-text index on Concept name + description",
    ),
    # ── Range / lookup indexes ──────────────────────────────────────────────
    (
        "CREATE INDEX paper_published_date IF NOT EXISTS FOR (p:Paper) ON (p.published_date)",
        "Index on Paper.published_date",
    ),
    (
        "CREATE INDEX paper_source IF NOT EXISTS FOR (p:Paper) ON (p.source)",
        "Index on Paper.source",
    ),
    (
        "CREATE INDEX paper_citation_count IF NOT EXISTS FOR (p:Paper) ON (p.citation_count)",
        "Index on Paper.citation_count",
    ),
]


async def init_graph(url: str, user: str, password: str) -> None:
    driver = AsyncGraphDatabase.driver(url, auth=(user, password))
    await driver.verify_connectivity()
    log.info("Connected to Neo4j at %s", url)

    async with driver.session() as session:
        for cypher, description in SETUP_STATEMENTS:
            try:
                await session.run(cypher)
                log.info("OK  %s", description)
            except Exception as exc:
                # Constraint/index already exists → not fatal
                log.warning("SKIP %s – %s", description, exc)

    await driver.close()
    log.info("Neo4j initialisation complete.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialise Neo4j schema for SIRA")
    parser.add_argument("--url", default="bolt://localhost:7687")
    parser.add_argument("--user", default="neo4j")
    parser.add_argument("--password", default="sira_dev_password")
    args = parser.parse_args()
    asyncio.run(init_graph(args.url, args.user, args.password))


if __name__ == "__main__":
    main()
