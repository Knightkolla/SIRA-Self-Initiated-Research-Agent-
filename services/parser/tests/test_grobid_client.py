"""
Unit tests for GrobidClient (services/parser/services/grobid_client.py)
All tests use sample TEI XML strings — no real GROBID needed.
"""
import sys
import os
import importlib.util
import pathlib
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from lxml import etree

# Load grobid_client module directly to avoid services/__init__.py triggering minio import
_mod_path = pathlib.Path(__file__).parent.parent / "services" / "grobid_client.py"

# We need core.config to be importable; mock settings before loading the module
_settings_mock = MagicMock()
_settings_mock.GROBID_URL = "http://localhost:8070"
_settings_mock.GROBID_TIMEOUT = 60

# Stub out core.config so grobid_client can import it
import types
_core_pkg = types.ModuleType("core")
_core_config = types.ModuleType("core.config")
_core_config.settings = _settings_mock
sys.modules.setdefault("core", _core_pkg)
sys.modules.setdefault("core.config", _core_config)

_grobid_spec = importlib.util.spec_from_file_location("grobid_client", _mod_path)
_grobid_mod = importlib.util.module_from_spec(_grobid_spec)
_grobid_spec.loader.exec_module(_grobid_mod)
GrobidClient = _grobid_mod.GrobidClient

# Minimal TEI XML template used across tests
_SAMPLE_TEI = """<?xml version="1.0" encoding="UTF-8"?>
<TEI xmlns="http://www.tei-c.org/ns/1.0">
  <teiHeader>
    <fileDesc>
      <titleStmt>
        <title type="main">Attention Is All You Need</title>
      </titleStmt>
      <sourceDesc>
        <biblStruct>
          <analytic>
            <author>
              <persName>
                <forename>Ashish</forename>
                <surname>Vaswani</surname>
              </persName>
              <affiliation>
                <orgName type="institution">Google Brain</orgName>
              </affiliation>
              <email>avaswani@google.com</email>
            </author>
            <author>
              <persName>
                <forename>Noam</forename>
                <surname>Shazeer</surname>
              </persName>
            </author>
          </analytic>
        </biblStruct>
      </sourceDesc>
    </fileDesc>
    <profileDesc>
      <abstract>
        <p>We propose a new simple network architecture, the Transformer.</p>
      </abstract>
      <textClass>
        <keywords>
          <term>attention mechanism</term>
          <term>transformer</term>
          <term>neural machine translation</term>
        </keywords>
      </textClass>
    </profileDesc>
  </teiHeader>
  <text>
    <body>
      <div>
        <head n="1">Introduction</head>
        <p>The dominant sequence transduction models are based on complex recurrent networks.</p>
      </div>
      <div>
        <head n="2">Background</head>
        <p>The goal of reducing sequential computation forms the foundation of the Extended Neural GPU.</p>
      </div>
    </body>
    <back>
      <div type="references">
        <listBibl>
          <biblStruct>
            <analytic>
              <title level="a">Neural Machine Translation by Jointly Learning to Align and Translate</title>
              <author>
                <persName>
                  <forename>Dzmitry</forename>
                  <surname>Bahdanau</surname>
                </persName>
              </author>
            </analytic>
            <monogr>
              <title level="j">ICLR</title>
              <imprint>
                <date type="published" when="2015"/>
              </imprint>
            </monogr>
            <idno type="DOI">10.48550/arXiv.1409.0473</idno>
          </biblStruct>
        </listBibl>
      </div>
    </back>
  </text>
</TEI>
"""

_TEI_NO_TITLE = """<?xml version="1.0" encoding="UTF-8"?>
<TEI xmlns="http://www.tei-c.org/ns/1.0">
  <teiHeader>
    <fileDesc>
      <titleStmt></titleStmt>
    </fileDesc>
    <profileDesc>
      <abstract></abstract>
    </profileDesc>
  </teiHeader>
  <text><body></body></text>
</TEI>
"""


def _make_client():
    """Create a GrobidClient instance (settings already mocked at module load)."""
    client = GrobidClient()
    client.base_url = "http://localhost:8070"
    client.timeout = 60
    return client


