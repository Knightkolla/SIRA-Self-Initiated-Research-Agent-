"""
Duplicate detection for scraped academic papers.

Strategy (in priority order):
1. Exact DOI match  — strongest signal
2. Exact title match (case-insensitive, normalised whitespace)
3. Fuzzy title similarity ≥ threshold (catches minor OCR / formatting differences)

The service works both against an in-memory list (for deduplicating a single
batch) and against the database (for cross-batch deduplication).
"""
from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from typing import List, Optional, Tuple

import structlog
from sqlalchemy.orm import Session

from core.database import Paper
from schemas.paper import PaperCreate

logger = structlog.get_logger()

# Minimum normalised title similarity to consider two papers duplicates
_TITLE_SIMILARITY_THRESHOLD = 0.92


# ---------------------------------------------------------------------------
# Text normalisation helpers
# ---------------------------------------------------------------------------

def _normalise_title(title: str) -> str:
    """Lower-case, strip accents, collapse whitespace, remove punctuation."""
    # Unicode normalisation (NFD → strip combining chars)
    nfd = unicodedata.normalize("NFD", title)
    ascii_approx = "".join(c for c in nfd if unicodedata.category(c) != "Mn")
    lower = ascii_approx.lower()
    # Remove punctuation except hyphens (keep word boundaries)
    no_punct = re.sub(r"[^\w\s-]", " ", lower)
    return re.sub(r"\s+", " ", no_punct).strip()


def _title_similarity(a: str, b: str) -> float:
    """Return SequenceMatcher ratio for two normalised titles."""
    return SequenceMatcher(None, _normalise_title(a), _normalise_title(b)).ratio()


def _doi_match(doi_a: Optional[str], doi_b: Optional[str]) -> bool:
    """Return True if both DOIs are non-empty and equal (case-insensitive)."""
    if not doi_a or not doi_b:
        return False
    return doi_a.strip().lower() == doi_b.strip().lower()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def is_duplicate_in_db(paper: PaperCreate, db: Session) -> bool:
    """
    Check whether *paper* already exists in the database.

    Checks (in order):
      1. Same source-specific external ID
      2. Same DOI
      3. Exact normalised title match
      4. Fuzzy title similarity ≥ threshold
    """
    # 1. Source-specific external ID. The canonical DB primary key is a UUID, so
    # scraper IDs live in either arxiv_id or metadata.external_id.
    if paper.source.lower() == "arxiv":
        if db.query(Paper).filter(Paper.arxiv_id == paper.id).first():
            logger.debug("Duplicate by ArXiv ID", arxiv_id=paper.id)
            return True
    elif db.query(Paper).filter(
        Paper.metadata_["external_id"].astext == paper.id,
        Paper.metadata_["scraper_source"].astext == paper.source,
    ).first():
        logger.debug("Duplicate by external ID", paper_id=paper.id, source=paper.source)
        return True

    # 2. DOI
    if paper.doi:
        if db.query(Paper).filter(Paper.doi == paper.doi).first():
            logger.debug("Duplicate by DOI", doi=paper.doi)
            return True

    # 3. Exact normalised title
    norm_title = _normalise_title(paper.title)
    candidates = (
        db.query(Paper)
        .filter(Paper.title.ilike(f"%{paper.title[:30]}%"))
        .limit(50)
        .all()
    )
    for candidate in candidates:
        if _normalise_title(candidate.title) == norm_title:
            logger.debug("Duplicate by exact title", title=paper.title[:60])
            return True
        if _title_similarity(paper.title, candidate.title) >= _TITLE_SIMILARITY_THRESHOLD:
            logger.debug(
                "Duplicate by fuzzy title",
                title=paper.title[:60],
                candidate=candidate.title[:60],
            )
            return True

    return False


def deduplicate_batch(papers: List[PaperCreate]) -> Tuple[List[PaperCreate], int]:
    """
    Remove duplicates within a single batch (no DB access).

    Returns:
        (unique_papers, duplicate_count)
    """
    seen_ids: set[str] = set()
    seen_dois: set[str] = set()
    seen_titles: List[str] = []
    unique: List[PaperCreate] = []
    dup_count = 0

    for paper in papers:
        # ID check
        if paper.id in seen_ids:
            dup_count += 1
            continue

        # DOI check
        if paper.doi and paper.doi.lower() in seen_dois:
            dup_count += 1
            continue

        # Title check
        norm = _normalise_title(paper.title)
        is_dup = False
        for existing_norm in seen_titles:
            if existing_norm == norm:
                is_dup = True
                break
            if SequenceMatcher(None, norm, existing_norm).ratio() >= _TITLE_SIMILARITY_THRESHOLD:
                is_dup = True
                break

        if is_dup:
            dup_count += 1
            continue

        # Accept
        seen_ids.add(paper.id)
        if paper.doi:
            seen_dois.add(paper.doi.lower())
        seen_titles.append(norm)
        unique.append(paper)

    logger.info("Batch deduplication complete", total=len(papers), unique=len(unique), duplicates=dup_count)
    return unique, dup_count
