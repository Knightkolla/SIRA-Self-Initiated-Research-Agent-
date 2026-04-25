"""
Database configuration and models for Parser Service
"""
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import Column, String, Text, DateTime, JSON, Enum as SQLEnum
from sqlalchemy import text
from datetime import datetime
import structlog
import enum

from .config import settings

logger = structlog.get_logger()


class ParseStatus(enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


# Create async engine
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    pool_pre_ping=True,
    pool_recycle=300,
)

# Create async session factory
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """Base class for all database models"""
    pass


class ParsedPaper(Base):
    """Model for storing parsed paper data"""
    __tablename__ = "parsed_papers"
    
    id = Column(String(255), primary_key=True)  # Same as paper_id from scraper
    paper_id = Column(String(255), nullable=False, index=True)
    status = Column(SQLEnum(ParseStatus), default=ParseStatus.PENDING)
    
    # Extracted content
    title = Column(String(1000), nullable=True)
    abstract = Column(Text, nullable=True)
    authors = Column(JSON, default=list)  # List of author dicts
    sections = Column(JSON, default=list)  # List of section dicts
    references = Column(JSON, default=list)  # List of reference dicts
    figures = Column(JSON, default=list)  # List of figure dicts
    keywords = Column(JSON, default=list)
    
    # Metadata
    raw_text = Column(Text, nullable=True)  # Full text for fallback
    pdf_path = Column(String(500), nullable=True)  # MinIO path
    parsed_path = Column(String(500), nullable=True)  # MinIO path for full JSON
    error_message = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    parsed_at = Column(DateTime, nullable=True)


async def init_db():
    """Initialize database connection and create tables"""
    try:
        async with engine.begin() as conn:
            # Test connection
            await conn.execute(text("SELECT 1"))
            # Create tables
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error("Failed to initialize database", error=str(e))
        raise


async def get_db():
    """Dependency to get database session"""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
