"""
Integration tests for the Semantic Scholar scraper client.
Tests search, batch processing, and result conversion.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from unittest.mock import MagicMock, patch
from datetime import datetime

from schemas.paper import PaperCreate


def _make_ss_result(
    paper_id="abc123",
    title="Test S2 Paper",
    abstract="An abstract.",
    year=2023,
    pub_date="2023-01-15",
    authors=None,
    fields=None,
    doi=None,
):
    return {
        "paperId": paper_id,
        "title": title,
        "abstract": abstract,
        "year": year,
        "publicationDate": pub_date,
        "authors": [{"name": n} for n in (authors or ["Alice Smith"])],
        "fieldsOfStudy": fields or ["Computer Science"],
        "openAccessPdf": {"url": f"https://example.com/{paper_id}.pdf"},
        "externalIds": {"DOI": doi} if doi else {},
    }


class TestSemanticScholarConversion:
    def _get_client(self):
        from clients.semantic_scholar_client import SemanticScholarClient
        return SemanticScholarClient()

    def test_convert_basic_fields(self):
        client = self._get_client()
        result = _make_ss_result()
        paper = client._convert_to_paper(result)
        assert paper.title == "Test S2 Paper"
        assert paper.abstract == "An abstract."
        assert paper.source == "semantic_scholar"

    def test_convert_id_prefix(self):
        client = self._get_client()
        result = _make_ss_result(paper_id="xyz789")
        paper = client._convert_to_paper(result)
        assert paper.id == "s2_xyz789"

    def test_convert_authors(self):
        client = self._get_client()
        result = _make_ss_result(authors=["Alice Smith", "Bob Jones"])
        paper = client._convert_to_paper(result)
        assert "Alice Smith" in paper.authors
        assert "Bob Jones" in paper.authors

    def test_convert_publication_date(self):
        client = self._get_client()
        result = _make_ss_result(pub_date="2023-06-15")
        paper = client._convert_to_paper(result)
        assert paper.published_date.year == 2023
        assert paper.published_date.month == 6

    def test_convert_year_fallback(self):
        client = self._get_client()
        result = _make_ss_result(pub_date=None, year=2022)
        paper = client._convert_to_paper(result)
        assert paper.published_date.year == 2022

    def test_convert_doi(self):
        client = self._get_client()
        result = _make_ss_result(doi="10.1234/test")
        paper = client._convert_to_paper(result)
        assert paper.doi == "10.1234/test"

    def test_convert_pdf_url(self):
        client = self._get_client()
        result = _make_ss_result(paper_id="p1")
        paper = client._convert_to_paper(result)
        assert paper.pdf_url == "https://example.com/p1.pdf"

    def test_convert_categories(self):
        client = self._get_client()
        result = _make_ss_result(fields=["Computer Science", "Mathematics"])
        paper = client._convert_to_paper(result)
        assert "Computer Science" in paper.categories

    def test_convert_missing_id_returns_none(self):
        client = self._get_client()
        result = {"title": "No ID Paper"}
        paper = client._convert_to_paper(result)
        assert paper is None

    def test_convert_missing_title_returns_none(self):
        client = self._get_client()
        result = {"paperId": "abc", "title": ""}
        paper = client._convert_to_paper(result)
        assert paper is None

    def test_returns_paper_create(self):
        client = self._get_client()
        result = _make_ss_result()
        paper = client._convert_to_paper(result)
        assert isinstance(paper, PaperCreate)

    def test_get_source_name(self):
        client = self._get_client()
        assert client.get_source_name() == "semantic_scholar"


class TestSemanticScholarBatch:
    @patch("clients.semantic_scholar_client.httpx.Client")
    def test_batch_empty_ids(self, mock_client_cls):
        from clients.semantic_scholar_client import SemanticScholarClient
        client = SemanticScholarClient()
        papers = client.get_papers_batch([])
        assert papers == []

    @patch("clients.semantic_scholar_client.httpx.Client")
    def test_batch_returns_papers(self, mock_client_cls):
        from clients.semantic_scholar_client import SemanticScholarClient

        mock_response = MagicMock()
        mock_response.json.return_value = [_make_ss_result("id1"), _make_ss_result("id2")]
        mock_response.raise_for_status = MagicMock()

        mock_http = MagicMock()
        mock_http.post.return_value = mock_response
        mock_client_cls.return_value = mock_http

        client = SemanticScholarClient()
        with patch.object(client, "_enforce_rate_limit"):
            papers = client.get_papers_batch(["id1", "id2"])

        assert len(papers) == 2

    @patch("clients.semantic_scholar_client.httpx.Client")
    def test_batch_handles_none_entries(self, mock_client_cls):
        """API may return null entries for unknown IDs."""
        from clients.semantic_scholar_client import SemanticScholarClient

        mock_response = MagicMock()
        mock_response.json.return_value = [_make_ss_result("id1"), None]
        mock_response.raise_for_status = MagicMock()

        mock_http = MagicMock()
        mock_http.post.return_value = mock_response
        mock_client_cls.return_value = mock_http

        client = SemanticScholarClient()
        with patch.object(client, "_enforce_rate_limit"):
            papers = client.get_papers_batch(["id1", "unknown_id"])

        assert len(papers) == 1


class TestSemanticScholarSearch:
    @patch("clients.semantic_scholar_client.httpx.Client")
    def test_search_returns_papers(self, mock_client_cls):
        from clients.semantic_scholar_client import SemanticScholarClient

        mock_response = MagicMock()
        mock_response.json.return_value = {
            "data": [_make_ss_result("r1"), _make_ss_result("r2")],
            "total": 2,
        }
        mock_response.raise_for_status = MagicMock()

        mock_http = MagicMock()
        mock_http.get.return_value = mock_response
        mock_client_cls.return_value = mock_http

        client = SemanticScholarClient()
        with patch.object(client, "_enforce_rate_limit"):
            papers = client._search_impl("deep learning", max_results=10)

        assert len(papers) == 2

    @patch("clients.semantic_scholar_client.httpx.Client")
    def test_search_empty_result(self, mock_client_cls):
        from clients.semantic_scholar_client import SemanticScholarClient

        mock_response = MagicMock()
        mock_response.json.return_value = {"data": [], "total": 0}
        mock_response.raise_for_status = MagicMock()

        mock_http = MagicMock()
        mock_http.get.return_value = mock_response
        mock_client_cls.return_value = mock_http

        client = SemanticScholarClient()
        with patch.object(client, "_enforce_rate_limit"):
            papers = client._search_impl("nonexistent xyz", max_results=10)

        assert papers == []
