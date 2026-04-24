"""
Database models and connection for Scraper Service.

The scraper writes into the canonical SIRA PostgreSQL schema owned by the API
gateway/Alembic migrations. Source-specific identifiers, authors, and categories
are kept in ``metadata`` so the shared ``papers`` table remains consistent.
"""
from __future__ import annotations

from sqlalchemy import Column, String, Text, Integer, create_engine
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP, UUID
from sqlalchemy.orm import declarative_base, sessionmaker
from datetime import datetime
import uuid
import structlog

from core.config import settings

logger = structlog.get_logger()

Base = declarative_base()


class Paper(Base):
    """Canonical paper model for storing scraped academic papers."""

    __tablename__ = "papers"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(Text, nullable=False)
    abstract = Column(Text)
    published_date = Column(TIMESTAMP(timezone=True))
    updated_date = Column(TIMESTAMP(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    source = Column(String(50), nullable=False)
    doi = Column(String(255), unique=True, nullable=True)
    arxiv_id = Column(String(50), unique=True, nullable=True)
    pdf_url = Column(Text)
    citation_count = Column(Integer, default=0)
    metadata_ = Column("metadata", JSONB, default=dict)
    created_at = Column(TIMESTAMP(timezone=True), default=datetime.utcnow)

    @property
    def authors(self) -> list[str]:
        return (self.metadata_ or {}).get("authors", [])

    @property
    def categories(self) -> list[str]:
        return (self.metadata_ or {}).get("categories", [])

    def __repr__(self):
        return f"<Paper(id={self.id}, title={self.title[:50]})>"


def _sync_database_url(url: str) -> str:
    """Convert async SQLAlchemy URLs to a sync driver for this service."""
    return url.replace("postgresql+asyncpg://", "postgresql+psycopg2://")


engine = create_engine(_sync_database_url(settings.DATABASE_URL), echo=settings.DEBUG)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    """Initialize database tables"""
    logger.info("Initializing database tables")
    Base.metadata.create_all(bind=engine)


def get_db():
    """Dependency for getting database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
