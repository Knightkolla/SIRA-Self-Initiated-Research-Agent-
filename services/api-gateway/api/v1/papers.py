"""
Papers routes: list, retrieve, and search.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.v1.auth import get_current_user
from core.database import get_db
from models import Paper, User

router = APIRouter()


# ─────────────────────────────────────────────
# Pydantic schemas
# ─────────────────────────────────────────────
class PaperResponse(BaseModel):
    id: str
    title: str
    abstract: Optional[str]
    source: str
    doi: Optional[str]
    arxiv_id: Optional[str]
    pdf_url: Optional[str]
    citation_count: int
    metadata: Optional[Dict[str, Any]]

    model_config = {"from_attributes": True}


class SearchRequest(BaseModel):
    query: str
    filters: Optional[Dict[str, Any]] = None
    limit: int = 20
    offset: int = 0


class SearchResponse(BaseModel):
    results: List[PaperResponse]
    total: int
    query: str


# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────
def _paper_to_response(paper: Paper) -> PaperResponse:
    return PaperResponse(
        id=str(paper.id),
        title=paper.title,
        abstract=paper.abstract,
        source=paper.source,
        doi=paper.doi,
        arxiv_id=paper.arxiv_id,
        pdf_url=paper.pdf_url,
        citation_count=paper.citation_count or 0,
        metadata=paper.metadata_,
    )


# ─────────────────────────────────────────────
# Routes
# ─────────────────────────────────────────────
@router.get("", response_model=List[PaperResponse])
async def list_papers(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    source: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """List papers with optional source filter."""
    stmt = select(Paper).order_by(Paper.created_at.desc()).limit(limit).offset(offset)
    if source:
        stmt = stmt.where(Paper.source == source)
    result = await db.execute(stmt)
    papers = result.scalars().all()
    return [_paper_to_response(p) for p in papers]


@router.get("/{paper_id}", response_model=PaperResponse)
async def get_paper(
    paper_id: UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Retrieve a single paper by ID."""
    result = await db.execute(select(Paper).where(Paper.id == paper_id))
    paper = result.scalar_one_or_none()
    if paper is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Paper not found")
    return _paper_to_response(paper)


@router.post("/search", response_model=SearchResponse)
async def search_papers(
    payload: SearchRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Full-text search over papers using PostgreSQL tsvector."""
    from sqlalchemy import func, text

    # Use PostgreSQL full-text search via the generated search_vector column
    stmt = (
        select(Paper)
        .where(
            text("search_vector @@ plainto_tsquery('english', :q)")
        )
        .params(q=payload.query)
        .order_by(
            text("ts_rank(search_vector, plainto_tsquery('english', :q)) DESC").bindparams(q=payload.query)
        )
        .limit(payload.limit)
        .offset(payload.offset)
    )

    # Apply extra filters from payload
    if payload.filters:
        if source := payload.filters.get("source"):
            stmt = stmt.where(Paper.source == source)

    result = await db.execute(stmt)
    papers = result.scalars().all()

    return SearchResponse(
        results=[_paper_to_response(p) for p in papers],
        total=len(papers),
        query=payload.query,
    )
