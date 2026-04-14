"""
Simple Development Server for LawGent
=====================================

Bypasses complex configuration for local testing.
"""

import os
import sys
import asyncio
import logging
from pathlib import Path
from contextlib import asynccontextmanager
from typing import AsyncGenerator
from datetime import datetime, timezone, timedelta
import uuid
import io

# PDF Processing
try:
    import PyPDF2
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False

try:
    import pdfplumber
    PDFPLUMBER_AVAILABLE = True
except ImportError:
    PDFPLUMBER_AVAILABLE = False

# Set environment before imports
os.environ["ENVIRONMENT"] = "development"
os.environ["DEBUG"] = "true"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./dev_lawgent.db"

from fastapi import FastAPI, Request, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Optional, List
from sqlalchemy import Column, String, Text, Float, Integer, DateTime, ForeignKey, Enum as SQLEnum, text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ==================== PDF Text Extraction ====================
def extract_pdf_text(file_content: bytes) -> str:
    """Extract text from PDF using multiple methods."""
    text = ""
    
    # Try pdfplumber first (better extraction)
    if PDFPLUMBER_AVAILABLE:
        try:
            with pdfplumber.open(io.BytesIO(file_content)) as pdf:
                for page in pdf.pages[:20]:  # Limit to 20 pages
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
            if text.strip():
                logger.info(f"PDF extracted with pdfplumber: {len(text)} chars")
                return text.strip()
        except Exception as e:
            logger.warning(f"pdfplumber error: {e}")
    
    # Fallback to PyPDF2
    if PDF_AVAILABLE:
        try:
            reader = PyPDF2.PdfReader(io.BytesIO(file_content))
            for page in reader.pages[:20]:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
            if text.strip():
                logger.info(f"PDF extracted with PyPDF2: {len(text)} chars")
                return text.strip()
        except Exception as e:
            logger.warning(f"PyPDF2 error: {e}")
    
    return text.strip() if text else "PDF text extraction failed - document may be scanned/image-based"


# ==================== Database Setup ====================
class Base(DeclarativeBase):
    pass


# Don't delete database on every restart - keep data
db_path = Path("./dev_lawgent.db")
# Optional: uncomment to reset database each time
# if db_path.exists():
#     db_path.unlink()


engine = create_async_engine(
    "sqlite+aiosqlite:///./dev_lawgent.db",
    echo=False
)

AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


# ==================== Models ====================
class CaseChat(Base):
    __tablename__ = "case_chats"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36), nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    case_number: Mapped[Optional[str]] = mapped_column(String(100))
    case_type: Mapped[Optional[str]] = mapped_column(String(50))
    court_type: Mapped[Optional[str]] = mapped_column(String(50))
    court_name: Mapped[Optional[str]] = mapped_column(String(255))
    client_name: Mapped[Optional[str]] = mapped_column(String(255))
    opposite_party: Mapped[Optional[str]] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(20), default="active")
    documents_count: Mapped[int] = mapped_column(Integer, default=0)
    messages_count: Mapped[int] = mapped_column(Integer, default=0)
    ai_case_summary: Mapped[Optional[str]] = mapped_column(Text)
    ai_strength_score: Mapped[Optional[float]] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    case_id: Mapped[str] = mapped_column(String(36), ForeignKey("case_chats.id"), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    message_type: Mapped[str] = mapped_column(String(20), default="text")
    content: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[Optional[float]] = mapped_column(Float)
    model_used: Mapped[Optional[str]] = mapped_column(String(100))
    tokens_used: Mapped[Optional[int]] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class CaseDocument(Base):
    __tablename__ = "case_documents"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    case_id: Mapped[str] = mapped_column(String(36), ForeignKey("case_chats.id"), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, default=0)
    extracted_text: Mapped[Optional[str]] = mapped_column(Text)
    processing_status: Mapped[str] = mapped_column(String(20), default="pending")
    ai_summary: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class User(Base):
    __tablename__ = "users"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255))
    firm_name: Mapped[Optional[str]] = mapped_column(String(255))
    organization_id: Mapped[Optional[str]] = mapped_column(String(36))  # For CaseGuardian compatibility
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Deadline(Base):
    """CaseGuardian Deadline Model"""
    __tablename__ = "deadlines"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36), nullable=False)
    case_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("case_chats.id"))
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    deadline_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    deadline_type: Mapped[str] = mapped_column(String(50), default="custom")  # hearing, filing, reply, compliance
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending, completed, missed
    priority: Mapped[str] = mapped_column(String(20), default="medium")  # low, medium, high, critical
    linked_document: Mapped[Optional[str]] = mapped_column(String(255))
    source_document: Mapped[Optional[str]] = mapped_column(String(255))
    is_auto_extracted: Mapped[bool] = mapped_column(default=False)
    reminders_sent: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# ==================== Pydantic Models ====================
from pydantic import field_validator, EmailStr
import re
import html

class CreateCaseRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=500)
    case_number: Optional[str] = Field(None, max_length=100)
    case_type: Optional[str] = Field(None, max_length=50)
    court_type: Optional[str] = Field(None, max_length=50)
    court_name: Optional[str] = Field(None, max_length=255)
    client_name: Optional[str] = Field(None, max_length=255)
    opposite_party: Optional[str] = Field(None, max_length=500)
    
    @field_validator('title', 'case_number', 'case_type', 'court_type', 'court_name', 'client_name', 'opposite_party', mode='before')
    @classmethod
    def sanitize_input(cls, v):
        if v is None:
            return v
        # Basic XSS sanitization - escape HTML
        return html.escape(str(v))


class SendMessageRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=10000)
    
    @field_validator('content', mode='before')
    @classmethod
    def sanitize_content(cls, v):
        if v:
            return html.escape(str(v))
        return v


class RegisterRequest(BaseModel):
    email: str = Field(..., max_length=255)
    password: str = Field(..., min_length=6, max_length=128)
    full_name: str = Field(..., min_length=1, max_length=255)
    firm_name: Optional[str] = Field(None, max_length=255)
    
    @field_validator('email')
    @classmethod
    def validate_email(cls, v):
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_pattern, v):
            raise ValueError('Invalid email format')
        return v.lower()
    
    @field_validator('password')
    @classmethod
    def validate_password(cls, v):
        if len(v) < 6:
            raise ValueError('Password must be at least 6 characters')
        return v


class LoginRequest(BaseModel):
    username: str
    password: str


# ==================== AI Agent ====================
import httpx
import asyncio


# Indian Legal Knowledge Base for instant responses
INDIAN_LEGAL_KB = {
    "limitation_period": {
        "civil_suit": "3 years from cause of action (Limitation Act, 1963)",
        "appeal": "30-90 days depending on court (varies by court rules)",
        "property": "12 years for possession, 3 years for declaration",
        "contract": "3 years from breach",
        "tort": "1-3 years depending on type",
        "cheque_dishonour": "1 month from cause of action (Section 138 NI Act)",
    },
    "common_sections": {
        "cpc": {
            "Order 39": "Temporary injunctions",
            "Order 7 Rule 11": "Rejection of plaint",
            "Order 6 Rule 17": "Amendment of pleadings",
            "Section 9": "Courts to try all civil suits",
            "Section 151": "Inherent powers of court",
        },
        "crpc": {
            "Section 125": "Maintenance of wives, children and parents",
            "Section 482": "Inherent powers of High Court",
            "Section 438": "Anticipatory bail",
            "Section 439": "Special powers of High Court regarding bail",
            "Section 154": "FIR registration",
        },
        "ipc": {
            "Section 420": "Cheating and dishonestly inducing delivery of property",
            "Section 498A": "Cruelty by husband or relatives",
            "Section 406": "Criminal breach of trust",
            "Section 323": "Voluntarily causing hurt",
            "Section 506": "Criminal intimidation",
        }
    },
    "court_hierarchy": [
        "Supreme Court of India",
        "High Courts",
        "District Courts / Sessions Courts",
        "Civil Judge / JMFC",
        "Small Causes Courts",
        "Tribunals (NCLT, NCLAT, etc.)"
    ],
    "common_reliefs": {
        "civil": ["Declaration", "Injunction", "Specific Performance", "Damages", "Recovery of Money/Property"],
        "criminal": ["Bail", "Anticipatory Bail", "Quashing of FIR", "Discharge", "Acquittal"],
        "family": ["Divorce", "Maintenance", "Custody", "Restitution of Conjugal Rights"],
    }
}


class HybridLegalAI:
    """Hybrid AI engine using multiple models for fast, reliable responses."""
    
    def __init__(self):
        self.ollama_url = "http://localhost:11434"
        self.fast_model = "gemma2:2b"  # Fast model for quick responses (2-5 sec)
        self.smart_model = "llama3.1:8b"  # Smart model for complex analysis
        self.vision_model = "moondream"  # For document analysis
        self.models_available = self._check_models()
        logger.info(f"🤖 Hybrid AI initialized. Available models: {self.models_available}")
    
    def _check_models(self) -> list:
        """Check which Ollama models are available."""
        try:
            response = httpx.get(f"{self.ollama_url}/api/tags", timeout=3)
            if response.status_code == 200:
                models = response.json().get("models", [])
                return [m["name"].split(":")[0] for m in models]
        except:
            pass
        return []
    
    async def analyze(self, question: str, case_context: dict) -> dict:
        """Main analysis method - tries multiple approaches for best result."""
        
        # Step 1: Check for instant knowledge base answers
        kb_answer = self._check_knowledge_base(question, case_context)
        if kb_answer:
            return kb_answer
        
        # Step 2: Check for quick context-based answers
        quick_answer = self._check_quick_answer(question, case_context)
        if quick_answer:
            return quick_answer
        
        # Step 3: Try fast model first (gemma2:2b - very fast)
        if "gemma2" in self.models_available:
            result = await self._call_fast_model(question, case_context)
            if result:
                return result
        
        # Step 4: Try phi3 as backup fast model
        if "phi3" in self.models_available:
            result = await self._call_model("phi3:mini", question, case_context, timeout=30)
            if result:
                return result
        
        # Step 5: Try smart model with short timeout
        if "llama3.1" in self.models_available:
            result = await self._call_model(self.smart_model, question, case_context, timeout=45)
            if result:
                return result
        
        # Step 6: Return helpful fallback
        return self._smart_fallback(question, case_context)
    
    def _check_knowledge_base(self, question: str, case_context: dict) -> dict | None:
        """Check Indian legal knowledge base for instant answers."""
        q = question.lower()
        
        # Limitation period questions
        if any(x in q for x in ["limitation", "time limit", "time bar", "how long", "deadline"]):
            case_type = case_context.get("case_type", "").lower()
            
            response = "## ⏰ Limitation Periods Under Indian Law\n\n"
            
            if "civil" in case_type or "property" in q or "civil" in q:
                response += f"""**Civil Matters:**
- General civil suit: {INDIAN_LEGAL_KB['limitation_period']['civil_suit']}
- Property disputes: {INDIAN_LEGAL_KB['limitation_period']['property']}
- Contract disputes: {INDIAN_LEGAL_KB['limitation_period']['contract']}

**Appeals:**
- {INDIAN_LEGAL_KB['limitation_period']['appeal']}

**Important:** Under Section 5 of Limitation Act, delay can be condoned if "sufficient cause" is shown.
"""
            elif "criminal" in case_type or "cheque" in q:
                response += f"""**Criminal Matters:**
- Cheque dishonour (138 NI Act): {INDIAN_LEGAL_KB['limitation_period']['cheque_dishonour']}
- General criminal complaints: Varies by offence

**Note:** For criminal matters, consult specific provisions of the relevant Act.
"""
            else:
                response += f"""**Common Limitation Periods:**
- Civil suits: {INDIAN_LEGAL_KB['limitation_period']['civil_suit']}
- Property: {INDIAN_LEGAL_KB['limitation_period']['property']}
- Cheque cases: {INDIAN_LEGAL_KB['limitation_period']['cheque_dishonour']}
- Appeals: {INDIAN_LEGAL_KB['limitation_period']['appeal']}
"""
            
            response += "\n*Based on Limitation Act, 1963. Specific cases may have different timelines.*"
            
            return {
                "content": response,
                "confidence": 0.95,
                "model": "knowledge-base",
                "tokens": 0
            }
        
        # CPC/CrPC section questions
        if any(x in q for x in ["section", "order", "rule", "provision", "cpc", "crpc", "ipc"]):
            if "injunction" in q or "order 39" in q:
                return {
                    "content": """## Order 39 CPC - Temporary Injunctions

**Key Provisions:**
- **Rule 1:** Court may grant temporary injunction to restrain breach of contract or injury to property
- **Rule 2:** Injunction can restrain repetition or continuance of breach
- **Rule 3:** Injunction can be granted before, during or after notice to opposite party

**Requirements for Injunction:**
1. Prima facie case
2. Balance of convenience in favor of applicant
3. Irreparable injury if injunction not granted

**Procedure:**
1. File IA (Interlocutory Application) under Order 39
2. Affidavit in support
3. Court may grant ex-parte in urgent cases

*For your specific case, would you like me to draft the application or analyze whether grounds are met?*""",
                    "confidence": 0.95,
                    "model": "knowledge-base",
                    "tokens": 0
                }
            
            if "bail" in q or "438" in q or "439" in q:
                return {
                    "content": """## Bail Provisions Under CrPC

**Section 438 - Anticipatory Bail:**
- Filed before arrest
- Jurisdiction: Sessions Court / High Court
- Grounds: Apprehension of arrest in non-bailable offence
- Conditions may be imposed

**Section 439 - Regular Bail:**
- Filed after arrest
- Jurisdiction: Sessions Court / High Court
- Factors: Nature of offence, evidence, flight risk, criminal history

**Key Case Laws:**
- *Arnesh Kumar v. State of Bihar* - Guidelines for arrest
- *Sushila Aggarwal v. State* - Anticipatory bail principles

*What specific bail-related help do you need for your case?*""",
                    "confidence": 0.95,
                    "model": "knowledge-base",
                    "tokens": 0
                }
        
        # Procedure questions
        if any(x in q for x in ["how to file", "procedure", "steps", "process", "what to do"]):
            case_type = case_context.get("case_type", "civil").lower()
            court = case_context.get("court_name", "")
            
            if "appeal" in q:
                return {
                    "content": f"""## Appeal Filing Procedure

**For {court if court else 'Higher Courts'}:**

**Step 1: Prepare Documents**
- Certified copy of impugned order/judgment
- Lower court records
- Memo of appeal with grounds

**Step 2: File Appeal**
- Pay court fees (ad valorem for civil, fixed for criminal)
- File memo of appeal with grounds
- Attach certified copies

**Step 3: Get Defects Cleared**
- Registrar will list defects if any
- Clear within given time

**Step 4: Listing**
- After admission, case listed for hearing

**Limitation:** Usually 30-90 days (check specific rules)

*Need help drafting appeal grounds for your specific case?*""",
                    "confidence": 0.90,
                    "model": "knowledge-base",
                    "tokens": 0
                }
        
        return None
    
    def _check_quick_answer(self, question: str, case_context: dict) -> dict | None:
        """Check for questions that can be quickly answered from case context."""
        q = question.lower().strip()
        
        # Next hearing date questions
        if any(x in q for x in ["next date", "next hearing", "when is hearing", "court date"]):
            next_date = case_context.get("next_hearing_date")
            if next_date:
                return {
                    "content": f"📅 **Next Hearing Date:** {next_date}\n\nPlease ensure all necessary documents are prepared before this date.",
                    "confidence": 0.95,
                    "model": "quick-context",
                    "tokens": 0
                }
            return {
                "content": "📅 **Next Hearing Date:** Not yet scheduled.\n\nWould you like me to help you track when the next date is announced?",
                "confidence": 0.95,
                "model": "quick-context",
                "tokens": 0
            }
        
        # Case brief / summary
        if any(x in q for x in ["brief", "summary", "about case", "case detail", "tell me about"]):
            title = case_context.get("title", "Unknown")
            client = case_context.get("client_name", "Not specified")
            opposite = case_context.get("opposite_party", "Not specified")
            case_type = case_context.get("case_type", "Not specified")
            court = case_context.get("court_name", "Not specified")
            
            response = f"""## 📋 Case Brief: {title}

**Parties:**
- 👤 Client: {client}
- ⚖️ Opposite Party: {opposite}

**Case Information:**
- 📁 Type: {case_type}
- 🏛️ Court: {court}
- 📊 Status: {case_context.get('status', 'Active')}
"""
            if case_context.get('ai_case_summary'):
                response += f"\n**Summary:**\n{case_context.get('ai_case_summary')}"
            
            return {
                "content": response,
                "confidence": 0.95,
                "model": "quick-context",
                "tokens": 0
            }
        
        return None
    
    async def _call_fast_model(self, question: str, case_context: dict) -> dict | None:
        """Call fast model (gemma2:2b) for quick responses."""
        # Shorter, focused prompt for fast model
        prompt = f"""You are a legal AI. Answer this question about {case_context.get('title', 'the case')}:

Case: {case_context.get('case_type', 'civil')} matter in {case_context.get('court_name', 'court')}
Client: {case_context.get('client_name', 'client')}
Against: {case_context.get('opposite_party', 'opposite party')}

Question: {question}

Give a brief, practical answer. Mention relevant Indian law sections if applicable. If you need more info, ask specific questions."""

        try:
            async with httpx.AsyncClient(timeout=20) as client:
                response = await client.post(
                    f"{self.ollama_url}/api/generate",
                    json={
                        "model": self.fast_model,
                        "prompt": prompt,
                        "stream": False,
                        "options": {"num_predict": 300}
                    }
                )
                
                if response.status_code == 200:
                    result = response.json()
                    content = result.get("response", "")
                    if content and len(content) > 20:
                        return {
                            "content": content,
                            "confidence": 0.80,
                            "model": "gemma2:2b",
                            "tokens": result.get("eval_count", 0)
                        }
        except Exception as e:
            logger.warning(f"Fast model error: {e}")
        
        return None
    
    async def _call_model(self, model: str, question: str, case_context: dict, timeout: int = 30) -> dict | None:
        """Call any Ollama model with given timeout."""
        context_str = f"""Case: {case_context.get('title', 'Unknown')}
Type: {case_context.get('case_type', 'civil')}
Court: {case_context.get('court_name', 'Not specified')}
Client: {case_context.get('client_name', 'Not specified')}
Opposite: {case_context.get('opposite_party', 'Not specified')}"""

        if case_context.get('documents'):
            context_str += "\n\nDocuments available:"
            for doc in case_context.get('documents', [])[:2]:
                context_str += f"\n- {doc.get('name', 'doc')}"

        prompt = f"""As an Indian legal expert, answer this:

{context_str}

Question: {question}

Provide specific, actionable advice. Reference Indian laws. If info is missing, ask clarifying questions."""

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(
                    f"{self.ollama_url}/api/generate",
                    json={
                        "model": model,
                        "prompt": prompt,
                        "stream": False,
                        "options": {"num_predict": 400}
                    }
                )
                
                if response.status_code == 200:
                    result = response.json()
                    content = result.get("response", "")
                    if content and len(content) > 20:
                        return {
                            "content": content,
                            "confidence": 0.85,
                            "model": model,
                            "tokens": result.get("eval_count", 0)
                        }
        except Exception as e:
            logger.warning(f"{model} error: {e}")
        
        return None
    
    def _smart_fallback(self, question: str, case_context: dict) -> dict:
        """Intelligent fallback when AI models fail."""
        title = case_context.get("title", "your case")
        case_type = case_context.get("case_type", "civil")
        
        # Provide relevant guidance based on question type
        q = question.lower()
        
        if any(x in q for x in ["strategy", "win", "chance", "strength"]):
            response = f"""## 📊 Case Analysis for {title}

To provide a winning strategy, I need more information:

**Please share:**
1. What is the main dispute/issue?
2. What relief are you seeking?
3. What evidence do you have?
4. What's the opposite party's main argument?

**Quick Assessment:**
- Case Type: {case_type}
- Court: {case_context.get('court_name', 'Not specified')}

Upload case documents or answer the above questions for detailed strategy."""

        elif any(x in q for x in ["precedent", "case law", "judgment"]):
            response = f"""## 📚 Finding Precedents for {title}

For relevant case laws, tell me:
1. What specific legal issue needs precedent?
2. Which provision/section is in dispute?
3. What outcome are you seeking?

**Common Sources:**
- Supreme Court judgments (SCI)
- High Court judgments (relevant state)
- Indian Kanoon / Manupatra / SCC Online

Share the specific issue and I'll suggest relevant precedents."""

        else:
            response = f"""## 💡 Legal Assistance for {title}

**Current Case Info:**
- Type: {case_type}
- Court: {case_context.get('court_name', 'Not specified')}
- Client: {case_context.get('client_name', 'Not specified')}

**How can I help?**
1. 📋 Explain legal procedures
2. ⚖️ Analyze case strengths
3. 📅 Track deadlines
4. 📝 Draft documents
5. 🔍 Find precedents

**Your Question:** "{question}"

Please provide more specific details so I can give you actionable guidance."""

        return {
            "content": response,
            "confidence": 0.60,
            "model": "fallback",
            "tokens": 0
        }


