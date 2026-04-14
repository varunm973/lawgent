"""
Enterprise Document & Case Models
=================================

Document management with version control (GitHub-style),
complete audit trail, and case management integration.
"""

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    Boolean,
    Column,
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
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.users import User, Organization


# ==================== Enums ====================
class DocumentType(str, Enum):
    """Legal document types."""
    # Court Documents
    PETITION = "petition"
    WRITTEN_STATEMENT = "written_statement"
    REPLY = "reply"
    REJOINDER = "rejoinder"
    AFFIDAVIT = "affidavit"
    APPLICATION = "application"
    MEMO = "memo"
    JUDGMENT = "judgment"
    ORDER = "order"
    DECREE = "decree"
    
    # Contracts
    CONTRACT = "contract"
    AGREEMENT = "agreement"
    MOU = "mou"
    NDA = "nda"
    LOI = "letter_of_intent"
    
    # Corporate
    BOARD_RESOLUTION = "board_resolution"
    SHAREHOLDER_AGREEMENT = "shareholder_agreement"
    AOA = "articles_of_association"
    MOA = "memorandum_of_association"
    
    # IP
    TRADEMARK_APPLICATION = "trademark_application"
    PATENT_APPLICATION = "patent_application"
    COPYRIGHT_REGISTRATION = "copyright_registration"
    
    # Research
    LEGAL_OPINION = "legal_opinion"
    RESEARCH_MEMO = "research_memo"
    CASE_BRIEF = "case_brief"
    
    # General
    CORRESPONDENCE = "correspondence"
    NOTICE = "notice"
    EVIDENCE = "evidence"
    OTHER = "other"


class DocumentStatus(str, Enum):
    """Document lifecycle status."""
    DRAFT = "draft"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    FILED = "filed"
    EXECUTED = "executed"
    ARCHIVED = "archived"


class CaseStatus(str, Enum):
    """Legal case status."""
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    PENDING_HEARING = "pending_hearing"
    RESERVED = "reserved"
    DECIDED = "decided"
    CLOSED = "closed"
    APPEALED = "appealed"
    ARCHIVED = "archived"


class CaseType(str, Enum):
    """Types of legal matters."""
    CIVIL = "civil"
    CRIMINAL = "criminal"
    CORPORATE = "corporate"
    TAXATION = "taxation"
    LABOR = "labor"
    INTELLECTUAL_PROPERTY = "intellectual_property"
    REAL_ESTATE = "real_estate"
    FAMILY = "family"
    ARBITRATION = "arbitration"
    REGULATORY = "regulatory"
    CONSTITUTIONAL = "constitutional"
    CONSUMER = "consumer"
    OTHER = "other"


class CourtType(str, Enum):
    """Indian court hierarchy."""
    SUPREME_COURT = "supreme_court"
    HIGH_COURT = "high_court"
    DISTRICT_COURT = "district_court"
    SESSIONS_COURT = "sessions_court"
    MAGISTRATE_COURT = "magistrate_court"
    NCLT = "nclt"  # National Company Law Tribunal
    NCLAT = "nclat"  # Appellate Tribunal
    NGT = "ngt"  # National Green Tribunal
    ITAT = "itat"  # Income Tax Appellate Tribunal
    RERA = "rera"  # Real Estate Regulatory Authority
    CONSUMER_FORUM = "consumer_forum"
    ARBITRATION = "arbitration"
    OTHER = "other"


