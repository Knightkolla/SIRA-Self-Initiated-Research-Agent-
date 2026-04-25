"""Initial schema: venues, papers, authors, paper_authors, users, search_queries, system_health

Revision ID: 0001
Revises:
Create Date: 2024-01-01 00:00:00.000000
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Extensions
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
    op.execute('CREATE EXTENSION IF NOT EXISTS "pg_trgm"')
    op.execute('CREATE EXTENSION IF NOT EXISTS "btree_gin"')

    # venues
    op.create_table(
        "venues",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("abbreviation", sa.String(50)),
        sa.Column("venue_type", sa.String(50)),
        sa.Column("publisher", sa.Text),
        sa.Column("impact_factor", sa.Float),
        sa.Column("metadata", postgresql.JSONB, server_default="{}"),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("NOW()")),
        sa.UniqueConstraint("name", name="uq_venues_name"),
    )

    # papers
    op.create_table(
        "papers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("title", sa.Text, nullable=False),
        sa.Column("abstract", sa.Text),
        sa.Column("published_date", sa.TIMESTAMP(timezone=True)),
        sa.Column("updated_date", sa.TIMESTAMP(timezone=True), server_default=sa.text("NOW()")),
        sa.Column("source", sa.String(50), nullable=False),
        sa.Column("doi", sa.String(255)),
        sa.Column("arxiv_id", sa.String(50)),
        sa.Column("pdf_url", sa.Text),
        sa.Column("citation_count", sa.Integer, server_default="0"),
        sa.Column("venue_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("venues.id", ondelete="SET NULL")),
        sa.Column("metadata", postgresql.JSONB, server_default="{}"),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("NOW()")),
        sa.UniqueConstraint("doi", name="uq_papers_doi"),
        sa.UniqueConstraint("arxiv_id", name="uq_papers_arxiv_id"),
    )
    # Generated tsvector column (PostgreSQL 12+)
    op.execute(
        """
        ALTER TABLE papers
        ADD COLUMN search_vector tsvector
        GENERATED ALWAYS AS (
            to_tsvector('english', title || ' ' || COALESCE(abstract, ''))
        ) STORED
        """
    )
    # GIN index on the generated tsvector column
    op.execute("CREATE INDEX IF NOT EXISTS idx_papers_search ON papers USING GIN(search_vector)")
    op.create_index("idx_papers_published_date", "papers", [sa.text("published_date DESC")])
    op.create_index("idx_papers_source", "papers", ["source"])
    op.execute("CREATE INDEX IF NOT EXISTS idx_papers_metadata ON papers USING GIN(metadata)")
    op.create_index("idx_papers_citation_count", "papers", [sa.text("citation_count DESC")])

    # authors
    op.create_table(
        "authors",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("email", sa.String(255)),
        sa.Column("orcid", sa.String(50)),
        sa.Column("affiliations", postgresql.JSONB, server_default="[]"),
        sa.Column("h_index", sa.Integer),
        sa.Column("paper_count", sa.Integer, server_default="0"),
        sa.Column("metadata", postgresql.JSONB, server_default="{}"),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("NOW()")),
        sa.UniqueConstraint("orcid", name="uq_authors_orcid"),
    )
    op.execute("CREATE INDEX IF NOT EXISTS idx_authors_name ON authors USING GIN(to_tsvector('english', name))")

    # paper_authors
    op.create_table(
        "paper_authors",
        sa.Column("paper_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("papers.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("author_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("authors.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("author_position", sa.Integer, nullable=False, server_default="0"),
        sa.Column("is_corresponding", sa.Boolean, server_default="false"),
    )
    op.create_index("idx_paper_authors_author", "paper_authors", ["author_id"])
    op.create_index("idx_paper_authors_paper", "paper_authors", ["paper_id"])

    # users
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("hashed_password", sa.Text, nullable=False),
        sa.Column("is_active", sa.Boolean, server_default="true"),
        sa.Column("is_superuser", sa.Boolean, server_default="false"),
        sa.Column("preferences", postgresql.JSONB, server_default="{}"),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("NOW()")),
        sa.Column("last_active", sa.TIMESTAMP(timezone=True), server_default=sa.text("NOW()")),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.create_index("idx_users_email", "users", ["email"])

    # search_queries
    op.create_table(
        "search_queries",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("query_text", sa.Text, nullable=False),
        sa.Column("filters", postgresql.JSONB, server_default="{}"),
        sa.Column("result_ids", postgresql.JSONB, server_default="[]"),
        sa.Column("feedback_score", sa.Float),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("NOW()")),
    )
    op.create_index("idx_search_queries_user", "search_queries", ["user_id"])
    op.create_index("idx_search_queries_created", "search_queries", [sa.text("created_at DESC")])

    # system_health
    op.create_table(
        "system_health",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("service_name", sa.String(50), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="healthy"),
        sa.Column("last_check", sa.TIMESTAMP(timezone=True), server_default=sa.text("NOW()")),
        sa.Column("metadata", postgresql.JSONB, server_default="{}"),
    )

    # Seed initial health record
    op.execute("INSERT INTO system_health (service_name, status) VALUES ('database', 'healthy')")


def downgrade() -> None:
    op.drop_table("system_health")
    op.drop_table("search_queries")
    op.drop_table("users")
    op.drop_table("paper_authors")
    op.drop_table("authors")
    op.drop_table("papers")
    op.drop_table("venues")