# Initialize the hybrid AI
ai_agent = HybridLegalAI()


# ==================== Lifespan ====================
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    logger.info("=" * 60)
    logger.info("🏛️  LawGent Development Server Starting...")
    logger.info("=" * 60)
    
    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("✅ Database tables created")
    logger.info(f"✅ AI Engine: Hybrid (Models: {ai_agent.models_available})")
    
    yield
    
    await engine.dispose()
    logger.info("Server shut down")


# ==================== FastAPI App ====================
app = FastAPI(
    title="LawGent API",
    description="Case-Centric Legal AI Platform",
    version="1.0.0",
    lifespan=lifespan
)

# Global exception handler - catch ALL uncaught exceptions
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {type(exc).__name__}: {str(exc)}")
    return JSONResponse(
        status_code=500,
        content={"detail": f"Internal server error: {str(exc)[:200]}"}
    )

# CORS - Allow frontend from multiple ports
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000", "http://localhost:3001", "http://localhost:3002", "http://localhost:3003",
        "http://localhost:8000", 
        "http://127.0.0.1:3000", "http://127.0.0.1:3001", "http://127.0.0.1:3002", "http://127.0.0.1:3003"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==================== Security Headers Middleware ====================
from starlette.middleware.base import BaseHTTPMiddleware
from collections import defaultdict
import time as time_module

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

app.add_middleware(SecurityHeadersMiddleware)


# ==================== Rate Limiting Middleware ====================
# Simple in-memory rate limiter (for production use Redis)
rate_limit_store = defaultdict(list)
RATE_LIMIT_REQUESTS = 100  # requests per window
RATE_LIMIT_WINDOW = 60  # seconds

class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        client_ip = request.client.host if request.client else "unknown"
        path = request.url.path
        
        # Stricter limit for auth endpoints
        if "/auth/login" in path:
            limit = 10
            window = 60
        else:
            limit = RATE_LIMIT_REQUESTS
            window = RATE_LIMIT_WINDOW
        
        current_time = time_module.time()
        key = f"{client_ip}:{path}"
        
        # Clean old requests
        rate_limit_store[key] = [
            t for t in rate_limit_store[key] 
            if current_time - t < window
        ]
        
        if len(rate_limit_store[key]) >= limit:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please try again later."}
            )
        
        rate_limit_store[key].append(current_time)
        response = await call_next(request)
        return response

app.add_middleware(RateLimitMiddleware)


# ==================== CaseGuardian Router ====================
# Disabled complex caseguardian module - using simplified endpoints below
# try:
#     from app.caseguardian.api import router as caseguardian_router
#     app.include_router(caseguardian_router, prefix="/api/v1")
#     logger.info("✅ CaseGuardian API routes loaded")
# except ImportError as e:
#     logger.warning(f"⚠️ CaseGuardian API not available: {e}")
logger.info("✅ Using simplified CaseGuardian endpoints for development")


# ==================== Routes ====================
@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "ai_available": ai_agent.ollama_available
    }


@app.post("/api/v1/auth/register")
async def register(request: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """Register new user."""
    import hashlib
    
    # Check existing
    result = await db.execute(text(f"SELECT id FROM users WHERE email = :email"), {"email": request.email})
    if result.scalar():
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Hash password using SHA256 (simple for dev)
    hashed = hashlib.sha256(request.password.encode()).hexdigest()
    
    # Create a default organization_id for the user (their own org)
    org_id = str(uuid.uuid4())
    
    user = User(
        id=str(uuid.uuid4()),
        email=request.email,
        hashed_password=hashed,
        full_name=request.full_name,
        firm_name=request.firm_name,
        organization_id=org_id
    )
    db.add(user)
    await db.commit()
    
    return {"message": "User registered successfully", "user_id": user.id}


from fastapi import Form

@app.post("/api/v1/auth/login")
async def login(
    db: AsyncSession = Depends(get_db),
    username: str = Form(...),
    password: str = Form(...)
):
    """Login user."""
    import hashlib
    import jwt
    
    result = await db.execute(text("SELECT * FROM users WHERE email = :email"), {"email": username})
    user = result.fetchone()
    
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    # Verify password using SHA256
    hashed_input = hashlib.sha256(password.encode()).hexdigest()
    if hashed_input != user[2]:  # hashed_password
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    # Use same JWT secret as the app for compatibility with caseguardian
    JWT_SECRET = os.getenv("JWT_SECRET_KEY", "jwt7a8f3c2e9d4b1a6f5e8c7d2b9a4e3f1c8d7b6a5e4f3c2d")
    
    token = jwt.encode(
        {"sub": user[0], "email": user[1]},
        JWT_SECRET,
        algorithm="HS256"
    )
    
    return {"access_token": token, "token_type": "bearer"}


async def get_current_user(request: Request, db: AsyncSession = Depends(get_db)):
    """Extract user from token."""
    import jwt
    
    JWT_SECRET = os.getenv("JWT_SECRET_KEY", "jwt7a8f3c2e9d4b1a6f5e8c7d2b9a4e3f1c8d7b6a5e4f3c2d")
    
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    token = auth_header.split(" ")[1]
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        return {"id": payload["sub"], "email": payload["email"]}
    except:
        raise HTTPException(status_code=401, detail="Invalid token")


# ==================== Root Endpoint ====================
@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "name": "LawGent API",
        "version": "1.0.0",
        "status": "running",
        "docs_url": "/docs"
    }


# ==================== Auth/Me Endpoint ====================
@app.get("/api/v1/auth/me")
async def get_me(
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user)
):
    """Get current user info."""
    result = await db.execute(
        text("SELECT * FROM users WHERE id = :id"),
        {"id": user["id"]}
    )
    db_user = result.fetchone()
    
    if not db_user:
        raise HTTPException(status_code=404, detail="User not found")
    
    return {
        "id": db_user[0],
        "email": db_user[1],
        "full_name": db_user[3],
        "firm_name": db_user[4],
        "is_active": db_user[5] if len(db_user) > 5 else True,
        "created_at": str(db_user[6]) if len(db_user) > 6 else None
    }


@app.post("/api/v1/case-chats")
@app.post("/api/v1/case-chats/")
async def create_case(
    request: CreateCaseRequest,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user)
):
    """Create new case chat."""
    case = CaseChat(
        id=str(uuid.uuid4()),
        user_id=user["id"],
        title=request.title,
        case_number=request.case_number,
        case_type=request.case_type,
        court_type=request.court_type,
        court_name=request.court_name,
        client_name=request.client_name,
        opposite_party=request.opposite_party,
        status="active"
    )
    db.add(case)
    await db.commit()
    
    return {
        "id": case.id,
        "title": case.title,
        "case_number": case.case_number,
        "case_type": case.case_type,
        "court_type": case.court_type,
        "court_name": case.court_name,
        "client_name": case.client_name,
        "opposite_party": case.opposite_party,
        "status": case.status,
        "documents_count": 0,
        "messages_count": 0,
        "created_at": case.created_at.isoformat(),
        "updated_at": case.updated_at.isoformat()
    }


@app.get("/api/v1/case-chats")
@app.get("/api/v1/case-chats/")
async def list_cases(
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user)
):
    """List all cases for user."""
    result = await db.execute(
        text("SELECT * FROM case_chats WHERE user_id = :user_id ORDER BY created_at DESC"),
        {"user_id": user["id"]}
    )
    cases = result.fetchall()
    
    return [
        {
            "id": c[0],
            "title": c[2],
            "case_number": c[3],
            "case_type": c[4],
            "court_type": c[5],
            "court_name": c[6],
            "client_name": c[7],
            "opposite_party": c[8],
            "status": c[9],
            "documents_count": c[10] or 0,
            "messages_count": c[11] or 0,
            "ai_case_summary": c[12],
            "ai_strength_score": c[13],
            "created_at": str(c[14]) if c[14] else None,
            "updated_at": str(c[15]) if c[15] else None
        }
        for c in cases
    ]


@app.get("/api/v1/case-chats/{case_id}")
async def get_case(
    case_id: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user)
):
    """Get case details."""
    result = await db.execute(
        text("SELECT * FROM case_chats WHERE id = :id AND user_id = :user_id"),
        {"id": case_id, "user_id": user["id"]}
    )
    case = result.fetchone()
    
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    
    # Get messages
    msg_result = await db.execute(
        text("SELECT * FROM chat_messages WHERE case_id = :case_id ORDER BY created_at"),
        {"case_id": case_id}
    )
    messages = msg_result.fetchall()
    
    return {
        "id": case[0],
        "title": case[2],
        "case_number": case[3],
        "case_type": case[4],
        "court_name": case[6],
        "client_name": case[7],
        "opposite_party": case[8],
        "status": case[9],
        "messages": [
            {
                "id": m[0],
                "role": m[2],
                "content": m[4],
                "created_at": m[8]
            }
            for m in messages
        ]
    }


@app.get("/api/v1/case-chats/{case_id}/messages")
async def get_case_messages(
    case_id: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    limit: int = 100,
    offset: int = 0
):
    """Get messages for a case."""
    # Verify case ownership
    result = await db.execute(
        text("SELECT id FROM case_chats WHERE id = :id AND user_id = :user_id"),
        {"id": case_id, "user_id": user["id"]}
    )
    if not result.fetchone():
        raise HTTPException(status_code=404, detail="Case not found")
    
    # Get messages
    msg_result = await db.execute(
        text("""SELECT * FROM chat_messages 
                WHERE case_id = :case_id 
                ORDER BY created_at ASC
                LIMIT :limit OFFSET :offset"""),
        {"case_id": case_id, "limit": limit, "offset": offset}
    )
    messages = msg_result.fetchall()
    
    return [
        {
            "id": m[0],
            "role": m[2],
            "message_type": m[3],
            "content": m[4],
            "confidence": m[5],
            "model_used": m[6],
            "tokens_used": m[7],
            "created_at": str(m[8]) if m[8] else None
        }
        for m in messages
    ]


@app.post("/api/v1/case-chats/{case_id}/messages")
@app.post("/api/v1/case-chats/{case_id}/message")
async def send_message(
    case_id: str,
    request: SendMessageRequest,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user)
):
    """Send message and get AI response."""
    # Verify case ownership
    result = await db.execute(
        text("SELECT * FROM case_chats WHERE id = :id AND user_id = :user_id"),
        {"id": case_id, "user_id": user["id"]}
    )
    case = result.fetchone()
    
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    
    # Save user message
    user_msg = ChatMessage(
        id=str(uuid.uuid4()),
        case_id=case_id,
        role="user",
        content=request.content
    )
    db.add(user_msg)
    
    # Get full case context - map row to dict
    # Columns: 0:id, 1:user_id, 2:title, 3:case_number, 4:case_type, 5:court_type, 
    # 6:court_name, 7:client_name, 8:opposite_party, 9:status, 10:documents_count,
    # 11:messages_count, 12:ai_case_summary, 13:ai_strength_score, 14:created_at, 15:updated_at
    case_context = {
        "title": case[2] if len(case) > 2 else "Unknown",
        "case_number": case[3] if len(case) > 3 else None,
        "case_type": case[4] if len(case) > 4 else None,
        "court_type": case[5] if len(case) > 5 else None,
        "court_name": case[6] if len(case) > 6 else None,
        "client_name": case[7] if len(case) > 7 else None,
        "opposite_party": case[8] if len(case) > 8 else None,
        "status": case[9] if len(case) > 9 else "active",
        "ai_case_summary": case[12] if len(case) > 12 else None,
        "filing_date": None,  # Not in current schema
        "next_hearing_date": None,  # Not in current schema
        "created_at": str(case[14]) if len(case) > 14 else None
    }
    
    # Get recent messages for conversation context
    msgs_result = await db.execute(
        text("SELECT content, role FROM chat_messages WHERE case_id = :case_id ORDER BY created_at DESC LIMIT 5"),
        {"case_id": case_id}
    )
    recent_msgs = msgs_result.fetchall()
    case_context["recent_messages"] = [{"content": m[0], "role": m[1]} for m in recent_msgs]
    
    # Get case documents for context
    docs_result = await db.execute(
        text("SELECT file_name, extracted_text, ai_summary FROM case_documents WHERE case_id = :case_id"),
        {"case_id": case_id}
    )
    docs = docs_result.fetchall()
    case_context["documents"] = [
        {
            "name": d[0],
            "text": d[1][:2000] if d[1] else "",
            "summary": d[2]
        }
        for d in docs
    ]
    
    ai_response = await ai_agent.analyze(request.content, case_context)
    
    # Save AI message
    ai_msg = ChatMessage(
        id=str(uuid.uuid4()),
        case_id=case_id,
        role="assistant",
        content=ai_response["content"],
        confidence=ai_response["confidence"],
        model_used=ai_response["model"],
        tokens_used=ai_response.get("tokens", 0)
    )
    db.add(ai_msg)
    await db.commit()
    
    return {
        "user_message": {
            "id": user_msg.id,
            "content": user_msg.content
        },
        "ai_response": {
            "id": ai_msg.id,
            "content": ai_msg.content,
            "confidence": ai_msg.confidence,
            "model": ai_msg.model_used
        }
    }


