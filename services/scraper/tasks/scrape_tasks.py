"""
Celery Tasks for Scraping Operations
"""
from typing import List, Dict
import structlog
from sqlalchemy.exc import IntegrityError

from worker import celery_app
from core.database import SessionLocal, Paper
from schemas.paper import PaperCreate

logger = structlog.get_logger()


@celery_app.task(bind=True, name="scrape_papers")
def scrape_papers_task(self, query: str, source: str = "arxiv", max_results: int = 10) -> Dict:
    """
    Background task to scrape papers from a source.
    
    Args:
        query: Search query
        source: Source to scrape from ('arxiv' or 'semantic_scholar')
        max_results: Maximum number of results
        
    Returns:
        Dictionary with task results
    """
    logger.info(f"Starting scrape task", task_id=self.request.id, query=query, source=source)
    
    try:
        # Get the appropriate client (Factory Pattern)
        if source.lower() == "arxiv":
            from clients.arxiv_client import ArxivClient
            client = ArxivClient()
        elif source.lower() in ["semantic_scholar", "semantic-scholar", "s2"]:
            from clients.semantic_scholar_client import SemanticScholarClient
            client = SemanticScholarClient()
        else:
            raise ValueError(f"Unsupported source: {source}. Supported sources: arxiv, semantic_scholar")

        
        # Search for papers
        papers = client.search_with_retry(query, max_results)
        
        # Save to database
        saved_count = 0
        duplicate_count = 0
        error_count = 0
        
        db = SessionLocal()
        try:
            for paper_data in papers:
                try:
                    # Check if paper already exists
                    existing = db.query(Paper).filter(Paper.id == paper_data.id).first()
                    
                    if existing:
                        logger.debug(f"Paper already exists: {paper_data.id}")
                        duplicate_count += 1
                        continue
                    
                    # Create new paper
                    paper = Paper(
                        id=paper_data.id,
                        title=paper_data.title,
                        abstract=paper_data.abstract,
                        authors=paper_data.authors,
                        published_date=paper_data.published_date,
                        updated_date=paper_data.updated_date,
                        pdf_url=paper_data.pdf_url,
                        source=paper_data.source,
                        categories=paper_data.categories
                    )
                    
                    db.add(paper)
                    db.commit()
                    saved_count += 1
                    logger.debug(f"Saved paper: {paper_data.id}")
                    
                except IntegrityError as e:
                    db.rollback()
                    duplicate_count += 1
                    logger.warning(f"Duplicate paper: {paper_data.id}")
                    
                except Exception as e:
                    db.rollback()
                    error_count += 1
                    logger.error(f"Error saving paper", paper_id=paper_data.id, error=str(e))
        
        finally:
            db.close()
        
        result = {
            "status": "completed",
            "query": query,
            "source": source,
            "total_found": len(papers),
            "saved": saved_count,
            "duplicates": duplicate_count,
            "errors": error_count
        }
        
        logger.info(f"Scrape task completed", task_id=self.request.id, **result)
        return result
        
    except Exception as e:
        logger.error(f"Scrape task failed", task_id=self.request.id, error=str(e))
        return {
            "status": "failed",
            "query": query,
            "source": source,
            "error": str(e)
        }
