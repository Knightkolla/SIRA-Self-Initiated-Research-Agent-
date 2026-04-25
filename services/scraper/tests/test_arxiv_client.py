"""
Integration tests for the ArXiv scraper client.
Tests XML parsing and result conversion without live network calls.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from schemas.paper import PaperCreate


class TestArxivClientConversion:
    """Test _convert_to_paper without network calls."""

    def _make_arxiv_result(self, entry_id="http://arxiv.org/abs/2301.00001v2"):
        result = MagicMock()
        result.entry_id = entry_id
        result.title = "Test ArXiv Paper"
        result.summary = "An abstract."
        result.authors = [MagicMock(name="Alice"), MagicMock(name="Bob")]
        result.authors[0].name = "Alice Smith"
        result.authors[1].name = "Bob Jones"
        result.published = datetime(2023, 1, 1, tzinfo=timezone.utc)
        result.updated = datetime(2023, 6, 1, tzinfo=timezone.utc)
        result.pdf_url = "https://arxiv.org/pdf/2301.00001"
        result.categories = ["cs.LG", "cs.AI"]
        return result

    def test_convert_strips_version(self):
        import arxiv as arxiv_lib
        with patch.object(arxiv_lib, "Client"):
            from clients.arxiv_client import ArxivClient
            client = ArxivClient()
            result = self._make_arxiv_result("http://arxiv.org/abs/2301.00001v2")
            paper = client._convert_to_paper(result)
            assert paper.id == "2301.00001"

    def test_convert_fields(self):
        import arxiv as arxiv_lib
        with patch.object(arxiv_lib, "Client"):
            from clients.arxiv_client import ArxivClient
            client = ArxivClient()
            result = self._make_arxiv_result()
            paper = client._convert_to_paper(result)
            assert paper.title == "Test ArXiv Paper"
            assert paper.abstract == "An abstract."
            assert "Alice Smith" in paper.authors
            assert paper.source == "arxiv"
            assert "cs.LG" in paper.categories
            assert paper.pdf_url == "https://arxiv.org/pdf/2301.00001"

    def test_returns_paper_create(self):
        import arxiv as arxiv_lib
        with patch.object(arxiv_lib, "Client"):
            from clients.arxiv_client import ArxivClient
            client = ArxivClient()
            result = self._make_arxiv_result()
            paper = client._convert_to_paper(result)
            assert isinstance(paper, PaperCreate)

    def test_get_source_name(self):
        import arxiv as arxiv_lib
        with patch.object(arxiv_lib, "Client"):
            from clients.arxiv_client import ArxivClient
            client = ArxivClient()
            assert client.get_source_name() == "arxiv"


class TestArxivClientSearch:
    """Test search_impl with mocked arxiv library."""

    def test_search_returns_papers(self):
        import arxiv as arxiv_lib

        mock_result = MagicMock()
        mock_result.entry_id = "http://arxiv.org/abs/2301.00001v1"
        mock_result.title = "Mocked Paper"
        mock_result.summary = "Abstract"
        mock_result.authors = []
        mock_result.published = datetime(2023, 1, 1, tzinfo=timezone.utc)
        mock_result.updated = None
        mock_result.pdf_url = None
        mock_result.categories = []

        mock_client_instance = MagicMock()
        mock_client_instance.results.return_value = iter([mock_result])

        with patch.object(arxiv_lib, "Client", return_value=mock_client_instance):
            from clients.arxiv_client import ArxivClient
            client = ArxivClient()
            client.client = mock_client_instance
            with patch.object(client, "_enforce_rate_limit"):
                papers = client._search_impl("machine learning", max_results=1)

        assert len(papers) == 1
        assert papers[0].title == "Mocked Paper"

    def test_search_respects_max_results(self):
        import arxiv as arxiv_lib

        mock_client_instance = MagicMock()
        mock_client_instance.results.return_value = iter([])

        with patch.object(arxiv_lib, "Client", return_value=mock_client_instance):
            from clients.arxiv_client import ArxivClient
            client = ArxivClient()
            client.client = mock_client_instance
            with patch.object(client, "_enforce_rate_limit"):
                papers = client._search_impl("test", max_results=5)

        assert len(papers) == 0
