"""
Base Scraper Client - Abstract interface for all scrapers
This ensures consistency and enforces rate limiting/retry logic
"""
from abc import ABC, abstractmethod
from typing import List, Optional
from tenacity import retry, stop_after_attempt, wait_exponential, before_sleep_log
import structlog
import time
import logging

from schemas.paper import PaperCreate
from core.config import settings

logger = structlog.get_logger()


class BaseScraper(ABC):
    """
    Abstract base class for all scraper implementations.

    Enforces:
    - Consistent interface (search method)
    - Rate limiting between requests
    - Exponential backoff retry logic
    - Structured logging
    """

    def __init__(self, source_name: str):
        self.source_name = source_name
        self.last_request_time: float = 0.0
        logger.info("Initialized scraper", source=source_name)

    def _enforce_rate_limit(self, wait_seconds: float) -> None:
        """Enforce minimum wait between requests to respect API rate limits."""
        elapsed = time.monotonic() - self.last_request_time
        if elapsed < wait_seconds:
            sleep_time = wait_seconds - elapsed
            logger.debug("Rate limiting", source=self.source_name, sleep_seconds=round(sleep_time, 2))
            time.sleep(sleep_time)
        self.last_request_time = time.monotonic()

    def search_with_retry(self, query: str, max_results: int = 10) -> List[PaperCreate]:
        """
        Public entry point: search with automatic exponential-backoff retries.

        Args:
            query: Search query string
            max_results: Maximum number of results to return

        Returns:
            List of PaperCreate objects
        """
        @retry(
            stop=stop_after_attempt(settings.MAX_RETRIES),
            wait=wait_exponential(multiplier=1, min=settings.RETRY_WAIT_SECONDS, max=60),
            reraise=True,
            before_sleep=before_sleep_log(logging.getLogger(__name__), logging.WARNING),
        )
        def _run() -> List[PaperCreate]:
            logger.info("Searching source", source=self.source_name, query=query, max_results=max_results)
            try:
                results = self._search_impl(query, max_results)
                logger.info("Search complete", source=self.source_name, count=len(results))
                return results
            except Exception as exc:
                logger.error("Search error", source=self.source_name, error=str(exc))
                raise

        return _run()

    @abstractmethod
    def _search_impl(self, query: str, max_results: int) -> List[PaperCreate]:
        """
        Actual search implementation — must be provided by each subclass.

        Args:
            query: Search query string
            max_results: Maximum number of results to return

        Returns:
            List of PaperCreate objects
        """
        pass

    @abstractmethod
    def get_source_name(self) -> str:
        """Return the canonical source identifier string."""
        pass
