"""
Indian Legal Corpus - Data Ingestion Pipeline
==============================================

Production-grade pipeline for ingesting Indian legal data:
- Supreme Court & High Court judgments
- Bare Acts from India Code
- Tribunals data
- Citation extraction and linking
"""

import asyncio
import hashlib
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, AsyncIterator, Dict, List, Optional
from urllib.parse import urljoin

import httpx
import structlog
from bs4 import BeautifulSoup

from app.core.config import settings

logger = structlog.get_logger(__name__)


@dataclass
class RawJudgment:
    """Raw judgment data before processing."""
    citation: str
    case_title: str
    court: str
    judgment_date: datetime
    petitioner: str
    respondent: str
    bench: str
    full_text: str
    source: str
    source_url: str
    case_number: Optional[str] = None
    case_type: Optional[str] = None
    headnotes: Optional[str] = None
    pdf_url: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class RawAct:
    """Raw legislation data."""
    title: str
    short_title: str
    act_number: Optional[str]
    act_type: str
    jurisdiction: str
    enactment_date: Optional[datetime]
    preamble: Optional[str]
    full_text: str
    source_url: str
    sections: List[Dict[str, Any]]
    metadata: Optional[Dict[str, Any]] = None


class DataSource(ABC):
    """Base class for legal data sources."""
    
    def __init__(self):
        self.http_client = httpx.AsyncClient(
            timeout=30.0,
            limits=httpx.Limits(max_keepalive_connections=5, max_connections=10),
            headers={"User-Agent": "LawGent-Corpus-Bot/1.0"}
        )
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.http_client.aclose()
    
    @abstractmethod
    async def fetch_judgments(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        court: Optional[str] = None,
        limit: int = 100
    ) -> AsyncIterator[RawJudgment]:
        """Fetch judgments from source."""
        pass
    
    @abstractmethod
    async def fetch_acts(
        self,
        jurisdiction: str = "central"
    ) -> AsyncIterator[RawAct]:
        """Fetch legislation from source."""
        pass


