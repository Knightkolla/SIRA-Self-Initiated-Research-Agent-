"""
Celery Tasks for Scraping Operations

Supported sources: arxiv, pubmed, openreview, semantic_scholar
"""
from __future__ import annotations

from typing import Dict, List

import structlog
from celery.schedules import crontab
from sqlalchemy.exc import IntegrityError

from worker import celery_app
from core.database import SessionLocal, Paper
from schemas.paper import PaperCreate
from services.deduplication import deduplicate_batch, is_duplicate_in_db

logger = structlog.get_logger()

# ---------------------------------------------------------------------------
# Source registry
# ---------------------------------------------------------------------------

_SUPPORTED_SOURCES = {"arxiv", "pubmed", "openreview", "semantic_scholar", "semantic-scholar", "s2"}


def _get_client(source: str):
    """Factory: return the appropriate scraper client for *source*."""
    s = source.lower()
    if s == "arxiv":
        from clients.arxiv_client import ArxivClient
        return ArxivClient()
    if s == "pubmed":
        from clients.pubmed_client import PubMedClient
        return PubMedClient()
    if s == "openreview":
        from clients.openreview_client import OpenReviewClient
        return OpenReviewClient()
    if s in {"semantic_scholar", "semantic-scholar", "s2"}:
        from clients.semantic_scholar_client import SemanticScholarClient
        return SemanticScholarClient()
    raise ValueError(
        f"Unsupported source: {source!r}. Supported: {sorted(_SUPPORTED_SOURCES)}"
    )


def _paper_metadata(paper_data: PaperCreate) -> Dict:
    """Pack source-specific scraper data into the canonical JSON metadata field."""
    return {
        "external_id": paper_data.id,
        "authors": paper_data.authors,
        "categories": paper_data.categories,
        "scraper_source": paper_data.source,
    }


def _arxiv_id(paper_data: PaperCreate) -> str | None:
    """Use the canonical arxiv_id column only for ArXiv records."""
    return paper_data.id if paper_data.source.lower() == "arxiv" else None


# ---------------------------------------------------------------------------
# Core scrape task
# ---------------------------------------------------------------------------

@celery_app.task(bind=True, name="scrape_papers", max_retries=3, default_retry_delay=60)
def scrape_papers_task(
    self,
    query: str,
    source: str = "arxiv",
    max_results: int = 10,
) -> Dict:
    """
    Background task: scrape papers from *source* for *query* and persist them.

    Args:
        query: Search query string
        source: One of arxiv | pubmed | openreview | semantic_scholar
        max_results: Maximum number of papers to fetch

    Returns:
        Summary dict with counts.
    """
    logger.info("Starting scrape task", task_id=self.request.id, query=query, source=source)

    try:
        client = _get_client(source)
        papers: List[PaperCreate] = client.search_with_retry(query, max_results)

        # In-batch deduplication before hitting the DB
        papers, batch_dups = deduplicate_batch(papers)

        saved_count = 0
        duplicate_count = batch_dups
        error_count = 0

        db = SessionLocal()
        try:
            for paper_data in papers:
                try:
                    if is_duplicate_in_db(paper_data, db):
                        duplicate_count += 1
                        continue

                    paper = Paper(
                        title=paper_data.title,
                        abstract=paper_data.abstract,
                        published_date=paper_data.published_date,
                        updated_date=paper_data.updated_date,
                        pdf_url=paper_data.pdf_url,
                        doi=getattr(paper_data, "doi", None),
                        arxiv_id=_arxiv_id(paper_data),
                        source=paper_data.source,
                        metadata_=_paper_metadata(paper_data),
                    )
                    db.add(paper)
                    db.commit()
                    saved_count += 1
                    logger.debug("Saved paper", paper_id=paper_data.id)

                except IntegrityError:
                    db.rollback()
                    duplicate_count += 1
                    logger.warning("Integrity error (duplicate)", paper_id=paper_data.id)

                except Exception as exc:
                    db.rollback()
                    error_count += 1
                    logger.error("Error saving paper", paper_id=paper_data.id, error=str(exc))
        finally:
            db.close()

        result = {
            "status": "completed",
            "query": query,
            "source": source,
            "total_found": len(papers) + batch_dups,
            "saved": saved_count,
            "duplicates": duplicate_count,
            "errors": error_count,
        }
        logger.info("Scrape task completed", task_id=self.request.id, **result)
        return result

    except Exception as exc:
        logger.error("Scrape task failed", task_id=self.request.id, error=str(exc))
        try:
            raise self.retry(exc=exc)
        except self.MaxRetriesExceededError:
            return {"status": "failed", "query": query, "source": source, "error": str(exc)}


# ---------------------------------------------------------------------------
# Scheduled scraping tasks
# ---------------------------------------------------------------------------

@celery_app.task(name="scheduled_arxiv_scrape")
def scheduled_arxiv_scrape() -> Dict:
    """Scheduled daily ArXiv scrape for common ML/AI topics."""
    queries = [
        "machine learning",
        "large language models",
        "neural networks",
        "computer vision",
        "natural language processing",
    ]
    results = []
    for q in queries:
        result = scrape_papers_task.apply(args=[q, "arxiv", 50])
        results.append(result.get())
    return {"scheduled": "arxiv", "queries": len(queries), "results": results}


@celery_app.task(name="scheduled_pubmed_scrape")
def scheduled_pubmed_scrape() -> Dict:
    """Scheduled daily PubMed scrape for biomedical AI topics."""
    queries = [
        "artificial intelligence clinical",
        "deep learning medical imaging",
        "natural language processing biomedical",
    ]
    results = []
    for q in queries:
        result = scrape_papers_task.apply(args=[q, "pubmed", 50])
        results.append(result.get())
    return {"scheduled": "pubmed", "queries": len(queries), "results": results}


@celery_app.task(name="scheduled_semantic_scholar_scrape")
def scheduled_semantic_scholar_scrape() -> Dict:
    """Scheduled daily Semantic Scholar scrape."""
    queries = ["transformer architecture", "reinforcement learning", "graph neural networks"]
    results = []
    for q in queries:
        result = scrape_papers_task.apply(args=[q, "semantic_scholar", 50])
        results.append(result.get())
    return {"scheduled": "semantic_scholar", "queries": len(queries), "results": results}


# ---------------------------------------------------------------------------
# Celery Beat schedule
# ---------------------------------------------------------------------------

celery_app.conf.beat_schedule = {
    "daily-arxiv-scrape": {
        "task": "scheduled_arxiv_scrape",
        "schedule": crontab(hour=2, minute=0),  # 02:00 UTC daily
    },
    "daily-pubmed-scrape": {
        "task": "scheduled_pubmed_scrape",
        "schedule": crontab(hour=3, minute=0),  # 03:00 UTC daily
    },
    "daily-semantic-scholar-scrape": {
        "task": "scheduled_semantic_scholar_scrape",
        "schedule": crontab(hour=4, minute=0),  # 04:00 UTC daily
    },
}
