"""
API Endpoints for Parser Service
"""
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional
import httpx
import uuid
from datetime import datetime
import structlog

from core.database import get_db, ParsedPaper, ParseStatus
from core.config import settings
from schemas import (
    ParseByURLRequest,
    ParseTaskResponse,
    ParsedPaperResponse,
    ParseStatusResponse,
    SectionsOnlyResponse,
    ParseStatusEnum,
)
from services import grobid_client, pdf_parser, minio_client

logger = structlog.get_logger()
router = APIRouter()


async def process_pdf_task(
    paper_id: str,
    pdf_data: bytes,
    db_session_factory,
):
    """Background task to process PDF"""
    async with db_session_factory() as db:
        try:
            # Get the record
            result = await db.execute(
                select(ParsedPaper).where(ParsedPaper.id == paper_id)
            )
            paper = result.scalar_one_or_none()
            
            if not paper:
                logger.error("Paper not found for processing", paper_id=paper_id)
                return
            
            # Update status to processing
            paper.status = ParseStatus.PROCESSING
            await db.commit()
            
            # Store PDF in MinIO
            pdf_path = minio_client.upload_pdf(paper_id, pdf_data)
            paper.pdf_path = pdf_path
            
            # Try GROBID first, fallback to PyPDF2
            parsed_data = None
            
            if await grobid_client.is_available():
                logger.info("Using GROBID for parsing", paper_id=paper_id)
                try:
                    parsed_data = await grobid_client.parse_pdf(pdf_data)
                except Exception as e:
                    logger.warning("GROBID failed, falling back to PyPDF2", error=str(e))
            
            if parsed_data is None:
                logger.info("Using PyPDF2 fallback", paper_id=paper_id)
                parsed_data = pdf_parser.parse(pdf_data)
            
            # Update paper with parsed data
            paper.title = parsed_data.get("title")
            paper.abstract = parsed_data.get("abstract")
            paper.authors = parsed_data.get("authors", [])
            paper.sections = parsed_data.get("sections", [])
            paper.references = parsed_data.get("references", [])
            paper.figures = parsed_data.get("figures", [])
            paper.keywords = parsed_data.get("keywords", [])
            paper.raw_text = parsed_data.get("raw_text")
            paper.status = ParseStatus.COMPLETED
            paper.parsed_at = datetime.utcnow()
            
            # Store full parsed result in MinIO
            parsed_path = minio_client.upload_parsed_result(paper_id, parsed_data)
            paper.parsed_path = parsed_path
            
            await db.commit()
            logger.info("PDF parsing completed", paper_id=paper_id, parser=parsed_data.get("parser"))
            
        except Exception as e:
            logger.error("PDF processing failed", paper_id=paper_id, error=str(e))
            paper.status = ParseStatus.FAILED
            paper.error_message = str(e)
            await db.commit()


