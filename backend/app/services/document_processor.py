"""
Document Processing Service
===========================

Processes uploaded documents:
- OCR for scanned documents
- Text extraction from PDFs and Word docs
- AI summarization and entity extraction
- Vector embedding generation
"""

import os
import uuid
import asyncio
from datetime import datetime, timezone
from typing import Optional, Dict, Any
import re

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cases import CaseDocument, CaseChat, ProcessingStatus
from app.ai.case_agent import case_agent

logger = structlog.get_logger(__name__)


class DocumentProcessor:
    """Process case documents for AI analysis."""
    
    def __init__(self):
        self.supported_mime_types = {
            "application/pdf": self._extract_pdf,
            "application/msword": self._extract_doc,
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document": self._extract_docx,
            "text/plain": self._extract_text,
            "image/jpeg": self._extract_image,
            "image/png": self._extract_image,
            "image/tiff": self._extract_image,
        }
    
    async def _extract_pdf(self, file_path: str) -> str:
        """Extract text from PDF files."""
        text = ""
        try:
            import fitz  # PyMuPDF
            
            doc = fitz.open(file_path)
            for page in doc:
                text += page.get_text()
            doc.close()
            
            # If no text extracted, might be scanned - try OCR
            if len(text.strip()) < 100:
                text = await self._ocr_pdf(file_path)
                
        except ImportError:
            logger.warning("PyMuPDF not installed, using basic extraction")
            text = await self._basic_text_extract(file_path)
        except Exception as e:
            logger.error(f"PDF extraction error: {e}")
            text = ""
        
        return text
    
    async def _ocr_pdf(self, file_path: str) -> str:
        """OCR scanned PDF pages."""
        text = ""
        try:
            import fitz
            import pytesseract
            from PIL import Image
            import io
            
            doc = fitz.open(file_path)
            for page_num, page in enumerate(doc):
                # Convert page to image
                pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # 2x zoom for better OCR
                img = Image.open(io.BytesIO(pix.tobytes()))
                
                # OCR
                page_text = pytesseract.image_to_string(img, lang='eng+hin')
                text += f"\n--- Page {page_num + 1} ---\n{page_text}"
            
            doc.close()
            
        except ImportError:
            logger.warning("OCR dependencies not installed")
        except Exception as e:
            logger.error(f"OCR error: {e}")
        
        return text
    
    async def _extract_docx(self, file_path: str) -> str:
        """Extract text from DOCX files."""
        text = ""
        try:
            from docx import Document
            
            doc = Document(file_path)
            paragraphs = []
            
            for para in doc.paragraphs:
                paragraphs.append(para.text)
            
            # Also extract from tables
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        paragraphs.append(cell.text)
            
            text = "\n".join(paragraphs)
            
        except ImportError:
            logger.warning("python-docx not installed")
        except Exception as e:
            logger.error(f"DOCX extraction error: {e}")
        
        return text
    
    async def _extract_doc(self, file_path: str) -> str:
        """Extract text from DOC files."""
        # DOC files are harder - try converting to text
        text = ""
        try:
            # Try using antiword or similar
            import subprocess
            result = subprocess.run(
                ["antiword", file_path],
                capture_output=True,
                text=True,
                timeout=30
            )
            text = result.stdout
        except Exception as e:
            logger.warning(f"DOC extraction failed: {e}")
            text = await self._basic_text_extract(file_path)
        
        return text
    
    async def _extract_text(self, file_path: str) -> str:
        """Extract text from plain text files."""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                return f.read()
        except Exception as e:
            logger.error(f"Text extraction error: {e}")
            return ""
    
    async def _extract_image(self, file_path: str) -> str:
        """OCR image files."""
        text = ""
        try:
            import pytesseract
            from PIL import Image
            
            img = Image.open(file_path)
            text = pytesseract.image_to_string(img, lang='eng+hin')
            
        except ImportError:
            logger.warning("OCR dependencies not installed")
        except Exception as e:
            logger.error(f"Image OCR error: {e}")
        
        return text
    
    async def _basic_text_extract(self, file_path: str) -> str:
        """Basic text extraction fallback."""
        try:
            with open(file_path, 'rb') as f:
                content = f.read()
            # Try to decode as text
            for encoding in ['utf-8', 'latin-1', 'ascii']:
                try:
                    return content.decode(encoding)
                except:
                    continue
        except:
            pass
        return ""
    
    async def extract_text(self, file_path: str, mime_type: str) -> str:
        """Extract text from document based on type."""
        extractor = self.supported_mime_types.get(mime_type)
        if extractor:
            return await extractor(file_path)
        return await self._basic_text_extract(file_path)
    
    def calculate_ocr_confidence(self, text: str) -> float:
        """Calculate OCR confidence based on text quality."""
        if not text:
            return 0.0
        
        # Simple heuristics
        total_chars = len(text)
        
        # Count readable characters
        readable = len(re.findall(r'[a-zA-Z0-9\s.,;:!?\'"()-]', text))
        
        # Calculate ratio
        if total_chars == 0:
            return 0.0
        
        ratio = readable / total_chars
        
        # Adjust for reasonable word length
        words = text.split()
        avg_word_length = sum(len(w) for w in words) / len(words) if words else 0
        
        if 3 <= avg_word_length <= 15:
            ratio = min(1.0, ratio + 0.1)
        
        return round(ratio, 2)
    
    async def analyze_with_ai(
        self,
        text: str,
        file_name: str,
        document_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """Analyze document content with AI."""
        try:
            analysis = await case_agent.analyze_document(
                document_content=text,
                document_name=file_name,
                document_type=document_type or "Unknown"
            )
            return analysis
        except Exception as e:
            logger.error(f"AI analysis error: {e}")
            return {
                "summary": "Analysis pending",
                "key_points": "",
                "entities": {},
                "full_analysis": ""
            }
    
    def detect_document_type(self, text: str, file_name: str) -> str:
        """Detect type of legal document from content."""
        text_lower = text.lower()
        file_name_lower = file_name.lower()
        
        # Check filename first
        type_keywords = {
            "judgment": ["judgment", "judgement", "order", "decree"],
            "petition": ["petition", "writ", "pil"],
            "affidavit": ["affidavit", "verification"],
            "contract": ["contract", "agreement", "mou", "nda"],
            "notice": ["notice", "demand", "legal notice"],
            "written_statement": ["written statement", "reply", "counter"],
            "plaint": ["plaint", "complaint", "suit"],
            "appeal": ["appeal", "revision", "review"],
            "application": ["application", "interlocutory", "interim"],
            "evidence": ["evidence", "exhibit", "proof"],
            "vakalatnama": ["vakalatnama", "power of attorney", "memo of appearance"],
        }
        
        for doc_type, keywords in type_keywords.items():
            for keyword in keywords:
                if keyword in file_name_lower or keyword in text_lower[:2000]:
                    return doc_type
        
        # Check content patterns
        if "in the matter of" in text_lower or "versus" in text_lower or "vs" in text_lower:
            if "hereby ordered" in text_lower or "accordingly" in text_lower:
                return "judgment"
            return "petition"
        
        if "this deed" in text_lower or "parties hereto" in text_lower:
            return "contract"
        
        return "other"
    
    def extract_dates(self, text: str) -> Dict[str, str]:
        """Extract important dates from document."""
        dates = {}
        
        # Date patterns
        date_pattern = r'\d{1,2}[-/\.]\d{1,2}[-/\.]\d{2,4}'
        date_pattern2 = r'\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}'
        
        all_dates = re.findall(date_pattern, text) + re.findall(date_pattern2, text, re.IGNORECASE)
        
        if all_dates:
            dates["dates_found"] = list(set(all_dates))[:10]
        
        # Look for specific date types
        hearing_pattern = r'(?:next|adjourned|posting|listing|hearing).*?(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{2,4})'
        hearing_match = re.search(hearing_pattern, text, re.IGNORECASE)
        if hearing_match:
            dates["hearing_date"] = hearing_match.group(1)
        
        filing_pattern = r'(?:filed|instituted|registered).*?(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{2,4})'
        filing_match = re.search(filing_pattern, text, re.IGNORECASE)
        if filing_match:
            dates["filing_date"] = filing_match.group(1)
        
        return dates


# Document processor instance
document_processor = DocumentProcessor()


async def process_case_document(document_id: str, db: AsyncSession):
    """
    Process a case document - main entry point.
    
    Steps:
    1. Update status to processing
    2. Extract text (OCR if needed)
    3. Analyze with AI
    4. Detect document type
    5. Extract entities and dates
    6. Update document record
    7. Update case summary
    """
    logger.info(f"Processing document: {document_id}")
    
    # Get document
    result = await db.execute(
        select(CaseDocument).where(CaseDocument.id == uuid.UUID(document_id))
    )
    doc = result.scalar_one_or_none()
    
    if not doc:
        logger.error(f"Document not found: {document_id}")
        return
    
    # Update status
    doc.processing_status = ProcessingStatus.PROCESSING
    await db.commit()
    
    try:
        # 1. Extract text
        text = await document_processor.extract_text(doc.file_path, doc.mime_type)
        
        if not text:
            doc.processing_status = ProcessingStatus.FAILED
            doc.processing_error = "Could not extract text from document"
            await db.commit()
            return
        
        # 2. Calculate OCR confidence
        ocr_confidence = document_processor.calculate_ocr_confidence(text)
        
        # 3. Detect document type
        detected_type = document_processor.detect_document_type(text, doc.file_name)
        
        # 4. Extract dates
        extracted_dates = document_processor.extract_dates(text)
        
        # 5. AI analysis
        analysis = await document_processor.analyze_with_ai(
            text=text,
            file_name=doc.file_name,
            document_type=doc.document_type or detected_type
        )
        
        # 6. Update document record
        doc.ocr_text = text[:100000]  # Limit text storage
        doc.ocr_confidence = ocr_confidence
        doc.ai_summary = analysis.get("summary", "")[:5000]
        doc.ai_key_points = {"key_points": analysis.get("key_points", "")}
        doc.ai_entities = analysis.get("entities", {})
        doc.ai_document_type = detected_type
        doc.extracted_dates = extracted_dates
        doc.ai_relevance_score = 0.8  # Default, can be refined
        doc.processing_status = ProcessingStatus.COMPLETED
        doc.processed_at = datetime.now(timezone.utc)
        
        await db.commit()
        
        # 7. Update case chat summary
        await update_case_summary(doc.chat_id, db)
        
        logger.info(f"Document processed successfully: {document_id}")
        
    except Exception as e:
        logger.error(f"Document processing failed: {e}")
        doc.processing_status = ProcessingStatus.FAILED
        doc.processing_error = str(e)[:500]
        await db.commit()


async def update_case_summary(chat_id: uuid.UUID, db: AsyncSession):
    """Update case chat summary based on all documents."""
    # Get chat
    result = await db.execute(
        select(CaseChat).where(CaseChat.id == chat_id)
    )
    chat = result.scalar_one_or_none()
    
    if not chat:
        return
    
    # Get all processed documents
    docs_result = await db.execute(
        select(CaseDocument).where(
            CaseDocument.chat_id == chat_id,
            CaseDocument.processing_status == ProcessingStatus.COMPLETED
        )
    )
    documents = docs_result.scalars().all()
    
    if not documents:
        return
    
    # Build summary from document summaries
    summaries = []
    key_issues = set()
    
    for doc in documents:
        if doc.ai_summary:
            summaries.append(f"**{doc.file_name}**: {doc.ai_summary[:300]}")
        
        # Extract issues from key points
        if doc.ai_key_points and isinstance(doc.ai_key_points, dict):
            points = doc.ai_key_points.get("key_points", "")
            if points:
                # Simple extraction of key issues
                issues = re.findall(r'(?:issue|question|matter)[:\s]+(.+?)(?:\.|$)', points, re.IGNORECASE)
                key_issues.update(issues[:3])
    
    # Update chat
    chat.ai_case_summary = "\n\n".join(summaries[:10])
    chat.ai_key_issues = {"issues": list(key_issues)[:10]}
    
    # Extract dates from documents
    for doc in documents:
        if doc.extracted_dates:
            dates = doc.extracted_dates
            if dates.get("hearing_date") and not chat.next_hearing_date:
                try:
                    # Parse date - simplified
                    date_str = dates["hearing_date"]
                    # Would need proper date parsing
                except:
                    pass
    
    await db.commit()