class TestIsAvailable:
    @pytest.mark.asyncio
    async def test_returns_true_when_grobid_responds_200(self):
        client = _make_client()

        mock_response = MagicMock()
        mock_response.status_code = 200

        mock_http = AsyncMock()
        mock_http.__aenter__ = AsyncMock(return_value=mock_http)
        mock_http.__aexit__ = AsyncMock(return_value=False)
        mock_http.get = AsyncMock(return_value=mock_response)

        with patch.object(_grobid_mod.httpx, "AsyncClient", return_value=mock_http):
            result = await client.is_available()

        assert result is True

    @pytest.mark.asyncio
    async def test_returns_false_when_grobid_unreachable(self):
        client = _make_client()

        mock_http = AsyncMock()
        mock_http.__aenter__ = AsyncMock(return_value=mock_http)
        mock_http.__aexit__ = AsyncMock(return_value=False)
        mock_http.get = AsyncMock(side_effect=Exception("Connection refused"))

        with patch.object(_grobid_mod.httpx, "AsyncClient", return_value=mock_http):
            result = await client.is_available()

        assert result is False

    @pytest.mark.asyncio
    async def test_returns_false_when_grobid_returns_non_200(self):
        client = _make_client()

        mock_response = MagicMock()
        mock_response.status_code = 503

        mock_http = AsyncMock()
        mock_http.__aenter__ = AsyncMock(return_value=mock_http)
        mock_http.__aexit__ = AsyncMock(return_value=False)
        mock_http.get = AsyncMock(return_value=mock_response)

        with patch.object(_grobid_mod.httpx, "AsyncClient", return_value=mock_http):
            result = await client.is_available()

        assert result is False


class TestExtractTitle:
    def setup_method(self):
        self.client = _make_client()

    def _root(self, xml=_SAMPLE_TEI):
        return etree.fromstring(xml.encode("utf-8"))

    def test_extracts_main_title(self):
        root = self._root()
        title = self.client._extract_title(root)
        assert title == "Attention Is All You Need"

    def test_returns_none_when_no_title(self):
        root = self._root(_TEI_NO_TITLE)
        title = self.client._extract_title(root)
        assert title is None

    def test_falls_back_to_any_title_element(self):
        xml = """<?xml version="1.0" encoding="UTF-8"?>
<TEI xmlns="http://www.tei-c.org/ns/1.0">
  <teiHeader>
    <fileDesc>
      <titleStmt>
        <title>Fallback Title</title>
      </titleStmt>
    </fileDesc>
  </teiHeader>
</TEI>"""
        root = self._root(xml)
        title = self.client._extract_title(root)
        assert title == "Fallback Title"


class TestExtractAbstract:
    def setup_method(self):
        self.client = _make_client()

    def _root(self, xml=_SAMPLE_TEI):
        return etree.fromstring(xml.encode("utf-8"))

    def test_extracts_abstract_text(self):
        root = self._root()
        abstract = self.client._extract_abstract(root)
        assert abstract is not None
        assert "Transformer" in abstract

    def test_returns_none_when_no_abstract(self):
        root = self._root(_TEI_NO_TITLE)
        abstract = self.client._extract_abstract(root)
        assert abstract is None


class TestExtractAuthors:
    def setup_method(self):
        self.client = _make_client()

    def _root(self, xml=_SAMPLE_TEI):
        return etree.fromstring(xml.encode("utf-8"))

    def test_extracts_author_names(self):
        root = self._root()
        authors = self.client._extract_authors(root)
        names = [a["name"] for a in authors]
        assert "Ashish Vaswani" in names
        assert "Noam Shazeer" in names

    def test_extracts_affiliation(self):
        root = self._root()
        authors = self.client._extract_authors(root)
        vaswani = next(a for a in authors if "Vaswani" in a["name"])
        assert vaswani["affiliation"] == "Google Brain"

    def test_extracts_email(self):
        root = self._root()
        authors = self.client._extract_authors(root)
        vaswani = next(a for a in authors if "Vaswani" in a["name"])
        assert vaswani["email"] == "avaswani@google.com"

    def test_author_without_affiliation_has_none(self):
        root = self._root()
        authors = self.client._extract_authors(root)
        shazeer = next(a for a in authors if "Shazeer" in a["name"])
        assert shazeer["affiliation"] is None

    def test_returns_empty_list_when_no_authors(self):
        root = self._root(_TEI_NO_TITLE)
        authors = self.client._extract_authors(root)
        assert authors == []


