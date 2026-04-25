"""
OpenReview Scraper Client - Uses the OpenReview public REST API v2
https://docs.openreview.net/reference/api-v2
"""
from typing import List, Optional
import httpx
import structlog
from datetime import datetime, timezone

from clients.base import BaseScraper
from schemas.paper import PaperCreate
from core.config import settings

logger = structlog.get_logger()

_OR_BASE = "https://api2.openreview.net"


class OpenReviewClient(BaseScraper):
    """
    OpenReview scraper using the public API v2.

    Supports paginated retrieval of notes (submissions) matching a query.
    """

    def __init__(self):
        super().__init__("openreview")
        self.client = httpx.Client(timeout=30.0)
        self._rate_limit = getattr(settings, "OPENREVIEW_RATE_LIMIT_SECONDS", 1.0)
        self._page_size = 25  # conservative page size

    def get_source_name(self) -> str:
        return "openreview"

    # ------------------------------------------------------------------
    # BaseScraper implementation
    # ------------------------------------------------------------------

    def _search_impl(self, query: str, max_results: int = 10) -> List[PaperCreate]:
        """
        Search OpenReview notes (submissions) matching the query term.
        Paginates through results until max_results is reached.
        """
        max_results = min(max_results, getattr(settings, "OPENREVIEW_MAX_RESULTS", 200))
        papers: List[PaperCreate] = []
        offset = 0

        while len(papers) < max_results:
            limit = min(self._page_size, max_results - len(papers))
            self._enforce_rate_limit(self._rate_limit)

            try:
                response = self.client.get(
                    f"{_OR_BASE}/notes/search",
                    params={
                        "term": query,
                        "limit": limit,
                        "offset": offset,
                        "source": "forum",
                    },
                )
                response.raise_for_status()
                data = response.json()
            except httpx.HTTPStatusError as exc:
                logger.error(
                    "OpenReview HTTP error",
                    status_code=exc.response.status_code,
                    error=str(exc),
                )
                raise
            except Exception as exc:
                logger.error("OpenReview request error", error=str(exc))
                raise

            notes = data.get("notes", [])
            if not notes:
                logger.info("No more OpenReview results", query=query, offset=offset)
                break

            for note in notes:
                paper = self._convert_note(note)
                if paper:
                    papers.append(paper)
                    logger.debug("Scraped OpenReview paper", paper_id=paper.id, title=paper.title[:50])

            # Pagination: if fewer results than requested, we've hit the end
            if len(notes) < limit:
                break

            offset += limit

        return papers

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _convert_note(self, note: dict) -> Optional[PaperCreate]:
        """Convert an OpenReview note dict to PaperCreate."""
        try:
            note_id = note.get("id")
            if not note_id:
                return None

            content = note.get("content") or {}

            # Title — stored as {"value": "..."} in API v2
            title_field = content.get("title") or {}
            title = (
                title_field.get("value", "") if isinstance(title_field, dict) else str(title_field)
            ).strip()
            if not title:
                return None

            # Abstract
            abstract_field = content.get("abstract") or {}
            abstract: Optional[str] = (
                abstract_field.get("value") if isinstance(abstract_field, dict) else str(abstract_field)
            ) or None

            # Authors
            authors_field = content.get("authors") or {}
            raw_authors = (
                authors_field.get("value", []) if isinstance(authors_field, dict) else authors_field
            )
            authors: List[str] = raw_authors if isinstance(raw_authors, list) else []

            # Published date — cdate is creation timestamp in ms
            published_date: Optional[datetime] = None
            cdate = note.get("cdate") or note.get("pdate")
            if cdate:
                try:
                    published_date = datetime.fromtimestamp(cdate / 1000, tz=timezone.utc)
                except (ValueError, OSError):
                    pass

            # PDF URL
            pdf_field = content.get("pdf") or {}
            pdf_value = (
                pdf_field.get("value") if isinstance(pdf_field, dict) else str(pdf_field)
            ) or ""
            pdf_url: Optional[str] = None
            if pdf_value:
                if pdf_value.startswith("http"):
                    pdf_url = pdf_value
                elif pdf_value.startswith("/pdf/"):
                    pdf_url = f"https://openreview.net{pdf_value}"

            # Keywords as categories
            kw_field = content.get("keywords") or {}
            raw_kw = (
                kw_field.get("value", []) if isinstance(kw_field, dict) else kw_field
            )
            categories: List[str] = raw_kw if isinstance(raw_kw, list) else []

            # Venue / forum as a category hint
            venue_field = content.get("venue") or {}
            venue = (
                venue_field.get("value") if isinstance(venue_field, dict) else str(venue_field)
            ) or ""
            if venue and venue not in categories:
                categories.append(venue)

            return PaperCreate(
                id=f"or_{note_id}",
                title=title,
                abstract=abstract,
                authors=authors,
                published_date=published_date,
                updated_date=None,
                pdf_url=pdf_url,
                source="openreview",
                categories=categories,
                doi=None,
            )

        except Exception as exc:
            logger.error("Error converting OpenReview note", error=str(exc))
            return None

    def __del__(self):
        if hasattr(self, "client"):
            self.client.close()