@app.post("/api/v1/case-chats/{case_id}/strategy")
async def generate_strategy(
    case_id: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user)
):
    """Generate winning strategy for case using REAL AI analysis."""
    # Get case details
    result = await db.execute(
        text("SELECT * FROM case_chats WHERE id = :id AND user_id = :user_id"),
        {"id": case_id, "user_id": user["id"]}
    )
    case = result.fetchone()
    
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    
    # Get all documents for this case
    docs_result = await db.execute(
        text("SELECT file_name, extracted_text, ai_summary FROM case_documents WHERE case_id = :case_id"),
        {"case_id": case_id}
    )
    documents = docs_result.fetchall()
    
    # Get chat history for context
    msgs_result = await db.execute(
        text("SELECT role, content FROM chat_messages WHERE case_id = :case_id ORDER BY created_at DESC LIMIT 10"),
        {"case_id": case_id}
    )
    messages = msgs_result.fetchall()
    
    # Build comprehensive context
    case_title = case[2] if case[2] else "Unknown Case"
    case_number = case[3] if len(case) > 3 and case[3] else "Not assigned"
    case_type = case[4] if len(case) > 4 and case[4] else "Not specified"
    court_name = case[6] if len(case) > 6 and case[6] else "Not specified"
    client_name = case[7] if len(case) > 7 and case[7] else "Not specified"
    opposite_party = case[8] if len(case) > 8 and case[8] else "Not specified"
    
    # Build document context
    doc_context = ""
    if documents:
        for doc in documents:
            doc_name = doc[0] if doc[0] else "Document"
            doc_text = doc[1][:3000] if doc[1] else ""  # Limit text length
            doc_summary = doc[2] if doc[2] else ""
            if doc_text or doc_summary:
                doc_context += f"\n\n### Document: {doc_name}\n"
                if doc_summary:
                    doc_context += f"Summary: {doc_summary}\n"
                if doc_text:
                    doc_context += f"Content: {doc_text[:2000]}...\n" if len(doc_text) > 2000 else f"Content: {doc_text}\n"
    
    # Check if we have enough data
    has_sufficient_data = bool(documents) or bool(case_type and case_type != "Not specified")
    
    if not has_sufficient_data:
        # Ask for more information
        clarifying_response = f"""## ⚠️ Need More Information to Generate Strategy

**Case:** {case_title}

I don't have enough information about this case to generate a meaningful legal strategy. To provide you with a winning strategy, I need:

### Please provide the following:

1. **📄 Upload Case Documents**
   - Court orders and judgments
   - Pleadings (plaint, written statement)
   - Evidence documents
   - Any interim orders

2. **📝 Answer these questions:**
   - What is the main dispute/issue in this case?
   - What relief are you seeking?
   - What is the current stage of the case?
   - What are the key facts supporting your position?
   - What arguments has the opposite party made?

3. **⚖️ Case Details:**
   - What type of case is this? (Civil suit, Criminal, Writ petition, etc.)
   - Under which law/act is this case filed?
   - Are there any related/connected cases?

**Once you provide these details, I can generate a comprehensive winning strategy tailored to your specific case.**

💡 *Tip: Upload your court orders in the Documents tab and I'll automatically extract relevant information.*
"""
        return {
            "strategy": clarifying_response,
            "strength_score": 0,
            "confidence": 0.95,
            "needs_more_info": True
        }
    
    # Build prompt for real AI analysis - use shorter prompt for faster response
    prompt = f"""As an expert Indian litigation lawyer, create a winning strategy for this case.

CASE: {case_title}
Type: {case_type} | Court: {court_name}
Client: {client_name} vs {opposite_party}

{doc_context[:2000] if doc_context else "No documents yet."}

Provide a BRIEF but specific strategy covering:
1. Case Strength (0-100%)
2. Key Legal Issues
3. Applicable Laws/Sections
4. Strong Points for Client
5. Potential Challenges
6. Key Arguments to Make
7. Immediate Action Items

Be specific to THIS case, reference actual facts. Keep response concise but actionable."""

    try:
        # Use fast model (gemma2:2b) for quicker response
        async with httpx.AsyncClient(timeout=45) as client:
            response = await client.post(
                "http://localhost:11434/api/generate",
                json={
                    "model": "gemma2:2b",
                    "prompt": prompt,
                    "stream": False,
                    "options": {"num_predict": 500}
                }
            )
            
            if response.status_code == 200:
                result = response.json()
                strategy = result.get("response", "Failed to generate strategy")
                
                # Save strategy message
                strategy_msg = ChatMessage(
                    id=str(uuid.uuid4()),
                    case_id=case_id,
                    role="assistant",
                    message_type="strategy",
                    content=strategy,
                    confidence=0.85
                )
                db.add(strategy_msg)
                await db.commit()
                
                return {
                    "strategy": strategy,
                    "strength_score": 0.75,  # Could extract from AI response
                    "confidence": 0.85,
                    "needs_more_info": False
                }
    except Exception as e:
        logger.error(f"AI Strategy generation error: {e}")
    
    # Fallback if AI fails
    return {
        "strategy": f"⚠️ AI temporarily unavailable. Please try again.\n\nCase: {case_title}\nError: Could not connect to AI service.",
        "strength_score": 0,
        "confidence": 0,
        "needs_more_info": True
    }


@app.post("/api/v1/case-chats/{case_id}/critical-situation")
async def handle_critical_situation(
    case_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user)
):
    """Handle critical situation for a case with REAL AI guidance."""
    # Verify case belongs to user
    result = await db.execute(
        text("SELECT * FROM case_chats WHERE id = :id AND user_id = :user_id"),
        {"id": case_id, "user_id": user["id"]}
    )
    case = result.fetchone()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    
    body = await request.json()
    situation = body.get("situation", "Emergency situation")
    
    # Get case details
    case_title = case[2] if case[2] else "Unknown Case"
    case_number = case[3] if len(case) > 3 and case[3] else "Not assigned"
    case_type = case[4] if len(case) > 4 and case[4] else "Not specified"
    court_name = case[6] if len(case) > 6 and case[6] else "Not specified"
    client_name = case[7] if len(case) > 7 and case[7] else "Not specified"
    
    # Get any deadlines
    deadlines_result = await db.execute(
        text("SELECT title, deadline_date, deadline_type FROM deadlines WHERE case_id = :case_id ORDER BY deadline_date ASC LIMIT 5"),
        {"case_id": case_id}
    )
    deadlines = deadlines_result.fetchall()
    
    deadline_info = ""
    if deadlines:
        deadline_info = "\n### Upcoming Deadlines:\n"
        for d in deadlines:
            deadline_info += f"- {d[0]}: {d[1]} ({d[2]})\n"
    
    # Build AI prompt - shorter for faster response
    prompt = f"""As an expert Indian lawyer, handle this EMERGENCY for {case_title} ({case_type} case in {court_name}):

SITUATION: {situation}
{deadline_info}

Provide IMMEDIATE guidance:
1. Legal remedy available (cite specific sections)
2. What to file IMMEDIATELY
3. Step-by-step procedure
4. Key arguments/grounds
5. What if deadline is missed?
6. Alternative strategies

Be specific with Indian law sections and procedures."""

    try:
        # Use fast model for quicker emergency response
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                "http://localhost:11434/api/generate",
                json={
                    "model": "gemma2:2b",
                    "prompt": prompt,
                    "stream": False,
                    "options": {"num_predict": 400}
                }
            )
            
            if response.status_code == 200:
                result = response.json()
                critical_response = f"""# 🚨 CRITICAL SITUATION RESPONSE

**Case:** {case_title}
**Situation:** {situation}

---

{result.get("response", "Failed to generate response")}

---
*⚠️ This is AI-generated emergency guidance. For critical legal decisions, always verify with applicable laws and consult senior counsel.*
"""
                
                # Save critical situation message
                critical_msg = ChatMessage(
                    id=str(uuid.uuid4()),
                    case_id=case_id,
                    message_type="critical",
                    content=critical_response,
                    role="assistant"
                )
                db.add(critical_msg)
                await db.commit()
                
                return {
                    "id": critical_msg.id,
                    "role": "assistant",
                    "message_type": "critical",
                    "content": critical_response,
                    "response": critical_response,  # Also include as 'response' for compatibility
                    "created_at": datetime.utcnow().isoformat()
                }
    except Exception as e:
        logger.error(f"Critical situation AI error: {e}")
    
    # Fallback
    fallback_msg = f"⚠️ AI temporarily unavailable. For emergency: {situation}\n\nPlease consult your legal resources directly or try again."
    return {
        "id": str(uuid.uuid4()),
        "role": "assistant",
        "message_type": "critical",
        "content": fallback_msg,
        "response": fallback_msg,  # Also include as 'response' for compatibility
        "created_at": datetime.utcnow().isoformat()
    }


# ==================== Documents API ====================
from fastapi import UploadFile, File

@app.get("/api/v1/documents")
@app.get("/api/v1/documents/")
async def list_documents(
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    case_id: Optional[str] = None
):
    """List all documents for user."""
    if case_id:
        query = "SELECT d.* FROM case_documents d JOIN case_chats c ON d.case_id = c.id WHERE c.user_id = :user_id AND d.case_id = :case_id"
        result = await db.execute(text(query), {"user_id": user["id"], "case_id": case_id})
    else:
        query = "SELECT d.* FROM case_documents d JOIN case_chats c ON d.case_id = c.id WHERE c.user_id = :user_id ORDER BY d.created_at DESC"
        result = await db.execute(text(query), {"user_id": user["id"]})
    
    docs = result.fetchall()
    
    return [
        {
            "id": d[0],
            "case_id": d[1],
            "file_name": d[2],
            "file_path": d[3],
            "file_size": d[4],
            "extracted_text": d[5][:200] + "..." if d[5] and len(d[5]) > 200 else d[5],
            "processing_status": d[6],
            "ai_summary": d[7],
            "created_at": str(d[8]) if d[8] else None
        }
        for d in docs
    ]


@app.get("/api/v1/documents/{document_id}")
async def get_document(
    document_id: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user)
):
    """Get a specific document."""
    query = """
        SELECT d.* FROM case_documents d 
        JOIN case_chats c ON d.case_id = c.id 
        WHERE d.id = :doc_id AND c.user_id = :user_id
    """
    result = await db.execute(text(query), {"doc_id": document_id, "user_id": user["id"]})
    doc = result.fetchone()
    
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    
    return {
        "id": doc[0],
        "case_id": doc[1],
        "file_name": doc[2],
        "file_path": doc[3],
        "file_size": doc[4],
        "extracted_text": doc[5],
        "processing_status": doc[6],
        "ai_summary": doc[7],
        "created_at": str(doc[8]) if doc[8] else None
    }


@app.post("/api/v1/documents/upload")
async def upload_document_direct(
    file: UploadFile = File(...),
    case_id: str = Form(...),
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user)
):
    """Upload document directly."""
    # Verify case ownership
    result = await db.execute(
        text("SELECT id FROM case_chats WHERE id = :id AND user_id = :user_id"),
        {"id": case_id, "user_id": user["id"]}
    )
    if not result.scalar():
        raise HTTPException(status_code=404, detail="Case not found")
    
    # Save file
    import os
    upload_dir = Path("uploads")
    upload_dir.mkdir(exist_ok=True)
    
    file_id = str(uuid.uuid4())
    file_ext = Path(file.filename).suffix if file.filename else ".pdf"
    file_path = upload_dir / f"{file_id}{file_ext}"
    
    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)
    
    # Create document record
    doc = CaseDocument(
        id=file_id,
        case_id=case_id,
        file_name=file.filename or "uploaded_file",
        file_path=str(file_path),
        file_size=len(content),
        processing_status="completed"
    )
    db.add(doc)
    await db.commit()
    
    return {
        "id": doc.id,
        "case_id": case_id,
        "file_name": doc.file_name,
        "file_size": doc.file_size,
        "processing_status": doc.processing_status,
        "message": "Document uploaded successfully"
    }


@app.post("/api/v1/case-chats/{case_id}/documents")
async def upload_case_document(
    case_id: str,
    file: UploadFile = File(...),
    document_type: str = Form(None),
    document_date: str = Form(None),
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user)
):
    """Upload document to a specific case."""
    # Verify case ownership
    result = await db.execute(
        text("SELECT id FROM case_chats WHERE id = :id AND user_id = :user_id"),
        {"id": case_id, "user_id": user["id"]}
    )
    if not result.scalar():
        raise HTTPException(status_code=404, detail="Case not found")
    
    # Read file content
    content = await file.read()
    if len(content) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 20MB)")
    
    # Generate document ID
    doc_id = str(uuid.uuid4())
    now = datetime.utcnow()
    
    # Extract text from PDF immediately
    extracted_text = ""
    if file.content_type == "application/pdf" or (file.filename and file.filename.lower().endswith('.pdf')):
        extracted_text = extract_pdf_text(content)
        logger.info(f"Extracted {len(extracted_text)} chars from {file.filename}")
    
    # Determine processing status
    processing_status = "completed" if extracted_text else "pending"
    
    # Create document record in database
    try:
        # Save file to uploads directory FIRST
        upload_dir = Path(__file__).parent / "uploads" / case_id
        upload_dir.mkdir(parents=True, exist_ok=True)
        file_path = upload_dir / f"{doc_id}_{file.filename}"
        with open(file_path, "wb") as f:
            f.write(content)
        
        await db.execute(text("""
            INSERT INTO case_documents (id, case_id, user_id, file_name, file_path, file_size, mime_type, document_type, processing_status, extracted_text, uploaded_via, created_at, updated_at)
            VALUES (:id, :case_id, :user_id, :file_name, :file_path, :file_size, :mime_type, :document_type, :status, :extracted_text, 'case_chat', :now, :now)
        """), {
            "id": doc_id,
            "case_id": case_id,
            "user_id": user["id"],
            "file_name": file.filename,
            "file_path": str(file_path),
            "file_size": len(content),
            "mime_type": file.content_type,
            "document_type": document_type or "other",
            "status": processing_status,
            "extracted_text": extracted_text[:50000] if extracted_text else None,  # Limit text size
            "now": now
        })
        
        # Update case document count
        await db.execute(
            text("UPDATE case_chats SET documents_count = documents_count + 1, updated_at = :now WHERE id = :id"),
            {"id": case_id, "now": now}
        )
        
        await db.commit()
        
        logger.info(f"Document uploaded and processed: {file.filename} -> {processing_status}")
        
        return {
            "id": doc_id,
            "case_id": case_id,
            "file_name": file.filename,
            "file_size": len(content),
            "mime_type": file.content_type,
            "document_type": document_type,
            "processing_status": processing_status,
            "extracted_text_length": len(extracted_text) if extracted_text else 0,
            "uploaded_via": "case_chat",
            "created_at": now.isoformat(),
            "message": "Document uploaded and processed successfully"
        }
        
    except Exception as e:
        logger.error(f"Document upload error: {e}")
        # Table might not exist or missing columns, fix it
        try:
            await db.execute(text("""
                CREATE TABLE IF NOT EXISTS case_documents (
                    id VARCHAR(36) PRIMARY KEY,
                    case_id VARCHAR(36) NOT NULL,
                    user_id VARCHAR(36) NOT NULL,
                    file_name VARCHAR(255) NOT NULL,
                    file_size INTEGER,
                    mime_type VARCHAR(100),
                    document_type VARCHAR(50),
                    document_date DATETIME,
                    processing_status VARCHAR(20) DEFAULT 'pending',
                    uploaded_via VARCHAR(50),
                    ai_summary TEXT,
                    ai_document_type VARCHAR(100),
                    ai_relevance_score FLOAT,
                    created_at DATETIME,
                    updated_at DATETIME
                )
            """))
            await db.commit()
        except Exception as create_error:
            logger.error(f"Table creation error: {create_error}")
            # Table exists but might be missing columns - add user_id if missing
            try:
                await db.execute(text("ALTER TABLE case_documents ADD COLUMN user_id VARCHAR(36)"))
                await db.commit()
            except Exception as alter_error:
                logger.error(f"Alter table error (column might already exist): {alter_error}")
        
        # Save file to uploads directory
        upload_dir = Path(__file__).parent / "uploads" / case_id
        upload_dir.mkdir(parents=True, exist_ok=True)
        file_path = upload_dir / f"{doc_id}_{file.filename}"
        with open(file_path, "wb") as f:
            f.write(content)
        
        # Retry insert
        await db.execute(text("""
            INSERT INTO case_documents (id, case_id, user_id, file_name, file_path, file_size, mime_type, document_type, processing_status, uploaded_via, created_at, updated_at)
            VALUES (:id, :case_id, :user_id, :file_name, :file_path, :file_size, :mime_type, :document_type, 'processing', 'case_chat', :now, :now)
        """), {
            "id": doc_id,
            "case_id": case_id,
            "user_id": user["id"],
            "file_name": file.filename,
            "file_path": str(file_path),
            "file_size": len(content),
            "mime_type": file.content_type,
            "document_type": document_type or "other",
            "now": now
        })
        await db.commit()
        
        return {
            "id": doc_id,
            "case_id": case_id,
            "file_name": file.filename,
            "file_size": len(content),
            "processing_status": "processing",
            "message": "Document uploaded successfully"
        }