class TestExtractSections:
    def setup_method(self):
        self.client = _make_client()

    def _root(self, xml=_SAMPLE_TEI):
        return etree.fromstring(xml.encode("utf-8"))

    def test_extracts_body_sections(self):
        root = self._root()
        sections = self.client._extract_sections(root)
        assert len(sections) == 2

    def test_section_titles(self):
        root = self._root()
        sections = self.client._extract_sections(root)
        titles = [s["title"] for s in sections]
        assert "Introduction" in titles
        assert "Background" in titles

    def test_section_has_content(self):
        root = self._root()
        sections = self.client._extract_sections(root)
        intro = next(s for s in sections if s["title"] == "Introduction")
        assert "recurrent" in intro["content"]

    def test_section_level_from_n_attribute(self):
        root = self._root()
        sections = self.client._extract_sections(root)
        # n="1" → level 1, n="2" → level 1 (no dots)
        for s in sections:
            assert s["level"] >= 1

    def test_returns_empty_list_when_no_body(self):
        root = self._root(_TEI_NO_TITLE)
        sections = self.client._extract_sections(root)
        assert sections == []


class TestExtractReferences:
    def setup_method(self):
        self.client = _make_client()

    def _root(self, xml=_SAMPLE_TEI):
        return etree.fromstring(xml.encode("utf-8"))

    def test_extracts_references(self):
        root = self._root()
        refs = self.client._extract_references(root)
        assert len(refs) == 1

    def test_reference_title(self):
        root = self._root()
        refs = self.client._extract_references(root)
        assert refs[0]["title"] == "Neural Machine Translation by Jointly Learning to Align and Translate"

    def test_reference_author(self):
        root = self._root()
        refs = self.client._extract_references(root)
        assert "Dzmitry Bahdanau" in refs[0]["authors"]

    def test_reference_year(self):
        root = self._root()
        refs = self.client._extract_references(root)
        assert refs[0]["year"] == "2015"

    def test_reference_doi(self):
        root = self._root()
        refs = self.client._extract_references(root)
        assert refs[0]["doi"] == "10.48550/arXiv.1409.0473"

    def test_reference_index_starts_at_1(self):
        root = self._root()
        refs = self.client._extract_references(root)
        assert refs[0]["index"] == 1

    def test_returns_empty_list_when_no_references(self):
        root = self._root(_TEI_NO_TITLE)
        refs = self.client._extract_references(root)
        assert refs == []


class TestExtractKeywords:
    def setup_method(self):
        self.client = _make_client()

    def _root(self, xml=_SAMPLE_TEI):
        return etree.fromstring(xml.encode("utf-8"))

    def test_extracts_keyword_terms(self):
        root = self._root()
        keywords = self.client._extract_keywords(root)
        assert "attention mechanism" in keywords
        assert "transformer" in keywords
        assert "neural machine translation" in keywords

    def test_returns_empty_list_when_no_keywords(self):
        root = self._root(_TEI_NO_TITLE)
        keywords = self.client._extract_keywords(root)
        assert keywords == []


class TestParseTeiXml:
    def setup_method(self):
        self.client = _make_client()

    def test_returns_dict_with_expected_keys(self):
        result = self.client._parse_tei_xml(_SAMPLE_TEI)
        expected_keys = {"title", "abstract", "authors", "sections", "references", "figures", "keywords", "raw_text", "parser"}
        assert expected_keys.issubset(result.keys())

    def test_parser_field_is_grobid(self):
        result = self.client._parse_tei_xml(_SAMPLE_TEI)
        assert result["parser"] == "grobid"

    def test_title_is_extracted(self):
        result = self.client._parse_tei_xml(_SAMPLE_TEI)
        assert result["title"] == "Attention Is All You Need"

    def test_abstract_is_extracted(self):
        result = self.client._parse_tei_xml(_SAMPLE_TEI)
        assert result["abstract"] is not None

    def test_authors_is_list(self):
        result = self.client._parse_tei_xml(_SAMPLE_TEI)
        assert isinstance(result["authors"], list)

    def test_sections_is_list(self):
        result = self.client._parse_tei_xml(_SAMPLE_TEI)
        assert isinstance(result["sections"], list)

    def test_references_is_list(self):
        result = self.client._parse_tei_xml(_SAMPLE_TEI)
        assert isinstance(result["references"], list)

    def test_keywords_is_list(self):
        result = self.client._parse_tei_xml(_SAMPLE_TEI)
        assert isinstance(result["keywords"], list)

    def test_raises_on_invalid_xml(self):
        with pytest.raises(Exception):
            self.client._parse_tei_xml("not valid xml <<<")
