"""
API Endpoints for Scraper Service
"""
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from sqlalchemy import or_
from typing import List
from uuid import UUID
import structlog

from schemas.paper import ScrapeRequest, ScrapeResponse, PaperResponse
from tasks.scrape_tasks import scrape_papers_task
from core.database import get_db, Paper

logger = structlog.get_logger()

router = APIRouter()


@router.post("/scrape", response_model=ScrapeResponse)
async def trigger_scrape(request: ScrapeRequest):
    """
    Trigger a scraping task in the background.
    
    Args:
        request: Scrape request with query, source, and max_results
        
    Returns:
        Task ID and status
    """
    logger.info("Triggering scrape", query=request.query, source=request.source)
    
    try:
        # Trigger Celery task
        task = scrape_papers_task.delay(
            query=request.query,
            source=request.source,
            max_results=request.max_results
        )
        
        return ScrapeResponse(
            task_id=task.id,
            status="pending",
            message=f"Scraping task started for query: {request.query}"
        )
    
    except Exception as e:
        logger.error("Failed to trigger scrape", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to start scraping: {str(e)}")


@router.get("/task/{task_id}")
async def get_task_status(task_id: str):
    """
    Get the status of a scraping task.
    
    Args:
        task_id: Celery task ID
        
    Returns:
        Task status and result
    """
    from worker import celery_app
    
    task = celery_app.AsyncResult(task_id)
    
    if task.state == "PENDING":
        response = {
            "task_id": task_id,
            "status": "pending",
            "message": "Task is waiting to be processed"
        }
    elif task.state == "STARTED":
        response = {
            "task_id": task_id,
            "status": "running",
            "message": "Task is currently running"
        }
    elif task.state == "SUCCESS":
        response = {
            "task_id": task_id,
            "status": "completed",
            "result": task.result
        }
    elif task.state == "FAILURE":
        response = {
            "task_id": task_id,
            "status": "failed",
            "error": str(task.info)
        }
    else:
        response = {
            "task_id": task_id,
            "status": task.state.lower(),
            "message": f"Task is in state: {task.state}"
        }
    
    return response


@router.get("/papers", response_model=List[PaperResponse])
async def list_papers(
    skip: int = 0,
    limit: int = 10,
    source: str = None,
    db: Session = Depends(get_db)
):
    """
    List scraped papers from the database.
    
    Args:
        skip: Number of records to skip (pagination)
        limit: Maximum number of records to return
        source: Filter by source (optional)
        db: Database session
        
    Returns:
        List of papers
    """
    query = db.query(Paper)
    
    if source:
        query = query.filter(Paper.source == source)
    
    papers = query.order_by(Paper.created_at.desc()).offset(skip).limit(limit).all()
    
    return papers


@router.get("/papers/{paper_id}", response_model=PaperResponse)
async def get_paper(paper_id: str, db: Session = Depends(get_db)):
    """
    Get a specific paper by ID.
    
    Args:
        paper_id: Paper ID (ArXiv ID or DOI)
        db: Database session
        
    Returns:
        Paper details
    """
    paper = None
    try:
        paper = db.query(Paper).filter(Paper.id == UUID(paper_id)).first()
    except ValueError:
        paper = (
            db.query(Paper)
            .filter(
                or_(
                    Paper.arxiv_id == paper_id,
                    Paper.metadata_["external_id"].astext == paper_id,
                )
            )
            .first()
        )
    
    if not paper:
        raise HTTPException(status_code=404, detail=f"Paper not found: {paper_id}")
    
    return paper