# ==================== Case Model ====================
class Case(Base):
    """
    Legal case/matter management.
    
    Central entity linking documents, parties, and activities.
    """
    
    __tablename__ = "cases"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE")
    )
    
    # Case identification
    case_number: Mapped[str] = mapped_column(String(100), nullable=False)  # Internal
    court_case_number: Mapped[Optional[str]] = mapped_column(String(100))  # Court's number
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    
    # Classification
    case_type: Mapped[CaseType] = mapped_column(SQLEnum(CaseType))
    court_type: Mapped[Optional[CourtType]] = mapped_column(SQLEnum(CourtType))
    court_name: Mapped[Optional[str]] = mapped_column(String(255))
    bench: Mapped[Optional[str]] = mapped_column(String(255))  # Judge(s)
    
    # Status
    status: Mapped[CaseStatus] = mapped_column(
        SQLEnum(CaseStatus), default=CaseStatus.OPEN
    )
    priority: Mapped[str] = mapped_column(String(20), default="medium")  # low, medium, high, critical
    
    # Description
    description: Mapped[Optional[str]] = mapped_column(Text)
    facts: Mapped[Optional[str]] = mapped_column(Text)
    issues: Mapped[Optional[list]] = mapped_column(ARRAY(Text))
    
    # Parties
    client_name: Mapped[str] = mapped_column(String(255), nullable=False)
    client_type: Mapped[str] = mapped_column(String(50), default="individual")  # individual, company, government
    opposite_party: Mapped[Optional[str]] = mapped_column(String(500))
    
    # Assignment
    lead_lawyer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    team_member_ids: Mapped[Optional[list]] = mapped_column(ARRAY(UUID(as_uuid=True)))
    
    # Important dates
    filing_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    next_hearing_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    limitation_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    
    # Financial
    estimated_value: Mapped[Optional[float]] = mapped_column(Float)
    fee_arrangement: Mapped[Optional[str]] = mapped_column(String(50))  # hourly, fixed, contingency
    retainer_amount: Mapped[Optional[float]] = mapped_column(Float)
    
    # Metadata
    tags: Mapped[Optional[list]] = mapped_column(ARRAY(String(50)))
    custom_fields: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)
    
    # E-Court integration
    ecourt_cnr_number: Mapped[Optional[str]] = mapped_column(String(50))  # CNR for e-courts
    
    # Full-text search
    search_vector: Mapped[Optional[str]] = mapped_column(TSVECTOR)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    
    # Relationships
    documents: Mapped[List["Document"]] = relationship(
        "Document", back_populates="case", cascade="all, delete-orphan"
    )
    hearings: Mapped[List["Hearing"]] = relationship(
        "Hearing", back_populates="case", cascade="all, delete-orphan"
    )
    notes: Mapped[List["CaseNote"]] = relationship(
        "CaseNote", back_populates="case", cascade="all, delete-orphan"
    )
    time_entries: Mapped[List["TimeEntry"]] = relationship(
        "TimeEntry", back_populates="case", cascade="all, delete-orphan"
    )
    
    __table_args__ = (
        UniqueConstraint('organization_id', 'case_number', name='uq_case_org_number'),
        Index('ix_cases_org_status', 'organization_id', 'status'),
        Index('ix_cases_court_number', 'court_case_number'),
        Index('ix_cases_next_hearing', 'next_hearing_date'),
        Index('ix_cases_search', 'search_vector', postgresql_using='gin'),
    )


# ==================== Document Model ====================
class Document(Base):
    """
    Document with version control.
    
    Every change creates a new version, maintaining complete history.
    """
    
    __tablename__ = "documents"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE")
    )
    case_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cases.id", ondelete="SET NULL")
    )
    
    # Document info
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    document_type: Mapped[DocumentType] = mapped_column(
        SQLEnum(DocumentType), default=DocumentType.OTHER
    )
    
    # File info
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)  # Encrypted storage path
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)  # Bytes
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False)  # SHA-256
    
    # Version control
    version: Mapped[int] = mapped_column(Integer, default=1)
    parent_document_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("documents.id", ondelete="SET NULL")
    )
    is_latest: Mapped[bool] = mapped_column(Boolean, default=True)
    
    # Status
    status: Mapped[DocumentStatus] = mapped_column(
        SQLEnum(DocumentStatus), default=DocumentStatus.DRAFT
    )
    
    # Ownership
    created_by_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    last_modified_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    
    # Access control
    is_confidential: Mapped[bool] = mapped_column(Boolean, default=False)
    access_level: Mapped[str] = mapped_column(String(50), default="team")  # team, case, organization, public
    allowed_user_ids: Mapped[Optional[list]] = mapped_column(ARRAY(UUID(as_uuid=True)))
    
    # OCR & Content
    ocr_processed: Mapped[bool] = mapped_column(Boolean, default=False)
    ocr_text: Mapped[Optional[str]] = mapped_column(Text)
    ocr_confidence: Mapped[Optional[float]] = mapped_column(Float)
    
    # AI Processing
    ai_summary: Mapped[Optional[str]] = mapped_column(Text)
    ai_entities: Mapped[Optional[dict]] = mapped_column(JSONB)  # Extracted entities
    ai_classifications: Mapped[Optional[list]] = mapped_column(ARRAY(String(50)))
    embedding_id: Mapped[Optional[str]] = mapped_column(String(100))  # Vector DB reference
    
    # Metadata
    tags: Mapped[Optional[list]] = mapped_column(ARRAY(String(50)))
    custom_metadata: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)
    
    # Legal metadata
    execution_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    expiry_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    parties: Mapped[Optional[list]] = mapped_column(ARRAY(String(255)))
    
    # Full-text search
    search_vector: Mapped[Optional[str]] = mapped_column(TSVECTOR)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )
    
    # Soft delete
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    deleted_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True))
    
    # Relationships
    case: Mapped[Optional["Case"]] = relationship("Case", back_populates="documents")
    versions: Mapped[List["Document"]] = relationship(
        "Document",
        foreign_keys=[parent_document_id],
        remote_side="Document.id",
        backref="child_versions"
    )
    annotations: Mapped[List["DocumentAnnotation"]] = relationship(
        "DocumentAnnotation", back_populates="document", cascade="all, delete-orphan"
    )
    
    __table_args__ = (
        Index('ix_documents_org_type', 'organization_id', 'document_type'),
        Index('ix_documents_case', 'case_id'),
        Index('ix_documents_hash', 'file_hash'),
        Index('ix_documents_search', 'search_vector', postgresql_using='gin'),
        Index('ix_documents_parent_version', 'parent_document_id', 'version'),
    )


