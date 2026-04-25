"""
PubMed Scraper Client - Uses NCBI E-utilities API
https://www.ncbi.nlm.nih.gov/books/NBK25501/
"""
from typing import List, Optional
import httpx
import structlog
from datetime import datetime
from xml.etree import ElementTree as ET

from clients.base import BaseScraper
from schemas.paper import PaperCreate
from core.config import settings

logger = structlog.get_logger()

_EUTILS_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"


class PubMedClient(BaseScraper):
    """
    PubMed scraper using NCBI E-utilities (ESearch + EFetch).

    Flow:
      1. ESearch  → get list of PMIDs matching the query
      2. EFetch   → fetch full XML records for those PMIDs
    """

    def __init__(self):
        super().__init__("pubmed")
        self.client = httpx.Client(timeout=30.0)
        # NCBI allows 3 requests/second without an API key
        self._rate_limit = getattr(settings, "PUBMED_RATE_LIMIT_SECONDS", 0.4)

    def get_source_name(self) -> str:
        return "pubmed"

    # ------------------------------------------------------------------
    # BaseScraper implementation
    # ------------------------------------------------------------------

    def _search_impl(self, query: str, max_results: int = 10) -> List[PaperCreate]:
        """Search PubMed and return parsed papers."""
        max_results = min(max_results, getattr(settings, "PUBMED_MAX_RESULTS", 200))

        pmids = self._esearch(query, max_results)
        if not pmids:
            return []

        return self._efetch(pmids)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _esearch(self, query: str, max_results: int) -> List[str]:
        """Run ESearch and return a list of PMIDs."""
        self._enforce_rate_limit(self._rate_limit)
        try:
            response = self.client.get(
                f"{_EUTILS_BASE}/esearch.fcgi",
                params={
                    "db": "pubmed",
                    "term": query,
                    "retmax": max_results,
                    "retmode": "json",
                    "usehistory": "n",
                },
            )
            response.raise_for_status()
            data = response.json()
            pmids = data.get("esearchresult", {}).get("idlist", [])
            logger.info("ESearch complete", query=query, count=len(pmids))
            return pmids
        except httpx.HTTPStatusError as exc:
            logger.error("ESearch HTTP error", status_code=exc.response.status_code, error=str(exc))
            raise
        except Exception as exc:
            logger.error("ESearch error", error=str(exc))
            raise

    def _efetch(self, pmids: List[str]) -> List[PaperCreate]:
        """Fetch full records for a list of PMIDs via EFetch (XML)."""
        self._enforce_rate_limit(self._rate_limit)
        papers: List[PaperCreate] = []

        # EFetch accepts comma-separated IDs
        batch_size = 200
        for i in range(0, len(pmids), batch_size):
            batch = pmids[i : i + batch_size]
            try:
                response = self.client.get(
                    f"{_EUTILS_BASE}/efetch.fcgi",
                    params={
                        "db": "pubmed",
                        "id": ",".join(batch),
                        "retmode": "xml",
                        "rettype": "abstract",
                    },
                )
                response.raise_for_status()
                batch_papers = self._parse_xml(response.text)
                papers.extend(batch_papers)
                if i + batch_size < len(pmids):
                    self._enforce_rate_limit(self._rate_limit)
            except httpx.HTTPStatusError as exc:
                logger.error("EFetch HTTP error", status_code=exc.response.status_code, error=str(exc))
                raise
            except Exception as exc:
                logger.error("EFetch error", error=str(exc))
                raise

        return papers

    def _parse_xml(self, xml_text: str) -> List[PaperCreate]:
        """Parse PubMed XML response into PaperCreate objects."""
        papers: List[PaperCreate] = []
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError as exc:
            logger.error("XML parse error", error=str(exc))
            return papers

        for article in root.findall(".//PubmedArticle"):
            paper = self._parse_article(article)
            if paper:
                papers.append(paper)

        return papers

    def _parse_article(self, article: ET.Element) -> Optional[PaperCreate]:
        """Convert a single PubmedArticle XML element to PaperCreate."""
        try:
            medline = article.find("MedlineCitation")
            if medline is None:
                return None

            # PMID
            pmid_el = medline.find("PMID")
            if pmid_el is None or not pmid_el.text:
                return None
            pmid = pmid_el.text.strip()

            art = medline.find("Article")
            if art is None:
                return None

            # Title
            title_el = art.find("ArticleTitle")
            title = (title_el.text or "").strip() if title_el is not None else ""
            if not title:
                return None

            # Abstract
            abstract_parts = art.findall(".//AbstractText")
            abstract: Optional[str] = None
            if abstract_parts:
                abstract = " ".join(
                    (p.text or "") for p in abstract_parts if p.text
                ).strip() or None

            # Authors
            authors: List[str] = []
            for author in art.findall(".//Author"):
                last = author.findtext("LastName", "")
                fore = author.findtext("ForeName", "")
                name = f"{fore} {last}".strip()
                if name:
                    authors.append(name)

            # Publication date
            pub_date = art.find(".//PubDate")
            published_date: Optional[datetime] = None
            if pub_date is not None:
                year_text = pub_date.findtext("Year")
                month_text = pub_date.findtext("Month") or "1"
                day_text = pub_date.findtext("Day") or "1"
                if year_text:
                    try:
                        # Month may be abbreviated (e.g. "Jan")
                        from dateutil import parser as dateparser
                        published_date = dateparser.parse(
                            f"{year_text} {month_text} {day_text}"
                        )
                    except Exception:
                        try:
                            published_date = datetime(int(year_text), 1, 1)
                        except ValueError:
                            pass

            # DOI
            doi: Optional[str] = None
            for id_el in article.findall(".//ArticleId"):
                if id_el.get("IdType") == "doi":
                    doi = (id_el.text or "").strip() or None
                    break

            # PDF URL — PubMed Central link when available
            pdf_url: Optional[str] = None
            for id_el in article.findall(".//ArticleId"):
                if id_el.get("IdType") == "pmc":
                    pmc_id = (id_el.text or "").strip()
                    if pmc_id:
                        pdf_url = f"https://www.ncbi.nlm.nih.gov/pmc/articles/{pmc_id}/pdf/"
                    break

            # MeSH categories
            categories: List[str] = [
                mh.findtext("DescriptorName", "")
                for mh in medline.findall(".//MeshHeading")
                if mh.findtext("DescriptorName")
            ]

            return PaperCreate(
                id=f"pubmed_{pmid}",
                title=title,
                abstract=abstract,
                authors=authors,
                published_date=published_date,
                updated_date=None,
                pdf_url=pdf_url,
                source="pubmed",
                categories=categories,
                doi=doi,
            )

        except Exception as exc:
            logger.error("Error parsing PubMed article", error=str(exc))
            return None

    def __del__(self):
        if hasattr(self, "client"):
            self.client.close()
