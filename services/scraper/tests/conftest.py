"""
Shared pytest fixtures for scraper service tests.
"""
import sys
import os

# Ensure the scraper service root is on the path so imports work
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from datetime import datetime
from unittest.mock import MagicMock, patch

from schemas.paper import PaperCreate


# ---------------------------------------------------------------------------
# Sample paper factories
# ---------------------------------------------------------------------------

def make_paper(
    paper_id: str = "test_001",
    title: str = "Test Paper Title",
    source: str = "arxiv",
    doi: str | None = None,
) -> PaperCreate:
    return PaperCreate(
        id=paper_id,
        title=title,
        abstract="An abstract about testing.",
        authors=["Alice Smith", "Bob Jones"],
        published_date=datetime(2024, 1, 15),
        updated_date=None,
        pdf_url="https://example.com/paper.pdf",
        source=source,
        categories=["cs.LG"],
        doi=doi,
    )


@pytest.fixture
def sample_paper():
    return make_paper()


@pytest.fixture
def sample_papers():
    return [
        make_paper("p1", "Deep Learning for NLP", doi="10.1234/p1"),
        make_paper("p2", "Transformer Architectures", doi="10.1234/p2"),
        make_paper("p3", "Graph Neural Networks", doi=None),
    ]