@router.post("/parse", response_model=ParseTaskResponse)
async def parse_by_url(
    request: ParseByURLRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Parse a PDF from URL
    
    Downloads the PDF and initiates background parsing.
    Returns a task_id to check status.
    """
    logger.info("Parse request received", url=request.pdf_url)
    
    # Generate paper_id if not provided
    paper_id = request.paper_id or str(uuid.uuid4())
    
    # Check if already exists
    result = await db.execute(
        select(ParsedPaper).where(ParsedPaper.id == paper_id)
    )
    existing = result.scalar_one_or_none()
    
    if existing:
        return ParseTaskResponse(
            task_id=paper_id,
            paper_id=paper_id,
            status=ParseStatusEnum(existing.status.value),
            message=f"Paper already exists with status: {existing.status.value}",
        )
    
    # Download PDF
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(request.pdf_url, timeout=60.0, follow_redirects=True)
            response.raise_for_status()
            pdf_data = response.content
    except Exception as e:
        logger.error("Failed to download PDF", url=request.pdf_url, error=str(e))
        raise HTTPException(status_code=400, detail=f"Failed to download PDF: {str(e)}")
    
    # Validate it's a PDF
    if not pdf_data[:4] == b"%PDF":
        raise HTTPException(status_code=400, detail="Downloaded file is not a valid PDF")
    
    # Create database record
    paper = ParsedPaper(
        id=paper_id,
        paper_id=paper_id,
        status=ParseStatus.PENDING,
    )
    db.add(paper)
    await db.commit()
    
    # Add background task
    from core.database import AsyncSessionLocal
    background_tasks.add_task(process_pdf_task, paper_id, pdf_data, AsyncSessionLocal)
    
    return ParseTaskResponse(
        task_id=paper_id,
        paper_id=paper_id,
        status=ParseStatusEnum.PENDING,
        message="PDF download complete, parsing started",
    )


@router.post("/parse/upload", response_model=ParseTaskResponse)
async def parse_by_upload(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    paper_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """
    Parse an uploaded PDF file
    """
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="File must be a PDF")
    
    pdf_data = await file.read()
    
    # Validate it's a PDF
    if not pdf_data[:4] == b"%PDF":
        raise HTTPException(status_code=400, detail="File is not a valid PDF")
    
    # Generate paper_id if not provided
    paper_id = paper_id or str(uuid.uuid4())
    
    # Check if already exists
    result = await db.execute(
        select(ParsedPaper).where(ParsedPaper.id == paper_id)
    )
    existing = result.scalar_one_or_none()
    
    if existing:
        return ParseTaskResponse(
            task_id=paper_id,
            paper_id=paper_id,
            status=ParseStatusEnum(existing.status.value),
            message=f"Paper already exists with status: {existing.status.value}",
        )
    
    # Create database record
    paper = ParsedPaper(
        id=paper_id,
        paper_id=paper_id,
        status=ParseStatus.PENDING,
    )
    db.add(paper)
    await db.commit()
    
    # Add background task
    from core.database import AsyncSessionLocal
    background_tasks.add_task(process_pdf_task, paper_id, pdf_data, AsyncSessionLocal)
    
    return ParseTaskResponse(
        task_id=paper_id,
        paper_id=paper_id,
        status=ParseStatusEnum.PENDING,
        message="PDF uploaded, parsing started",
    )


@router.get("/parse/{task_id}", response_model=ParseStatusResponse)
async def get_parse_status(
    task_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get the status of a parsing task"""
    result = await db.execute(
        select(ParsedPaper).where(ParsedPaper.id == task_id)
    )
    paper = result.scalar_one_or_none()
    
    if not paper:
        raise HTTPException(status_code=404, detail=f"Task not found: {task_id}")
    
    status_messages = {
        ParseStatus.PENDING: "Waiting to be processed",
        ParseStatus.PROCESSING: "Parsing in progress",
        ParseStatus.COMPLETED: "Parsing completed successfully",
        ParseStatus.FAILED: "Parsing failed",
    }
    
    return ParseStatusResponse(
        task_id=task_id,
        paper_id=paper.paper_id,
        status=ParseStatusEnum(paper.status.value),
        message=status_messages.get(paper.status, "Unknown status"),
        error_message=paper.error_message,
    )


@router.get("/papers/{paper_id}/parsed", response_model=ParsedPaperResponse)
async def get_parsed_paper(
    paper_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get the full parsed content of a paper"""
    result = await db.execute(
        select(ParsedPaper).where(ParsedPaper.paper_id == paper_id)
    )
    paper = result.scalar_one_or_none()
    
    if not paper:
        raise HTTPException(status_code=404, detail=f"Paper not found: {paper_id}")
    
    if paper.status != ParseStatus.COMPLETED:
        raise HTTPException(
            status_code=400,
            detail=f"Paper not ready. Current status: {paper.status.value}",
        )
    
    return paper


@router.get("/papers/{paper_id}/sections", response_model=SectionsOnlyResponse)
async def get_paper_sections(
    paper_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get only the sections of a parsed paper (lightweight endpoint)"""
    result = await db.execute(
        select(ParsedPaper).where(ParsedPaper.paper_id == paper_id)
    )
    paper = result.scalar_one_or_none()
    
    if not paper:
        raise HTTPException(status_code=404, detail=f"Paper not found: {paper_id}")
    
    if paper.status != ParseStatus.COMPLETED:
        raise HTTPException(
            status_code=400,
            detail=f"Paper not ready. Current status: {paper.status.value}",
        )
    
    return SectionsOnlyResponse(
        paper_id=paper.paper_id,
        title=paper.title,
        sections=paper.sections or [],
    )
