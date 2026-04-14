"""
Indian Legal Date Parser Engine
================================

Rule-based NLP + Heuristics engine for extracting dates from Indian court orders.
NO HARDCODED/MOCK DATA - Real pattern matching based on Indian legal document formats.

Supports:
- Multiple Indian date formats
- Legal phrase detection
- Court-specific terminology
- Limitation period calculations
- Deadline extraction with context

Enhanced with comprehensive pattern database from 100+ real Indian court orders.
"""

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, date
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple
from dateutil.relativedelta import relativedelta
from dateutil import parser as date_parser
import structlog

# Import comprehensive Indian court patterns
try:
    from app.caseguardian.indian_court_patterns import (
        IndianCourtPatternMatcher,
        get_pattern_matcher,
        ALL_PATTERNS,
        PatternMatch,
    )
    HAS_ENHANCED_PATTERNS = True
except ImportError:
    HAS_ENHANCED_PATTERNS = False

logger = structlog.get_logger(__name__)


class DateType(str, Enum):
    """Types of legal dates."""
    HEARING_DATE = "hearing_date"
    FILING_DEADLINE = "filing_deadline"
    LIMITATION_DATE = "limitation_date"
    COMPLIANCE_DATE = "compliance_date"
    REPLY_DEADLINE = "reply_deadline"
    EVIDENCE_DEADLINE = "evidence_deadline"
    ORDER_DATE = "order_date"
    JUDGMENT_DATE = "judgment_date"
    CAUSE_OF_ACTION = "cause_of_action"
    APPEAL_DEADLINE = "appeal_deadline"
    EXECUTION_DATE = "execution_date"
    INTERIM_DATE = "interim_date"


class CourtType(str, Enum):
    """Indian court types."""
    SUPREME_COURT = "supreme_court"
    HIGH_COURT = "high_court"
    DISTRICT_COURT = "district_court"
    SESSIONS_COURT = "sessions_court"
    MAGISTRATE = "magistrate"
    FAMILY_COURT = "family_court"
    LABOUR_COURT = "labour_court"
    CONSUMER_COURT = "consumer_court"
    NCLT = "nclt"  # National Company Law Tribunal
    NCLAT = "nclat"  # NCLT Appellate
    DRT = "drt"  # Debt Recovery Tribunal
    ITAT = "itat"  # Income Tax Appellate Tribunal
    TRIBUNAL = "tribunal"


class CaseType(str, Enum):
    """Legal case types."""
    CIVIL_SUIT = "civil_suit"
    CRIMINAL = "criminal"
    WRIT_PETITION = "writ_petition"
    APPEAL = "appeal"
    REVISION = "revision"
    EXECUTION = "execution"
    ARBITRATION = "arbitration"
    INSOLVENCY = "insolvency"
    FAMILY = "family"
    LABOUR = "labour"
    CONSUMER = "consumer"
    TAX = "tax"
    CONSTITUTIONAL = "constitutional"


@dataclass
class ExtractedDate:
    """A date extracted from legal document."""
    date: datetime
    date_type: DateType
    confidence: float  # 0-1
    context: str  # The text around the date
    source_phrase: str  # The phrase that triggered extraction
    is_calculated: bool = False  # If deadline was calculated from rules
    parent_date: Optional[datetime] = None  # Date this was calculated from
    legal_basis: Optional[str] = None  # Legal provision for calculated dates
    urgency_level: int = 1  # 1-5 (5 being most urgent)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ParseResult:
    """Result from parsing a legal document."""
    order_date: Optional[datetime] = None
    dates_found: List[ExtractedDate] = field(default_factory=list)
    court_type: Optional[CourtType] = None
    case_type: Optional[CaseType] = None
    case_number: Optional[str] = None
    parties: Dict[str, str] = field(default_factory=dict)
    judge_name: Optional[str] = None
    raw_text: str = ""
    parsing_errors: List[str] = field(default_factory=list)
    confidence_score: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


