"""
Pydantic schemas for Parser Service
"""
from pydantic import BaseModel, Field, HttpUrl
from typing import List, Optional
from datetime import datetime
from enum import Enum


class ParseStatusEnum(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


# --- Request Schemas ---

class ParseByURLRequest(BaseModel):
    """Request to parse a paper from URL"""
    pdf_url: str = Field(..., description="URL to the PDF file")
    paper_id: Optional[str] = Field(None, description="Optional paper ID (will be generated if not provided)")


class ParseByFileRequest(BaseModel):
    """Request to parse an uploaded PDF file"""
    paper_id: Optional[str] = Field(None, description="Optional paper ID")


# --- Response Schemas ---

class ParseTaskResponse(BaseModel):
    """Response when a parse task is initiated"""
    task_id: str
    paper_id: str
    status: ParseStatusEnum
    message: str


class Author(BaseModel):
    """Extracted author information"""
    name: str
    affiliation: Optional[str] = None
    email: Optional[str] = None


class Section(BaseModel):
    """Extracted paper section"""
    title: str
    level: int = 1  # Heading level (1=h1, 2=h2, etc.)
    content: str


class Reference(BaseModel):
    """Extracted reference/citation"""
    index: int
    title: Optional[str] = None
    authors: List[str] = Field(default_factory=list)
    year: Optional[str] = None
    venue: Optional[str] = None
    doi: Optional[str] = None
    raw_text: str


class Figure(BaseModel):
    """Extracted figure information"""
    index: int
    caption: Optional[str] = None
    label: Optional[str] = None


class ParsedPaperResponse(BaseModel):
    """Full parsed paper response"""
    id: str
    paper_id: str
    status: ParseStatusEnum
    
    # Extracted content
    title: Optional[str] = None
    abstract: Optional[str] = None
    authors: List[Author] = Field(default_factory=list)
    sections: List[Section] = Field(default_factory=list)
    references: List[Reference] = Field(default_factory=list)
    figures: List[Figure] = Field(default_factory=list)
    keywords: List[str] = Field(default_factory=list)
    
    # Metadata
    raw_text: Optional[str] = None
    error_message: Optional[str] = None
    
    # Timestamps
    created_at: datetime
    parsed_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class ParseStatusResponse(BaseModel):
    """Status check response"""
    task_id: str
    paper_id: str
    status: ParseStatusEnum
    message: str
    progress: Optional[int] = None  # 0-100 percentage
    error_message: Optional[str] = None


class SectionsOnlyResponse(BaseModel):
    """Response with only sections (for lightweight queries)"""
    paper_id: str
    title: Optional[str] = None
    sections: List[Section] = Field(default_factory=list)