class IndianKanoonSource(DataSource):
    """
    Indian Kanoon data source.
    
    Note: For production, you should use their official API
    with proper licensing. This is a reference implementation.
    """
    
    BASE_URL = "https://indiankanoon.org"
    
    async def search(
        self,
        query: str,
        page: int = 0,
        court_filter: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Search Indian Kanoon.
        
        Args:
            query: Search query
            page: Page number (0-indexed)
            court_filter: Court to filter by
            
        Returns:
            Search results
        """
        params = {
            "formInput": query,
            "pagenum": page
        }
        
        if court_filter:
            params["fromcourt"] = court_filter
        
        try:
            response = await self.http_client.get(
                f"{self.BASE_URL}/search/",
                params=params
            )
            response.raise_for_status()
            
            # Parse results
            soup = BeautifulSoup(response.text, 'html.parser')
            results = []
            
            for result in soup.select('.result'):
                title_elem = result.select_one('.result_title a')
                if title_elem:
                    results.append({
                        'title': title_elem.text.strip(),
                        'url': urljoin(self.BASE_URL, title_elem['href']),
                        'snippet': result.select_one('.result_text').text.strip() if result.select_one('.result_text') else None
                    })
            
            return {
                'results': results,
                'page': page,
                'total_pages': self._extract_total_pages(soup)
            }
            
        except Exception as e:
            logger.error("indian_kanoon_search_error", error=str(e), query=query)
            return {'results': [], 'page': page, 'total_pages': 0}
    
    def _extract_total_pages(self, soup: BeautifulSoup) -> int:
        """Extract total pages from pagination."""
        pagination = soup.select('.pagination a')
        if pagination:
            try:
                return int(pagination[-1].text)
            except (ValueError, IndexError):
                return 1
        return 1
    
    async def fetch_judgments(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        court: Optional[str] = None,
        limit: int = 100
    ) -> AsyncIterator[RawJudgment]:
        """Fetch judgments from Indian Kanoon."""
        # Build query
        query_parts = []
        
        if court:
            query_parts.append(f"doctypes: {court}")
        
        if start_date:
            query_parts.append(f"fromdate: {start_date.strftime('%d-%m-%Y')}")
        
        if end_date:
            query_parts.append(f"todate: {end_date.strftime('%d-%m-%Y')}")
        
        query = " ".join(query_parts) if query_parts else "*"
        
        fetched = 0
        page = 0
        
        while fetched < limit:
            results = await self.search(query, page=page, court_filter=court)
            
            if not results['results']:
                break
            
            for result in results['results']:
                if fetched >= limit:
                    break
                
                try:
                    judgment = await self._fetch_judgment_detail(result['url'])
                    if judgment:
                        yield judgment
                        fetched += 1
                except Exception as e:
                    logger.warning("judgment_fetch_error", url=result['url'], error=str(e))
                
                # Rate limiting
                await asyncio.sleep(0.5)
            
            page += 1
            if page >= results['total_pages']:
                break
    
    async def _fetch_judgment_detail(self, url: str) -> Optional[RawJudgment]:
        """Fetch full judgment details."""
        try:
            response = await self.http_client.get(url)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Extract judgment text
            judgment_div = soup.select_one('#judgments')
            if not judgment_div:
                return None
            
            full_text = judgment_div.get_text(separator='\n', strip=True)
            
            # Extract metadata
            title = soup.select_one('h2.doc_title')
            title_text = title.text.strip() if title else "Unknown"
            
            # Parse citation and parties from title
            citation, petitioner, respondent = self._parse_title(title_text)
            
            # Extract court and date
            doc_info = soup.select_one('.doc_info')
            court, judgment_date, bench = self._parse_doc_info(doc_info)
            
            return RawJudgment(
                citation=citation,
                case_title=title_text,
                court=court,
                judgment_date=judgment_date,
                petitioner=petitioner,
                respondent=respondent,
                bench=bench,
                full_text=full_text,
                source="indian_kanoon",
                source_url=url
            )
            
        except Exception as e:
            logger.error("judgment_detail_error", url=url, error=str(e))
            return None
    
    def _parse_title(self, title: str) -> tuple[str, str, str]:
        """Parse case title into components."""
        # Pattern: "Petitioner vs Respondent on Date"
        vs_pattern = r'(.+?)\s+(?:vs?\.?|versus)\s+(.+?)(?:\s+on\s+|\s*$)'
        match = re.search(vs_pattern, title, re.IGNORECASE)
        
        if match:
            petitioner = match.group(1).strip()
            respondent = match.group(2).strip()
        else:
            petitioner = title
            respondent = "Unknown"
        
        # Generate citation from title
        citation = self._generate_citation(title)
        
        return citation, petitioner, respondent
    
    def _generate_citation(self, title: str) -> str:
        """Generate a unique citation identifier."""
        # Hash the title for uniqueness
        hash_val = hashlib.md5(title.encode()).hexdigest()[:8]
        return f"IK-{hash_val}"
    
    def _parse_doc_info(self, doc_info) -> tuple[str, datetime, str]:
        """Parse document info section."""
        court = "Unknown"
        judgment_date = datetime.now()
        bench = ""
        
        if doc_info:
            text = doc_info.get_text()
            
            # Extract court
            court_patterns = [
                r'Supreme Court of India',
                r'High Court of (\w+)',
                r'(\w+) High Court',
            ]
            
            for pattern in court_patterns:
                match = re.search(pattern, text, re.IGNORECASE)
                if match:
                    court = match.group(0)
                    break
            
            # Extract date
            date_pattern = r'(\d{1,2})[/-](\d{1,2})[/-](\d{4})'
            date_match = re.search(date_pattern, text)
            if date_match:
                try:
                    judgment_date = datetime(
                        int(date_match.group(3)),
                        int(date_match.group(2)),
                        int(date_match.group(1))
                    )
                except ValueError:
                    pass
            
            # Extract bench
            bench_pattern = r'Bench:\s*(.+?)(?:\n|$)'
            bench_match = re.search(bench_pattern, text)
            if bench_match:
                bench = bench_match.group(1).strip()
        
        return court, judgment_date, bench
    
    async def fetch_acts(
        self,
        jurisdiction: str = "central"
    ) -> AsyncIterator[RawAct]:
        """Fetch acts - stub for Indian Kanoon."""
        # Indian Kanoon is primarily for case law
        # Use India Code for legislation
        return
        yield  # Make this a generator


class IndiaCodeSource(DataSource):
    """
    India Code (indiacode.nic.in) data source.
    
    Official source for Central Acts.
    """
    
    BASE_URL = "https://www.indiacode.nic.in"
    
    async def fetch_act_list(self) -> List[Dict[str, str]]:
        """Fetch list of all central acts."""
        try:
            response = await self.http_client.get(
                f"{self.BASE_URL}/handle/123456789/1362",
                follow_redirects=True
            )
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            acts = []
            
            # Parse act listings
            for link in soup.select('a[href*="/handle/"]'):
                title = link.text.strip()
                if title and 'Act' in title:
                    acts.append({
                        'title': title,
                        'url': urljoin(self.BASE_URL, link['href'])
                    })
            
            return acts
            
        except Exception as e:
            logger.error("india_code_list_error", error=str(e))
            return []
    
    async def fetch_judgments(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        court: Optional[str] = None,
        limit: int = 100
    ) -> AsyncIterator[RawJudgment]:
        """India Code doesn't have judgments."""
        return
        yield
    
    async def fetch_acts(
        self,
        jurisdiction: str = "central"
    ) -> AsyncIterator[RawAct]:
        """Fetch acts from India Code."""
        acts_list = await self.fetch_act_list()
        
        for act_info in acts_list[:50]:  # Limit for testing
            try:
                act = await self._fetch_act_detail(act_info['url'])
                if act:
                    yield act
            except Exception as e:
                logger.warning("act_fetch_error", url=act_info['url'], error=str(e))
            
            await asyncio.sleep(0.5)  # Rate limiting
    
    async def _fetch_act_detail(self, url: str) -> Optional[RawAct]:
        """Fetch detailed act information."""
        try:
            response = await self.http_client.get(url, follow_redirects=True)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Extract title
            title_elem = soup.select_one('h2, .item-page-field-wrapper h2')
            title = title_elem.text.strip() if title_elem else "Unknown Act"
            
            # Extract content
            content = soup.select_one('.item-page-field-wrapper')
            full_text = content.get_text(separator='\n') if content else ""
            
            # Extract sections (simplified)
            sections = self._extract_sections(full_text)
            
            # Parse act number and date
            act_number = self._extract_act_number(title)
            enactment_date = self._extract_date(full_text)
            
            return RawAct(
                title=title,
                short_title=title.split(',')[0] if ',' in title else title,
                act_number=act_number,
                act_type="central_act",
                jurisdiction="central",
                enactment_date=enactment_date,
                preamble=None,
                full_text=full_text,
                source_url=url,
                sections=sections
            )
            
        except Exception as e:
            logger.error("act_detail_error", url=url, error=str(e))
            return None
    
    def _extract_act_number(self, title: str) -> Optional[str]:
        """Extract act number from title."""
        pattern = r'Act\s+(?:No\.?\s*)?(\d+)\s+of\s+(\d{4})'
        match = re.search(pattern, title, re.IGNORECASE)
        if match:
            return f"Act No. {match.group(1)} of {match.group(2)}"
        return None
    
    def _extract_date(self, text: str) -> Optional[datetime]:
        """Extract enactment date from text."""
        patterns = [
            r'enacted\s+on\s+(\d{1,2})\s+(\w+)\s+(\d{4})',
            r'(\d{1,2})[/-](\d{1,2})[/-](\d{4})',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                try:
                    # Handle different formats
                    if len(match.groups()) == 3:
                        day = int(match.group(1))
                        month_str = match.group(2)
                        year = int(match.group(3))
                        
                        # Convert month name to number if needed
                        if month_str.isdigit():
                            month = int(month_str)
                        else:
                            months = {
                                'january': 1, 'february': 2, 'march': 3,
                                'april': 4, 'may': 5, 'june': 6,
                                'july': 7, 'august': 8, 'september': 9,
                                'october': 10, 'november': 11, 'december': 12
                            }
                            month = months.get(month_str.lower(), 1)
                        
                        return datetime(year, month, day)
                except (ValueError, KeyError):
                    continue
        
        return None
    
    def _extract_sections(self, text: str) -> List[Dict[str, Any]]:
        """Extract sections from act text."""
        sections = []
        
        # Pattern for section headers
        section_pattern = r'(?:Section|S\.)\s*(\d+[A-Z]?)\.?\s*[-–]?\s*([^\n]+)'
        
        for match in re.finditer(section_pattern, text, re.IGNORECASE):
            section_num = match.group(1)
            section_title = match.group(2).strip()
            
            # Find section text (simplified - between this and next section)
            start_pos = match.end()
            next_match = re.search(section_pattern, text[start_pos:], re.IGNORECASE)
            
            if next_match:
                section_text = text[start_pos:start_pos + next_match.start()].strip()
            else:
                section_text = text[start_pos:start_pos + 2000].strip()
            
            sections.append({
                'section_number': section_num,
                'title': section_title,
                'text': section_text
            })
        
        return sections


class ManupatraSource(DataSource):
    """
    Manupatra API integration.
    
    Requires licensed API access for production.
    """
    
    def __init__(self):
        super().__init__()
        self.api_key = settings.MANUPATRA_API_KEY.get_secret_value() if settings.MANUPATRA_API_KEY else None
        self.api_url = settings.MANUPATRA_API_URL
    
    async def search(
        self,
        query: str,
        doc_type: str = "cases",
        filters: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Search Manupatra database.
        
        Requires valid API key.
        """
        if not self.api_key:
            logger.warning("manupatra_api_key_missing")
            return {'results': [], 'total': 0}
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "query": query,
            "docType": doc_type,
            "filters": filters or {}
        }
        
        try:
            response = await self.http_client.post(
                f"{self.api_url}/search",
                json=payload,
                headers=headers
            )
            response.raise_for_status()
            return response.json()
            
        except Exception as e:
            logger.error("manupatra_search_error", error=str(e))
            return {'results': [], 'total': 0}
    
    async def fetch_judgments(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        court: Optional[str] = None,
        limit: int = 100
    ) -> AsyncIterator[RawJudgment]:
        """Fetch judgments from Manupatra."""
        if not self.api_key:
            return
        
        # Implementation depends on Manupatra API specifics
        # This is a placeholder structure
        return
        yield
    
    async def fetch_acts(
        self,
        jurisdiction: str = "central"
    ) -> AsyncIterator[RawAct]:
        """Fetch acts from Manupatra."""
        if not self.api_key:
            return
        
        return
        yield


# ==================== Citation Extractor ====================
class CitationExtractor:
    """
    Extract legal citations from text.
    
    Supports Indian citation formats:
    - AIR 2020 SC 123
    - (2020) 5 SCC 456
    - 2020 SCC OnLine SC 789
    """
    
    PATTERNS = [
        # AIR citations
        r'AIR\s+(\d{4})\s+(\w+)\s+(\d+)',
        
        # SCC citations
        r'\((\d{4})\)\s+(\d+)\s+SCC\s+(\d+)',
        
        # SCC Online
        r'(\d{4})\s+SCC\s+OnLine\s+(\w+)\s+(\d+)',
        
        # SCR citations
        r'\((\d{4})\)\s+(\d+)\s+SCR\s+(\d+)',
        
        # Manu citations
        r'MANU/(\w+)/(\d+)/(\d{4})',
        
        # Generic court citations
        r'(\d{4})\s+(\w+)\s+(\d+)',
    ]
    
    @classmethod
    def extract_citations(cls, text: str) -> List[str]:
        """
        Extract all citations from text.
        
        Args:
            text: Text to search for citations
            
        Returns:
            List of citation strings
        """
        citations = []
        
        for pattern in cls.PATTERNS:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                if isinstance(match, tuple):
                    citation = " ".join(str(m) for m in match)
                else:
                    citation = match
                
                citations.append(citation.upper())
        
        # Deduplicate
        return list(set(citations))
    
    @classmethod
    def normalize_citation(cls, citation: str) -> str:
        """Normalize citation to standard format."""
        # Remove extra whitespace
        citation = " ".join(citation.split())
        return citation.upper()
    
    @classmethod
    def identify_court(cls, citation: str) -> Optional[str]:
        """Identify court from citation."""
        citation = citation.upper()
        
        court_indicators = {
            'SC': 'supreme_court',
            'DEL': 'delhi_high_court',
            'BOM': 'bombay_high_court',
            'CAL': 'calcutta_high_court',
            'MAD': 'madras_high_court',
            'KAR': 'karnataka_high_court',
            'KER': 'kerala_high_court',
            'AP': 'andhra_pradesh_high_court',
            'ALL': 'allahabad_high_court',
            'RAJ': 'rajasthan_high_court',
            'P&H': 'punjab_haryana_high_court',
            'GUJ': 'gujarat_high_court',
        }
        
        for indicator, court in court_indicators.items():
            if indicator in citation:
                return court
        
        return None
