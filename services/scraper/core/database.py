"""
Database models and connection for Scraper Service
"""
from sqlalchemy import Column, String, Text, DateTime, Integer, ARRAY, create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
import structlog

from core.config import settings

logger = structlog.get_logger()

Base = declarative_base()


class Paper(Base):
    """Paper model for storing scraped academic papers"""
    __tablename__ = "papers"
    
    id = Column(String, primary_key=True)  # ArXiv ID or DOI
    title = Column(String, nullable=False)
    abstract = Column(Text)
    authors = Column(ARRAY(String))  # List of author names
    published_date = Column(DateTime)
    updated_date = Column(DateTime)
    pdf_url = Column(String)
    source = Column(String)  # 'arxiv', 'semantic_scholar', etc.
    categories = Column(ARRAY(String))  # Subject categories
    created_at = Column(DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f"<Paper(id={self.id}, title={self.title[:50]})>"


# Database engine
engine = create_engine(settings.DATABASE_URL, echo=settings.DEBUG)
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