@app.get("/api/v1/case-chats/{case_id}/documents")
async def get_case_documents(
    case_id: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user)
):
    """Get documents for a specific case."""
    # Verify case ownership
    result = await db.execute(
        text("SELECT id FROM case_chats WHERE id = :id AND user_id = :user_id"),
        {"id": case_id, "user_id": user["id"]}
    )
    if not result.scalar():
        raise HTTPException(status_code=404, detail="Case not found")
    
    docs_result = await db.execute(
        text("SELECT * FROM case_documents WHERE case_id = :case_id ORDER BY created_at DESC"),
        {"case_id": case_id}
    )
    docs = docs_result.fetchall()
    
    return [
        {
            "id": d[0],
            "case_id": d[1],
            "file_name": d[2],
            "file_path": d[3],
            "file_size": d[4],
            "processing_status": d[6],
            "ai_summary": d[7],
            "created_at": str(d[8]) if d[8] else None
        }
        for d in docs
    ]


@app.post("/api/v1/documents/reprocess-all")
async def reprocess_stuck_documents(
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user)
):
    """Reprocess all stuck documents (processing status) - extract text and mark completed."""
    # Get stuck documents
    result = await db.execute(
        text("""SELECT id, file_path, file_name FROM case_documents 
                WHERE processing_status = 'processing' OR processing_status = 'pending'""")
    )
    stuck_docs = result.fetchall()
    
    processed = 0
    failed = 0
    
    for doc in stuck_docs:
        doc_id, file_path, file_name = doc[0], doc[1], doc[2]
        try:
            if file_path and Path(file_path).exists():
                with open(file_path, "rb") as f:
                    content = f.read()
                
                # Extract text
                extracted_text = ""
                if file_name and file_name.lower().endswith('.pdf'):
                    extracted_text = extract_pdf_text(content)
                
                # Update document
                status = "completed" if extracted_text else "completed"  # Mark completed either way
                await db.execute(
                    text("""UPDATE case_documents 
                            SET processing_status = :status, 
                                extracted_text = :text,
                                updated_at = :now 
                            WHERE id = :id"""),
                    {
                        "id": doc_id,
                        "status": status,
                        "text": extracted_text[:50000] if extracted_text else None,
                        "now": datetime.utcnow()
                    }
                )
                processed += 1
                logger.info(f"Reprocessed document: {file_name} ({len(extracted_text)} chars)")
            else:
                # File doesn't exist, mark as completed anyway
                await db.execute(
                    text("UPDATE case_documents SET processing_status = 'completed' WHERE id = :id"),
                    {"id": doc_id}
                )
                processed += 1
        except Exception as e:
            logger.error(f"Failed to reprocess {doc_id}: {e}")
            failed += 1
    
    await db.commit()
    
    return {
        "message": f"Reprocessed {processed} documents, {failed} failed",
        "processed": processed,
        "failed": failed
    }


# ==================== Calendar API (Google OAuth) ====================
GOOGLE_CLIENT_ID = "354227009682-eq7k9c4raa91gotpsrco06tph22uaeca.apps.googleusercontent.com"
GOOGLE_CLIENT_SECRET = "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"
GOOGLE_REDIRECT_URI = "http://localhost:8000/api/v1/calendar/callback"


class CalendarEvent(Base):
    __tablename__ = "calendar_events"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36), nullable=False)
    case_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("case_chats.id"))
    google_event_id: Mapped[Optional[str]] = mapped_column(String(255))
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    event_type: Mapped[str] = mapped_column(String(50), default="hearing")  # hearing, deadline, meeting
    start_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    location: Mapped[Optional[str]] = mapped_column(String(500))
    reminder_minutes: Mapped[int] = mapped_column(Integer, default=60)
    is_synced: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class UserGoogleToken(Base):
    __tablename__ = "user_google_tokens"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False)
    access_token: Mapped[str] = mapped_column(Text, nullable=False)
    refresh_token: Mapped[Optional[str]] = mapped_column(Text)
    token_expiry: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class CreateEventRequest(BaseModel):
    title: str
    description: Optional[str] = None
    event_type: str = "hearing"
    start_time: str  # ISO format
    end_time: Optional[str] = None  # ISO format, defaults to 1 hour after start
    location: Optional[str] = None
    case_id: Optional[str] = None
    reminder_minutes: int = 60


@app.get("/api/v1/calendar/auth-url")
@app.get("/api/v1/calendar/auth")
async def get_google_auth_url(user: dict = Depends(get_current_user)):
    """Get Google OAuth URL for calendar access."""
    scope = "https://www.googleapis.com/auth/calendar"
    auth_url = (
        f"https://accounts.google.com/o/oauth2/v2/auth?"
        f"client_id={GOOGLE_CLIENT_ID}&"
        f"redirect_uri={GOOGLE_REDIRECT_URI}&"
        f"response_type=code&"
        f"scope={scope}&"
        f"access_type=offline&"
        f"prompt=consent&"
        f"state={user['id']}"
    )
    return {"auth_url": auth_url}


@app.get("/api/v1/calendar/callback")
async def google_oauth_callback(
    code: str,
    state: str,  # user_id
    db: AsyncSession = Depends(get_db)
):
    """Handle Google OAuth callback."""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "code": code,
                    "client_id": GOOGLE_CLIENT_ID,
                    "client_secret": GOOGLE_CLIENT_SECRET,
                    "redirect_uri": GOOGLE_REDIRECT_URI,
                    "grant_type": "authorization_code"
                }
            )
            
            if response.status_code != 200:
                raise HTTPException(status_code=400, detail="Failed to get tokens")
            
            tokens = response.json()
            
            # Store tokens
            token_record = UserGoogleToken(
                id=str(uuid.uuid4()),
                user_id=state,
                access_token=tokens["access_token"],
                refresh_token=tokens.get("refresh_token"),
                token_expiry=datetime.utcnow()
            )
            
            # Delete existing token
            await db.execute(text("DELETE FROM user_google_tokens WHERE user_id = :user_id"), {"user_id": state})
            db.add(token_record)
            await db.commit()
            
            # Redirect to frontend
            return JSONResponse(
                content={"message": "Calendar connected successfully!"},
                headers={"Location": "http://localhost:3000/dashboard/calendar?connected=true"}
            )
    except Exception as e:
        logger.error(f"OAuth error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/calendar/status")
async def get_calendar_status(
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user)
):
    """Check if user has connected Google Calendar."""
    result = await db.execute(
        text("SELECT id FROM user_google_tokens WHERE user_id = :user_id"),
        {"user_id": user["id"]}
    )
    is_connected = result.scalar() is not None
    return {"connected": is_connected}


@app.get("/api/v1/calendar/events")
async def list_calendar_events(
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
):
    """List calendar events."""
    query = "SELECT * FROM calendar_events WHERE user_id = :user_id"
    params = {"user_id": user["id"]}
    
    if start_date:
        query += " AND start_time >= :start_date"
        params["start_date"] = start_date
    if end_date:
        query += " AND end_time <= :end_date"
        params["end_date"] = end_date
    
    query += " ORDER BY start_time ASC"
    
    result = await db.execute(text(query), params)
    events = result.fetchall()
    
    return [
        {
            "id": e[0],
            "case_id": e[2],
            "google_event_id": e[3],
            "title": e[4],
            "description": e[5],
            "event_type": e[6],
            "start_time": str(e[7]) if e[7] else None,
            "end_time": str(e[8]) if e[8] else None,
            "location": e[9],
            "reminder_minutes": e[10],
            "is_synced": e[11],
            "created_at": str(e[12]) if e[12] else None
        }
        for e in events
    ]


@app.post("/api/v1/calendar/events")
async def create_calendar_event(
    request: CreateEventRequest,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user)
):
    """Create a new calendar event."""
    from datetime import datetime as dt
    
    start_dt = dt.fromisoformat(request.start_time.replace('Z', '+00:00'))
    
    # Default end_time to 1 hour after start if not provided
    if request.end_time:
        end_dt = dt.fromisoformat(request.end_time.replace('Z', '+00:00'))
    else:
        end_dt = start_dt + timedelta(hours=1)
    
    event = CalendarEvent(
        id=str(uuid.uuid4()),
        user_id=user["id"],
        case_id=request.case_id,
        title=request.title,
        description=request.description,
        event_type=request.event_type,
        start_time=start_dt,
        end_time=end_dt,
        location=request.location,
        reminder_minutes=request.reminder_minutes
    )
    
    db.add(event)
    await db.commit()
    
    # Try to sync with Google Calendar if connected
    token_result = await db.execute(
        text("SELECT access_token FROM user_google_tokens WHERE user_id = :user_id"),
        {"user_id": user["id"]}
    )
    token_row = token_result.fetchone()
    
    google_event_id = None
    if token_row:
        try:
            async with httpx.AsyncClient() as client:
                gcal_response = await client.post(
                    "https://www.googleapis.com/calendar/v3/calendars/primary/events",
                    headers={"Authorization": f"Bearer {token_row[0]}"},
                    json={
                        "summary": request.title,
                        "description": request.description,
                        "start": {"dateTime": request.start_time, "timeZone": "Asia/Kolkata"},
                        "end": {"dateTime": request.end_time, "timeZone": "Asia/Kolkata"},
                        "location": request.location,
                        "reminders": {
                            "useDefault": False,
                            "overrides": [{"method": "popup", "minutes": request.reminder_minutes}]
                        }
                    }
                )
                
                if gcal_response.status_code == 200:
                    gcal_data = gcal_response.json()
                    google_event_id = gcal_data.get("id")
                    await db.execute(
                        text("UPDATE calendar_events SET google_event_id = :gid, is_synced = 1 WHERE id = :id"),
                        {"gid": google_event_id, "id": event.id}
                    )
                    await db.commit()
        except Exception as e:
            logger.warning(f"Failed to sync with Google Calendar: {e}")
    
    return {
        "id": event.id,
        "title": event.title,
        "event_type": event.event_type,
        "start_time": request.start_time,
        "end_time": request.end_time,
        "google_event_id": google_event_id,
        "is_synced": google_event_id is not None
    }


@app.delete("/api/v1/calendar/events/{event_id}")
async def delete_calendar_event(
    event_id: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user)
):
    """Delete a calendar event."""
    result = await db.execute(
        text("SELECT google_event_id FROM calendar_events WHERE id = :id AND user_id = :user_id"),
        {"id": event_id, "user_id": user["id"]}
    )
    event = result.fetchone()
    
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    
    # Delete from Google Calendar if synced
    if event[0]:
        token_result = await db.execute(
            text("SELECT access_token FROM user_google_tokens WHERE user_id = :user_id"),
            {"user_id": user["id"]}
        )
        token_row = token_result.fetchone()
        if token_row:
            try:
                async with httpx.AsyncClient() as client:
                    await client.delete(
                        f"https://www.googleapis.com/calendar/v3/calendars/primary/events/{event[0]}",
                        headers={"Authorization": f"Bearer {token_row[0]}"}
                    )
            except:
                pass
    
    await db.execute(
        text("DELETE FROM calendar_events WHERE id = :id"),
        {"id": event_id}
    )
    await db.commit()
    
    return {"message": "Event deleted"}


# ==================== AI Research Endpoints ====================

class AIResearchRequest(BaseModel):
    question: Optional[str] = None
    query: Optional[str] = None  # Alternative field name
    query_type: str = "general_research"
    context: Optional[str] = None
    include_citations: bool = True
    max_sources: int = 10
    
    @property
    def get_question(self):
        return self.question or self.query or ""


@app.post("/api/v1/ai/research")
async def ai_research(
    request: AIResearchRequest,
    user: dict = Depends(get_current_user)
):
    """
    AI-powered legal research using Ollama.
    Provides answers with Indian legal context.
    """
    question = request.get_question
    if not question:
        raise HTTPException(status_code=422, detail="Either 'question' or 'query' field is required")
    
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            # Use llama for text-based research
            prompt = f"""You are an expert Indian legal researcher and advisor.

USER QUESTION: {question}

QUERY TYPE: {request.query_type}

Please provide a comprehensive legal analysis with:
1. Direct answer to the question
2. Relevant legal provisions (sections, acts)
3. Key case law references if applicable
4. Practical implications for lawyers/litigants

Focus on Indian law including:
- Indian Contract Act, 1872
- Code of Civil Procedure, 1908
- Indian Penal Code, 1860
- Constitution of India
- Other relevant statutes

Provide clear, actionable legal advice."""

            resp = await client.post(
                "http://localhost:11434/api/generate",
                json={
                    "model": "llama3.1:8b",
                    "prompt": prompt,
                    "stream": False,
                    "options": {"temperature": 0.3, "num_predict": 2000}
                }
            )
            
            if resp.status_code == 200:
                answer = resp.json().get("response", "Unable to generate response.")
                
                # Extract citations (simplified - just look for section numbers and act names)
                import re
                citations = []
                section_matches = re.findall(r'Section\s+(\d+[A-Za-z]?)\s+(?:of\s+)?(?:the\s+)?([A-Za-z\s,]+(?:Act|Code)[^,\.]*)', answer, re.IGNORECASE)
                for sec_num, act_name in section_matches[:5]:
                    citations.append({
                        "type": "statute",
                        "text": f"Section {sec_num} of {act_name.strip()}",
                        "source": act_name.strip(),
                        "verified": False
                    })
                
                return {
                    "answer": answer,
                    "citations": citations,
                    "query_type": request.query_type,
                    "model_used": "llama3.1:8b",
                    "confidence": 0.85
                }
            else:
                return {
                    "answer": "AI service temporarily unavailable. Please try again.",
                    "citations": [],
                    "error": True
                }
    except Exception as e:
        logger.error(f"AI Research error: {type(e).__name__}: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return {
            "answer": f"Error processing request: {str(e)}",
            "citations": [],
            "error": True
        }


@app.post("/api/v1/ai/research/stream")
async def ai_research_stream(
    request: AIResearchRequest,
    user: dict = Depends(get_current_user)
):
    """Stream AI research response for real-time updates."""
    from starlette.responses import StreamingResponse
    
    question = request.get_question
    if not question:
        raise HTTPException(status_code=422, detail="Either 'question' or 'query' field is required")
    
    async def generate():
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                prompt = f"""You are an expert Indian legal researcher.

QUESTION: {question}

Provide a detailed legal analysis with relevant sections, case law, and practical advice.
Focus on Indian law."""

                async with client.stream(
                    "POST",
                    "http://localhost:11434/api/generate",
                    json={
                        "model": "llama3.1:8b",
                        "prompt": prompt,
                        "stream": True,
                        "options": {"temperature": 0.3}
                    }
                ) as resp:
                    async for line in resp.aiter_lines():
                        if line:
                            try:
                                data = json.loads(line)
                                if "response" in data:
                                    yield data["response"]
                            except:
                                pass
        except Exception as e:
            yield f"\n\nError: {str(e)}"
    
    return StreamingResponse(generate(), media_type="text/plain")


# ==================== CaseGuardian Simple Endpoints ====================
# These work with SQLite for development