class DocumentAnnotation(Base):
    """
    Annotations and comments on documents.
    
    Supports highlighting, notes, and collaborative review.
    """
    
    __tablename__ = "document_annotations"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE")
    )
    
    # Annotation type
    annotation_type: Mapped[str] = mapped_column(String(50))  # highlight, comment, note, issue
    
    # Position (for PDF highlighting)
    page_number: Mapped[Optional[int]] = mapped_column(Integer)
    position: Mapped[Optional[dict]] = mapped_column(JSONB)  # x, y, width, height
    selected_text: Mapped[Optional[str]] = mapped_column(Text)
    
    # Content
    content: Mapped[str] = mapped_column(Text, nullable=False)
    
    # Threading
    parent_annotation_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("document_annotations.id", ondelete="CASCADE")
    )
    
    # Status
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    resolved_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True))
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )
    
    # Relationships
    document: Mapped["Document"] = relationship("Document", back_populates="annotations")
    replies: Mapped[List["DocumentAnnotation"]] = relationship(
        "DocumentAnnotation",
        foreign_keys=[parent_annotation_id],
        remote_side="DocumentAnnotation.id",
        backref="child_replies"
    )


# ==================== Hearing Model ====================
class Hearing(Base):
    """
    Court hearing records.
    """
    
    __tablename__ = "hearings"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE")
    )
    
    # Hearing details
    hearing_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    hearing_type: Mapped[str] = mapped_column(String(100))  # arguments, evidence, judgment, misc
    court_room: Mapped[Optional[str]] = mapped_column(String(50))
    judge: Mapped[Optional[str]] = mapped_column(String(255))
    
    # Outcome
    status: Mapped[str] = mapped_column(String(50), default="scheduled")  # scheduled, completed, adjourned, cancelled
    outcome: Mapped[Optional[str]] = mapped_column(Text)
    next_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    
    # Notes
    notes: Mapped[Optional[str]] = mapped_column(Text)
    action_items: Mapped[Optional[list]] = mapped_column(ARRAY(Text))
    
    # Attendance
    appearing_lawyers: Mapped[Optional[list]] = mapped_column(ARRAY(UUID(as_uuid=True)))
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )
    
    # Relationships
    case: Mapped["Case"] = relationship("Case", back_populates="hearings")
    
    __table_args__ = (
        Index('ix_hearings_case_date', 'case_id', 'hearing_date'),
        Index('ix_hearings_date', 'hearing_date'),
    )


# ==================== Case Notes ====================
class CaseNote(Base):
    """
    Internal case notes and research.
    """
    
    __tablename__ = "case_notes"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    
    # Note content
    title: Mapped[Optional[str]] = mapped_column(String(255))
    content: Mapped[str] = mapped_column(Text, nullable=False)
    note_type: Mapped[str] = mapped_column(String(50), default="general")  # general, research, strategy, communication
    
    # Visibility
    is_private: Mapped[bool] = mapped_column(Boolean, default=False)  # Only creator can see
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )
    
    # Relationships
    case: Mapped["Case"] = relationship("Case", back_populates="notes")


# ==================== Time Tracking (Billing) ====================
class TimeEntry(Base):
    """
    Time tracking for billing integration.
    """
    
    __tablename__ = "time_entries"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE")
    )
    case_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cases.id", ondelete="SET NULL")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE")
    )
    
    # Time details
    date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    
    # Description
    description: Mapped[str] = mapped_column(Text, nullable=False)
    activity_type: Mapped[str] = mapped_column(String(100))  # research, drafting, court, meeting, etc.
    
    # Billing
    billable: Mapped[bool] = mapped_column(Boolean, default=True)
    hourly_rate: Mapped[Optional[float]] = mapped_column(Float)
    amount: Mapped[Optional[float]] = mapped_column(Float)
    
    # Status
    status: Mapped[str] = mapped_column(String(50), default="draft")  # draft, submitted, approved, billed
    
    # AI suggestions
    ai_suggested: Mapped[bool] = mapped_column(Boolean, default=False)
    ai_confidence: Mapped[Optional[float]] = mapped_column(Float)
    
    # External sync
    external_id: Mapped[Optional[str]] = mapped_column(String(100))  # For QuickBooks/Zoho sync
    synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )
    
    # Relationships
    case: Mapped[Optional["Case"]] = relationship("Case", back_populates="time_entries")
    
    __table_args__ = (
        Index('ix_time_entries_user_date', 'user_id', 'date'),
        Index('ix_time_entries_case', 'case_id'),
        Index('ix_time_entries_status', 'status'),
    )
