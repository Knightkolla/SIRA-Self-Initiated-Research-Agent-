"""
GROBID client for scientific PDF processing
GROBID extracts structured content from academic papers including:
- Metadata (title, authors, affiliations)
- Full text with section structure
- References with parsed fields
- Figures and tables
"""
import httpx
from lxml import etree
import structlog
from typing import List, Optional, Dict
import re

from core.config import settings

logger = structlog.get_logger()

# TEI namespace
TEI_NS = {"tei": "http://www.tei-c.org/ns/1.0"}


class GrobidClient:
    """Client for GROBID scientific document analysis"""
    
    def __init__(self):
        self.base_url = settings.GROBID_URL
        self.timeout = settings.GROBID_TIMEOUT
    
    async def is_available(self) -> bool:
        """Check if GROBID service is available"""
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{self.base_url}/api/isalive",
                    timeout=5.0
                )
                return response.status_code == 200
        except Exception as e:
            logger.warning("GROBID not available", error=str(e))
            return False
    
    async def parse_pdf(self, pdf_data: bytes) -> dict:
        """
        Parse PDF using GROBID's processFulltextDocument endpoint
        
        Args:
            pdf_data: Raw PDF bytes
            
        Returns:
            Structured paper data extracted from TEI-XML
        """
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.base_url}/api/processFulltextDocument",
                    files={"input": ("paper.pdf", pdf_data, "application/pdf")},
                    data={
                        "consolidateHeader": "1",
                        "consolidateCitations": "1",
                        "includeRawCitations": "1",
                        "includeRawAffiliations": "1",
                    },
                    timeout=self.timeout,
                )
                
                if response.status_code != 200:
                    raise Exception(f"GROBID returned status {response.status_code}")
                
                tei_xml = response.text
                return self._parse_tei_xml(tei_xml)
                
        except httpx.TimeoutException:
            logger.error("GROBID request timed out")
            raise
        except Exception as e:
            logger.error("GROBID parsing failed", error=str(e))
            raise
    
    async def parse_header_only(self, pdf_data: bytes) -> dict:
        """Parse only the header (title, authors, abstract) - faster"""
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.base_url}/api/processHeaderDocument",
                    files={"input": ("paper.pdf", pdf_data, "application/pdf")},
                    data={"consolidateHeader": "1"},
                    timeout=30.0,
                )
                
                if response.status_code != 200:
                    raise Exception(f"GROBID returned status {response.status_code}")
                
                tei_xml = response.text
                return self._parse_header_xml(tei_xml)
                
        except Exception as e:
            logger.error("GROBID header parsing failed", error=str(e))
            raise
    
    def _parse_tei_xml(self, xml_string: str) -> dict:
        """Parse GROBID TEI-XML output to structured dict"""
        try:
            root = etree.fromstring(xml_string.encode("utf-8"))
            
            return {
                "title": self._extract_title(root),
                "abstract": self._extract_abstract(root),
                "authors": self._extract_authors(root),
                "sections": self._extract_sections(root),
                "references": self._extract_references(root),
                "figures": self._extract_figures(root),
                "keywords": self._extract_keywords(root),
                "raw_text": None,  # Not needed with GROBID
                "parser": "grobid",
            }
        except Exception as e:
            logger.error("Failed to parse TEI XML", error=str(e))
            raise
    
    def _parse_header_xml(self, xml_string: str) -> dict:
        """Parse header-only TEI-XML"""
        try:
            root = etree.fromstring(xml_string.encode("utf-8"))
            
            return {
                "title": self._extract_title(root),
                "abstract": self._extract_abstract(root),
                "authors": self._extract_authors(root),
                "keywords": self._extract_keywords(root),
                "parser": "grobid-header",
            }
        except Exception as e:
            logger.error("Failed to parse header XML", error=str(e))
            raise
    
    def _extract_title(self, root) -> Optional[str]:
        """Extract paper title"""
        title_elem = root.find(".//tei:titleStmt/tei:title[@type='main']", TEI_NS)
        if title_elem is None:
            title_elem = root.find(".//tei:titleStmt/tei:title", TEI_NS)
        
        return title_elem.text.strip() if title_elem is not None and title_elem.text else None
    
    def _extract_abstract(self, root) -> Optional[str]:
        """Extract abstract"""
        abstract_elem = root.find(".//tei:profileDesc/tei:abstract", TEI_NS)
        if abstract_elem is not None:
            # Get all text content
            text_parts = abstract_elem.itertext()
            abstract = " ".join(t.strip() for t in text_parts if t.strip())
            return abstract if abstract else None
        return None
    
    def _extract_authors(self, root) -> List[dict]:
        """Extract author information"""
        authors = []
        
        for author_elem in root.findall(".//tei:fileDesc//tei:author", TEI_NS):
            persname = author_elem.find("tei:persName", TEI_NS)
            if persname is None:
                continue
            
            # Extract name parts
            forename = persname.find("tei:forename", TEI_NS)
            surname = persname.find("tei:surname", TEI_NS)
            
            name_parts = []
            if forename is not None and forename.text:
                name_parts.append(forename.text.strip())
            if surname is not None and surname.text:
                name_parts.append(surname.text.strip())
            
            if not name_parts:
                continue
            
            name = " ".join(name_parts)
            
            # Extract affiliation
            affiliation = None
            affil_elem = author_elem.find("tei:affiliation", TEI_NS)
            if affil_elem is not None:
                org_elem = affil_elem.find("tei:orgName[@type='institution']", TEI_NS)
                if org_elem is not None and org_elem.text:
                    affiliation = org_elem.text.strip()
            
            # Extract email
            email = None
            email_elem = author_elem.find("tei:email", TEI_NS)
            if email_elem is not None and email_elem.text:
                email = email_elem.text.strip()
            
            authors.append({
                "name": name,
                "affiliation": affiliation,
                "email": email,
            })
        
        return authors
    
    def _extract_sections(self, root) -> List[dict]:
        """Extract document sections"""
        sections = []
        
        body = root.find(".//tei:text/tei:body", TEI_NS)
        if body is None:
            return sections
        
        for div in body.findall("tei:div", TEI_NS):
            head = div.find("tei:head", TEI_NS)
            title = head.text.strip() if head is not None and head.text else "Untitled Section"
            
            # Get section level from @n attribute or default to 1
            level = 1
            if head is not None:
                n_attr = head.get("n", "")
                level = n_attr.count(".") + 1 if n_attr else 1
            
            # Get all paragraph text
            paragraphs = []
            for p in div.findall("tei:p", TEI_NS):
                text_parts = p.itertext()
                para_text = " ".join(t.strip() for t in text_parts if t.strip())
                if para_text:
                    paragraphs.append(para_text)
            
            content = "\n\n".join(paragraphs)
            
            if content:
                sections.append({
                    "title": title,
                    "level": level,
                    "content": content[:5000],  # Limit content size
                })
        
        return sections
    
    def _extract_references(self, root) -> List[dict]:
        """Extract bibliography references"""
        references = []
        
        for i, bibl in enumerate(root.findall(".//tei:listBibl/tei:biblStruct", TEI_NS), 1):
            # Get title
            title_elem = bibl.find(".//tei:title[@level='a']", TEI_NS)
            if title_elem is None:
                title_elem = bibl.find(".//tei:title", TEI_NS)
            title = title_elem.text.strip() if title_elem is not None and title_elem.text else None
            
            # Get authors
            authors = []
            for author in bibl.findall(".//tei:author/tei:persName", TEI_NS):
                forename = author.find("tei:forename", TEI_NS)
                surname = author.find("tei:surname", TEI_NS)
                name_parts = []
                if forename is not None and forename.text:
                    name_parts.append(forename.text.strip())
                if surname is not None and surname.text:
                    name_parts.append(surname.text.strip())
                if name_parts:
                    authors.append(" ".join(name_parts))
            
            # Get year
            year = None
            date_elem = bibl.find(".//tei:date[@type='published']", TEI_NS)
            if date_elem is None:
                date_elem = bibl.find(".//tei:date", TEI_NS)
            if date_elem is not None:
                when = date_elem.get("when", "")
                year = when[:4] if when else date_elem.text
            
            # Get venue
            venue = None
            venue_elem = bibl.find(".//tei:title[@level='j']", TEI_NS)  # Journal
            if venue_elem is None:
                venue_elem = bibl.find(".//tei:title[@level='m']", TEI_NS)  # Book/Conference
            if venue_elem is not None and venue_elem.text:
                venue = venue_elem.text.strip()
            
            # Get DOI
            doi = None
            doi_elem = bibl.find(".//tei:idno[@type='DOI']", TEI_NS)
            if doi_elem is not None and doi_elem.text:
                doi = doi_elem.text.strip()
            
            # Get raw text
            raw_text = bibl.find("tei:note[@type='raw_reference']", TEI_NS)
            raw = raw_text.text.strip() if raw_text is not None and raw_text.text else ""
            
            references.append({
                "index": i,
                "title": title,
                "authors": authors,
                "year": year,
                "venue": venue,
                "doi": doi,
                "raw_text": raw[:500],
            })
        
        return references
    
    def _extract_figures(self, root) -> List[dict]:
        """Extract figure information"""
        figures = []
        
        for i, fig in enumerate(root.findall(".//tei:figure", TEI_NS), 1):
            # Skip tables
            if fig.get("type") == "table":
                continue
            
            label = fig.find("tei:label", TEI_NS)
            caption = fig.find("tei:figDesc", TEI_NS)
            
            figures.append({
                "index": i,
                "label": label.text.strip() if label is not None and label.text else None,
                "caption": caption.text.strip() if caption is not None and caption.text else None,
            })
        
        return figures
    
    def _extract_keywords(self, root) -> List[str]:
        """Extract keywords"""
        keywords = []
        
        for kw in root.findall(".//tei:keywords/tei:term", TEI_NS):
            if kw.text and kw.text.strip():
                keywords.append(kw.text.strip())
        
        return keywords


# Singleton instance
grobid_client = GrobidClient()