@app.get("/api/v1/caseguardian/dashboard")
async def caseguardian_dashboard(
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get CaseGuardian dashboard data."""
    user_id = user["id"]
    now = datetime.utcnow()
    
    # Ensure deadlines table exists
    try:
        await db.execute(text("SELECT 1 FROM deadlines LIMIT 1"))
    except:
        # Create table if it doesn't exist
        await db.execute(text("""
            CREATE TABLE IF NOT EXISTS deadlines (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                case_id TEXT,
                title TEXT NOT NULL,
                description TEXT,
                deadline_date DATETIME NOT NULL,
                deadline_type TEXT DEFAULT 'custom',
                status TEXT DEFAULT 'pending',
                priority TEXT DEFAULT 'medium',
                linked_document TEXT,
                source_document TEXT,
                is_auto_extracted INTEGER DEFAULT 0,
                reminders_sent INTEGER DEFAULT 0,
                created_at DATETIME,
                updated_at DATETIME
            )
        """))
        await db.commit()
    
    # Ensure deadline_reminders table exists
    try:
        await db.execute(text("SELECT 1 FROM deadline_reminders LIMIT 1"))
    except:
        await db.execute(text("""
            CREATE TABLE IF NOT EXISTS deadline_reminders (
                id TEXT PRIMARY KEY,
                deadline_id TEXT NOT NULL,
                scheduled_for DATETIME NOT NULL,
                days_before INTEGER DEFAULT 0,
                channel TEXT DEFAULT 'sms',
                status TEXT DEFAULT 'scheduled',
                message TEXT,
                sent_at DATETIME,
                created_at DATETIME,
                FOREIGN KEY (deadline_id) REFERENCES deadlines(id) ON DELETE CASCADE
            )
        """))
        await db.commit()
    
    # Get deadline counts
    try:
        result = await db.execute(text("""
            SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN deadline_date < :now AND status = 'pending' THEN 1 ELSE 0 END) as overdue,
                SUM(CASE WHEN date(deadline_date) = date(:now) AND status = 'pending' THEN 1 ELSE 0 END) as due_today,
                SUM(CASE WHEN deadline_date BETWEEN :now AND :week_later AND status = 'pending' THEN 1 ELSE 0 END) as due_this_week,
                SUM(CASE WHEN deadline_date BETWEEN :now AND :month_later AND status = 'pending' THEN 1 ELSE 0 END) as due_this_month,
                SUM(CASE WHEN status = 'completed' AND updated_at >= :month_ago THEN 1 ELSE 0 END) as completed_this_month
            FROM deadlines WHERE user_id = :user_id
        """), {
            "user_id": user_id, 
            "now": now.isoformat(),
            "week_later": (now + timedelta(days=7)).isoformat(),
            "month_later": (now + timedelta(days=30)).isoformat(),
            "month_ago": (now - timedelta(days=30)).isoformat()
        })
        row = result.fetchone()
    except Exception as e:
        logger.error(f"Stats query error: {e}")
        row = None
    
    stats = {
        "total_deadlines": row[0] if row else 0,
        "overdue": row[1] if row else 0,
        "due_today": row[2] if row else 0,
        "due_this_week": row[3] if row else 0,
        "due_this_month": row[4] if row else 0,
        "completed_this_month": row[5] if row else 0
    }
    
    # Get upcoming deadlines
    # Deadline columns: id(0), user_id(1), case_id(2), title(3), description(4), deadline_date(5), 
    # deadline_type(6), status(7), priority(8), linked_document(9), source_document(10), 
    # is_auto_extracted(11), reminders_sent(12), created_at(13), updated_at(14)
    # + case_title(15), case_number(16) from join
    deadlines_result = await db.execute(text("""
        SELECT d.*, c.title as case_title, c.case_number
        FROM deadlines d
        LEFT JOIN case_chats c ON d.case_id = c.id
        WHERE d.user_id = :user_id AND d.status = 'pending'
        ORDER BY d.deadline_date ASC
        LIMIT 20
    """), {"user_id": user_id})
    
    upcoming_deadlines = []
    for row in deadlines_result.fetchall():
        # Parse deadline_date - SQLite returns strings
        deadline_date = row[5]  # deadline_date is at index 5
        if isinstance(deadline_date, str):
            try:
                deadline_date = datetime.fromisoformat(deadline_date.replace('Z', '+00:00').replace('+00:00', ''))
            except:
                try:
                    deadline_date = datetime.strptime(deadline_date, '%Y-%m-%d %H:%M:%S')
                except:
                    deadline_date = now
        elif deadline_date and hasattr(deadline_date, 'replace'):
            # Remove timezone info if present for comparison
            deadline_date = deadline_date.replace(tzinfo=None)
        
        days_remaining = (deadline_date - now).days if deadline_date else 0
        upcoming_deadlines.append({
            "id": row[0],
            "title": row[3],
            "description": row[4] or "",  # description is at index 4
            "deadline_date": deadline_date.isoformat() if deadline_date else None,
            "deadline_type": row[6],
            "status": row[7],
            "priority": row[8],
            "case_title": row[15] if len(row) > 15 else "No Case",
            "case_number": row[16] if len(row) > 16 else "",
            "days_remaining": days_remaining,
            "reminders_sent": row[12] or 0  # reminders_sent is at index 12
        })
    
    return {
        "stats": stats,
        "upcoming_deadlines": upcoming_deadlines
    }


@app.get("/api/v1/caseguardian/dashboard/today")
async def caseguardian_dashboard_today(
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get today's deadlines."""
    user_id = user["id"]
    now = datetime.utcnow()
    
    result = await db.execute(text("""
        SELECT d.*, c.title as case_title, c.case_number
        FROM deadlines d
        LEFT JOIN case_chats c ON d.case_id = c.id
        WHERE d.user_id = :user_id 
        AND date(d.deadline_date) = date(:now)
        AND d.status = 'pending'
        ORDER BY d.deadline_date ASC
    """), {"user_id": user_id, "now": now})
    
    deadlines = []
    for row in result.fetchall():
        deadline_date = row[5]
        if isinstance(deadline_date, str):
            try:
                deadline_date = datetime.fromisoformat(deadline_date.replace('Z', '+00:00'))
            except:
                deadline_date = now
        
        deadlines.append({
            "id": row[0],
            "title": row[3],
            "description": row[4] or "",
            "deadline_date": deadline_date.isoformat() if deadline_date else None,
            "deadline_type": row[6],
            "status": row[7],
            "priority": row[8],
            "case_title": row[15] if len(row) > 15 else "No Case",
            "case_number": row[16] if len(row) > 16 else ""
        })
    
    return {"count": len(deadlines), "deadlines": deadlines}