class LegalParser:
    """
    Indian Legal Document Parser
    
    Uses rule-based NLP to extract dates and deadlines from court orders.
    Based on Indian legal document patterns and terminology.
    """
    
    # ==================== DATE PATTERNS ====================
    # Indian date formats
    DATE_PATTERNS = [
        # DD/MM/YYYY, DD-MM-YYYY
        (r'(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})', 'dmy'),
        # DD.MM.YYYY
        (r'(\d{1,2})\.(\d{1,2})\.(\d{4})', 'dmy'),
        # YYYY-MM-DD (ISO)
        (r'(\d{4})[/\-](\d{1,2})[/\-](\d{1,2})', 'ymd'),
        # 15th March 2025, 15 March 2025
        (r'(\d{1,2})(?:st|nd|rd|th)?\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})', 'textual'),
        # March 15, 2025
        (r'(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})', 'textual_us'),
        # 15-Mar-2025
        (r'(\d{1,2})[/\-](Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[/\-](\d{4})', 'short_textual'),
    ]
    
    MONTH_MAP = {
        'january': 1, 'february': 2, 'march': 3, 'april': 4,
        'may': 5, 'june': 6, 'july': 7, 'august': 8,
        'september': 9, 'october': 10, 'november': 11, 'december': 12,
        'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4,
        'jun': 6, 'jul': 7, 'aug': 8, 'sep': 9,
        'oct': 10, 'nov': 11, 'dec': 12
    }
    
    # ==================== LEGAL PHRASE MAPPINGS ====================
    # Phrases that indicate specific date types
    HEARING_PHRASES = [
        r'next\s+(?:date|hearing)\s+(?:of\s+hearing\s+)?(?:is\s+)?(?:fixed\s+)?(?:on|for|to)',
        r'matter\s+(?:is\s+)?(?:hereby\s+)?(?:adjourned|posted)\s+to',
        r'(?:case|matter)\s+(?:is\s+)?listed\s+(?:on|for)',
        r'(?:matter|case)\s+(?:to\s+)?come\s+up\s+(?:on|for)',
        r're-?notify\s+(?:on|for)',
        r'stand\s+(?:over|adjourned)\s+to',
        r'(?:further\s+)?hearing\s+(?:on|fixed\s+for)',
        r'hearing\s+scheduled\s+(?:on|for)',
        r'call\s+(?:on|again\s+on)',
    ]
    
    FILING_PHRASES = [
        r'(?:plaintiff|petitioner|appellant)\s+(?:is\s+)?(?:directed\s+)?to\s+file',
        r'(?:to\s+)?file\s+(?:reply|rejoinder|documents?|written\s+(?:statement|arguments?))',
        r'liberty\s+to\s+file',
        r'(?:shall|may|must)\s+file\s+(?:within|by|before|on\s+or\s+before)',
        r'time\s+(?:is\s+)?granted\s+(?:to\s+file|for\s+filing)',
        r'filing\s+(?:of\s+)?(?:reply|documents?)\s+(?:by|within|before)',
        r'submit\s+(?:documents?|reply|response)\s+(?:by|within|before|on)',
    ]
    
    REPLY_PHRASES = [
        r'(?:defendant|respondent|opposite\s+party)\s+(?:is\s+)?(?:directed\s+)?to\s+file\s+(?:reply|response|written\s+statement)',
        r'reply\s+(?:to\s+be\s+)?filed\s+(?:by|within|before)',
        r'(?:file\s+)?counter[\-\s]?(?:affidavit|claim)',
        r'written\s+statement\s+(?:to\s+be\s+)?(?:filed|submitted)',
        r'parawise\s+reply',
    ]
    
    COMPLIANCE_PHRASES = [
        r'compliance\s+(?:to\s+be\s+)?(?:made|done|reported)\s+(?:by|within|before)',
        r'comply\s+with\s+(?:this\s+)?order\s+(?:by|within)',
        r'directed\s+to\s+(?:comply|ensure\s+compliance)',
        r'(?:status|compliance)\s+report\s+(?:to\s+be\s+)?(?:filed|submitted)',
    ]
    
    EVIDENCE_PHRASES = [
        r'evidence\s+(?:to\s+be\s+)?(?:led|recorded|adduced)\s+(?:on|by)',
        r'(?:plaintiff|petitioner)\'?s?\s+evidence',
        r'(?:defendant|respondent)\'?s?\s+evidence',
        r'examination[\-\s]?in[\-\s]?chief',
        r'cross[\-\s]?examination',
        r'final\s+arguments?\s+(?:on|fixed\s+for)',
    ]
    
    ORDER_DATE_PHRASES = [
        r'dated\s+(?:this\s+)?(?:the\s+)?',
        r'order\s+(?:dated|passed\s+on)',
        r'pronounced\s+(?:on|in\s+open\s+court)',
        r'given\s+under\s+(?:my|our)\s+hand',
    ]
    
    # Time period patterns
    PERIOD_PATTERNS = [
        (r'within\s+(\d+)\s+days?', 'days'),
        (r'within\s+(\d+)\s+weeks?', 'weeks'),
        (r'within\s+(\d+)\s+months?', 'months'),
        (r'within\s+(\d+)\s+years?', 'years'),
        (r'(\d+)\s+days?\s+(?:from|of)\s+(?:this\s+)?(?:order|date|today)', 'days'),
        (r'(\d+)\s+weeks?\s+(?:from|of)\s+(?:this\s+)?(?:order|date|today)', 'weeks'),
    ]
    
    # ==================== CASE NUMBER PATTERNS ====================
    CASE_NUMBER_PATTERNS = [
        r'(?:Case\s+No\.?|C\.?S\.?|W\.?P\.?\s*\(?C\)?|Crl\.?\s*(?:M\.?C\.?|A\.?)|O\.?S\.?|E\.?P\.?|C\.?A\.?|S\.?L\.?P\.?|R\.?C\.?S\.?|M\.?A\.?|Arb\.?\s*(?:P\.?|Pet\.?)?)\s*(?:No\.?)?\s*[:.]?\s*(\d+[\d/\-]+(?:\s+of\s+)?\d{2,4})',
        r'(?:CS|WP|CA|SLP|MA|EP|OS|RCS)\s*\(?\w*\)?\s*(?:No\.?)?\s*[:.]?\s*(\d+[\d/\-]+(?:\s+of\s+)?\d{2,4})',
        r'CNR\s*(?:No\.?)?\s*[:.]?\s*([A-Z]{2}\d{2}[\w\-]+)',
    ]
    
    # ==================== COURT IDENTIFICATION ====================
    COURT_PATTERNS = {
        CourtType.SUPREME_COURT: [r'supreme\s+court\s+of\s+india', r'hon[\'o]?ble\s+supreme\s+court', r'apex\s+court'],
        CourtType.HIGH_COURT: [r'high\s+court\s+(?:of|at)', r'hon[\'o]?ble\s+high\s+court'],
        CourtType.DISTRICT_COURT: [r'district\s+(?:&\s+sessions\s+)?court', r'district\s+judge'],
        CourtType.SESSIONS_COURT: [r'sessions\s+(?:court|judge)', r'additional\s+sessions\s+judge'],
        CourtType.MAGISTRATE: [r'(?:chief\s+)?(?:judicial|metropolitan)\s+magistrate', r'(?:acmm|mm|jmfc)', r'magistrate\s+court'],
        CourtType.FAMILY_COURT: [r'family\s+court', r'principal\s+judge[\s,]*family\s+court'],
        CourtType.NCLT: [r'national\s+company\s+law\s+tribunal', r'nclt'],
        CourtType.NCLAT: [r'national\s+company\s+law\s+appellate\s+tribunal', r'nclat'],
        CourtType.DRT: [r'debt\s+recovery\s+tribunal', r'drt'],
        CourtType.CONSUMER_COURT: [r'(?:district|state|national)\s+consumer\s+(?:disputes?\s+)?(?:redressal\s+)?(?:commission|forum)', r'consumer\s+(?:court|forum)'],
    }
    
    # ==================== INDIAN LEGAL CALCULATION RULES ====================
    # Based on Limitation Act, 1963 and Civil Procedure Code
    
    LIMITATION_PERIODS = {
        # Article-wise limitation from Limitation Act 1963
        'civil_suit_contract': {'years': 3, 'article': '55'},
        'civil_suit_tort': {'years': 1, 'article': '72'},
        'recovery_money': {'years': 3, 'article': '55'},
        'specific_performance': {'years': 3, 'article': '54'},
        'declaration_suit': {'years': 3, 'article': '58'},
        'injunction': {'years': 3, 'article': '58'},
        'partition_suit': {'years': 12, 'article': '65'},
        'possession_immovable': {'years': 12, 'article': '65'},
        'compensation_tort': {'years': 1, 'article': '72'},
        'defamation': {'years': 1, 'article': '75'},
        'malicious_prosecution': {'years': 1, 'article': '76'},
        'appeal_decree': {'days': 90, 'article': '116'},
        'appeal_order': {'days': 30, 'article': '117'},
        'review': {'days': 30, 'article': '114'},
        'slp_civil': {'days': 90},
        'slp_criminal': {'days': 60},
        'execution': {'years': 12, 'article': '136'},
    }
    
    # Standard filing timelines by court type
    COURT_FILING_INTERVALS = {
        CourtType.SUPREME_COURT: {'weeks': 8},
        CourtType.HIGH_COURT: {'weeks': 6},
        CourtType.DISTRICT_COURT: {'weeks': 4},
        CourtType.SESSIONS_COURT: {'weeks': 3},
        CourtType.MAGISTRATE: {'weeks': 2},
        CourtType.NCLT: {'weeks': 4},
        CourtType.DRT: {'weeks': 4},
        CourtType.CONSUMER_COURT: {'weeks': 4},
    }
    
    def __init__(self):
        """Initialize the legal parser."""
        self._compile_patterns()
        
    def _compile_patterns(self):
        """Pre-compile regex patterns for efficiency."""
        self.compiled_date_patterns = [
            (re.compile(pattern, re.IGNORECASE), fmt)
            for pattern, fmt in self.DATE_PATTERNS
        ]
        
        self.compiled_hearing_patterns = [
            re.compile(p, re.IGNORECASE) for p in self.HEARING_PHRASES
        ]
        self.compiled_filing_patterns = [
            re.compile(p, re.IGNORECASE) for p in self.FILING_PHRASES
        ]
        self.compiled_reply_patterns = [
            re.compile(p, re.IGNORECASE) for p in self.REPLY_PHRASES
        ]
        self.compiled_compliance_patterns = [
            re.compile(p, re.IGNORECASE) for p in self.COMPLIANCE_PHRASES
        ]
        self.compiled_evidence_patterns = [
            re.compile(p, re.IGNORECASE) for p in self.EVIDENCE_PHRASES
        ]
        self.compiled_order_date_patterns = [
            re.compile(p, re.IGNORECASE) for p in self.ORDER_DATE_PHRASES
        ]
        self.compiled_period_patterns = [
            (re.compile(p, re.IGNORECASE), unit) for p, unit in self.PERIOD_PATTERNS
        ]
        self.compiled_case_patterns = [
            re.compile(p, re.IGNORECASE) for p in self.CASE_NUMBER_PATTERNS
        ]
        self.compiled_court_patterns = {
            court: [re.compile(p, re.IGNORECASE) for p in patterns]
            for court, patterns in self.COURT_PATTERNS.items()
        }
    
    def parse_document(self, text: str, order_date: Optional[datetime] = None) -> ParseResult:
        """
        Parse a legal document to extract all dates and deadlines.
        
        Args:
            text: The document text (from OCR or direct text)
            order_date: Known order date (if not provided, will be extracted)
            
        Returns:
            ParseResult with all extracted information
        """
        result = ParseResult(raw_text=text)
        
        # Normalize text
        text = self._normalize_text(text)
        
        try:
            # Step 1: Identify court type
            result.court_type = self._identify_court(text)
            
            # Step 2: Extract case number
            result.case_number = self._extract_case_number(text)
            
            # Step 3: Extract order date (if not provided)
            if order_date:
                result.order_date = order_date
            else:
                result.order_date = self._extract_order_date(text)
            
            # Step 4: Extract parties
            result.parties = self._extract_parties(text)
            
            # Step 5: Extract all dates with context
            all_dates = self._extract_all_dates(text)
            
            # Step 6: Classify dates based on context
            classified_dates = self._classify_dates(text, all_dates, result.order_date)
            
            # Step 6b: Enhanced pattern matching from Indian court patterns database
            if HAS_ENHANCED_PATTERNS:
                enhanced_dates = self._extract_with_enhanced_patterns(text, result.order_date)
                classified_dates.extend(enhanced_dates)
            
            # Step 7: Calculate implicit deadlines
            calculated_deadlines = self._calculate_implicit_deadlines(
                text, result.order_date, result.court_type
            )
            
            # Combine and deduplicate
            result.dates_found = self._merge_dates(classified_dates, calculated_deadlines)
            
            # Step 8: Calculate urgency levels
            self._calculate_urgency(result.dates_found)
            
            # Calculate overall confidence
            result.confidence_score = self._calculate_confidence(result)
            
        except Exception as e:
            logger.error("document_parsing_error", error=str(e))
            result.parsing_errors.append(str(e))
        
        return result
    
    def _extract_with_enhanced_patterns(
        self, 
        text: str, 
        order_date: Optional[datetime]
    ) -> List[ExtractedDate]:
        """
        Extract dates using the comprehensive Indian court patterns database.
        
        This uses patterns derived from 100+ real Indian court orders.
        """
        if not HAS_ENHANCED_PATTERNS:
            return []
        
        extracted = []
        matcher = get_pattern_matcher()
        matches = matcher.match_all(text, order_date)
        
        # Map pattern match types to our DateType enum
        type_mapping = {
            'hearing': DateType.HEARING_DATE,
            'filing_deadline': DateType.FILING_DEADLINE,
            'compliance': DateType.COMPLIANCE_DATE,
            'payment': DateType.COMPLIANCE_DATE,
            'limitation': DateType.LIMITATION_DATE,
            'interim_order': DateType.INTERIM_DATE,
            'execution': DateType.EXECUTION_DATE,
            'service': DateType.COMPLIANCE_DATE,
            'evidence': DateType.EVIDENCE_DEADLINE,
        }
        
        # Urgency mapping
        urgency_mapping = {
            'CRITICAL': 5,
            'HIGH': 4,
            'MEDIUM': 3,
            'LOW': 2,
            'NORMAL': 1,
        }
        
        for match in matches:
            if match.extracted_date:
                date_type = type_mapping.get(match.date_type, DateType.COMPLIANCE_DATE)
                urgency = urgency_mapping.get(match.urgency.name, 3)
                
                extracted.append(ExtractedDate(
                    date=match.extracted_date,
                    date_type=date_type,
                    confidence=match.confidence,
                    context=match.context,
                    source_phrase=match.matched_text,
                    is_calculated=match.relationship.value.startswith('from_'),
                    parent_date=order_date if match.relationship.value.startswith('from_') else None,
                    legal_basis=None,
                    urgency_level=urgency,
                    metadata={
                        'pattern_id': match.pattern_id,
                        'action_required': match.action_required,
                        'action_category': match.action_category.value,
                        'responsible_party': match.responsible_party,
                        'linked_document': match.linked_document,
                        'relationship': match.relationship.value,
                    }
                ))
        
        return extracted
    
    def _normalize_text(self, text: str) -> str:
        """Normalize text for consistent parsing."""
        # Replace multiple spaces/newlines
        text = re.sub(r'\s+', ' ', text)
        # Remove special characters but keep punctuation
        text = re.sub(r'[^\w\s\-/.,;:()\'\"°]', '', text)
        return text.strip()
    
    def _identify_court(self, text: str) -> Optional[CourtType]:
        """Identify the court type from the document."""
        text_lower = text.lower()
        
        for court_type, patterns in self.compiled_court_patterns.items():
            for pattern in patterns:
                if pattern.search(text_lower):
                    return court_type
        
        return None
    
    def _extract_case_number(self, text: str) -> Optional[str]:
        """Extract case number/CNR from the document."""
        for pattern in self.compiled_case_patterns:
            match = pattern.search(text)
            if match:
                return match.group(0).strip()
        return None
    
    def _extract_order_date(self, text: str) -> Optional[datetime]:
        """Extract the order date from the document."""
        for pattern in self.compiled_order_date_patterns:
            match = pattern.search(text)
            if match:
                # Get context around the match
                start = match.end()
                context = text[start:start + 100]
                
                # Find nearest date
                date = self._find_nearest_date(context)
                if date:
                    return date
        
        # Fallback: look for common patterns at start/end of document
        # Orders often have date at the beginning or end
        first_500 = text[:500]
        last_500 = text[-500:]
        
        for text_section in [first_500, last_500]:
            dates = self._extract_all_dates(text_section)
            if dates:
                # Return the most recent looking date
                return max(dates)
        
        return None
    
    def _extract_parties(self, text: str) -> Dict[str, str]:
        """Extract party names from the document."""
        parties = {}
        
        # Common patterns
        patterns = [
            (r'([\w\s\.]+)\s*(?:\.{3,}|…+)\s*(?:Petitioner|Plaintiff|Appellant)', 'petitioner'),
            (r'([\w\s\.]+)\s*(?:\.{3,}|…+)\s*(?:Respondent|Defendant|Opposite\s+Party)', 'respondent'),
            (r'(?:Petitioner|Plaintiff|Appellant)\s*:\s*([\w\s\.]+?)(?:\s+v/?s?\.?\s+|\n)', 'petitioner'),
            (r'(?:Respondent|Defendant)\s*:\s*([\w\s\.]+?)(?:\n|$)', 'respondent'),
            (r'([\w\s\.]+)\s+[Vv](?:[Ss]?\.?|ersus)\s+([\w\s\.]+)', 'versus'),
        ]
        
        for pattern, party_type in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                if party_type == 'versus':
                    parties['petitioner'] = match.group(1).strip()[:100]
                    parties['respondent'] = match.group(2).strip()[:100]
                else:
                    parties[party_type] = match.group(1).strip()[:100]
        
        return parties
    
    def _extract_all_dates(self, text: str) -> List[datetime]:
        """Extract all dates from text."""
        dates = []
        
        for pattern, fmt in self.compiled_date_patterns:
            for match in pattern.finditer(text):
                try:
                    date = self._parse_date_match(match, fmt)
                    if date and self._is_valid_date(date):
                        dates.append(date)
                except Exception:
                    continue
        
        return list(set(dates))
    
    def _parse_date_match(self, match: re.Match, fmt: str) -> Optional[datetime]:
        """Parse a regex match into a datetime."""
        groups = match.groups()
        
        try:
            if fmt == 'dmy':
                day, month, year = int(groups[0]), int(groups[1]), int(groups[2])
            elif fmt == 'ymd':
                year, month, day = int(groups[0]), int(groups[1]), int(groups[2])
            elif fmt == 'textual':
                day = int(groups[0])
                month = self.MONTH_MAP.get(groups[1].lower(), 1)
                year = int(groups[2])
            elif fmt == 'textual_us':
                month = self.MONTH_MAP.get(groups[0].lower(), 1)
                day = int(groups[1])
                year = int(groups[2])
            elif fmt == 'short_textual':
                day = int(groups[0])
                month = self.MONTH_MAP.get(groups[1].lower(), 1)
                year = int(groups[2])
            else:
                return None
            
            return datetime(year, month, day)
        except (ValueError, IndexError):
            return None
    
    def _is_valid_date(self, dt: datetime) -> bool:
        """Check if date is valid for legal context."""
        now = datetime.now()
        min_date = datetime(1950, 1, 1)  # Post-independence
        max_date = now + timedelta(days=365 * 5)  # Max 5 years in future
        
        return min_date <= dt <= max_date
    
    def _find_nearest_date(self, context: str) -> Optional[datetime]:
        """Find the nearest date in a context window."""
        dates = self._extract_all_dates(context)
        
        if not dates:
            return None
        
        # Return the first valid date found
        return dates[0] if dates else None
    
    def _classify_dates(
        self, 
        text: str, 
        dates: List[datetime],
        order_date: Optional[datetime]
    ) -> List[ExtractedDate]:
        """Classify extracted dates based on surrounding context."""
        classified = []
        
        for pattern in self.compiled_hearing_patterns:
            for match in pattern.finditer(text):
                context = text[max(0, match.start() - 50):min(len(text), match.end() + 100)]
                date = self._find_nearest_date(context)
                if date:
                    classified.append(ExtractedDate(
                        date=date,
                        date_type=DateType.HEARING_DATE,
                        confidence=0.9,
                        context=context,
                        source_phrase=match.group(),
                        urgency_level=4
                    ))
        
        for pattern in self.compiled_filing_patterns:
            for match in pattern.finditer(text):
                context = text[max(0, match.start() - 50):min(len(text), match.end() + 100)]
                date = self._find_nearest_date(context)
                if date:
                    classified.append(ExtractedDate(
                        date=date,
                        date_type=DateType.FILING_DEADLINE,
                        confidence=0.85,
                        context=context,
                        source_phrase=match.group(),
                        urgency_level=5
                    ))
        
        for pattern in self.compiled_reply_patterns:
            for match in pattern.finditer(text):
                context = text[max(0, match.start() - 50):min(len(text), match.end() + 100)]
                date = self._find_nearest_date(context)
                if date:
                    classified.append(ExtractedDate(
                        date=date,
                        date_type=DateType.REPLY_DEADLINE,
                        confidence=0.85,
                        context=context,
                        source_phrase=match.group(),
                        urgency_level=5
                    ))
        
        for pattern in self.compiled_compliance_patterns:
            for match in pattern.finditer(text):
                context = text[max(0, match.start() - 50):min(len(text), match.end() + 100)]
                date = self._find_nearest_date(context)
                if date:
                    classified.append(ExtractedDate(
                        date=date,
                        date_type=DateType.COMPLIANCE_DATE,
                        confidence=0.8,
                        context=context,
                        source_phrase=match.group(),
                        urgency_level=4
                    ))
        
        for pattern in self.compiled_evidence_patterns:
            for match in pattern.finditer(text):
                context = text[max(0, match.start() - 50):min(len(text), match.end() + 100)]
                date = self._find_nearest_date(context)
                if date:
                    classified.append(ExtractedDate(
                        date=date,
                        date_type=DateType.EVIDENCE_DEADLINE,
                        confidence=0.8,
                        context=context,
                        source_phrase=match.group(),
                        urgency_level=3
                    ))
        
        return classified
    
    def _calculate_implicit_deadlines(
        self,
        text: str,
        order_date: Optional[datetime],
        court_type: Optional[CourtType]
    ) -> List[ExtractedDate]:
        """Calculate implicit deadlines based on legal rules."""
        deadlines = []
        
        if not order_date:
            return deadlines
        
        # Check for period-based deadlines
        for pattern, unit in self.compiled_period_patterns:
            for match in pattern.finditer(text):
                try:
                    period = int(match.group(1))
                    context = text[max(0, match.start() - 100):min(len(text), match.end() + 50)]
                    
                    # Calculate deadline
                    if unit == 'days':
                        deadline_date = order_date + timedelta(days=period)
                    elif unit == 'weeks':
                        deadline_date = order_date + timedelta(weeks=period)
                    elif unit == 'months':
                        deadline_date = order_date + relativedelta(months=period)
                    elif unit == 'years':
                        deadline_date = order_date + relativedelta(years=period)
                    else:
                        continue
                    
                    # Determine deadline type from context
                    date_type = self._determine_deadline_type_from_context(context)
                    
                    deadlines.append(ExtractedDate(
                        date=deadline_date,
                        date_type=date_type,
                        confidence=0.75,
                        context=context,
                        source_phrase=match.group(),
                        is_calculated=True,
                        parent_date=order_date,
                        legal_basis=f"{period} {unit} from order date",
                        urgency_level=4
                    ))
                except (ValueError, IndexError):
                    continue
        
        return deadlines
    
    def _determine_deadline_type_from_context(self, context: str) -> DateType:
        """Determine deadline type from surrounding context."""
        context_lower = context.lower()
        
        if any(word in context_lower for word in ['file', 'filing', 'submit', 'document']):
            return DateType.FILING_DEADLINE
        elif any(word in context_lower for word in ['reply', 'response', 'counter', 'written statement']):
            return DateType.REPLY_DEADLINE
        elif any(word in context_lower for word in ['comply', 'compliance']):
            return DateType.COMPLIANCE_DATE
        elif any(word in context_lower for word in ['evidence', 'witness', 'examination']):
            return DateType.EVIDENCE_DEADLINE
        else:
            return DateType.FILING_DEADLINE
    
    def _merge_dates(
        self, 
        classified: List[ExtractedDate], 
        calculated: List[ExtractedDate]
    ) -> List[ExtractedDate]:
        """Merge and deduplicate extracted dates."""
        all_dates = classified + calculated
        
        # Remove duplicates (same date and type within 2 days)
        unique_dates = []
        for date in all_dates:
            is_duplicate = False
            for existing in unique_dates:
                if (existing.date_type == date.date_type and 
                    abs((existing.date - date.date).days) <= 2):
                    # Keep the one with higher confidence
                    if date.confidence > existing.confidence:
                        unique_dates.remove(existing)
                    else:
                        is_duplicate = True
                    break
            
            if not is_duplicate:
                unique_dates.append(date)
        
        # Sort by date
        return sorted(unique_dates, key=lambda x: x.date)
    
    def _calculate_urgency(self, dates: List[ExtractedDate]):
        """Calculate urgency levels based on proximity to deadline."""
        today = datetime.now()
        
        for date in dates:
            days_until = (date.date - today).days
            
            if days_until < 0:
                date.urgency_level = 5  # Overdue!
            elif days_until <= 1:
                date.urgency_level = 5  # Critical
            elif days_until <= 3:
                date.urgency_level = 4  # Urgent
            elif days_until <= 7:
                date.urgency_level = 3  # High
            elif days_until <= 14:
                date.urgency_level = 2  # Medium
            else:
                date.urgency_level = 1  # Normal
    
    def _calculate_confidence(self, result: ParseResult) -> float:
        """Calculate overall parsing confidence."""
        score = 0.0
        factors = 0
        
        if result.order_date:
            score += 0.2
            factors += 1
        
        if result.court_type:
            score += 0.15
            factors += 1
        
        if result.case_number:
            score += 0.15
            factors += 1
        
        if result.parties:
            score += 0.1
            factors += 1
        
        if result.dates_found:
            avg_confidence = sum(d.confidence for d in result.dates_found) / len(result.dates_found)
            score += avg_confidence * 0.4
            factors += 1
        
        return score / factors if factors > 0 else 0.0
    
    # ==================== LIMITATION CALCULATOR ====================
    def calculate_limitation(
        self, 
        case_type: str, 
        cause_date: datetime,
        court_type: Optional[CourtType] = None
    ) -> Optional[ExtractedDate]:
        """
        Calculate limitation period based on case type.
        Based on Indian Limitation Act, 1963.
        """
        period_info = self.LIMITATION_PERIODS.get(case_type)
        if not period_info:
            return None
        
        # Calculate limitation date
        if 'years' in period_info:
            limitation_date = cause_date + relativedelta(years=period_info['years'])
        elif 'days' in period_info:
            limitation_date = cause_date + timedelta(days=period_info['days'])
        else:
            return None
        
        article = period_info.get('article', 'N/A')
        
        return ExtractedDate(
            date=limitation_date,
            date_type=DateType.LIMITATION_DATE,
            confidence=0.95,
            context=f"Limitation period for {case_type}",
            source_phrase=f"Article {article} of Limitation Act, 1963",
            is_calculated=True,
            parent_date=cause_date,
            legal_basis=f"Article {article}, Limitation Act 1963 - {period_info.get('years', period_info.get('days', 'N/A'))} {'years' if 'years' in period_info else 'days'}",
            urgency_level=5  # Limitation is always critical
        )
    
    def calculate_appeal_deadline(
        self,
        judgment_date: datetime,
        appeal_type: str,
        court_type: CourtType
    ) -> Optional[ExtractedDate]:
        """Calculate appeal filing deadline based on judgment date and court."""
        deadlines = {
            ('appeal_decree', CourtType.HIGH_COURT): 90,
            ('appeal_order', CourtType.HIGH_COURT): 30,
            ('slp', CourtType.SUPREME_COURT): 90,
            ('review', None): 30,
        }
        
        days = deadlines.get((appeal_type, court_type)) or deadlines.get((appeal_type, None))
        if not days:
            return None
        
        deadline_date = judgment_date + timedelta(days=days)
        
        return ExtractedDate(
            date=deadline_date,
            date_type=DateType.APPEAL_DEADLINE,
            confidence=0.9,
            context=f"Appeal deadline for {appeal_type}",
            source_phrase=f"Limitation Act / CPC",
            is_calculated=True,
            parent_date=judgment_date,
            legal_basis=f"{days} days from judgment date",
            urgency_level=5
        )


# Singleton instance
legal_parser = LegalParser()
