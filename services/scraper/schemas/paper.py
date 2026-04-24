"""
Pydantic schemas for paper data validation
"""
from pydantic import BaseModel, Field, HttpUrl
from typing import List, Optional
from datetime import datetime
from uuid import UUID


class PaperBase(BaseModel):
    """Base schema for paper data"""
    title: str = Field(..., min_length=1, max_length=1000)
    abstract: Optional[str] = None
    authors: List[str] = Field(default_factory=list)
    published_date: Optional[datetime] = None
    updated_date: Optional[datetime] = None
    pdf_url: Optional[str] = None
    categories: List[str] = Field(default_factory=list)


class PaperCreate(PaperBase):
    """Schema for creating a new paper"""
    id: str = Field(..., min_length=1, max_length=255)
    source: str = Field(..., min_length=1, max_length=50)
    doi: Optional[str] = Field(None, max_length=255)


class PaperResponse(PaperBase):
    """Schema for paper response"""
    id: UUID | str
    source: str
    created_at: datetime
    doi: Optional[str] = None
    arxiv_id: Optional[str] = None
    citation_count: int = 0
    
    class Config:
        from_attributes = True


class ScrapeRequest(BaseModel):
    """Schema for scrape request"""
    query: str = Field(..., min_length=1, max_length=500, description="Search query")
    source: str = Field(default="arxiv", description="Source to scrape from")
    max_results: int = Field(default=10, ge=1, le=100, description="Maximum number of results")


class ScrapeResponse(BaseModel):
    """Schema for scrape response"""
    task_id: str
    status: str
    message: str
