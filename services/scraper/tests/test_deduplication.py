"""
Tests for the deduplication service.
Validates Requirements 1.3 (duplicate detection by title, DOI, content similarity).
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from datetime import datetime
from unittest.mock import MagicMock, patch

from schemas.paper import PaperCreate
from services.deduplication import (
    deduplicate_batch,
    is_duplicate_in_db,
    _normalise_title,
    _title_similarity,
    _doi_match,
)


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


# ---------------------------------------------------------------------------
# Unit tests: helpers
# ---------------------------------------------------------------------------

class TestNormaliseTitle:
    def test_lowercases(self):
        assert _normalise_title("HELLO WORLD") == "hello world"

    def test_strips_accents(self):
        result = _normalise_title("Résumé")
        assert "é" not in result

    def test_collapses_whitespace(self):
        assert _normalise_title("  hello   world  ") == "hello world"

    def test_removes_punctuation(self):
        result = _normalise_title("Hello, World!")
        assert "," not in result
        assert "!" not in result


class TestTitleSimilarity:
    def test_identical_titles(self):
        assert _title_similarity("Deep Learning", "Deep Learning") == 1.0

    def test_completely_different(self):
        score = _title_similarity("Deep Learning", "Quantum Physics")
        assert score < 0.5

    def test_minor_difference(self):
        score = _title_similarity(
            "Attention Is All You Need",
            "Attention is All You Need",
        )
        assert score > 0.95


class TestDoiMatch:
    def test_matching_dois(self):
        assert _doi_match("10.1234/abc", "10.1234/abc") is True

    def test_case_insensitive(self):
        assert _doi_match("10.1234/ABC", "10.1234/abc") is True

    def test_none_doi(self):
        assert _doi_match(None, "10.1234/abc") is False
        assert _doi_match("10.1234/abc", None) is False

    def test_different_dois(self):
        assert _doi_match("10.1234/abc", "10.5678/xyz") is False


# ---------------------------------------------------------------------------
# Unit tests: deduplicate_batch
# ---------------------------------------------------------------------------

class TestDeduplicateBatch:
    def test_empty_list(self):
        unique, dups = deduplicate_batch([])
        assert unique == []
        assert dups == 0

    def test_no_duplicates(self, sample_papers):
        unique, dups = deduplicate_batch(sample_papers)
        assert len(unique) == len(sample_papers)
        assert dups == 0

    def test_exact_id_duplicate(self):
        p1 = make_paper("dup_id", "Paper One")
        p2 = make_paper("dup_id", "Paper One Copy")
        unique, dups = deduplicate_batch([p1, p2])
        assert len(unique) == 1
        assert dups == 1

    def test_doi_duplicate(self):
        p1 = make_paper("id_a", "Paper A", doi="10.1234/same")
        p2 = make_paper("id_b", "Paper B", doi="10.1234/same")
        unique, dups = deduplicate_batch([p1, p2])
        assert len(unique) == 1
        assert dups == 1

    def test_exact_title_duplicate(self):
        p1 = make_paper("id_a", "Attention Is All You Need")
        p2 = make_paper("id_b", "Attention Is All You Need")
        unique, dups = deduplicate_batch([p1, p2])
        assert len(unique) == 1
        assert dups == 1

    def test_fuzzy_title_duplicate(self):
        p1 = make_paper("id_a", "Attention Is All You Need")
        p2 = make_paper("id_b", "Attention is All You Need.")  # minor diff
        unique, dups = deduplicate_batch([p1, p2])
        assert len(unique) == 1
        assert dups == 1

    def test_preserves_first_occurrence(self):
        p1 = make_paper("id_a", "Same Title")
        p2 = make_paper("id_b", "Same Title")
        unique, _ = deduplicate_batch([p1, p2])
        assert unique[0].id == "id_a"

    def test_multiple_duplicates(self):
        papers = [make_paper(f"id_{i}", "Repeated Title") for i in range(5)]
        unique, dups = deduplicate_batch(papers)
        assert len(unique) == 1
        assert dups == 4


# ---------------------------------------------------------------------------
# Unit tests: is_duplicate_in_db
# ---------------------------------------------------------------------------

class TestIsDuplicateInDb:
    def _make_db_paper(self, paper_id, title, doi=None):
        mock = MagicMock()
        mock.id = paper_id
        mock.title = title
        mock.doi = doi
        return mock

    def _make_db(self, existing_papers=None):
        """Return a mock SQLAlchemy Session."""
        db = MagicMock()
        existing_papers = existing_papers or []

        def query_side_effect(model):
            q = MagicMock()

            def filter_side_effect(*args, **kwargs):
                fq = MagicMock()
                fq.first.return_value = None
                # Simulate ID match
                for p in existing_papers:
                    fq.first.return_value = None
                fq.limit.return_value = fq
                fq.all.return_value = existing_papers
                return fq

            q.filter.side_effect = filter_side_effect
            return q

        db.query.side_effect = query_side_effect
        return db

    def test_no_duplicate(self):
        paper = make_paper("new_id", "Brand New Paper")
        db = MagicMock()
        # Simulate no existing records
        mock_query = MagicMock()
        mock_query.filter.return_value.first.return_value = None
        mock_query.filter.return_value.limit.return_value.all.return_value = []
        db.query.return_value = mock_query

        assert is_duplicate_in_db(paper, db) is False

    def test_duplicate_by_id(self):
        paper = make_paper("existing_id", "Some Title")
        db = MagicMock()
        mock_query = MagicMock()
        # First filter call (ID check) returns a match
        mock_query.filter.return_value.first.return_value = MagicMock()
        db.query.return_value = mock_query

        assert is_duplicate_in_db(paper, db) is True