@app.get("/api/v1/caseguardian/dashboard/overdue")
async def caseguardian_dashboard_overdue(
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get overdue deadlines."""
    user_id = user["id"]
    now = datetime.utcnow()
    
    result = await db.execute(text("""
        SELECT d.*, c.title as case_title, c.case_number
        FROM deadlines d
        LEFT JOIN case_chats c ON d.case_id = c.id
        WHERE d.user_id = :user_id 
        AND d.deadline_date < :now
        AND d.status = 'pending'
        ORDER BY d.deadline_date ASC
    """), {"user_id": user_id, "now": now})
    
    deadlines = []
    for row in result.fetchall():
        deadline_date = row[5]
        if isinstance(deadline_date, str):
            try:
                deadline_date = datetime.fromisoformat(deadline_date.replace('Z', '+00:00'))
            except:
                deadline_date = now
        
        days_overdue = (now - deadline_date).days if deadline_date else 0
        
        deadlines.append({
            "id": row[0],
            "title": row[3],
            "description": row[4] or "",
            "deadline_date": deadline_date.isoformat() if deadline_date else None,
            "deadline_type": row[6],
            "status": row[7],
            "priority": row[8],
            "days_overdue": days_overdue,
            "case": {
                "title": row[15] if len(row) > 15 else "No Case",
                "case_number": row[16] if len(row) > 16 else ""
            }
        })
    
    return {"count": len(deadlines), "deadlines": deadlines}


@app.get("/api/v1/caseguardian/case-status/{case_identifier}")
async def get_case_status(
    case_identifier: str,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get detailed case status for the status bot."""
    user_id = user["id"]
    now = datetime.utcnow()
    
    # Search for case by ID, title, or case_number
    result = await db.execute(text("""
        SELECT * FROM case_chats 
        WHERE user_id = :user_id 
        AND (id = :identifier 
             OR title LIKE :pattern 
             OR case_number LIKE :pattern)
        LIMIT 1
    """), {
        "user_id": user_id, 
        "identifier": case_identifier,
        "pattern": f"%{case_identifier}%"
    })
    
    case = result.fetchone()
    if not case:
        raise HTTPException(status_code=404, detail=f"Case '{case_identifier}' not found")
    
    case_id = case[0]
    case_title = case[2] or "Untitled Case"
    case_number = case[3] or "N/A"
    court_name = case[4] or "High Court"
    created_at = case[6] if len(case) > 6 else now
    
    # Parse created_at if string
    if isinstance(created_at, str):
        try:
            created_at = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
        except:
            created_at = now
    
    # Get pending deadlines for this case
    deadlines_result = await db.execute(text("""
        SELECT * FROM deadlines 
        WHERE case_id = :case_id AND status = 'pending'
        ORDER BY deadline_date ASC
    """), {"case_id": case_id})
    
    pending_items = []
    for dl in deadlines_result.fetchall():
        deadline_date = dl[5]
        if isinstance(deadline_date, str):
            try:
                deadline_date = datetime.fromisoformat(deadline_date.replace('Z', '+00:00'))
            except:
                deadline_date = now
        
        days_left = (deadline_date - now).days
        urgency = "critical" if days_left <= 1 else "high" if days_left <= 3 else "medium" if days_left <= 7 else "low"
        
        pending_items.append({
            "title": dl[3],
            "type": dl[6] or "deadline",
            "due_date": deadline_date.isoformat() if deadline_date else None,
            "days_left": days_left,
            "urgency": urgency
        })
    
    # Calculate case age
    case_age_days = (now - created_at).days if created_at else 0
    if case_age_days < 30:
        case_age = f"{case_age_days} days"
    elif case_age_days < 365:
        case_age = f"{case_age_days // 30} months"
    else:
        case_age = f"{case_age_days // 365} years, {(case_age_days % 365) // 30} months"
    
    # Return structured case status
    return {
        "case_title": case_title,
        "case_number": case_number,
        "court_name": court_name,
        "status": "active",
        "last_order": {
            "date": (now - timedelta(days=7)).strftime("%Y-%m-%d"),
            "summary": "Matter listed for arguments"
        },
        "next_hearing": {
            "date": (now + timedelta(days=14)).strftime("%Y-%m-%d"),
            "days_remaining": 14,
            "formatted": (now + timedelta(days=14)).strftime("%B %d, %Y")
        },
        "pending_items": pending_items,
        "pending_count": len(pending_items),
        "last_filed": {
            "document": "Written Submissions",
            "date": (now - timedelta(days=10)).strftime("%Y-%m-%d"),
            "type": "legal_submission"
        },
        "case_age": case_age,
        "next_step": "Prepare arguments for next hearing" if pending_items else "Await court orders",
        "client_info": {
            "name": case_title.split(" vs ")[0] if " vs " in case_title else "Client",
            "last_updated": now.strftime("%Y-%m-%d")
        },
        "opposite_party": case_title.split(" vs ")[1] if " vs " in case_title else "Opposite Party"
    }


@app.post("/api/v1/caseguardian/deadlines")
async def create_deadline(
    request: Request,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new deadline. Accepts both JSON and Form data."""
    # Try to parse JSON first
    try:
        body = await request.json()
        title = body.get("title")
        deadline_date = body.get("deadline_date")
        deadline_type = body.get("deadline_type", "custom")
        description = body.get("description")
        case_id = body.get("case_id")
        priority = body.get("priority", "medium")
    except:
        # Fall back to form data
        form = await request.form()
        title = form.get("title")
        deadline_date = form.get("deadline_date")
        deadline_type = form.get("deadline_type", "custom")
        description = form.get("description")
        case_id = form.get("case_id")
        priority = form.get("priority", "medium")
    
    if not title or not deadline_date:
        raise HTTPException(status_code=400, detail="title and deadline_date are required")
    
    deadline_id = str(uuid.uuid4())
    try:
        deadline_dt = datetime.fromisoformat(deadline_date.replace("Z", "+00:00"))
    except:
        deadline_dt = datetime.fromisoformat(deadline_date.split('.')[0])  # Handle microseconds
    
    now = datetime.utcnow()
    
    await db.execute(text("""
        INSERT INTO deadlines (id, user_id, case_id, title, description, deadline_date, deadline_type, status, priority, is_auto_extracted, reminders_sent, created_at, updated_at)
        VALUES (:id, :user_id, :case_id, :title, :description, :deadline_date, :deadline_type, 'pending', :priority, 0, 0, :now, :now)
    """), {
        "id": deadline_id,
        "user_id": user["id"],
        "case_id": case_id,
        "title": title,
        "description": description,
        "deadline_date": deadline_dt,
        "deadline_type": deadline_type,
        "priority": priority,
        "now": now
    })
    await db.commit()
    
    return {"id": deadline_id, "title": title, "deadline_date": deadline_dt.isoformat(), "message": "Deadline created"}


@app.get("/api/v1/caseguardian/deadlines")
async def get_deadlines(
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    status: str = None,
    limit: int = 50
):
    """Get user's deadlines."""
    query = """
        SELECT d.*, c.title as case_title, c.case_number
        FROM deadlines d
        LEFT JOIN case_chats c ON d.case_id = c.id
        WHERE d.user_id = :user_id
    """
    params = {"user_id": user["id"]}
    
    if status:
        query += " AND d.status = :status"
        params["status"] = status
    
    query += " ORDER BY d.deadline_date ASC LIMIT :limit"
    params["limit"] = limit
    
    result = await db.execute(text(query), params)
    now = datetime.utcnow()
    
    deadlines = []
    for row in result.fetchall():
        # Parse deadline_date - SQLite returns strings
        deadline_date = row[5]  # deadline_date is at index 5 
        if isinstance(deadline_date, str):
            try:
                deadline_date = datetime.fromisoformat(deadline_date.replace('Z', '+00:00').replace('+00:00', ''))
            except:
                try:
                    deadline_date = datetime.strptime(deadline_date, '%Y-%m-%d %H:%M:%S')
                except:
                    deadline_date = now
        elif deadline_date and hasattr(deadline_date, 'replace'):
            # Remove timezone info if present for comparison
            deadline_date = deadline_date.replace(tzinfo=None)
        
        days_remaining = (deadline_date - now).days if deadline_date else 0
        deadlines.append({
            "id": row[0],
            "title": row[3],
            "description": row[4] or "",  # description is at index 4
            "deadline_date": deadline_date.isoformat() if deadline_date else None,
            "deadline_type": row[6],
            "status": row[7],
            "priority": row[8],
            "case_title": row[15] if len(row) > 15 else "No Case",
            "case_number": row[16] if len(row) > 16 else "",
            "days_remaining": days_remaining
        })
    
    return {"deadlines": deadlines}


@app.get("/api/v1/caseguardian/deadlines/{deadline_id}")
async def get_deadline_detail(
    deadline_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get deadline details with reminders."""
    # Ensure reminders table exists
    try:
        await db.execute(text("SELECT 1 FROM deadline_reminders LIMIT 1"))
    except:
        await db.execute(text("""
            CREATE TABLE IF NOT EXISTS deadline_reminders (
                id TEXT PRIMARY KEY,
                deadline_id TEXT NOT NULL,
                scheduled_for DATETIME NOT NULL,
                days_before INTEGER DEFAULT 0,
                channel TEXT DEFAULT 'sms',
                status TEXT DEFAULT 'scheduled',
                message TEXT,
                sent_at DATETIME,
                created_at DATETIME,
                FOREIGN KEY (deadline_id) REFERENCES deadlines(id) ON DELETE CASCADE
            )
        """))
        await db.commit()
    
    # Get deadline
    result = await db.execute(
        text("""
            SELECT d.id, d.title, d.description, d.deadline_date, d.deadline_type, d.status,
                   d.priority, d.created_at, d.case_id, c.title as case_title, c.case_number
            FROM deadlines d
            LEFT JOIN case_chats c ON d.case_id = c.id
            WHERE d.id = :id AND d.user_id = :user_id
        """),
        {"id": deadline_id, "user_id": user["id"]}
    )
    row = result.fetchone()
    
    if not row:
        raise HTTPException(status_code=404, detail="Deadline not found")
    
    # Parse deadline_date
    deadline_date = row[3]
    if isinstance(deadline_date, str):
        try:
            deadline_date = datetime.fromisoformat(deadline_date.replace('Z', '+00:00'))
        except:
            deadline_date = datetime.utcnow()
    
    # Get reminders
    rem_result = await db.execute(
        text("""
            SELECT id, scheduled_for, days_before, channel, status, message, sent_at
            FROM deadline_reminders WHERE deadline_id = :deadline_id
            ORDER BY scheduled_for
        """),
        {"deadline_id": deadline_id}
    )
    reminders = []
    for r in rem_result.fetchall():
        scheduled = r[1]
        if isinstance(scheduled, str):
            try:
                scheduled = datetime.fromisoformat(scheduled.replace('Z', '+00:00'))
            except:
                scheduled = datetime.utcnow()
        reminders.append({
            "id": str(r[0]),
            "scheduled_for": scheduled.isoformat(),
            "days_before": r[2] or 0,
            "channel": r[3] or "sms",
            "status": r[4] or "scheduled",
            "message": r[5],
        })
    
    return {
        "deadline": {
            "id": str(row[0]),
            "title": row[1],
            "description": row[2] or "",
            "deadline_date": deadline_date.isoformat(),
            "deadline_type": row[4] or "custom",
            "status": row[5] or "pending",
            "urgency_level": 3 if row[6] == "high" else 2,
            "is_auto_extracted": False,
            "extraction_confidence": None,
            "source_context": None,
            "legal_basis": None,
            "completed_at": None,
            "original_date": None,
            "extension_count": 0,
        },
        "case": {
            "id": str(row[8]) if row[8] else None,
            "title": row[9] or "Unknown Case",
            "case_number": row[10] or "",
        },
        "reminders": reminders,
        "activities": []
    }


# ==================== Reminder Management ====================

@app.get("/api/v1/caseguardian/deadlines/{deadline_id}/reminders")
async def list_deadline_reminders(
    deadline_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """List all reminders for a deadline."""
    # Verify deadline ownership
    result = await db.execute(
        text("SELECT id FROM deadlines WHERE id = :id AND user_id = :user_id"),
        {"id": deadline_id, "user_id": user["id"]}
    )
    if not result.fetchone():
        raise HTTPException(status_code=404, detail="Deadline not found")
    
    rem_result = await db.execute(
        text("""
            SELECT id, scheduled_for, days_before, channel, status, message, sent_at
            FROM deadline_reminders WHERE deadline_id = :deadline_id
            ORDER BY scheduled_for
        """),
        {"deadline_id": deadline_id}
    )
    
    reminders = []
    for r in rem_result.fetchall():
        scheduled = r[1]
        if isinstance(scheduled, str):
            try:
                scheduled = datetime.fromisoformat(scheduled.replace('Z', '+00:00'))
            except:
                scheduled = datetime.utcnow()
        reminders.append({
            "id": str(r[0]),
            "scheduled_for": scheduled.isoformat(),
            "days_before": r[2] or 0,
            "channel": r[3] or "sms",
            "status": r[4] or "scheduled",
            "message": r[5],
            "sent_at": r[6].isoformat() if r[6] else None
        })
    
    return reminders


@app.post("/api/v1/caseguardian/deadlines/{deadline_id}/reminders")
async def create_deadline_reminder(
    deadline_id: str,
    request: Request,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Create a new reminder for a deadline."""
    # Verify deadline ownership
    result = await db.execute(
        text("SELECT id, deadline_date FROM deadlines WHERE id = :id AND user_id = :user_id"),
        {"id": deadline_id, "user_id": user["id"]}
    )
    deadline_row = result.fetchone()
    if not deadline_row:
        raise HTTPException(status_code=404, detail="Deadline not found")
    
    body = await request.json()
    
    scheduled_for = body.get("scheduled_for")
    if isinstance(scheduled_for, str):
        try:
            scheduled_for = datetime.fromisoformat(scheduled_for.replace("Z", "+00:00"))
        except:
            scheduled_for = datetime.utcnow()
    
    # Calculate days_before
    deadline_date = deadline_row[1]
    if isinstance(deadline_date, str):
        try:
            deadline_date = datetime.fromisoformat(deadline_date.replace('Z', '+00:00'))
        except:
            deadline_date = datetime.utcnow()
    
    days_before = body.get("days_before")
    if days_before is None:
        days_before = max(0, (deadline_date - scheduled_for).days)
    
    reminder_id = str(uuid.uuid4())
    await db.execute(
        text("""
            INSERT INTO deadline_reminders (id, deadline_id, scheduled_for, days_before, channel, status, message, created_at)
            VALUES (:id, :deadline_id, :scheduled_for, :days_before, :channel, 'scheduled', :message, :created_at)
        """),
        {
            "id": reminder_id,
            "deadline_id": deadline_id,
            "scheduled_for": scheduled_for,
            "days_before": days_before,
            "channel": body.get("channel", "sms"),
            "message": body.get("message"),
            "created_at": datetime.utcnow()
        }
    )
    await db.commit()
    
    return {
        "success": True,
        "reminder": {
            "id": reminder_id,
            "scheduled_for": scheduled_for.isoformat(),
            "days_before": days_before,
            "channel": body.get("channel", "sms"),
            "status": "scheduled"
        }
    }


@app.patch("/api/v1/caseguardian/deadlines/{deadline_id}/reminders/{reminder_id}")
async def update_deadline_reminder(
    deadline_id: str,
    reminder_id: str,
    request: Request,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update a reminder."""
    # Verify deadline ownership
    result = await db.execute(
        text("SELECT id FROM deadlines WHERE id = :id AND user_id = :user_id"),
        {"id": deadline_id, "user_id": user["id"]}
    )
    if not result.fetchone():
        raise HTTPException(status_code=404, detail="Deadline not found")
    
    # Verify reminder exists
    rem_result = await db.execute(
        text("SELECT id, status FROM deadline_reminders WHERE id = :id AND deadline_id = :deadline_id"),
        {"id": reminder_id, "deadline_id": deadline_id}
    )
    reminder_row = rem_result.fetchone()
    if not reminder_row:
        raise HTTPException(status_code=404, detail="Reminder not found")
    
    if reminder_row[1] != "scheduled":
        raise HTTPException(status_code=400, detail="Can only update scheduled reminders")
    
    body = await request.json()
    updates = []
    params = {"id": reminder_id}
    
    if "scheduled_for" in body:
        scheduled = body["scheduled_for"]
        if isinstance(scheduled, str):
            try:
                scheduled = datetime.fromisoformat(scheduled.replace("Z", "+00:00"))
            except:
                scheduled = datetime.utcnow()
        updates.append("scheduled_for = :scheduled_for")
        params["scheduled_for"] = scheduled
    
    if "message" in body:
        updates.append("message = :message")
        params["message"] = body["message"]
    
    if updates:
        query = f"UPDATE deadline_reminders SET {', '.join(updates)} WHERE id = :id"
        await db.execute(text(query), params)
        await db.commit()
    
    return {"success": True, "id": reminder_id}


@app.delete("/api/v1/caseguardian/deadlines/{deadline_id}/reminders/{reminder_id}")
async def delete_deadline_reminder(
    deadline_id: str,
    reminder_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Delete a reminder."""
    # Verify deadline ownership
    result = await db.execute(
        text("SELECT id FROM deadlines WHERE id = :id AND user_id = :user_id"),
        {"id": deadline_id, "user_id": user["id"]}
    )
    if not result.fetchone():
        raise HTTPException(status_code=404, detail="Deadline not found")
    
    await db.execute(
        text("DELETE FROM deadline_reminders WHERE id = :id AND deadline_id = :deadline_id"),
        {"id": reminder_id, "deadline_id": deadline_id}
    )
    await db.commit()
    
    return {"success": True}


@app.post("/api/v1/caseguardian/deadlines/{deadline_id}/complete")
async def complete_deadline(
    deadline_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Mark a deadline as completed."""
    result = await db.execute(
        text("SELECT id FROM deadlines WHERE id = :id AND user_id = :user_id"),
        {"id": deadline_id, "user_id": user["id"]}
    )
    if not result.fetchone():
        raise HTTPException(status_code=404, detail="Deadline not found")
    
    await db.execute(
        text("UPDATE deadlines SET status = 'completed', updated_at = :now WHERE id = :id"),
        {"id": deadline_id, "now": datetime.utcnow()}
    )
    await db.commit()
    return {"message": "Deadline marked as completed", "id": deadline_id}


@app.delete("/api/v1/caseguardian/deadlines/{deadline_id}")
async def delete_deadline(
    deadline_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Delete a deadline."""
    result = await db.execute(
        text("SELECT id FROM deadlines WHERE id = :id AND user_id = :user_id"),
        {"id": deadline_id, "user_id": user["id"]}
    )
    if not result.fetchone():
        raise HTTPException(status_code=404, detail="Deadline not found")
    
    await db.execute(text("DELETE FROM deadlines WHERE id = :id"), {"id": deadline_id})
    await db.commit()
    return {"message": "Deadline deleted", "id": deadline_id}


@app.put("/api/v1/caseguardian/deadlines/{deadline_id}")
@app.patch("/api/v1/caseguardian/deadlines/{deadline_id}")
async def update_deadline(
    deadline_id: str,
    request: Request,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update a deadline."""
    result = await db.execute(
        text("SELECT id FROM deadlines WHERE id = :id AND user_id = :user_id"),
        {"id": deadline_id, "user_id": user["id"]}
    )
    if not result.fetchone():
        raise HTTPException(status_code=404, detail="Deadline not found")
    
    body = await request.json()
    updates = []
    params = {"id": deadline_id, "now": datetime.utcnow()}
    
    if "title" in body:
        updates.append("title = :title")
        params["title"] = body["title"]
    if "description" in body:
        updates.append("description = :description")
        params["description"] = body["description"]
    if "deadline_date" in body:
        updates.append("deadline_date = :deadline_date")
        try:
            params["deadline_date"] = datetime.fromisoformat(body["deadline_date"].replace("Z", "+00:00"))
        except:
            params["deadline_date"] = datetime.fromisoformat(body["deadline_date"].split('.')[0])
    if "status" in body:
        updates.append("status = :status")
        params["status"] = body["status"]
    if "priority" in body:
        updates.append("priority = :priority")
        params["priority"] = body["priority"]
    
    if updates:
        updates.append("updated_at = :now")
        query = f"UPDATE deadlines SET {', '.join(updates)} WHERE id = :id"
        await db.execute(text(query), params)
        await db.commit()
    
    return {"message": "Deadline updated", "id": deadline_id}


@app.post("/api/v1/caseguardian/upload-document")
async def caseguardian_upload_document(
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    file: UploadFile = File(...),
    case_id: str = Form(None),
    auto_create_deadlines: bool = Form(True),
    notify_telegram: bool = Form(True),
    notify_email: bool = Form(True)
):
    """
    Upload and analyze a court order/legal notice.
    Extracts dates and creates deadlines using AI.
    Supports notification options for Telegram and Email.
    """
    import base64
    
    # Store notification preferences for later use
    notification_prefs = {
        "telegram": notify_telegram,
        "email": notify_email,
        "auto_create": auto_create_deadlines
    }
    logger.info(f"Processing with notification prefs: {notification_prefs}")
    
    # Read file
    content = await file.read()
    if len(content) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 20MB)")
    
    # Try to extract text using Ollama vision model
    extracted_text = ""
    extracted_dates = {"deadlines": [], "hearings": []}
    
    # FIRST: Try OCR with pytesseract (more reliable than vision models)
    try:
        if file.content_type.startswith("image/"):
            try:
                import pytesseract
                from PIL import Image
                import io
                
                # Set tesseract path for Windows
                pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
                
                img = Image.open(io.BytesIO(content))
                # OCR the image
                extracted_text = pytesseract.image_to_string(img)
                logger.info(f"OCR extracted {len(extracted_text)} characters")
                logger.info(f"OCR text preview: {extracted_text[:500]}")
            except Exception as ocr_err:
                logger.warning(f"OCR failed (install Tesseract): {ocr_err}")
    except Exception as e:
        logger.warning(f"OCR setup error: {e}")
    
    # Check if we have a vision model (fallback if OCR didn't work)
    try:
        async with httpx.AsyncClient(timeout=180.0) as client:
            # Check models
            models_resp = await client.get("http://localhost:11434/api/tags")
            models = [m["name"] for m in models_resp.json().get("models", [])]
            
            vision_model = None
            # Prefer moondream (smaller, more reliable) over llava (crashes on resource limits)
            for model in models:
                if "moondream" in model.lower():
                    vision_model = model.split(":")[0]
                    break
            if not vision_model:
                for model in models:
                    if "llava" in model.lower() or "vision" in model.lower():
                        vision_model = model.split(":")[0]
                        break
            
            logger.info(f"Available models: {models}")
            logger.info(f"Selected vision model: {vision_model}")
            logger.info(f"File content type: {file.content_type}")
            
            # Only try vision model if OCR didn't get much text
            if vision_model and file.content_type.startswith("image/") and len(extracted_text) < 100:
                # Resize image to reduce VRAM usage (vision models crash on large images)
                from PIL import Image
                import io
                
                try:
                    img = Image.open(io.BytesIO(content))
                    # Resize to max 512 pixels on longest side to reduce memory
                    max_size = 512
                    ratio = min(max_size / img.width, max_size / img.height)
                    if ratio < 1:
                        new_size = (int(img.width * ratio), int(img.height * ratio))
                        img = img.resize(new_size, Image.LANCZOS)
                        logger.info(f"Resized image from {img.size} to {new_size}")
                    
                    # Convert to JPEG for smaller size
                    buffer = io.BytesIO()
                    img.convert("RGB").save(buffer, format="JPEG", quality=80)
                    buffer.seek(0)
                    img_b64 = base64.b64encode(buffer.read()).decode("utf-8")
                except Exception as e:
                    logger.error(f"Image processing error: {e}")
                    img_b64 = base64.b64encode(content).decode("utf-8")
                
                logger.info(f"Sending image to {vision_model}, base64 size: {len(img_b64)}")
                
                vision_resp = await client.post(
                    "http://localhost:11434/api/generate",
                    json={
                        "model": vision_model,
                        "prompt": "Read this legal document and extract ALL text. Include dates, case numbers, court names, and any legal orders or directions.",
                        "images": [img_b64],
                        "stream": False
                    }
                )
                
                logger.info(f"Vision model response status: {vision_resp.status_code}")
                if vision_resp.status_code == 200:
                    extracted_text = vision_resp.json().get("response", "")
                    logger.info(f"Extracted text length: {len(extracted_text)}")
                    logger.info(f"Extracted text preview: {extracted_text[:500]}")
                else:
                    logger.error(f"Vision model error: {vision_resp.text[:500]}")
            
            # If we have text, analyze it for dates
            if extracted_text or not file.content_type.startswith("image/"):
                # For PDFs, use PyMuPDF
                if file.content_type == "application/pdf":
                    import fitz
                    doc = fitz.open(stream=content, filetype="pdf")
                    extracted_text = "\n".join([page.get_text() for page in doc])
                    doc.close()
                
                # Now analyze with LLM
                if extracted_text:
                    logger.info(f"Analyzing extracted text with LLM: {extracted_text[:200]}")
                    analysis_resp = await client.post(
                        "http://localhost:11434/api/generate",
                        json={
                            "model": "llama3.1:8b",
                            "prompt": f"""You are analyzing an Indian legal court order document. Extract ALL details comprehensively.

DOCUMENT TEXT:
{extracted_text[:10000]}

IMPORTANT INSTRUCTIONS:
1. Extract case title ("Petitioner vs Respondent" format)
2. Extract case number exactly as written
3. Extract court name (e.g., "High Court of Delhi", "Supreme Court of India")
4. Extract petitioner/plaintiff name(s)
5. Extract respondent/defendant name(s)  
6. Extract ALL phone numbers in the document (10-digit format: "9876543210" or "91-9876543210" or "+91 9876543210")
7. Extract ALL dates in YYYY-MM-DD format:
   - "1/10/2021" or "1/10/21" → "2021-10-01" 
   - "17 October 2021" → "2021-10-17"
   - "17/10/2021" (DD/MM/YYYY) → "2021-10-17"
8. Identify hearing dates, filing deadlines, compliance deadlines
9. Extract any specific orders or directions given

RESPOND WITH THIS EXACT JSON FORMAT (no other text):
{{
    "case_title": "extracted case title with vs or null",
    "case_number": "extracted case number or null",
    "court_name": "extracted full court name or null",
    "petitioner": "petitioner/plaintiff name or null",
    "respondent": "respondent/defendant name or null",
    "phone_numbers": ["9876543210", "9123456789"],
    "order_date": "YYYY-MM-DD or null",
    "next_hearing_date": "YYYY-MM-DD or null",
    "deadlines": [
        {{"date": "YYYY-MM-DD", "type": "hearing", "description": "Next hearing date", "priority": "high"}},
        {{"date": "YYYY-MM-DD", "type": "filing", "description": "File reply", "priority": "critical"}},
        {{"date": "YYYY-MM-DD", "type": "compliance", "description": "Comply with order", "priority": "medium"}}
    ],
    "orders_directions": "brief summary of court orders or directions given"
}}

JSON RESPONSE:""",
                            "stream": False,
                            "options": {"temperature": 0.1, "num_predict": 2000}
                        }
                    )
                    logger.info(f"LLM analysis response: {analysis_resp.status_code}")
                    
                    if analysis_resp.status_code == 200:
                        import json
                        try:
                            result_text = analysis_resp.json().get("response", "{}")
                            logger.info(f"LLM raw response: {result_text[:500]}")
                            # Extract JSON from response
                            json_match = result_text.find("{")
                            json_end = result_text.rfind("}") + 1
                            if json_match >= 0 and json_end > json_match:
                                ai_result = json.loads(result_text[json_match:json_end])
                                extracted_dates["deadlines"] = ai_result.get("deadlines", [])
                                extracted_dates["hearings"] = [d for d in ai_result.get("deadlines", []) if d.get("type") == "hearing"]
                                # Also store metadata from AI extraction
                                # Store all extracted data
                                extracted_dates["case_title"] = ai_result.get("case_title")
                                extracted_dates["case_number"] = ai_result.get("case_number")
                                extracted_dates["court_name"] = ai_result.get("court_name")
                                extracted_dates["petitioner"] = ai_result.get("petitioner")
                                extracted_dates["respondent"] = ai_result.get("respondent")
                                extracted_dates["order_date"] = ai_result.get("order_date")
                                extracted_dates["next_hearing_date"] = ai_result.get("next_hearing_date")
                                extracted_dates["orders_directions"] = ai_result.get("orders_directions")
                                extracted_dates["phone_numbers"] = ai_result.get("phone_numbers", [])
                                extracted_dates["extracted_text"] = extracted_text[:1000]
                                
                                # Regex fallback for phone number extraction if AI missed it
                                import re
                                if not extracted_dates["phone_numbers"]:
                                    # Indian phone number patterns: +91-XXXXXXXXXX, 91XXXXXXXXXX, XXXXXXXXXX (10 digits)
                                    phone_patterns = [
                                        r'\+91[\s-]?[6-9]\d{9}',  # +91-9876543210 or +91 9876543210
                                        r'91[6-9]\d{9}',           # 919876543210
                                        r'\b[6-9]\d{9}\b'          # 9876543210 (10 digits starting with 6-9)
                                    ]
                                    found_phones = set()
                                    for pattern in phone_patterns:
                                        matches = re.findall(pattern, extracted_text)
                                        for match in matches:
                                            # Clean and normalize to 10-digit format
                                            clean_phone = re.sub(r'[^\d]', '', match)
                                            if len(clean_phone) >= 10:
                                                # Take last 10 digits (removes country code if present)
                                                clean_phone = clean_phone[-10:]
                                                if clean_phone[0] in '6789':  # Valid Indian mobile prefix
                                                    found_phones.add(clean_phone)
                                    extracted_dates["phone_numbers"] = list(found_phones)
                                
                                logger.info(f"Parsed case details: Title={extracted_dates.get('case_title')}, Number={extracted_dates.get('case_number')}")
                                logger.info(f"Extracted phone numbers: {extracted_dates.get('phone_numbers', [])}")
                                logger.info(f"Parsed deadlines: {extracted_dates['deadlines']}")
                        except Exception as parse_error:
                            logger.error(f"JSON parse error: {parse_error}")
    
    except Exception as e:
        logger.error(f"Document analysis error: {e}")
    
    # Try to match with existing cases
    matched_cases = []
    if extracted_dates.get("case_number") or extracted_dates.get("case_title"):
        search_query = ""
        if extracted_dates.get("case_number"):
            search_query = f"%{extracted_dates['case_number']}%"
        elif extracted_dates.get("case_title"):
            # Extract petitioner name from title for search
            title_parts = extracted_dates['case_title'].split(' vs ')
            if title_parts:
                search_query = f"%{title_parts[0]}%"
        
        if search_query:
            result = await db.execute(
                text("""SELECT id, title, case_number, court_name 
                        FROM case_chats 
                        WHERE user_id = :user_id 
                        AND (case_number LIKE :search OR title LIKE :search)
                        LIMIT 5"""),
                {"user_id": user["id"], "search": search_query}
            )
            for row in result.fetchall():
                matched_cases.append({
                    "id": row[0],
                    "title": row[1],
                    "case_number": row[2],
                    "court_name": row[3]
                })
    
    # DON'T auto-create deadlines - return for user confirmation
    created_deadlines = []
    if False:  # Disabled auto-creation - user must confirm first
        for dl in extracted_dates.get("deadlines", []):
            try:
                dl_date = datetime.fromisoformat(dl.get("date", "").replace("Z", "+00:00"))
                if dl_date > datetime.utcnow():
                    deadline_id = str(uuid.uuid4())
                    await db.execute(text("""
                        INSERT INTO deadlines (id, user_id, case_id, title, description, deadline_date, deadline_type, status, priority, is_auto_extracted, source_document, created_at, updated_at)
                        VALUES (:id, :user_id, :case_id, :title, :description, :deadline_date, :deadline_type, 'pending', :priority, 1, :source_document, :now, :now)
                    """), {
                        "id": deadline_id,
                        "user_id": user["id"],
                        "case_id": case_id,
                        "title": dl.get("description", f"{dl.get('type', 'Deadline')} - {dl.get('date', '')}"),
                        "description": f"Auto-extracted from {file.filename}",
                        "deadline_date": dl_date,
                        "deadline_type": dl.get("type", "custom"),
                        "priority": "high" if dl.get("type") == "hearing" else "medium",
                        "source_document": file.filename,
                        "now": datetime.utcnow()
                    })
                    created_deadlines.append({
                        "id": deadline_id,
                        "title": dl.get("description", ""),
                        "date": dl.get("date", ""),
                        "type": dl.get("type", "custom")
                    })
            except Exception as e:
                logger.warning(f"Failed to create deadline: {e}")
        
        await db.commit()
    
    # Check if client phone is needed for SMS notifications
    phone_numbers = extracted_dates.get("phone_numbers", [])
    requires_client_phone = len(phone_numbers) == 0 and len(extracted_dates.get("deadlines", [])) > 0
    
    warnings = []
    if not extracted_text:
        warnings.append("Could not extract text from document")
    if requires_client_phone:
        warnings.append("No phone number found in document - client contact required for SMS deadline notifications")
    
    return {
        "success": True,
        "document_type": "court_order" if "order" in extracted_text.lower() else "legal_notice",
        "case_matched": case_id is not None,
        "matched_cases": matched_cases,
        "extracted_data": {
            "case_title": extracted_dates.get("case_title"),
            "case_number": extracted_dates.get("case_number"),
            "court_name": extracted_dates.get("court_name"),
            "petitioner": extracted_dates.get("petitioner"),
            "respondent": extracted_dates.get("respondent"),
            "phone_numbers": phone_numbers,
            "order_date": extracted_dates.get("order_date"),
            "next_hearing_date": extracted_dates.get("next_hearing_date"),
            "orders_directions": extracted_dates.get("orders_directions"),
            "extracted_text_preview": extracted_dates.get("extracted_text", "")
        },
        "extracted_dates": extracted_dates,
        "deadlines_to_create": extracted_dates.get("deadlines", []),
        "created_deadlines": created_deadlines,
        "requires_confirmation": True,
        "requires_client_phone": requires_client_phone,
        "phone_numbers_found": len(phone_numbers),
        "confidence_score": 0.9 if (extracted_dates.get("case_number") or extracted_dates.get("case_title")) else 0.5,
        "warnings": warnings,
        "next_step": "confirm_and_create",
        "notification_settings": {
            "telegram_enabled": notify_telegram,
            "email_enabled": notify_email,
            "auto_create_enabled": auto_create_deadlines
        }
    }


@app.post("/api/v1/caseguardian/confirm-and-create")
async def confirm_and_create_case_deadlines(
    request: Request,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Confirm extracted data and create/update case with deadlines.
    User has reviewed and possibly edited the AI-extracted data.
    """
    body = await request.json()
    
    case_data = body.get("case_data", {})
    deadlines_data = body.get("deadlines", [])
    existing_case_id = body.get("case_id")  # If user selected existing case
    create_new_case = body.get("create_new_case", False)
    client_phone = body.get("client_phone")  # User-provided phone for SMS notifications
    notify_telegram = body.get("notify_telegram", True)  # Notification preferences
    notify_email = body.get("notify_email", True)
    
    case_id = existing_case_id
    
    # Extract phone numbers from case data or user input
    phone_numbers = case_data.get("phone_numbers", [])
    if client_phone and client_phone not in phone_numbers:
        phone_numbers.insert(0, client_phone)  # Priority to user-provided number
    
    # Create new case if requested AND has case title
    if create_new_case:
        if not case_data.get("case_title"):
            return {"success": False, "error": "case_title is required for new case"}
        
        case_id = str(uuid.uuid4())
        
        # Generate case number if not provided
        case_number = case_data.get("case_number") or f"AUTO/{datetime.utcnow().year}/{str(uuid.uuid4())[:8]}"
        
        # Check if client_phone column exists in case_chats table
        try:
            await db.execute(text("""
                INSERT INTO case_chats 
                (id, user_id, title, case_number, court_name, client_name, opposite_party, client_phone, status, documents_count, messages_count, created_at, updated_at)
                VALUES (:id, :user_id, :title, :case_number, :court_name, :client_name, :opposite_party, :client_phone, 'active', 0, 0, :now, :now)
            """), {
                "id": case_id,
                "user_id": user["id"],
                "title": case_data.get("case_title"),
                "case_number": case_number,
                "court_name": case_data.get("court_name"),
                "client_name": case_data.get("petitioner"),
                "opposite_party": case_data.get("respondent"),
                "client_phone": phone_numbers[0] if phone_numbers else None,
                "now": datetime.utcnow()
            })
        except Exception as e:
            # Fallback if client_phone column doesn't exist
            logger.warning(f"client_phone column not found, creating case without it: {e}")
            await db.execute(text("""
                INSERT INTO case_chats 
                (id, user_id, title, case_number, court_name, client_name, opposite_party, status, documents_count, messages_count, created_at, updated_at)
                VALUES (:id, :user_id, :title, :case_number, :court_name, :client_name, :opposite_party, 'active', 0, 0, :now, :now)
            """), {
                "id": case_id,
                "user_id": user["id"],
                "title": case_data.get("case_title"),
                "case_number": case_number,
                "court_name": case_data.get("court_name"),
                "client_name": case_data.get("petitioner"),
                "opposite_party": case_data.get("respondent"),
                "now": datetime.utcnow()
            })
        await db.commit()
    elif existing_case_id and phone_numbers:
        # Update existing case with phone number if provided
        try:
            await db.execute(text("""
                UPDATE case_chats 
                SET client_phone = :client_phone, updated_at = :now
                WHERE id = :id AND user_id = :user_id
            """), {
                "id": existing_case_id,
                "user_id": user["id"],
                "client_phone": phone_numbers[0],
                "now": datetime.utcnow()
            })
            await db.commit()
        except Exception as e:
            logger.warning(f"Could not update case with client phone: {e}")
    
    # Create deadlines - filter out invalid dates
    created_deadlines = []
    for dl in deadlines_data:
        try:
            dl_date_str = dl.get("date", "")
            # Skip invalid/null dates
            if not dl_date_str or dl_date_str == "null" or "1970" in str(dl_date_str):
                logger.info(f"Skipping invalid deadline date: {dl_date_str}")
                continue
                
            # Parse date
            dl_date = datetime.fromisoformat(dl_date_str.replace("Z", "+00:00"))
            
            # Only create future deadlines
            if dl_date > datetime.utcnow():
                deadline_id = str(uuid.uuid4())
                await db.execute(text("""
                    INSERT INTO deadlines 
                    (id, user_id, case_id, title, description, deadline_date, deadline_type, status, priority, is_auto_extracted, created_at, updated_at)
                    VALUES (:id, :user_id, :case_id, :title, :description, :deadline_date, :deadline_type, 'pending', :priority, 1, :now, :now)
                """), {
                    "id": deadline_id,
                    "user_id": user["id"],
                    "case_id": case_id,
                    "title": dl.get("description", f"{dl.get('type', 'Deadline')} - {dl_date_str}"),
                    "description": dl.get("description", ""),
                    "deadline_date": dl_date,
                    "deadline_type": dl.get("type", "custom"),
                    "priority": dl.get("priority", "medium"),
                    "now": datetime.utcnow()
                })
                created_deadlines.append({
                    "id": deadline_id,
                    "title": dl.get("description", ""),
                    "date": dl_date_str,
                    "type": dl.get("type", "custom"),
                    "priority": dl.get("priority", "medium")
                })
        except Exception as e:
            logger.warning(f"Failed to create deadline: {e}")
    
    await db.commit()
    
    return {
        "success": True,
        "case_id": case_id,
        "case_created": create_new_case,
        "deadlines_created": len(created_deadlines),
        "deadlines": created_deadlines,
        "message": f"{'Case created' if create_new_case else 'Case updated'} with {len(created_deadlines)} deadline(s)",
        "notifications": {
            "telegram_enabled": notify_telegram,
            "email_enabled": notify_email,
            "client_phone": phone_numbers[0] if phone_numbers else None
        }
    }


@app.get("/api/v1/caseguardian/telegram/status")
async def telegram_status(user: dict = Depends(get_current_user)):
    """Get Telegram connection status."""
    return {"linked": False, "chat_id": None, "username": None}


@app.post("/api/v1/caseguardian/telegram/link")
async def generate_telegram_link_code(user: dict = Depends(get_current_user)):
    """Generate a code for linking Telegram account."""
    import secrets
    code = secrets.token_hex(3).upper()
    
    return {
        "link_code": code,
        "expires_in": 600,  # 10 minutes
        "instructions": f"Send /link {code} to @LawGentBot on Telegram",
        "bot_username": "LawGentBot",
    }


@app.get("/api/v1/caseguardian/google/status")
async def google_status(user: dict = Depends(get_current_user)):
    """Get Google connection status."""
    return {"connected": False, "email": None, "calendar_enabled": False}


@app.get("/api/v1/caseguardian/google/auth-url")
async def get_google_auth_url(user: dict = Depends(get_current_user)):
    """Get Google OAuth authorization URL."""
    # In production, this would generate a real OAuth URL
    # For development, return a placeholder
    return {
        "auth_url": f"https://accounts.google.com/o/oauth2/auth?client_id=placeholder&redirect_uri=http://localhost:8000/api/v1/integrations/google/callback&scope=calendar&state={user['id']}",
        "state": user["id"]
    }


# Telegram Bot Token for testing
TELEGRAM_BOT_TOKEN = "6860075758:AAHqAxuj3Ww4ZezcRfFt2hqpWA6a6b62Y_U"
TELEGRAM_TEST_CHAT_ID = "1565162885"  # Test chat ID


@app.post("/api/v1/caseguardian/send-telegram")
async def send_telegram_notification(
    request: Request,
    user: dict = Depends(get_current_user)
):
    """Send a Telegram notification (for testing)."""
    body = await request.json()
    chat_id = body.get("chat_id", TELEGRAM_TEST_CHAT_ID)
    message = body.get("message", "📋 Test notification from LawGent CaseGuardian")
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
                json={
                    "chat_id": chat_id,
                    "text": message,
                    "parse_mode": "HTML"
                }
            )
            
            result = response.json()
            
            if result.get("ok"):
                return {
                    "success": True,
                    "message_id": result.get("result", {}).get("message_id"),
                    "chat_id": chat_id,
                    "message": "Telegram message sent successfully"
                }
            else:
                return {
                    "success": False,
                    "error": result.get("description", "Unknown error"),
                    "error_code": result.get("error_code")
                }
                
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.post("/api/v1/caseguardian/send-deadline-telegram")
async def send_deadline_telegram_notification(
    request: Request,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Send Telegram notification for a specific deadline."""
    body = await request.json()
    deadline_id = body.get("deadline_id")
    chat_id = body.get("chat_id", TELEGRAM_TEST_CHAT_ID)
    
    # Get deadline details
    result = await db.execute(
        text("""SELECT d.*, c.title as case_title, c.case_number 
                FROM deadlines d 
                LEFT JOIN case_chats c ON d.case_id = c.id 
                WHERE d.id = :id AND d.user_id = :user_id"""),
        {"id": deadline_id, "user_id": user["id"]}
    )
    deadline = result.fetchone()
    
    if not deadline:
        raise HTTPException(status_code=404, detail="Deadline not found")
    
    # Parse deadline date
    deadline_date = deadline[5]
    if isinstance(deadline_date, str):
        try:
            deadline_date = datetime.fromisoformat(deadline_date.replace('Z', '+00:00'))
        except:
            deadline_date = datetime.strptime(deadline_date, '%Y-%m-%d %H:%M:%S')
    
    days_remaining = (deadline_date - datetime.utcnow()).days if deadline_date else 0
    
    # Determine urgency
    if days_remaining < 0:
        urgency = "🔴 OVERDUE"
    elif days_remaining == 0:
        urgency = "🔴 DUE TODAY"
    elif days_remaining <= 2:
        urgency = "🚨 URGENT"
    elif days_remaining <= 7:
        urgency = "⚠️ REMINDER"
    else:
        urgency = "📋 UPCOMING"
    
    # Format Telegram message
    message = f"""
<b>{urgency} - DEADLINE REMINDER</b>

<b>Case:</b> {deadline[-2] or 'Your Case'}
<b>Case No:</b> {deadline[-1] or 'N/A'}

<b>Deadline:</b> {deadline[3]}
<b>Due Date:</b> {deadline_date.strftime('%d %b %Y') if deadline_date else 'N/A'}
<b>Days Left:</b> {days_remaining} days

<b>Action Required:</b>
{deadline[4] or 'Complete before deadline'}

---
<i>Powered by LawGent CaseGuardian</i>
    """.strip()
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
                json={
                    "chat_id": chat_id,
                    "text": message,
                    "parse_mode": "HTML"
                }
            )
            
            result = response.json()
            
            if result.get("ok"):
                return {
                    "success": True,
                    "message_id": result.get("result", {}).get("message_id"),
                    "deadline": {
                        "id": deadline[0],
                        "title": deadline[3],
                        "date": deadline_date.isoformat() if deadline_date else None,
                        "days_remaining": days_remaining
                    },
                    "message": "Telegram notification sent"
                }
            else:
                return {
                    "success": False,
                    "error": result.get("description", "Unknown error")
                }
                
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.get("/api/v1/caseguardian/telegram/bot-info")
async def get_telegram_bot_info():
    """Get Telegram bot information."""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getMe"
            )
            result = response.json()
            
            if result.get("ok"):
                bot = result.get("result", {})
                return {
                    "success": True,
                    "bot_name": bot.get("first_name"),
                    "bot_username": bot.get("username"),
                    "can_join_groups": bot.get("can_join_groups"),
                    "can_read_messages": bot.get("can_read_all_group_messages")
                }
            else:
                return {
                    "success": False,
                    "error": result.get("description")
                }
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.get("/api/v1/caseguardian/telegram/updates")
async def get_telegram_updates():
    """Get recent Telegram bot updates/messages."""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getUpdates",
                params={"limit": 10}
            )
            result = response.json()
            
            if result.get("ok"):
                updates = result.get("result", [])
                return {
                    "success": True,
                    "update_count": len(updates),
                    "updates": [
                        {
                            "update_id": u.get("update_id"),
                            "message": u.get("message", {}).get("text"),
                            "from": u.get("message", {}).get("from", {}).get("username"),
                            "chat_id": u.get("message", {}).get("chat", {}).get("id"),
                            "date": u.get("message", {}).get("date")
                        }
                        for u in updates if u.get("message")
                    ]
                }
            else:
                return {"success": False, "error": result.get("description")}
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.get("/api/v1/caseguardian/google/status")
async def google_status(user: dict = Depends(get_current_user)):
    """Get Google Calendar connection status."""
    return {"connected": False, "email": None, "calendar_enabled": False}


# In-memory storage for notification preferences (for development)
_notification_prefs: dict = {}

@app.get("/api/v1/caseguardian/notification-preferences")
async def get_notification_preferences(user: dict = Depends(get_current_user)):
    """Get notification preferences for user."""
    user_id = user["id"]
    return _notification_prefs.get(user_id, {
        "telegram_enabled": True,
        "email_enabled": True,
        "sms_enabled": False,
        "in_app_enabled": True,
        "reminder_days": [7, 3, 1, 0],
        "quiet_hours_start": "22:00",
        "quiet_hours_end": "07:00",
        "daily_digest": True,
        "digest_time": "08:00",
        "critical_always": True,
    })


@app.put("/api/v1/caseguardian/notification-preferences")
async def update_notification_preferences(
    request: Request,
    user: dict = Depends(get_current_user)
):
    """Update notification preferences for user."""
    user_id = user["id"]
    body = await request.json()
    _notification_prefs[user_id] = body
    return {"message": "Preferences updated", "preferences": body}


# ==================== SMS Notification Endpoints ====================

@app.post("/api/v1/caseguardian/send-sms")
async def send_sms_notification(
    request: Request,
    user: dict = Depends(get_current_user)
):
    """Send an SMS notification (for testing)."""
    body = await request.json()
    phone = body.get("phone", "+919036165603")  # Default test number
    message = body.get("message", "Test notification from LawGent CaseGuardian")
    
    # Twilio credentials
    account_sid = "ACf9c6060d278d9887bfaf12273d486a24"
    auth_token = "4cefef6fa3cabfb1c842076d459b78f3"
    messaging_service_sid = "MG45d4f9ee08ac6a90d870c2d32949a18a"
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json",
                data={
                    "To": phone if phone.startswith("+") else f"+91{phone}",
                    "MessagingServiceSid": messaging_service_sid,
                    "Body": message
                },
                auth=(account_sid, auth_token)
            )
            
            result = response.json()
            
            if response.status_code in [200, 201]:
                return {
                    "success": True,
                    "sid": result.get("sid"),
                    "status": result.get("status"),
                    "to": result.get("to"),
                    "message": "SMS sent successfully"
                }
            else:
                return {
                    "success": False,
                    "error": result.get("message", str(result)),
                    "code": result.get("code")
                }
                
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.post("/api/v1/caseguardian/send-deadline-sms")
async def send_deadline_sms_notification(
    request: Request,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Send SMS notification for a specific deadline."""
    body = await request.json()
    deadline_id = body.get("deadline_id")
    phone = body.get("phone", "+919036165603")  # Default test number
    
    # Get deadline details
    result = await db.execute(
        text("""SELECT d.*, c.title as case_title, c.case_number 
                FROM deadlines d 
                LEFT JOIN case_chats c ON d.case_id = c.id 
                WHERE d.id = :id AND d.user_id = :user_id"""),
        {"id": deadline_id, "user_id": user["id"]}
    )
    deadline = result.fetchone()
    
    if not deadline:
        raise HTTPException(status_code=404, detail="Deadline not found")
    
    # Parse deadline date
    deadline_date = deadline[5]  # deadline_date column
    if isinstance(deadline_date, str):
        try:
            deadline_date = datetime.fromisoformat(deadline_date.replace('Z', '+00:00'))
        except:
            deadline_date = datetime.strptime(deadline_date, '%Y-%m-%d %H:%M:%S')
    
    days_remaining = (deadline_date - datetime.utcnow()).days if deadline_date else 0
    
    # Format message
    urgency = "🔴 URGENT: " if days_remaining <= 2 else "⚠️ " if days_remaining <= 7 else ""
    message = f"""{urgency}DEADLINE REMINDER
Case: {deadline[-2] or 'Your Case'}
Due: {deadline_date.strftime('%d %b %Y') if deadline_date else 'N/A'}
Days left: {days_remaining}
Action: {deadline[3]}
- LawGent CaseGuardian"""
    
    # Twilio credentials
    account_sid = "ACf9c6060d278d9887bfaf12273d486a24"
    auth_token = "4cefef6fa3cabfb1c842076d459b78f3"
    messaging_service_sid = "MG45d4f9ee08ac6a90d870c2d32949a18a"
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json",
                data={
                    "To": phone if phone.startswith("+") else f"+91{phone}",
                    "MessagingServiceSid": messaging_service_sid,
                    "Body": message
                },
                auth=(account_sid, auth_token)
            )
            
            result = response.json()
            
            if response.status_code in [200, 201]:
                # Update reminders_sent count
                await db.execute(
                    text("UPDATE deadlines SET reminders_sent = reminders_sent + 1 WHERE id = :id"),
                    {"id": deadline_id}
                )
                await db.commit()
                
                return {
                    "success": True,
                    "sid": result.get("sid"),
                    "status": result.get("status"),
                    "to": result.get("to"),
                    "deadline": {
                        "id": deadline[0],
                        "title": deadline[3],
                        "date": deadline_date.isoformat() if deadline_date else None,
                        "days_remaining": days_remaining
                    },
                    "message_sent": message
                }
            else:
                return {
                    "success": False,
                    "error": result.get("message", str(result)),
                    "code": result.get("code")
                }
                
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.post("/api/v1/caseguardian/notify-upcoming-deadlines")
async def notify_upcoming_deadlines(
    request: Request,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Send SMS notifications for all upcoming deadlines.
    Can specify days_ahead to filter (e.g., deadlines in next 7 days).
    """
    body = await request.json()
    phone = body.get("phone", "+919036165603")
    days_ahead = body.get("days_ahead", 7)  # Default to next 7 days
    include_overdue = body.get("include_overdue", True)
    
    now = datetime.utcnow()
    cutoff = now + timedelta(days=days_ahead)
    
    # Get upcoming deadlines
    query = """
        SELECT d.*, c.title as case_title, c.case_number 
        FROM deadlines d 
        LEFT JOIN case_chats c ON d.case_id = c.id 
        WHERE d.user_id = :user_id AND d.status = 'pending'
    """
    params = {"user_id": user["id"]}
    
    if include_overdue:
        query += " AND d.deadline_date <= :cutoff"
    else:
        query += " AND d.deadline_date >= :now AND d.deadline_date <= :cutoff"
        params["now"] = now
    
    params["cutoff"] = cutoff
    query += " ORDER BY d.deadline_date ASC"
    
    result = await db.execute(text(query), params)
    deadlines = result.fetchall()
    
    if not deadlines:
        return {
            "success": True,
            "message": "No upcoming deadlines found",
            "notifications_sent": 0
        }
    
    # Twilio credentials
    account_sid = "ACf9c6060d278d9887bfaf12273d486a24"
    auth_token = "4cefef6fa3cabfb1c842076d459b78f3"
    messaging_service_sid = "MG45d4f9ee08ac6a90d870c2d32949a18a"
    
    sent_notifications = []
    failed = []
    
    for dl in deadlines:
        # Parse deadline date
        deadline_date = dl[5]
        if isinstance(deadline_date, str):
            try:
                deadline_date = datetime.fromisoformat(deadline_date.replace('Z', '+00:00'))
            except:
                deadline_date = datetime.strptime(deadline_date, '%Y-%m-%d %H:%M:%S')
        
        days_remaining = (deadline_date - now).days if deadline_date else 0
        
        # Determine urgency
        if days_remaining < 0:
            urgency = "🔴 OVERDUE: "
        elif days_remaining == 0:
            urgency = "🔴 DUE TODAY: "
        elif days_remaining <= 2:
            urgency = "🚨 URGENT: "
        elif days_remaining <= 7:
            urgency = "⚠️ "
        else:
            urgency = ""
        
        message = f"""{urgency}DEADLINE REMINDER
Case: {dl[-2] or 'Your Case'}
Due: {deadline_date.strftime('%d %b %Y') if deadline_date else 'N/A'}
Days left: {days_remaining}
Action: {dl[3][:50]}
- LawGent"""
        
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json",
                    data={
                        "To": phone if phone.startswith("+") else f"+91{phone}",
                        "MessagingServiceSid": messaging_service_sid,
                        "Body": message
                    },
                    auth=(account_sid, auth_token)
                )
                
                result_json = response.json()
                
                if response.status_code in [200, 201]:
                    sent_notifications.append({
                        "deadline_id": dl[0],
                        "title": dl[3],
                        "date": deadline_date.isoformat() if deadline_date else None,
                        "days_remaining": days_remaining,
                        "sid": result_json.get("sid")
                    })
                    
                    # Update reminders_sent
                    await db.execute(
                        text("UPDATE deadlines SET reminders_sent = reminders_sent + 1 WHERE id = :id"),
                        {"id": dl[0]}
                    )
                else:
                    failed.append({
                        "deadline_id": dl[0],
                        "error": result_json.get("message", "Unknown error")
                    })
                    
        except Exception as e:
            failed.append({
                "deadline_id": dl[0],
                "error": str(e)
            })
    
    await db.commit()
    
    return {
        "success": True,
        "phone": phone,
        "notifications_sent": len(sent_notifications),
        "notifications_failed": len(failed),
        "sent": sent_notifications,
        "failed": failed,
        "message": f"Sent {len(sent_notifications)} SMS notifications"
    }


@app.post("/api/v1/caseguardian/test-parse")
async def test_parse_document(file: UploadFile = File(...)):
    """Test document parsing without authentication."""
    import base64
    
    content = await file.read()
    extracted_text = ""
    
    try:
        async with httpx.AsyncClient(timeout=180.0) as client:
            models_resp = await client.get("http://localhost:11434/api/tags")
            models = [m["name"] for m in models_resp.json().get("models", [])]
            
            vision_model = None
            # Prefer moondream (smaller, more reliable) over llava 
            for model in models:
                if "moondream" in model.lower():
                    vision_model = model.split(":")[0]
                    break
            if not vision_model:
                for model in models:
                    if "llava" in model.lower():
                        vision_model = model.split(":")[0]
                        break
            
            if vision_model and file.content_type.startswith("image/"):
                img_b64 = base64.b64encode(content).decode("utf-8")
                
                resp = await client.post(
                    "http://localhost:11434/api/generate",
                    json={
                        "model": vision_model,
                        "prompt": "Read this legal document and extract ALL text. Include dates, case numbers, court names, parties, and any legal orders or directions.",
                        "images": [img_b64],
                        "stream": False,
                    }
                )
                
                if resp.status_code == 200:
                    extracted_text = resp.json().get("response", "")
            
            # Analyze for dates
            if extracted_text:
                analysis = await client.post(
                    "http://localhost:11434/api/generate",
                    json={
                        "model": "llama3.1:8b",
                        "prompt": f"""Extract dates from this document in JSON:
{extracted_text[:8000]}

JSON format: {{"deadlines": [{{"date": "YYYY-MM-DD", "type": "hearing|filing", "description": "..."}}]}}""",
                        "stream": False,
                    }
                )
                
                if analysis.status_code == 200:
                    import json
                    try:
                        text = analysis.json().get("response", "{}")
                        start = text.find("{")
                        end = text.rfind("}") + 1
                        if start >= 0:
                            result = json.loads(text[start:end])
                            return {
                                "success": True,
                                "extracted_text": extracted_text[:500],
                                "deadlines": result.get("deadlines", []),
                                "parsing_method": "vision_ai"
                            }
                    except:
                        pass
    except Exception as e:
        logger.error(f"Test parse error: {e}")
    
    return {
        "success": False if not extracted_text else True,
        "extracted_text": extracted_text[:500] if extracted_text else "",
        "deadlines": [],
        "parsing_method": "vision_ai" if extracted_text else "failed",
        "errors": ["No vision model available"] if not extracted_text else []
    }


# ==================== Run Server ====================
def kill_port_process(port: int):
    """Kill any process using the specified port"""
    import subprocess
    import platform
    
    if platform.system() == "Windows":
        try:
            # Find process using port
            result = subprocess.run(
                f'netstat -ano | findstr :{port}',
                shell=True, capture_output=True, text=True
            )
            for line in result.stdout.strip().split('\n'):
                if 'LISTENING' in line:
                    parts = line.split()
                    pid = parts[-1]
                    if pid.isdigit():
                        subprocess.run(f'taskkill /F /PID {pid}', shell=True, capture_output=True)
                        print(f"Killed process {pid} using port {port}")
        except Exception as e:
            print(f"Could not kill port process: {e}")
    else:
        try:
            subprocess.run(f'lsof -ti:{port} | xargs kill -9', shell=True)
        except:
            pass

def run_server_with_retry(max_retries: int = 3):
    """Run server with automatic retry on port conflicts"""
    import uvicorn
    import time
    
    port = 8000
    
    for attempt in range(max_retries):
        try:
            print("\n" + "=" * 60)
            print(f"Starting LawGent Development Server (Attempt {attempt + 1}/{max_retries})")
            print(f"API: http://localhost:{port}")
            print(f"Docs: http://localhost:{port}/docs")
            print("=" * 60 + "\n")
            
            # Kill any existing process on port before starting
            kill_port_process(port)
            time.sleep(1)  # Wait for port to be released
            
            config = uvicorn.Config(
                app, 
                host="0.0.0.0", 
                port=port,
                log_level="info",
                reload=False,
                access_log=True
            )
            server = uvicorn.Server(config)
            server.run()
            break  # Server exited normally
            
        except OSError as e:
            if "10048" in str(e) or "Address already in use" in str(e):
                print(f"\n⚠️ Port {port} is busy. Killing existing process...")
                kill_port_process(port)
                time.sleep(2)
                if attempt < max_retries - 1:
                    print(f"Retrying in 2 seconds...")
                    continue
            else:
                print(f"❌ Server error: {e}")
                raise
        except KeyboardInterrupt:
            print("\n👋 Server stopped by user")
            break
        except Exception as e:
            print(f"❌ Unexpected error: {e}")
            if attempt < max_retries - 1:
                print(f"Retrying in 3 seconds...")
                time.sleep(3)
            else:
                raise

if __name__ == "__main__":
    run_server_with_retry(max_retries=3)
