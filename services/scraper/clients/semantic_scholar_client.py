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


class SemanticScholarClient(BaseScraper):
    """
    Semantic Scholar scraper implementation.
    Uses the free Semantic Scholar Academic Graph API.
    """
    
    def __init__(self):
        super().__init__("semantic_scholar")
        self.base_url = settings.SEMANTIC_SCHOLAR_API_URL
        self.client = httpx.Client(timeout=30.0)
    
    def _search_impl(self, query: str, max_results: int = 10) -> List[PaperCreate]:
        """
        Search Semantic Scholar for papers matching the query.
        
        Args:
            query: Search query
            max_results: Maximum number of results
            
        Returns:
            List of PaperCreate objects
        """
        # Enforce rate limit (1 second between requests for free tier)
        self._enforce_rate_limit(settings.SEMANTIC_SCHOLAR_RATE_LIMIT_SECONDS)
        
        # Limit max results
        max_results = min(max_results, settings.SEMANTIC_SCHOLAR_MAX_RESULTS)
        
        papers = []
        offset = 0
        limit = min(100, max_results)  # API max is 100 per request
        
        try:
            while len(papers) < max_results:
                # Build request parameters
                params = {
                    "query": query,
                    "offset": offset,
                    "limit": limit,
                    "fields": "paperId,title,abstract,authors,year,publicationDate,openAccessPdf,citationCount,fieldsOfStudy"
                }
                
                # Make API request
                response = self.client.get(
                    f"{self.base_url}/paper/search",
                    params=params
                )
                response.raise_for_status()
                
                data = response.json()
                
                # Check if we have results
                if "data" not in data or not data["data"]:
                    logger.info("No more results from Semantic Scholar")
                    break
                
                # Convert results to papers
                for result in data["data"]:
                    if len(papers) >= max_results:
                        break
                    
                    paper = self._convert_to_paper(result)
                    if paper:  # Only add if conversion was successful
                        papers.append(paper)
                        logger.debug(f"Scraped paper: {paper.id} - {paper.title[:50]}")
                
                # Check if there are more results
                total = data.get("total", 0)
                if offset + limit >= total or len(data["data"]) < limit:
                    break
                
                offset += limit
                
                # Enforce rate limit between pagination requests
                if len(papers) < max_results:
                    self._enforce_rate_limit(settings.SEMANTIC_SCHOLAR_RATE_LIMIT_SECONDS)
        
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error from Semantic Scholar", status_code=e.response.status_code, error=str(e))
            raise
        except Exception as e:
            logger.error(f"Error fetching from Semantic Scholar", error=str(e), query=query)
            raise
        
        return papers
    
    def _convert_to_paper(self, result: dict) -> Optional[PaperCreate]:
        """
        Convert Semantic Scholar result to PaperCreate schema.
        
        Args:
            result: Semantic Scholar result object
            
        Returns:
            PaperCreate object or None if conversion fails
        """
        try:
            # Extract paper ID
            paper_id = result.get("paperId")
            if not paper_id:
                logger.warning("Paper missing ID, skipping")
                return None
            
            # Extract title
            title = result.get("title", "")
            if not title:
                logger.warning(f"Paper {paper_id} missing title, skipping")
                return None
            
            # Extract authors
            authors = []
            if "authors" in result and result["authors"]:
                authors = [author.get("name", "Unknown") for author in result["authors"]]
            
            # Extract abstract
            abstract = result.get("abstract")
            
            # Extract publication date
            published_date = None
            if "publicationDate" in result and result["publicationDate"]:
                try:
                    published_date = datetime.fromisoformat(result["publicationDate"])
                except (ValueError, TypeError):
                    # Fallback to year if date parsing fails
                    if "year" in result and result["year"]:
                        published_date = datetime(result["year"], 1, 1)
            
            # Extract PDF URL (open access)
            pdf_url = None
            if "openAccessPdf" in result and result["openAccessPdf"]:
                pdf_url = result["openAccessPdf"].get("url")
            
            # Extract fields of study (categories)
            categories = result.get("fieldsOfStudy", []) or []
            
            return PaperCreate(
                id=f"s2_{paper_id}",  # Prefix with 's2_' to distinguish from ArXiv
                title=title,
                abstract=abstract,
                authors=authors,
                published_date=published_date,
                updated_date=None,  # Semantic Scholar doesn't provide update dates
                pdf_url=pdf_url,
                source="semantic_scholar",
                categories=categories
            )
        
        except Exception as e:
            logger.error(f"Error converting Semantic Scholar result", error=str(e), result=result)
            return None
    
    def __del__(self):
        """Cleanup HTTP client"""
        if hasattr(self, 'client'):
            self.client.close()
