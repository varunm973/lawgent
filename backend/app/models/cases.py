"""
Case-Centric Chat Models
========================

Each chat = One case
Lawyers upload documents to case chats
AI analyzes case documents for strategy recommendations
"""

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import TYPE_CHECKING, List, Optional, Dict, Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum as SQLEnum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB, ARRAY, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    pass  # Type imports for relationships


# ==================== Enums ====================
class ChatStatus(str, Enum):
    """Chat/Case status."""
    ACTIVE = "active"
    ARCHIVED = "archived"
    CLOSED = "closed"


class MessageRole(str, Enum):
    """Message sender role."""
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class MessageType(str, Enum):
    """Type of message content."""
    TEXT = "text"
    DOCUMENT_UPLOAD = "document_upload"
    STRATEGY_REQUEST = "strategy_request"
    ANALYSIS_RESULT = "analysis_result"
    CITATION = "citation"
    ERROR = "error"


class ProcessingStatus(str, Enum):
    """Document processing status."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class UploadSource(str, Enum):
    """How document was uploaded."""
    CHAT = "chat"
    API = "api"
    EMAIL = "email"
    WHATSAPP = "whatsapp"
    MOBILE = "mobile"
    BULK_IMPORT = "bulk_import"


# ==================== Case Chat Session ====================
class CaseChat(Base):
    """
    Case Chat Session - Each chat is one legal case.
    
    All documents, messages, and AI analysis are scoped to this case.
    Complete isolation - no cross-case data leakage.
    """
    
    __tablename__ = "case_chats"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    
    # Organization (multi-tenant isolation)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False
    )
    
    # Link to Case (if case record exists)
    case_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cases.id", ondelete="SET NULL")
    )
    
    # Chat/Case identification
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    case_number: Mapped[Optional[str]] = mapped_column(String(100))
    court_case_number: Mapped[Optional[str]] = mapped_column(String(100))
    
    # Case type classification
    case_type: Mapped[Optional[str]] = mapped_column(String(50))  # civil, criminal, corporate, etc.
    court_type: Mapped[Optional[str]] = mapped_column(String(50))
    court_name: Mapped[Optional[str]] = mapped_column(String(255))
    
    # Client info
    client_name: Mapped[Optional[str]] = mapped_column(String(255))
    opposite_party: Mapped[Optional[str]] = mapped_column(String(500))
    
    # Status
    status: Mapped[ChatStatus] = mapped_column(
        SQLEnum(ChatStatus), default=ChatStatus.ACTIVE
    )
    
    # Ownership
    created_by_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"),
        nullable=False
    )
    
    # Team (array of user IDs who can access this chat)
    team_member_ids: Mapped[Optional[list]] = mapped_column(ARRAY(UUID(as_uuid=True)))
    
    # AI Processing state
    documents_count: Mapped[int] = mapped_column(Integer, default=0)
    messages_count: Mapped[int] = mapped_column(Integer, default=0)
    last_ai_analysis: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    
    # Case summary (AI-generated from documents)
    ai_case_summary: Mapped[Optional[str]] = mapped_column(Text)
    ai_key_issues: Mapped[Optional[dict]] = mapped_column(JSONB)
    ai_strength_score: Mapped[Optional[float]] = mapped_column(Float)  # 0-1 confidence
    
    # Important dates extracted from documents
    filing_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    next_hearing_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    limitation_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    
    # Metadata
    tags: Mapped[Optional[list]] = mapped_column(ARRAY(String(50)))
    custom_fields: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )
    last_message_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    
    # Relationships
    messages: Mapped[List["ChatMessage"]] = relationship(
        "ChatMessage", back_populates="chat", cascade="all, delete-orphan",
        order_by="ChatMessage.created_at"
    )
    case_documents: Mapped[List["CaseDocument"]] = relationship(
        "CaseDocument", back_populates="chat", cascade="all, delete-orphan"
    )
    
    __table_args__ = (
        Index('ix_case_chats_org', 'organization_id'),
        Index('ix_case_chats_creator', 'created_by_id'),
        Index('ix_case_chats_status', 'status'),
        Index('ix_case_chats_case_number', 'case_number'),
        Index('ix_case_chats_updated', 'updated_at'),
    )


# ==================== Chat Message ====================
class ChatMessage(Base):
    """
    Individual message in a case chat.
    
    Stores both user queries and AI responses with full context.
    """
    
    __tablename__ = "chat_messages"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    
    chat_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("case_chats.id", ondelete="CASCADE"),
        nullable=False
    )
    
    # Message details
    role: Mapped[MessageRole] = mapped_column(
        SQLEnum(MessageRole), nullable=False
    )
    message_type: Mapped[MessageType] = mapped_column(
        SQLEnum(MessageType), default=MessageType.TEXT
    )
    
    # Content
    content: Mapped[str] = mapped_column(Text, nullable=False)
    
    # For AI responses
    citations: Mapped[Optional[dict]] = mapped_column(JSONB)  # List of citations with verification
    confidence: Mapped[Optional[float]] = mapped_column(Float)  # 0-1 confidence score
    sources_used: Mapped[Optional[list]] = mapped_column(ARRAY(String(255)))  # Document IDs used
    
    # Processing metadata
    tokens_used: Mapped[Optional[int]] = mapped_column(Integer)
    processing_time_ms: Mapped[Optional[int]] = mapped_column(Integer)
    model_used: Mapped[Optional[str]] = mapped_column(String(100))
    
    # Error handling
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    
    # User who sent (for user messages)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    
    # Feedback
    feedback_rating: Mapped[Optional[int]] = mapped_column(Integer)  # 1-5
    feedback_text: Mapped[Optional[str]] = mapped_column(Text)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    
    # Relationships
    chat: Mapped["CaseChat"] = relationship("CaseChat", back_populates="messages")
    
    __table_args__ = (
        Index('ix_chat_messages_chat', 'chat_id'),
        Index('ix_chat_messages_created', 'created_at'),
        Index('ix_chat_messages_role', 'role'),
    )


# ==================== Case Document (Chat-specific) ====================
class CaseDocument(Base):
    """
    Document uploaded to a specific case chat.
    
    Links documents to chats with processing status and AI analysis.
    """
    
    __tablename__ = "case_documents"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    
    # Links
    chat_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("case_chats.id", ondelete="CASCADE"),
        nullable=False
    )
    document_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("documents.id", ondelete="SET NULL")
    )
    
    # Document info (duplicated for quick access)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    
    # Document type classification
    document_type: Mapped[Optional[str]] = mapped_column(String(50))  # judgment, petition, contract, etc.
    document_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    
    # Upload source
    uploaded_via: Mapped[UploadSource] = mapped_column(
        SQLEnum(UploadSource), default=UploadSource.CHAT
    )
    uploaded_by_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"),
        nullable=False
    )
    
    # Processing status
    processing_status: Mapped[ProcessingStatus] = mapped_column(
        SQLEnum(ProcessingStatus), default=ProcessingStatus.PENDING
    )
    processing_error: Mapped[Optional[str]] = mapped_column(Text)
    processed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    
    # OCR
    ocr_text: Mapped[Optional[str]] = mapped_column(Text)
    ocr_confidence: Mapped[Optional[float]] = mapped_column(Float)
    
    # AI Analysis
    ai_summary: Mapped[Optional[str]] = mapped_column(Text)
    ai_key_points: Mapped[Optional[dict]] = mapped_column(JSONB)  # List of key points
    ai_entities: Mapped[Optional[dict]] = mapped_column(JSONB)  # Extracted entities
    ai_document_type: Mapped[Optional[str]] = mapped_column(String(50))  # AI-classified type
    ai_relevance_score: Mapped[Optional[float]] = mapped_column(Float)  # How relevant to case
    
    # Vector embedding status
    embedding_status: Mapped[ProcessingStatus] = mapped_column(
        SQLEnum(ProcessingStatus), default=ProcessingStatus.PENDING
    )
    embedding_id: Mapped[Optional[str]] = mapped_column(String(100))  # Vector DB reference
    
    # Extracted dates (important for legal)
    extracted_dates: Mapped[Optional[dict]] = mapped_column(JSONB)  # {filing_date, hearing_date, etc.}
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    
    # Relationships
    chat: Mapped["CaseChat"] = relationship("CaseChat", back_populates="case_documents")
    
    __table_args__ = (
        Index('ix_case_documents_chat', 'chat_id'),
        Index('ix_case_documents_status', 'processing_status'),
        Index('ix_case_documents_type', 'document_type'),
    )


# ==================== Case Activity Log ====================
class CaseActivity(Base):
    """
    Activity feed for a case chat.
    
    Tracks all actions: messages, uploads, AI analysis, etc.
    """
    
    __tablename__ = "case_activities"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    
    chat_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("case_chats.id", ondelete="CASCADE"),
        nullable=False
    )
    
    # Activity type
    activity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    # Types: message_sent, document_uploaded, ai_analysis, strategy_generated,
    #        case_updated, team_member_added, hearing_scheduled, etc.
    
    # Description
    description: Mapped[str] = mapped_column(Text, nullable=False)
    
    # Actor
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    actor_name: Mapped[Optional[str]] = mapped_column(String(200))  # For display
    
    # Related entities
    related_message_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True))
    related_document_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True))
    
    # Additional data
    extra_data: Mapped[Optional[dict]] = mapped_column(JSONB)
    
    # Timestamp
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    
    __table_args__ = (
        Index('ix_case_activities_chat', 'chat_id'),
        Index('ix_case_activities_created', 'created_at'),
        Index('ix_case_activities_type', 'activity_type'),
    )


# ==================== Legal Corpus (Indian Law) ====================
class LegalStatute(Base):
    """
    Indian Legal Statutes - Acts, Sections, Rules.
    
    Pre-loaded with Indian laws for reference.
    """
    
    __tablename__ = "legal_statutes"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    
    # Act information
    act_name: Mapped[str] = mapped_column(String(500), nullable=False)
    act_number: Mapped[Optional[str]] = mapped_column(String(50))
    act_year: Mapped[int] = mapped_column(Integer, nullable=False)
    
    # Section/Article
    section_number: Mapped[str] = mapped_column(String(50), nullable=False)
    section_title: Mapped[Optional[str]] = mapped_column(String(500))
    
    # Content
    content: Mapped[str] = mapped_column(Text, nullable=False)
    
    # Explanation/Illustrations
    explanation: Mapped[Optional[str]] = mapped_column(Text)
    illustrations: Mapped[Optional[dict]] = mapped_column(JSONB)  # List of illustrations
    
    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    repealed_by: Mapped[Optional[str]] = mapped_column(String(500))
    amendment_history: Mapped[Optional[dict]] = mapped_column(JSONB)
    
    # Search
    search_vector: Mapped[Optional[str]] = mapped_column(TSVECTOR)
    
    # Embedding
    embedding_id: Mapped[Optional[str]] = mapped_column(String(100))
    
    # Metadata
    category: Mapped[Optional[str]] = mapped_column(String(100))  # criminal, civil, corporate, etc.
    keywords: Mapped[Optional[list]] = mapped_column(ARRAY(String(100)))
    
    __table_args__ = (
        Index('ix_legal_statutes_act', 'act_name', 'act_year'),
        Index('ix_legal_statutes_section', 'section_number'),
        Index('ix_legal_statutes_search', 'search_vector', postgresql_using='gin'),
        UniqueConstraint('act_name', 'act_year', 'section_number', name='uq_statute'),
    )


class LegalJudgment(Base):
    """
    Indian Court Judgments from Supreme Court, High Courts, Tribunals.
    """
    
    __tablename__ = "legal_judgments"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    
    # Citation
    citation: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    # Format: "(2024) 5 SCC 123" or "AIR 2024 SC 456"
    
    alternate_citations: Mapped[Optional[list]] = mapped_column(ARRAY(String(255)))
    
    # Case details
    case_name: Mapped[str] = mapped_column(String(500), nullable=False)
    case_number: Mapped[Optional[str]] = mapped_column(String(100))
    
    # Court
    court: Mapped[str] = mapped_column(String(100), nullable=False)  # Supreme Court, Delhi HC, etc.
    bench: Mapped[Optional[str]] = mapped_column(String(500))  # Judge names
    
    # Date
    judgment_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    
    # Parties
    petitioner: Mapped[Optional[str]] = mapped_column(String(500))
    respondent: Mapped[Optional[str]] = mapped_column(String(500))
    
    # Content
    headnote: Mapped[Optional[str]] = mapped_column(Text)
    judgment_text: Mapped[str] = mapped_column(Text, nullable=False)
    
    # Classification
    subject: Mapped[Optional[list]] = mapped_column(ARRAY(String(100)))
    acts_referred: Mapped[Optional[list]] = mapped_column(ARRAY(String(255)))
    sections_referred: Mapped[Optional[list]] = mapped_column(ARRAY(String(100)))
    
    # Legal principles
    ratio_decidendi: Mapped[Optional[str]] = mapped_column(Text)
    key_holdings: Mapped[Optional[dict]] = mapped_column(JSONB)
    
    # Related cases
    cases_cited: Mapped[Optional[list]] = mapped_column(ARRAY(String(255)))
    cited_by: Mapped[Optional[list]] = mapped_column(ARRAY(String(255)))
    overruled_by: Mapped[Optional[str]] = mapped_column(String(255))
    
    # Search
    search_vector: Mapped[Optional[str]] = mapped_column(TSVECTOR)
    
    # Embedding
    embedding_id: Mapped[Optional[str]] = mapped_column(String(100))
    
    # Source
    source: Mapped[Optional[str]] = mapped_column(String(100))  # indiankanoon, scconline, etc.
    source_url: Mapped[Optional[str]] = mapped_column(String(500))
    
    __table_args__ = (
        Index('ix_legal_judgments_citation', 'citation'),
        Index('ix_legal_judgments_court', 'court'),
        Index('ix_legal_judgments_date', 'judgment_date'),
        Index('ix_legal_judgments_search', 'search_vector', postgresql_using='gin'),
    )
