"""
Document Analyzer - AI-Powered Court Order Processing
=====================================================

Analyzes uploaded court orders/legal notices using:
1. OCR for images/scanned PDFs
2. Text extraction for digital PDFs
3. Ollama Llama 3.1 for intelligent date extraction
4. LegalParser for rule-based validation

NO MOCK DATA - Real AI processing of legal documents.
"""

import io
import re
import json
import asyncio
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
import structlog

# PDF Processing
import fitz  # PyMuPDF
from PIL import Image

# OCR
try:
    import pytesseract
    # Check if tesseract binary is actually available
    try:
        pytesseract.get_tesseract_version()
        HAS_OCR = True
    except:
        HAS_OCR = False
except ImportError:
    HAS_OCR = False

# Vision AI for images when OCR unavailable
HAS_VISION = True  # Will check at runtime for llava model

# AI
import httpx

from app.caseguardian.legal_parser import LegalParser, ParseResult, ExtractedDate, DateType
from app.core.config import settings

logger = structlog.get_logger(__name__)


@dataclass
class AnalysisResult:
    """Complete analysis result from a document."""
    success: bool
    document_type: str  # court_order, notice, summons, judgment, etc.
    case_number: Optional[str]
    case_title: Optional[str]
    court_name: Optional[str]
    order_date: Optional[datetime]
    
    # Extracted dates with context
    deadlines: List[Dict[str, Any]]
    hearings: List[Dict[str, Any]]
    
    # Raw parsing info
    extracted_text: str
    confidence_score: float
    parsing_method: str  # ocr, text_extraction, hybrid
    
    # Errors/warnings
    warnings: List[str]
    errors: List[str]


