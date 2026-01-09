"""
Base Scraper Client - Abstract interface for all scrapers
This ensures consistency and enforces rate limiting/retry logic
"""
from abc import ABC, abstractmethod
from typing import List, Optional
from tenacity import retry, stop_after_attempt, wait_exponential
import structlog
import time

from schemas.paper import PaperCreate
from core.config import settings

logger = structlog.get_logger()


class BaseScraper(ABC):
    """
    Abstract base class for all scraper implementations.
    
    This enforces:
    - Consistent interface (search method)
    - Rate limiting
    - Retry logic
    - Logging
    """
    
    def __init__(self, source_name: str):
        self.source_name = source_name
        self.last_request_time = 0
        logger.info(f"Initialized {source_name} scraper")
    
    def _enforce_rate_limit(self, wait_seconds: int):
        """Enforce rate limiting between requests"""
        elapsed = time.time() - self.last_request_time
        if elapsed < wait_seconds:
            sleep_time = wait_seconds - elapsed
            logger.debug(f"Rate limiting: sleeping for {sleep_time:.2f}s")
            time.sleep(sleep_time)
        self.last_request_time = time.time()
    
    @retry(
        stop=stop_after_attempt(settings.MAX_RETRIES),
        wait=wait_exponential(multiplier=1, min=settings.RETRY_WAIT_SECONDS, max=10),
        reraise=True
    )
    def search_with_retry(self, query: str, max_results: int = 10) -> List[PaperCreate]:
        """
        Wrapper that adds retry logic to the search method.
        This is the method that should be called externally.
        """
        logger.info(f"Searching {self.source_name}", query=query, max_results=max_results)
        try:
            results = self._search_impl(query, max_results)
            logger.info(f"Found {len(results)} papers from {self.source_name}")
            return results
        except Exception as e:
            logger.error(f"Error searching {self.source_name}", error=str(e))
            raise
    
    @abstractmethod
    def _search_impl(self, query: str, max_results: int) -> List[PaperCreate]:
        """
        Actual implementation of the search logic.
        Must be implemented by subclasses.
        
        Args:
            query: Search query string
            max_results: Maximum number of results to return
            
        Returns:
            List of PaperCreate objects
        """
        pass
