"""
Unit tests for PDFParser (services/parser/services/pdf_parser.py)
All tests use mocks — no real PDF files needed.
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from unittest.mock import MagicMock, patch, PropertyMock
from io import BytesIO

import importlib.util, pathlib
_mod_path = pathlib.Path(__file__).parent.parent / "services" / "pdf_parser.py"
_spec = importlib.util.spec_from_file_location("pdf_parser", _mod_path)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
PDFParser = _mod.PDFParser


class TestExtractTitle:
    def setup_method(self):
        self.parser = PDFParser()

    def test_returns_first_meaningful_line(self):
        first_page = "Attention Is All You Need\nVaswani et al.\nAbstract"
        assert self.parser._extract_title(first_page) == "Attention Is All You Need"

    def test_skips_short_lines(self):
        first_page = "Hi\nThis Is A Proper Title Line\nSome author"
        assert self.parser._extract_title(first_page) == "This Is A Proper Title Line"

    def test_skips_all_uppercase_lines(self):
        first_page = "PROCEEDINGS\nA Mixed Case Title Here\nAuthor Name"
        assert self.parser._extract_title(first_page) == "A Mixed Case Title Here"

    def test_skips_digit_only_lines(self):
        first_page = "2024\nDeep Learning for NLP Tasks\nAuthor"
        assert self.parser._extract_title(first_page) == "Deep Learning for NLP Tasks"

    def test_returns_none_on_empty_page(self):
        assert self.parser._extract_title("") is None

    def test_returns_first_line_if_no_better_option(self):
        first_page = "A reasonable title line here\n"
        result = self.parser._extract_title(first_page)
        assert result == "A reasonable title line here"


class TestExtractAbstract:
    def setup_method(self):
        self.parser = PDFParser()

    def test_finds_abstract_section(self):
        text = (
            "Title\n\nAbstract\nThis paper presents a novel approach to machine learning "
            "that achieves state-of-the-art results on multiple benchmarks.\n\n"
            "1. Introduction\nSome intro text."
        )
        result = self.parser._extract_abstract(text)
        assert result is not None
        assert "novel approach" in result

    def test_returns_none_when_no_abstract(self):
        text = "Title\n\n1. Introduction\nSome text here."
        result = self.parser._extract_abstract(text)
        assert result is None

    def test_abstract_is_capped_at_2000_chars(self):
        long_abstract = "word " * 500  # ~2500 chars
        text = f"Abstract\n{long_abstract}\n\n1. Introduction\n"
        result = self.parser._extract_abstract(text)
        if result is not None:
            assert len(result) <= 2000

    def test_abstract_minimum_length_filter(self):
        text = "Abstract\nShort.\n\n1. Introduction\n"
        result = self.parser._extract_abstract(text)
        # Short abstract (< 100 chars) should not be returned
        assert result is None


class TestExtractSections:
    def setup_method(self):
        self.parser = PDFParser()

    def test_finds_numbered_sections(self):
        text = (
            "1. Introduction\nThis is the introduction content.\n\n"
            "2. Related Work\nThis is related work content.\n\n"
            "3. Methodology\nThis is the methodology content.\n"
        )
        sections = self.parser._extract_sections(text)
        assert len(sections) >= 2
        titles = [s["title"] for s in sections]
        assert any("Introduction" in t for t in titles)

    def test_section_has_required_keys(self):
        text = "1. Introduction\nSome content here.\n\n2. Conclusion\nFinal thoughts.\n"
        sections = self.parser._extract_sections(text)
        if sections:
            assert "title" in sections[0]
            assert "level" in sections[0]
            assert "content" in sections[0]

    def test_section_level_is_1(self):
        text = "1. Introduction\nContent.\n\n2. Methods\nMore content.\n"
        sections = self.parser._extract_sections(text)
        for s in sections:
            assert s["level"] == 1

    def test_returns_empty_list_when_no_sections(self):
        text = "Just some plain text without any numbered sections."
        sections = self.parser._extract_sections(text)
        assert sections == []

    def test_limits_to_20_sections(self):
        lines = []
        for i in range(1, 30):
            lines.append(f"{i}. Section Title Here")
            lines.append("Content for this section.")
        text = "\n".join(lines)
        sections = self.parser._extract_sections(text)
        assert len(sections) <= 20


class TestExtractReferences:
    def setup_method(self):
        self.parser = PDFParser()

    def test_finds_references_section(self):
        text = (
            "Some paper content.\n\n"
            "References\n"
            "[1] Smith, A. (2020). A great paper. Journal of AI, 10(2), 1-10.\n"
            "[2] Jones, B. (2021). Another paper. Conference on ML, 5-15.\n"
        )
        refs = self.parser._extract_references(text)
        assert len(refs) >= 1

    def test_reference_has_required_keys(self):
        text = (
            "References\n"
            "[1] Smith, A. (2020). A great paper. Journal of AI. doi:10.1234/ai.2020\n"
            "[2] Jones, B. (2021). Another paper. Conference on ML.\n"
        )
        refs = self.parser._extract_references(text)
        if refs:
            assert "index" in refs[0]
            assert "raw_text" in refs[0]
            assert "year" in refs[0]
            assert "doi" in refs[0]

    def test_returns_empty_list_when_no_references(self):
        text = "Just some content without a references section."
        refs = self.parser._extract_references(text)
        assert refs == []

    def test_limits_to_100_references(self):
        entries = "\n".join(
            f"[{i}] Author{i}, X. (2020). Paper title {i}. Some Journal." for i in range(1, 120)
        )
        text = f"References\n{entries}"
        refs = self.parser._extract_references(text)
        assert len(refs) <= 100


class TestExtractYear:
    def setup_method(self):
        self.parser = PDFParser()

    def test_extracts_4_digit_year(self):
        assert self.parser._extract_year("Smith et al. (2021). Some title.") == "2021"

    def test_extracts_year_from_date_string(self):
        assert self.parser._extract_year("Published in 2019 in Nature.") == "2019"

    def test_returns_none_when_no_year(self):
        assert self.parser._extract_year("No year here at all.") is None

    def test_matches_1900s(self):
        assert self.parser._extract_year("Turing, A. (1950). Computing Machinery.") == "1950"

    def test_matches_2000s(self):
        assert self.parser._extract_year("LeCun et al. 2015 deep learning.") == "2015"


class TestExtractDOI:
    def setup_method(self):
        self.parser = PDFParser()

    def test_extracts_doi_pattern(self):
        text = "Available at doi: 10.1038/nature12373"
        assert self.parser._extract_doi(text) == "10.1038/nature12373"

    def test_extracts_doi_with_slash(self):
        text = "Smith et al. 10.1145/3292500.3330919 ACM KDD 2019."
        assert self.parser._extract_doi(text) == "10.1145/3292500.3330919"

    def test_returns_none_when_no_doi(self):
        assert self.parser._extract_doi("No DOI in this text.") is None

    def test_extracts_doi_with_long_suffix(self):
        text = "See 10.1016/j.neunet.2021.01.001 for details."
        result = self.parser._extract_doi(text)
        assert result is not None
        assert result.startswith("10.")


class TestPDFParserParse:
    def setup_method(self):
        self.parser = PDFParser()

    def _make_mock_reader(self, pages_text):
        """Helper: build a mock PdfReader with given page texts."""
        mock_pages = []
        for text in pages_text:
            p = MagicMock()
            p.extract_text.return_value = text
            mock_pages.append(p)
        mock_reader = MagicMock()
        mock_reader.pages = mock_pages
        return mock_reader

    def test_parse_returns_expected_dict_structure(self):
        mock_reader = self._make_mock_reader([
            "Attention Is All You Need\n"
            "Vaswani et al.\n\n"
            "Abstract\nWe propose a new simple network architecture, the Transformer, "
            "based solely on attention mechanisms, dispensing with recurrence and convolutions "
            "entirely. Experiments on two machine translation tasks show these models to be "
            "superior in quality.\n\n"
            "1. Introduction\nThe dominant sequence transduction models are based on complex "
            "recurrent or convolutional neural networks.\n\n"
            "References\n"
            "[1] Bahdanau, D. (2015). Neural machine translation. ICLR.\n"
        ])

        with patch.object(_mod, "PyPDF2") as mock_pypdf2:
            mock_pypdf2.PdfReader.return_value = mock_reader
            result = self.parser.parse(b"fake-pdf-bytes")

        assert isinstance(result, dict)
        assert result["parser"] == "pypdf2"
        assert "title" in result
        assert "abstract" in result
        assert "authors" in result
        assert "sections" in result
        assert "references" in result
        assert "figures" in result
        assert "keywords" in result
        assert "raw_text" in result
        assert "page_count" in result

    def test_parse_page_count(self):
        mock_reader = self._make_mock_reader(["Page content here."] * 3)

        with patch.object(_mod, "PyPDF2") as mock_pypdf2:
            mock_pypdf2.PdfReader.return_value = mock_reader
            result = self.parser.parse(b"fake-pdf-bytes")

        assert result["page_count"] == 3

    def test_parse_authors_is_empty_list(self):
        mock_reader = self._make_mock_reader(["Some title\nSome content."])

        with patch.object(_mod, "PyPDF2") as mock_pypdf2:
            mock_pypdf2.PdfReader.return_value = mock_reader
            result = self.parser.parse(b"fake-pdf-bytes")

        assert result["authors"] == []

    def test_parse_raises_on_corrupt_data(self):
        with patch.object(_mod, "PyPDF2") as mock_pypdf2:
            mock_pypdf2.PdfReader.side_effect = Exception("PDF is corrupt")
            with pytest.raises(Exception, match="PDF is corrupt"):
                self.parser.parse(b"corrupt-data")

    def test_parse_handles_empty_pages(self):
        mock_reader = self._make_mock_reader([None])

        with patch.object(_mod, "PyPDF2") as mock_pypdf2:
            mock_pypdf2.PdfReader.return_value = mock_reader
            result = self.parser.parse(b"fake-pdf-bytes")

        assert result["parser"] == "pypdf2"
        assert result["raw_text"] == ""
