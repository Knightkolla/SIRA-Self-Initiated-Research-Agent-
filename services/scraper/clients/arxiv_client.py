"""
ArXiv Scraper Client - Implementation for ArXiv API
"""
from typing import List
import arxiv
import structlog
from datetime import datetime

from clients.base import BaseScraper
from schemas.paper import PaperCreate
from core.config import settings

logger = structlog.get_logger()


class ArxivClient(BaseScraper):
    """
    ArXiv scraper implementation.
    Uses the official arxiv Python library.
    """
    
    def __init__(self):
        super().__init__("arxiv")
        self.client = arxiv.Client()
    
    def _search_impl(self, query: str, max_results: int = 10) -> List[PaperCreate]:
        """
        Search ArXiv for papers matching the query.
        
        Args:
            query: Search query (can use ArXiv query syntax)
            max_results: Maximum number of results
            
        Returns:
            List of PaperCreate objects
        """
        # Enforce ArXiv rate limit (3 seconds between requests)
        self._enforce_rate_limit(settings.ARXIV_RATE_LIMIT_SECONDS)
        
        # Limit max results to avoid overwhelming the system
        max_results = min(max_results, settings.ARXIV_MAX_RESULTS)
        
        # Create search object
        search = arxiv.Search(
            query=query,
            max_results=max_results,
            sort_by=arxiv.SortCriterion.Relevance,
            sort_order=arxiv.SortOrder.Descending
        )
        
        papers = []
        
        try:
            # Fetch results
            for result in self.client.results(search):
                paper = self._convert_to_paper(result)
                papers.append(paper)
                logger.debug(f"Scraped paper: {paper.id} - {paper.title[:50]}")
        
        except Exception as e:
            logger.error(f"Error fetching from ArXiv", error=str(e), query=query)
            raise
        
        return papers
    
    def get_source_name(self) -> str:
        return "arxiv"

    def _convert_to_paper(self, result: arxiv.Result) -> PaperCreate:
        """
        Convert ArXiv result to PaperCreate schema.
        
        Args:
            result: ArXiv result object
            
        Returns:
            PaperCreate object
        """
        # Extract ArXiv ID (remove version if present)
        arxiv_id = result.entry_id.split('/')[-1].split('v')[0]
        
        # Extract author names
        authors = [author.name for author in result.authors]
        
        # Extract categories
        categories = result.categories
        
        return PaperCreate(
            id=arxiv_id,
            title=result.title,
            abstract=result.summary,
            authors=authors,
            published_date=result.published,
            updated_date=result.updated,
            pdf_url=result.pdf_url,
            source="arxiv",
            categories=categories
        )
