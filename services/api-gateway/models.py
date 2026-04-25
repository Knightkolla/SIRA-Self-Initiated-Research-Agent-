"""
SQLAlchemy ORM models for SIRA.
All models inherit from Base (defined in core.database) so Alembic
can auto-detect schema changes.
"""
from __future__ import annotations

import uuid
from typing import Optional

from sqlalchemy import (
    Boolean,
    Column,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP, UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from core.database import Base


class Venue(Base):
    __tablename__ = "venues"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(Text, nullable=False, unique=True)
    abbreviation = Column(String(50))
    venue_type = Column(String(50))
    publisher = Column(Text)
    impact_factor = Column(Float)
    metadata_ = Column("metadata", JSONB, default=dict)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

    papers = relationship("Paper", back_populates="venue")


class Paper(Base):
    __tablename__ = "papers"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(Text, nullable=False)
    abstract = Column(Text)
    published_date = Column(TIMESTAMP(timezone=True))
    updated_date = Column(TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now())
    source = Column(String(50), nullable=False)
    doi = Column(String(255), unique=True)
    arxiv_id = Column(String(50), unique=True)
    pdf_url = Column(Text)
    citation_count = Column(Integer, default=0)
    venue_id = Column(UUID(as_uuid=True), ForeignKey("venues.id", ondelete="SET NULL"))
    metadata_ = Column("metadata", JSONB, default=dict)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    # search_vector is a GENERATED column – managed by PostgreSQL, not SQLAlchemy

    venue = relationship("Venue", back_populates="papers")
    paper_authors = relationship("PaperAuthor", back_populates="paper", cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_papers_published_date", published_date.desc()),
        Index("idx_papers_source", source),
        Index("idx_papers_citation_count", citation_count.desc()),
    )


class Author(Base):
    __tablename__ = "authors"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(Text, nullable=False)
    email = Column(String(255))
    orcid = Column(String(50), unique=True)
    affiliations = Column(JSONB, default=list)
    h_index = Column(Integer)
    paper_count = Column(Integer, default=0)
    metadata_ = Column("metadata", JSONB, default=dict)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now())

    paper_authors = relationship("PaperAuthor", back_populates="author", cascade="all, delete-orphan")


class PaperAuthor(Base):
    __tablename__ = "paper_authors"

    paper_id = Column(UUID(as_uuid=True), ForeignKey("papers.id", ondelete="CASCADE"), primary_key=True)
    author_id = Column(UUID(as_uuid=True), ForeignKey("authors.id", ondelete="CASCADE"), primary_key=True)
    author_position = Column(Integer, nullable=False, default=0)
    is_corresponding = Column(Boolean, default=False)

    paper = relationship("Paper", back_populates="paper_authors")
    author = relationship("Author", back_populates="paper_authors")

    __table_args__ = (
        Index("idx_paper_authors_author", author_id),
        Index("idx_paper_authors_paper", paper_id),
    )


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), nullable=False, unique=True)
    name = Column(Text, nullable=False)
    hashed_password = Column(Text, nullable=False)
    is_active = Column(Boolean, default=True)
    is_superuser = Column(Boolean, default=False)
    preferences = Column(JSONB, default=dict)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    last_active = Column(TIMESTAMP(timezone=True), server_default=func.now())

    search_queries = relationship("SearchQuery", back_populates="user")

    __table_args__ = (Index("idx_users_email", email),)


class SearchQuery(Base):
    __tablename__ = "search_queries"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    query_text = Column(Text, nullable=False)
    filters = Column(JSONB, default=dict)
    result_ids = Column(JSONB, default=list)
    feedback_score = Column(Float)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="search_queries")

    __table_args__ = (
        Index("idx_search_queries_user", user_id),
        Index("idx_search_queries_created", created_at.desc()),
    )


class SystemHealth(Base):
    __tablename__ = "system_health"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    service_name = Column(String(50), nullable=False)
    status = Column(String(20), nullable=False, default="healthy")
    last_check = Column(TIMESTAMP(timezone=True), server_default=func.now())
    metadata_ = Column("metadata", JSONB, default=dict)
