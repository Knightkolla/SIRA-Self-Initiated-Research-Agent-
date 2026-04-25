"""
Semantic Scholar Scraper Client - Implementation for Semantic Scholar API
"""
from typing import List, Optional
import httpx
import structlog
from datetime import datetime

from clients.base import BaseScraper
from schemas.paper import PaperCreate
from core.config import settings

logger = structlog.get_logger()

_SS_FIELDS = "paperId,title,abstract,authors,year,publicationDate,openAccessPdf,citationCount,fieldsOfStudy,externalIds"


class SemanticScholarClient(BaseScraper):
    """
    Semantic Scholar scraper using the free Academic Graph API.
    Supports batch paper lookups by paper ID in addition to keyword search.
    """

    def __init__(self):
        super().__init__("semantic_scholar")
        self.base_url = settings.SEMANTIC_SCHOLAR_API_URL
        self.client = httpx.Client(timeout=30.0)

    def get_source_name(self) -> str:
        return "semantic_scholar"

    # ------------------------------------------------------------------
    # Public helpers
    # ------------------------------------------------------------------

    def get_papers_batch(self, paper_ids: List[str]) -> List[PaperCreate]:
        """
        Fetch a batch of papers by their Semantic Scholar paper IDs.
        The API accepts up to 500 IDs per request.

        Args:
            paper_ids: List of Semantic Scholar paper IDs

        Returns:
            List of PaperCreate objects
        """
        if not paper_ids:
            return []

        papers: List[PaperCreate] = []
        batch_size = 500

        for i in range(0, len(paper_ids), batch_size):
            batch = paper_ids[i : i + batch_size]
            self._enforce_rate_limit(settings.SEMANTIC_SCHOLAR_RATE_LIMIT_SECONDS)

            try:
                response = self.client.post(
                    f"{self.base_url}/paper/batch",
                    params={"fields": _SS_FIELDS},
                    json={"ids": batch},
                )
                response.raise_for_status()
                for item in response.json():
                    if item:
                        paper = self._convert_to_paper(item)
                        if paper:
                            papers.append(paper)
            except httpx.HTTPStatusError as exc:
                logger.error(
                    "HTTP error in batch fetch",
                    status_code=exc.response.status_code,
                    error=str(exc),
                )
                raise

        return papers

    # ------------------------------------------------------------------
    # BaseScraper implementation
    # ------------------------------------------------------------------

    def _search_impl(self, query: str, max_results: int = 10) -> List[PaperCreate]:
        """Search Semantic Scholar for papers matching the query."""
        self._enforce_rate_limit(settings.SEMANTIC_SCHOLAR_RATE_LIMIT_SECONDS)

        max_results = min(max_results, settings.SEMANTIC_SCHOLAR_MAX_RESULTS)
        papers: List[PaperCreate] = []
        offset = 0
        limit = min(100, max_results)

        try:
            while len(papers) < max_results:
                params = {
                    "query": query,
                    "offset": offset,
                    "limit": limit,
                    "fields": _SS_FIELDS,
                }
                response = self.client.get(f"{self.base_url}/paper/search", params=params)
                response.raise_for_status()
                data = response.json()

                if "data" not in data or not data["data"]:
                    break

                for result in data["data"]:
                    if len(papers) >= max_results:
                        break
                    paper = self._convert_to_paper(result)
                    if paper:
                        papers.append(paper)
                        logger.debug("Scraped paper", paper_id=paper.id, title=paper.title[:50])

                total = data.get("total", 0)
                if offset + limit >= total or len(data["data"]) < limit:
                    break

                offset += limit
                if len(papers) < max_results:
                    self._enforce_rate_limit(settings.SEMANTIC_SCHOLAR_RATE_LIMIT_SECONDS)

        except httpx.HTTPStatusError as exc:
            logger.error(
                "HTTP error from Semantic Scholar",
                status_code=exc.response.status_code,
                error=str(exc),
            )
            raise
        except Exception as exc:
            logger.error("Error fetching from Semantic Scholar", error=str(exc), query=query)
            raise

        return papers

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _convert_to_paper(self, result: dict) -> Optional[PaperCreate]:
        """Convert a Semantic Scholar API result dict to PaperCreate."""
        try:
            paper_id = result.get("paperId")
            if not paper_id:
                return None

            title = result.get("title", "")
            if not title:
                return None

            authors = [a.get("name", "Unknown") for a in (result.get("authors") or [])]
            abstract = result.get("abstract")

            # Extract DOI from externalIds if available
            external_ids = result.get("externalIds") or {}
            doi = external_ids.get("DOI")

            published_date = None
            if result.get("publicationDate"):
                try:
                    published_date = datetime.fromisoformat(result["publicationDate"])
                except (ValueError, TypeError):
                    pass
            if published_date is None and result.get("year"):
                published_date = datetime(result["year"], 1, 1)

            pdf_url = None
            if result.get("openAccessPdf"):
                pdf_url = result["openAccessPdf"].get("url")

            categories = result.get("fieldsOfStudy") or []

            return PaperCreate(
                id=f"s2_{paper_id}",
                title=title,
                abstract=abstract,
                authors=authors,
                published_date=published_date,
                updated_date=None,
                pdf_url=pdf_url,
                source="semantic_scholar",
                categories=categories,
                doi=doi,
            )

        except Exception as exc:
            logger.error("Error converting Semantic Scholar result", error=str(exc))
            return None

    def __del__(self):
        if hasattr(self, "client"):
            self.client.close()
