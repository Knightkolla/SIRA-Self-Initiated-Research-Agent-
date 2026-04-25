"""
Integration tests for the OpenReview scraper client.
Tests note conversion and pagination logic.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from unittest.mock import MagicMock, patch
from datetime import datetime, timezone

from schemas.paper import PaperCreate


def _make_note(
    note_id="abc123",
    title="Test OpenReview Paper",
    abstract="An abstract.",
    authors=None,
    cdate=1672531200000,  # 2023-01-01 UTC in ms
    pdf="/pdf/abc123.pdf",
    keywords=None,
    venue="ICLR 2023",
):
    return {
        "id": note_id,
        "cdate": cdate,
        "content": {
            "title": {"value": title},
            "abstract": {"value": abstract},
            "authors": {"value": authors or ["Alice Smith", "Bob Jones"]},
            "pdf": {"value": pdf},
            "keywords": {"value": keywords or ["deep learning", "NLP"]},
            "venue": {"value": venue},
        },
    }


class TestOpenReviewNoteConversion:
    def _get_client(self):
        from clients.openreview_client import OpenReviewClient
        return OpenReviewClient()

    def test_convert_note_title(self):
        client = self._get_client()
        note = _make_note()
        paper = client._convert_note(note)
        assert paper.title == "Test OpenReview Paper"

    def test_convert_note_abstract(self):
        client = self._get_client()
        note = _make_note()
        paper = client._convert_note(note)
        assert paper.abstract == "An abstract."

    def test_convert_note_authors(self):
        client = self._get_client()
        note = _make_note()
        paper = client._convert_note(note)
        assert "Alice Smith" in paper.authors

    def test_convert_note_id_prefix(self):
        client = self._get_client()
        note = _make_note(note_id="xyz789")
        paper = client._convert_note(note)
        assert paper.id == "or_xyz789"

    def test_convert_note_source(self):
        client = self._get_client()
        note = _make_note()
        paper = client._convert_note(note)
        assert paper.source == "openreview"

    def test_convert_note_pdf_url_relative(self):
        client = self._get_client()
        note = _make_note(pdf="/pdf/abc123.pdf")
        paper = client._convert_note(note)
        assert paper.pdf_url == "https://openreview.net/pdf/abc123.pdf"

    def test_convert_note_pdf_url_absolute(self):
        client = self._get_client()
        note = _make_note(pdf="https://openreview.net/pdf/abc123.pdf")
        paper = client._convert_note(note)
        assert paper.pdf_url == "https://openreview.net/pdf/abc123.pdf"

    def test_convert_note_published_date(self):
        client = self._get_client()
        note = _make_note(cdate=1672531200000)  # 2023-01-01
        paper = client._convert_note(note)
        assert paper.published_date is not None
        assert paper.published_date.year == 2023

    def test_convert_note_categories_include_keywords(self):
        client = self._get_client()
        note = _make_note(keywords=["transformers", "attention"])
        paper = client._convert_note(note)
        assert "transformers" in paper.categories

    def test_convert_note_categories_include_venue(self):
        client = self._get_client()
        note = _make_note(venue="NeurIPS 2023")
        paper = client._convert_note(note)
        assert "NeurIPS 2023" in paper.categories

    def test_convert_note_missing_id_returns_none(self):
        client = self._get_client()
        note = {"content": {"title": {"value": "Some Title"}}}
        paper = client._convert_note(note)
        assert paper is None

    def test_convert_note_missing_title_returns_none(self):
        client = self._get_client()
        note = {"id": "abc", "content": {"title": {"value": ""}}}
        paper = client._convert_note(note)
        assert paper is None

    def test_returns_paper_create(self):
        client = self._get_client()
        note = _make_note()
        paper = client._convert_note(note)
        assert isinstance(paper, PaperCreate)

    def test_get_source_name(self):
        client = self._get_client()
        assert client.get_source_name() == "openreview"


class TestOpenReviewPagination:
    @patch("clients.openreview_client.httpx.Client")
    def test_pagination_stops_when_no_results(self, mock_client_cls):
        from clients.openreview_client import OpenReviewClient

        mock_response = MagicMock()
        mock_response.json.return_value = {"notes": []}
        mock_response.raise_for_status = MagicMock()

        mock_http = MagicMock()
        mock_http.get.return_value = mock_response
        mock_client_cls.return_value = mock_http

        client = OpenReviewClient()
        with patch.object(client, "_enforce_rate_limit"):
            papers = client._search_impl("test query", max_results=10)

        assert papers == []

    @patch("clients.openreview_client.httpx.Client")
    def test_pagination_collects_all_pages(self, mock_client_cls):
        from clients.openreview_client import OpenReviewClient

        page1_notes = [_make_note(note_id=f"n{i}", title=f"Paper {i}") for i in range(5)]
        page2_notes = [_make_note(note_id=f"m{i}", title=f"Paper M{i}") for i in range(3)]

        responses = [
            MagicMock(**{"json.return_value": {"notes": page1_notes}, "raise_for_status": MagicMock()}),
            MagicMock(**{"json.return_value": {"notes": page2_notes}, "raise_for_status": MagicMock()}),
            MagicMock(**{"json.return_value": {"notes": []}, "raise_for_status": MagicMock()}),
        ]

        mock_http = MagicMock()
        mock_http.get.side_effect = responses
        mock_client_cls.return_value = mock_http

        client = OpenReviewClient()
        client._page_size = 5  # force pagination
        with patch.object(client, "_enforce_rate_limit"):
            papers = client._search_impl("test", max_results=100)

        assert len(papers) == 8