class DocumentAnalyzer:
    """
    Enterprise Document Analyzer
    
    Processes legal documents to extract:
    - All dates (hearings, deadlines, limitation periods)
    - Case information (number, parties, court)
    - Required actions and linked documents
    """
    
    OLLAMA_URL = "http://localhost:11434"
    MODEL = "llama3.1"
    
    # Document type detection
    DOC_TYPE_PATTERNS = {
        'court_order': [
            r'(?:court\s+)?order', r'directed', r'hereby\s+ordered',
            r'it\s+is\s+ordered', r'in\s+the\s+matter\s+of'
        ],
        'judgment': [
            r'judgment', r'decree', r'pronounced', r'disposed\s+of',
            r'allowed', r'dismissed'
        ],
        'notice': [
            r'notice', r'summons', r'show\s+cause', r'legal\s+notice',
            r'demand\s+notice'
        ],
        'petition': [
            r'petition', r'writ\s+petition', r'application', r'prayer'
        ],
        'interim_order': [
            r'interim\s+order', r'stay', r'ad[\-\s]?interim',
            r'status\s+quo', r'injunction'
        ],
    }
    
    # AI Extraction prompt
    EXTRACTION_PROMPT = """You are a legal document analyzer for Indian courts. Extract ALL dates and deadlines from this document.

DOCUMENT TEXT:
{document_text}

INSTRUCTIONS:
1. Find ALL dates mentioned (hearings, filing deadlines, limitation periods, compliance dates)
2. For each date, identify:
   - The exact date (in YYYY-MM-DD format)
   - The type: hearing_date, filing_deadline, reply_deadline, compliance_date, limitation_date
   - What action is required
   - Who is responsible (petitioner, respondent, court, etc.)
   - Any linked document requirement

3. Extract case information:
   - Case number/CNR number
   - Court name
   - Parties (petitioner vs respondent)
   - Order date

RESPOND IN VALID JSON ONLY (no markdown, no explanation):
{{
    "case_number": "string or null",
    "case_title": "Petitioner vs Respondent or null",
    "court_name": "string or null",
    "order_date": "YYYY-MM-DD or null",
    "deadlines": [
        {{
            "date": "YYYY-MM-DD",
            "type": "hearing_date|filing_deadline|reply_deadline|compliance_date|limitation_date",
            "description": "what needs to be done",
            "responsible_party": "petitioner|respondent|court|both",
            "linked_document": "document type needed or null",
            "urgency": 1-5 (5 is most urgent)
        }}
    ],
    "warnings": ["any concerns about document interpretation"]
}}"""
    
    def __init__(self):
        self.legal_parser = LegalParser()
        self.http_client = None
        
    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self.http_client is None:
            self.http_client = httpx.AsyncClient(timeout=120.0)
        return self.http_client
    
    async def close(self):
        """Close HTTP client."""
        if self.http_client:
            await self.http_client.aclose()
            self.http_client = None
    
    async def analyze_document(
        self,
        file_content: bytes,
        filename: str,
        mime_type: str
    ) -> AnalysisResult:
        """
        Analyze a legal document.
        
        Args:
            file_content: Raw file bytes
            filename: Original filename
            mime_type: MIME type of file
            
        Returns:
            AnalysisResult with all extracted information
        """
        errors = []
        warnings = []
        
        logger.info(
            "document_analysis_started",
            filename=filename,
            mime_type=mime_type,
            size=len(file_content)
        )
        
        # Step 1: Extract text from document
        extracted_text, parsing_method = await self._extract_text(
            file_content, filename, mime_type
        )
        
        if not extracted_text or len(extracted_text) < 50:
            return AnalysisResult(
                success=False,
                document_type="unknown",
                case_number=None,
                case_title=None,
                court_name=None,
                order_date=None,
                deadlines=[],
                hearings=[],
                extracted_text=extracted_text or "",
                confidence_score=0.0,
                parsing_method=parsing_method,
                warnings=warnings,
                errors=["Could not extract sufficient text from document"]
            )
        
        # Step 2: Detect document type
        doc_type = self._detect_document_type(extracted_text)
        
        # Step 3: Rule-based parsing with LegalParser
        rule_result = self.legal_parser.parse_document(extracted_text)
        
        # Step 4: AI-enhanced extraction with Ollama
        ai_result = await self._ai_extract(extracted_text)
        
        # Step 5: Merge and validate results
        final_result = self._merge_results(
            rule_result, ai_result, doc_type, extracted_text, parsing_method
        )
        
        logger.info(
            "document_analysis_completed",
            filename=filename,
            deadlines_found=len(final_result.deadlines),
            hearings_found=len(final_result.hearings),
            confidence=final_result.confidence_score
        )
        
        return final_result
    
    async def _extract_text(
        self,
        content: bytes,
        filename: str,
        mime_type: str
    ) -> Tuple[str, str]:
        """Extract text from document."""
        
        # Handle PDF
        if mime_type == "application/pdf" or filename.lower().endswith(".pdf"):
            return await self._extract_from_pdf(content)
        
        # Handle images
        if mime_type.startswith("image/") or any(
            filename.lower().endswith(ext) 
            for ext in [".jpg", ".jpeg", ".png", ".tiff", ".bmp"]
        ):
            return await self._extract_from_image(content)
        
        # Try as plain text
        try:
            return content.decode("utf-8"), "text"
        except:
            return "", "failed"
    
    async def _extract_from_pdf(self, content: bytes) -> Tuple[str, str]:
        """Extract text from PDF, using OCR if needed."""
        try:
            doc = fitz.open(stream=content, filetype="pdf")
            text_parts = []
            has_text = False
            
            for page in doc:
                # Try text extraction first
                text = page.get_text()
                if text.strip():
                    text_parts.append(text)
                    has_text = True
                elif HAS_OCR:
                    # Scanned page - use OCR
                    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
                    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                    ocr_text = pytesseract.image_to_string(img, lang="eng")
                    if ocr_text.strip():
                        text_parts.append(ocr_text)
            
            doc.close()
            
            full_text = "\n\n".join(text_parts)
            method = "text_extraction" if has_text else "ocr"
            
            return full_text, method
            
        except Exception as e:
            logger.error("pdf_extraction_failed", error=str(e))
            return "", "failed"
    
    async def _extract_from_image(self, content: bytes) -> Tuple[str, str]:
        """Extract text from image using OCR or Vision AI."""
        # Try Tesseract OCR first
        if HAS_OCR:
            try:
                img = Image.open(io.BytesIO(content))
                text = pytesseract.image_to_string(img, lang="eng")
                if text.strip():
                    return text, "ocr"
            except Exception as e:
                logger.warning("tesseract_ocr_failed", error=str(e))
        
        # Fallback to Ollama Vision AI (llava model)
        try:
            text = await self._vision_extract(content)
            if text:
                return text, "vision_ai"
        except Exception as e:
            logger.warning("vision_ai_failed", error=str(e))
        
        return "", "failed"
    
    async def _vision_extract(self, content: bytes) -> str:
        """Use Ollama with llava model for vision-based text extraction."""
        import base64
        
        client = await self._get_client()
        
        # Convert image to base64
        img_b64 = base64.b64encode(content).decode("utf-8")
        
        # Check if llava is available
        try:
            response = await client.get(f"{self.OLLAMA_URL}/api/tags")
            models = [m["name"] for m in response.json().get("models", [])]
            
            # Use llava if available, otherwise try llama3.2-vision or any vision model
            vision_model = None
            for model in models:
                if "llava" in model.lower() or "vision" in model.lower():
                    vision_model = model.split(":")[0]
                    break
            
            if not vision_model:
                logger.warning("no_vision_model_available")
                return ""
            
        except Exception as e:
            logger.error("ollama_check_failed", error=str(e))
            return ""
        
        # Call vision model
        prompt = """Extract ALL text from this court order/legal document image.
Include ALL dates, case numbers, names, and legal terms exactly as written.
Format the text clearly with proper line breaks.
Do NOT summarize - extract the full text."""
        
        try:
            response = await client.post(
                f"{self.OLLAMA_URL}/api/generate",
                json={
                    "model": vision_model,
                    "prompt": prompt,
                    "images": [img_b64],
                    "stream": False,
                    "options": {
                        "temperature": 0.1,
                        "num_predict": 4000,
                    }
                },
                timeout=180.0
            )
            
            if response.status_code == 200:
                result = response.json()
                return result.get("response", "")
        except Exception as e:
            logger.error("vision_extraction_failed", error=str(e))
        
        return ""
            return "", "failed"
    
    def _detect_document_type(self, text: str) -> str:
        """Detect the type of legal document."""
        text_lower = text.lower()
        
        scores = {}
        for doc_type, patterns in self.DOC_TYPE_PATTERNS.items():
            score = sum(
                1 for p in patterns 
                if re.search(p, text_lower)
            )
            scores[doc_type] = score
        
        if scores:
            best_type = max(scores, key=scores.get)
            if scores[best_type] > 0:
                return best_type
        
        return "unknown"
    
    async def _ai_extract(self, text: str) -> Optional[Dict[str, Any]]:
        """Use Ollama Llama 3.1 for intelligent extraction."""
        try:
            client = await self._get_client()
            
            # Truncate very long documents
            if len(text) > 15000:
                text = text[:15000] + "\n...[truncated]..."
            
            prompt = self.EXTRACTION_PROMPT.format(document_text=text)
            
            response = await client.post(
                f"{self.OLLAMA_URL}/api/generate",
                json={
                    "model": self.MODEL,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.1,  # Low temp for accuracy
                        "num_predict": 2000,
                    }
                }
            )
            
            if response.status_code != 200:
                logger.warning("ollama_request_failed", status=response.status_code)
                return None
            
            result = response.json()
            response_text = result.get("response", "")
            
            # Parse JSON from response
            # Try to find JSON in the response
            json_match = re.search(r'\{[\s\S]*\}', response_text)
            if json_match:
                try:
                    return json.loads(json_match.group())
                except json.JSONDecodeError:
                    pass
            
            logger.warning("ai_json_parse_failed", response=response_text[:500])
            return None
            
        except Exception as e:
            logger.error("ai_extraction_failed", error=str(e))
            return None
    
    def _merge_results(
        self,
        rule_result: ParseResult,
        ai_result: Optional[Dict[str, Any]],
        doc_type: str,
        text: str,
        method: str
    ) -> AnalysisResult:
        """Merge rule-based and AI results."""
        
        deadlines = []
        hearings = []
        warnings = []
        
        # Process rule-based dates
        for ext_date in rule_result.dates_found:
            date_info = {
                "date": ext_date.date.isoformat(),
                "type": ext_date.date_type.value,
                "description": ext_date.context[:200],
                "responsible_party": "unknown",
                "linked_document": None,
                "urgency": ext_date.urgency_level,
                "source": "rule_parser",
                "confidence": ext_date.confidence
            }
            
            if ext_date.date_type == DateType.HEARING_DATE:
                hearings.append(date_info)
            else:
                deadlines.append(date_info)
        
        # Merge AI results
        if ai_result:
            for dl in ai_result.get("deadlines", []):
                try:
                    # Check if date already exists
                    existing = any(
                        d["date"] == dl.get("date") 
                        for d in (deadlines + hearings)
                    )
                    
                    if not existing:
                        date_info = {
                            "date": dl.get("date"),
                            "type": dl.get("type", "unknown"),
                            "description": dl.get("description", ""),
                            "responsible_party": dl.get("responsible_party", "unknown"),
                            "linked_document": dl.get("linked_document"),
                            "urgency": dl.get("urgency", 3),
                            "source": "ai_extraction",
                            "confidence": 0.8
                        }
                        
                        if dl.get("type") == "hearing_date":
                            hearings.append(date_info)
                        else:
                            deadlines.append(date_info)
                except:
                    pass
            
            warnings.extend(ai_result.get("warnings", []))
        
        # Determine case info (prefer AI, fall back to rules)
        case_number = (
            (ai_result or {}).get("case_number") or 
            rule_result.case_number
        )
        case_title = (
            (ai_result or {}).get("case_title") or
            self._format_parties(rule_result.parties)
        )
        court_name = (
            (ai_result or {}).get("court_name") or
            (rule_result.court_type.value if rule_result.court_type else None)
        )
        
        # Parse order date
        order_date = None
        if ai_result and ai_result.get("order_date"):
            try:
                order_date = datetime.fromisoformat(ai_result["order_date"])
            except:
                pass
        if not order_date and rule_result.order_date:
            order_date = rule_result.order_date
        
        # Calculate confidence
        confidence = self._calculate_confidence(
            rule_result, ai_result, len(deadlines) + len(hearings)
        )
        
        return AnalysisResult(
            success=True,
            document_type=doc_type,
            case_number=case_number,
            case_title=case_title,
            court_name=court_name,
            order_date=order_date,
            deadlines=deadlines,
            hearings=hearings,
            extracted_text=text[:5000],  # Truncate for storage
            confidence_score=confidence,
            parsing_method=method,
            warnings=warnings,
            errors=rule_result.parsing_errors
        )
    
    def _format_parties(self, parties: Dict[str, str]) -> Optional[str]:
        """Format parties dict to title."""
        if not parties:
            return None
        
        petitioner = parties.get("petitioner") or parties.get("plaintiff") or parties.get("appellant")
        respondent = parties.get("respondent") or parties.get("defendant") or parties.get("opposite_party")
        
        if petitioner and respondent:
            return f"{petitioner} vs {respondent}"
        return petitioner or respondent
    
    def _calculate_confidence(
        self,
        rule_result: ParseResult,
        ai_result: Optional[Dict],
        total_dates: int
    ) -> float:
        """Calculate overall confidence score."""
        score = 0.3  # Base
        
        # Boost for found dates
        if total_dates > 0:
            score += min(0.2, total_dates * 0.05)
        
        # Boost for case number
        if rule_result.case_number or (ai_result and ai_result.get("case_number")):
            score += 0.15
        
        # Boost for court identification
        if rule_result.court_type:
            score += 0.1
        
        # Boost if both parsers agree
        if ai_result and rule_result.dates_found:
            score += 0.15
        
        # Rule parser confidence
        score += rule_result.confidence_score * 0.1
        
        return min(1.0, score)


# Global analyzer instance
_analyzer: Optional[DocumentAnalyzer] = None


async def get_document_analyzer() -> DocumentAnalyzer:
    """Get or create document analyzer."""
    global _analyzer
    if _analyzer is None:
        _analyzer = DocumentAnalyzer()
    return _analyzer
