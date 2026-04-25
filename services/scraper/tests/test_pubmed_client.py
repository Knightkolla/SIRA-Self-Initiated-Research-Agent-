"""
Integration tests for the PubMed scraper client.
Tests XML parsing and E-utilities response handling.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from unittest.mock import MagicMock, patch
from datetime import datetime

from schemas.paper import PaperCreate


_SAMPLE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<PubmedArticleSet>
  <PubmedArticle>
    <MedlineCitation>
      <PMID>12345678</PMID>
      <Article>
        <ArticleTitle>Deep Learning for Medical Imaging</ArticleTitle>
        <Abstract>
          <AbstractText>This paper presents a deep learning approach.</AbstractText>
        </Abstract>
        <AuthorList>
          <Author>
            <LastName>Smith</LastName>
            <ForeName>Alice</ForeName>
          </Author>
          <Author>
            <LastName>Jones</LastName>
            <ForeName>Bob</ForeName>
          </Author>
        </AuthorList>
        <Journal>
          <JournalIssue>
            <PubDate>
              <Year>2023</Year>
              <Month>Jan</Month>
              <Day>15</Day>
            </PubDate>
          </JournalIssue>
        </Journal>
      </Article>
      <MeshHeadingList>
        <MeshHeading>
          <DescriptorName>Deep Learning</DescriptorName>
        </MeshHeading>
      </MeshHeadingList>
    </MedlineCitation>
    <PubmedData>
      <ArticleIdList>
        <ArticleId IdType="doi">10.1234/dlmi.2023</ArticleId>
        <ArticleId IdType="pmc">PMC1234567</ArticleId>
      </ArticleIdList>
    </PubmedData>
  </PubmedArticle>
</PubmedArticleSet>
"""

_EMPTY_XML = """<?xml version="1.0" encoding="UTF-8"?>
<PubmedArticleSet>
</PubmedArticleSet>
"""


class TestPubMedXmlParsing:
    def _get_client(self):
        from clients.pubmed_client import PubMedClient
        return PubMedClient()

    def test_parse_xml_returns_papers(self):
        client = self._get_client()
        papers = client._parse_xml(_SAMPLE_XML)
        assert len(papers) == 1

    def test_parse_xml_title(self):
        client = self._get_client()
        papers = client._parse_xml(_SAMPLE_XML)
        assert papers[0].title == "Deep Learning for Medical Imaging"

    def test_parse_xml_authors(self):
        client = self._get_client()
        papers = client._parse_xml(_SAMPLE_XML)
        assert "Alice Smith" in papers[0].authors
        assert "Bob Jones" in papers[0].authors

    def test_parse_xml_abstract(self):
        client = self._get_client()
        papers = client._parse_xml(_SAMPLE_XML)
        assert "deep learning" in papers[0].abstract.lower()

    def test_parse_xml_doi(self):
        client = self._get_client()
        papers = client._parse_xml(_SAMPLE_XML)
        assert papers[0].doi == "10.1234/dlmi.2023"

    def test_parse_xml_pmc_pdf_url(self):
        client = self._get_client()
        papers = client._parse_xml(_SAMPLE_XML)
        assert "PMC1234567" in papers[0].pdf_url

    def test_parse_xml_categories(self):
        client = self._get_client()
        papers = client._parse_xml(_SAMPLE_XML)
        assert "Deep Learning" in papers[0].categories

    def test_parse_xml_source(self):
        client = self._get_client()
        papers = client._parse_xml(_SAMPLE_XML)
        assert papers[0].source == "pubmed"

    def test_parse_xml_id_prefix(self):
        client = self._get_client()
        papers = client._parse_xml(_SAMPLE_XML)
        assert papers[0].id == "pubmed_12345678"

    def test_parse_empty_xml(self):
        client = self._get_client()
        papers = client._parse_xml(_EMPTY_XML)
        assert papers == []

    def test_parse_invalid_xml(self):
        client = self._get_client()
        papers = client._parse_xml("not xml at all <<<")
        assert papers == []

    def test_returns_paper_create_instances(self):
        client = self._get_client()
        papers = client._parse_xml(_SAMPLE_XML)
        assert all(isinstance(p, PaperCreate) for p in papers)

    def test_get_source_name(self):
        client = self._get_client()
        assert client.get_source_name() == "pubmed"


class TestPubMedESearch:
    @patch("clients.pubmed_client.httpx.Client")
    def test_esearch_returns_pmids(self, mock_client_cls):
        from clients.pubmed_client import PubMedClient

        mock_response = MagicMock()
        mock_response.json.return_value = {
            "esearchresult": {"idlist": ["11111111", "22222222"]}
        }
        mock_response.raise_for_status = MagicMock()

        mock_http = MagicMock()
        mock_http.get.return_value = mock_response
        mock_client_cls.return_value = mock_http

        client = PubMedClient()
        with patch.object(client, "_enforce_rate_limit"):
            pmids = client._esearch("deep learning", 10)

        assert pmids == ["11111111", "22222222"]

    @patch("clients.pubmed_client.httpx.Client")
    def test_esearch_empty_result(self, mock_client_cls):
        from clients.pubmed_client import PubMedClient

        mock_response = MagicMock()
        mock_response.json.return_value = {"esearchresult": {"idlist": []}}
        mock_response.raise_for_status = MagicMock()

        mock_http = MagicMock()
        mock_http.get.return_value = mock_response
        mock_client_cls.return_value = mock_http

        client = PubMedClient()
        with patch.object(client, "_enforce_rate_limit"):
            pmids = client._esearch("nonexistent query xyz", 10)

        assert pmids == []
