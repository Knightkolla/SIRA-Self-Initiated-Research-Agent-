"""
PDF Parser using PyPDF2 as fallback when GROBID is unavailable
"""
import PyPDF2
from io import BytesIO
import re
import structlog
from typing import List, Optional, Tuple

logger = structlog.get_logger()


class PDFParser:
    """Simple PDF text extraction using PyPDF2"""
    
    def parse(self, pdf_data: bytes) -> dict:
        """
        Extract text and basic structure from PDF
        
        Args:
            pdf_data: Raw PDF bytes
            
        Returns:
            Dict with extracted content
        """
        try:
            reader = PyPDF2.PdfReader(BytesIO(pdf_data))
            
            # Extract text from all pages
            pages_text = []
            for page_num, page in enumerate(reader.pages):
                text = page.extract_text() or ""
                pages_text.append(text)
            
            full_text = "\n\n".join(pages_text)
            
            # Try to extract structure
            title = self._extract_title(pages_text[0] if pages_text else "")
            abstract = self._extract_abstract(full_text)
            sections = self._extract_sections(full_text)
            references = self._extract_references(full_text)
            
            return {
                "title": title,
                "abstract": abstract,
                "authors": [],  # Hard to extract reliably without GROBID
                "sections": sections,
                "references": references,
                "figures": [],
                "keywords": [],
                "raw_text": full_text,
                "page_count": len(reader.pages),
                "parser": "pypdf2",
            }
            
        except Exception as e:
            logger.error("Failed to parse PDF", error=str(e))
            raise
    
    def _extract_title(self, first_page: str) -> Optional[str]:
        """Extract title from first page (usually first non-empty line)"""
        lines = [l.strip() for l in first_page.split("\n") if l.strip()]
        
        # Title is usually one of the first lines, typically longer than 10 chars
        for line in lines[:10]:
            # Skip very short lines or lines that look like headers/logos
            if len(line) > 10 and not line.isupper() and not line.isdigit():
                return line
        
        return lines[0] if lines else None
    
    def _extract_abstract(self, text: str) -> Optional[str]:
        """Extract abstract section"""
        # Common patterns for abstract
        patterns = [
            r"(?i)abstract[:\s]*\n(.+?)(?=\n\s*(?:introduction|1\.|keywords|i\.))",
            r"(?i)abstract[:\s]*(.+?)(?=\n\n)",
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.DOTALL)
            if match:
                abstract = match.group(1).strip()
                # Clean up and limit length
                abstract = re.sub(r"\s+", " ", abstract)
                if len(abstract) > 100:  # Minimum reasonable abstract length
                    return abstract[:2000]  # Cap at 2000 chars
        
        return None
    
    def _extract_sections(self, text: str) -> List[dict]:
        """Extract section headings and content"""
        sections = []
        
        # Common section heading patterns
        # Pattern: number followed by title (e.g., "1. Introduction" or "1 Introduction")
        pattern = r"(?m)^(\d+\.?\s+[A-Z][A-Za-z\s]+)$"
        
        matches = list(re.finditer(pattern, text))
        
        for i, match in enumerate(matches):
            title = match.group(1).strip()
            start = match.end()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            
            content = text[start:end].strip()
            # Limit content length
            content = content[:5000] if len(content) > 5000 else content
            
            sections.append({
                "title": title,
                "level": 1,
                "content": content,
            })
        
        return sections[:20]  # Limit to 20 sections
    
    def _extract_references(self, text: str) -> List[dict]:
        """Extract references section"""
        references = []
        
        # Find references section
        ref_pattern = r"(?i)(?:references|bibliography)\s*\n(.+?)(?=\n*$|appendix)"
        match = re.search(ref_pattern, text, re.DOTALL)
        
        if match:
            ref_text = match.group(1)
            
            # Split by common reference patterns
            # Pattern: [1], [2] or 1., 2. at start of line
            ref_entries = re.split(r"(?m)^\s*(?:\[\d+\]|\d+\.)\s*", ref_text)
            
            for i, entry in enumerate(ref_entries[1:], 1):  # Skip first empty
                entry = entry.strip()
                if entry and len(entry) > 20:
                    references.append({
                        "index": i,
                        "title": None,  # Hard to parse without NLP
                        "authors": [],
                        "year": self._extract_year(entry),
                        "venue": None,
                        "doi": self._extract_doi(entry),
                        "raw_text": entry[:500],
                    })
        
        return references[:100]  # Limit to 100 references
    
    def _extract_year(self, text: str) -> Optional[str]:
        """Extract year from reference text"""
        match = re.search(r"(?:19|20)\d{2}", text)
        return match.group(0) if match else None
    
    def _extract_doi(self, text: str) -> Optional[str]:
        """Extract DOI from reference text"""
        match = re.search(r"10\.\d{4,}/[^\s]+", text)
        return match.group(0) if match else None


# Singleton instance
pdf_parser = PDFParser()
