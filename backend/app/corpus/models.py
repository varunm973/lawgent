"""
Indian Legal Corpus Models
==========================

Comprehensive database models for Indian legal data:
- Supreme Court judgments (1950-present)
- High Court judgments (all 25 High Courts)
- Bare Acts (Central & State)
- Tribunals (NCLT, NGT, ITAT, etc.)
- Legal citations and references
"""

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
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


# ==================== Enums ====================
class CourtName(str, Enum):
    """Indian courts."""
    SUPREME_COURT = "supreme_court"
    
    # High Courts (All 25)
    DELHI_HC = "delhi_high_court"
    BOMBAY_HC = "bombay_high_court"
    CALCUTTA_HC = "calcutta_high_court"
    MADRAS_HC = "madras_high_court"
    KARNATAKA_HC = "karnataka_high_court"
    KERALA_HC = "kerala_high_court"
    ANDHRA_PRADESH_HC = "andhra_pradesh_high_court"
    TELANGANA_HC = "telangana_high_court"
    ALLAHABAD_HC = "allahabad_high_court"
    RAJASTHAN_HC = "rajasthan_high_court"
    PUNJAB_HARYANA_HC = "punjab_haryana_high_court"
    GUJARAT_HC = "gujarat_high_court"
    ORISSA_HC = "orissa_high_court"
    PATNA_HC = "patna_high_court"
    JHARKHAND_HC = "jharkhand_high_court"
    CHHATTISGARH_HC = "chhattisgarh_high_court"
    MP_HC = "madhya_pradesh_high_court"
    HIMACHAL_PRADESH_HC = "himachal_pradesh_high_court"
    UTTARAKHAND_HC = "uttarakhand_high_court"
    GAUHATI_HC = "gauhati_high_court"
    MANIPUR_HC = "manipur_high_court"
    MEGHALAYA_HC = "meghalaya_high_court"
    TRIPURA_HC = "tripura_high_court"
    SIKKIM_HC = "sikkim_high_court"
    JK_LADAKH_HC = "jammu_kashmir_ladakh_high_court"
    
    # Tribunals
    NCLT = "nclt"
    NCLAT = "nclat"
    NGT = "ngt"
    ITAT = "itat"
    CAT = "cat"
    DRT = "drt"
    DRAT = "drat"
    SAT = "sat"
    TDSAT = "tdsat"


class JudgmentType(str, Enum):
    """Types of judgments."""
    FINAL_JUDGMENT = "final_judgment"
    INTERIM_ORDER = "interim_order"
    REVIEW = "review"
    REVISION = "revision"
    APPEAL = "appeal"
    WRIT = "writ"
    CONSTITUTIONAL = "constitutional"
    CIVIL = "civil"
    CRIMINAL = "criminal"
    PIL = "pil"


class ActType(str, Enum):
    """Types of legislation."""
    CENTRAL_ACT = "central_act"
    STATE_ACT = "state_act"
    ORDINANCE = "ordinance"
    RULES = "rules"
    REGULATIONS = "regulations"
    NOTIFICATION = "notification"
    CIRCULAR = "circular"
    CONSTITUTION = "constitution"


# ==================== Judgment Model ====================
class Judgment(Base):
    """
    Legal judgment/case law from Indian courts.
    
    Comprehensive model with citation linking and AI analysis.
    """
    
    __tablename__ = "judgments"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    
    # Citation identifiers
    citation: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    alternate_citations: Mapped[Optional[list]] = mapped_column(ARRAY(String(255)))
    neutral_citation: Mapped[Optional[str]] = mapped_column(String(255))  # Court's official citation
    
    # Court info
    court: Mapped[CourtName] = mapped_column(String(100), nullable=False, index=True)
    bench: Mapped[Optional[str]] = mapped_column(String(500))  # Judge names
    bench_size: Mapped[Optional[int]] = mapped_column(Integer)  # 1, 2, 3, 5, 7, etc.
    
    # Case identification
    case_number: Mapped[str] = mapped_column(String(255), nullable=False)
    case_type: Mapped[Optional[str]] = mapped_column(String(100))  # Civil Appeal, SLP, Writ, etc.
    diary_number: Mapped[Optional[str]] = mapped_column(String(100))
    
    # Parties
    petitioner: Mapped[str] = mapped_column(Text, nullable=False)
    respondent: Mapped[str] = mapped_column(Text, nullable=False)
    case_title: Mapped[str] = mapped_column(String(500), nullable=False)
    
    # Dates
    judgment_date: Mapped[datetime] = mapped_column(Date, nullable=False, index=True)
    filing_date: Mapped[Optional[datetime]] = mapped_column(Date)
    
    # Judgment type & result
    judgment_type: Mapped[JudgmentType] = mapped_column(
        String(50), default=JudgmentType.FINAL_JUDGMENT
    )
    result: Mapped[Optional[str]] = mapped_column(String(100))  # Allowed, Dismissed, etc.
    
    # Full text
    full_text: Mapped[str] = mapped_column(Text, nullable=False)
    headnotes: Mapped[Optional[str]] = mapped_column(Text)
    
    # Subject classification
    subject: Mapped[Optional[str]] = mapped_column(String(255))  # Primary subject
    subjects: Mapped[Optional[list]] = mapped_column(ARRAY(String(100)))
    keywords: Mapped[Optional[list]] = mapped_column(ARRAY(String(100)))
    
    # Legal provisions
    acts_referred: Mapped[Optional[list]] = mapped_column(ARRAY(String(255)))
    sections_referred: Mapped[Optional[list]] = mapped_column(ARRAY(String(100)))
    
    # Citation analysis
    cases_cited: Mapped[Optional[list]] = mapped_column(ARRAY(String(255)))  # Citations this case refers to
    cited_by_count: Mapped[int] = mapped_column(Integer, default=0)  # How many cases cite this
    
    # Precedent status
    is_overruled: Mapped[bool] = mapped_column(Boolean, default=False)
    overruled_by: Mapped[Optional[str]] = mapped_column(String(255))
    is_landmark: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # AI Analysis
    ai_summary: Mapped[Optional[str]] = mapped_column(Text)
    ai_ratio_decidendi: Mapped[Optional[str]] = mapped_column(Text)  # Core legal principle
    ai_obiter_dicta: Mapped[Optional[str]] = mapped_column(Text)  # Passing remarks
    ai_key_holdings: Mapped[Optional[list]] = mapped_column(ARRAY(Text))
    ai_classification_confidence: Mapped[Optional[float]] = mapped_column(Float)
    
    # Vector embedding reference
    embedding_id: Mapped[Optional[str]] = mapped_column(String(100))
    
    # Full-text search
    search_vector: Mapped[Optional[str]] = mapped_column(TSVECTOR)
    
    # Source metadata
    source: Mapped[str] = mapped_column(String(100))  # indian_kanoon, manupatra, scc, official
    source_url: Mapped[Optional[str]] = mapped_column(String(500))
    pdf_url: Mapped[Optional[str]] = mapped_column(String(500))
    
    # Quality
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    verified_by: Mapped[Optional[str]] = mapped_column(String(100))
    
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
    cited_judgments: Mapped[List["JudgmentCitation"]] = relationship(
        "JudgmentCitation",
        foreign_keys="[JudgmentCitation.citing_judgment_id]",
        back_populates="citing_judgment"
    )
    
    __table_args__ = (
        Index('ix_judgments_court_date', 'court', 'judgment_date'),
        Index('ix_judgments_subjects', 'subjects', postgresql_using='gin'),
        Index('ix_judgments_keywords', 'keywords', postgresql_using='gin'),
        Index('ix_judgments_search', 'search_vector', postgresql_using='gin'),
        Index('ix_judgments_landmark', 'is_landmark'),
    )


class JudgmentCitation(Base):
    """
    Citation relationships between judgments.
    
    Tracks which judgments cite which, with context.
    """
    
    __tablename__ = "judgment_citations"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    
    # The judgment that contains the citation
    citing_judgment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("judgments.id", ondelete="CASCADE")
    )
    
    # The judgment being cited (may not exist in our DB)
    cited_judgment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("judgments.id", ondelete="SET NULL")
    )
    cited_citation: Mapped[str] = mapped_column(String(255), nullable=False)  # Always store citation string
    
    # Context
    citation_context: Mapped[Optional[str]] = mapped_column(Text)  # Surrounding text
    citation_type: Mapped[str] = mapped_column(String(50), default="referred")  # referred, followed, distinguished, overruled
    
    # Position
    paragraph_number: Mapped[Optional[int]] = mapped_column(Integer)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    
    # Relationships
    citing_judgment: Mapped["Judgment"] = relationship(
        "Judgment",
        foreign_keys=[citing_judgment_id],
        back_populates="cited_judgments"
    )
    
    __table_args__ = (
        Index('ix_citations_citing', 'citing_judgment_id'),
        Index('ix_citations_cited', 'cited_judgment_id'),
        UniqueConstraint('citing_judgment_id', 'cited_citation', name='uq_citation_pair'),
    )


# ==================== Legislation Model ====================
class Act(Base):
    """
    Legislation - Acts, Rules, Regulations.
    
    Includes section-level granularity and amendment tracking.
    """
    
    __tablename__ = "acts"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    
    # Identification
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    short_title: Mapped[str] = mapped_column(String(255), nullable=False)
    act_number: Mapped[Optional[str]] = mapped_column(String(50))  # e.g., "Act No. 9 of 1872"
    
    # Type & Jurisdiction
    act_type: Mapped[ActType] = mapped_column(String(50), nullable=False)
    jurisdiction: Mapped[str] = mapped_column(String(100), default="central")  # central or state name
    
    # Dates
    enactment_date: Mapped[Optional[datetime]] = mapped_column(Date)
    commencement_date: Mapped[Optional[datetime]] = mapped_column(Date)
    
    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    repealed_date: Mapped[Optional[datetime]] = mapped_column(Date)
    repealed_by: Mapped[Optional[str]] = mapped_column(String(255))
    
    # Content
    preamble: Mapped[Optional[str]] = mapped_column(Text)
    full_text: Mapped[Optional[str]] = mapped_column(Text)
    
    # Classification
    subjects: Mapped[Optional[list]] = mapped_column(ARRAY(String(100)))
    keywords: Mapped[Optional[list]] = mapped_column(ARRAY(String(100)))
    
    # Amendments
    amendment_history: Mapped[Optional[dict]] = mapped_column(JSONB, default=list)
    last_amended_date: Mapped[Optional[datetime]] = mapped_column(Date)
    
    # AI Analysis
    ai_summary: Mapped[Optional[str]] = mapped_column(Text)
    
    # Source
    source_url: Mapped[Optional[str]] = mapped_column(String(500))
    gazette_reference: Mapped[Optional[str]] = mapped_column(String(255))
    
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
    
    # Relationships
    sections: Mapped[List["ActSection"]] = relationship(
        "ActSection", back_populates="act", cascade="all, delete-orphan"
    )
    
    __table_args__ = (
        Index('ix_acts_type_jurisdiction', 'act_type', 'jurisdiction'),
        Index('ix_acts_subjects', 'subjects', postgresql_using='gin'),
        Index('ix_acts_search', 'search_vector', postgresql_using='gin'),
        UniqueConstraint('act_number', 'jurisdiction', name='uq_act_number'),
    )


class ActSection(Base):
    """
    Individual sections within an Act.
    
    Enables precise section-level searching and citation.
    """
    
    __tablename__ = "act_sections"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    act_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("acts.id", ondelete="CASCADE")
    )
    
    # Section identification
    section_number: Mapped[str] = mapped_column(String(50), nullable=False)
    section_title: Mapped[Optional[str]] = mapped_column(String(500))
    
    # Hierarchy
    parent_section_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("act_sections.id", ondelete="SET NULL")
    )
    chapter: Mapped[Optional[str]] = mapped_column(String(100))
    part: Mapped[Optional[str]] = mapped_column(String(100))
    
    # Content
    text: Mapped[str] = mapped_column(Text, nullable=False)
    
    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    omitted_date: Mapped[Optional[datetime]] = mapped_column(Date)
    substituted_date: Mapped[Optional[datetime]] = mapped_column(Date)
    
    # Amendment tracking
    original_text: Mapped[Optional[str]] = mapped_column(Text)
    amendment_notes: Mapped[Optional[str]] = mapped_column(Text)
    
    # AI Analysis
    ai_summary: Mapped[Optional[str]] = mapped_column(Text)
    ai_interpretation: Mapped[Optional[str]] = mapped_column(Text)
    
    # Embedding
    embedding_id: Mapped[Optional[str]] = mapped_column(String(100))
    
    # Order
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    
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
    
    # Relationships
    act: Mapped["Act"] = relationship("Act", back_populates="sections")
    subsections: Mapped[List["ActSection"]] = relationship(
        "ActSection",
        foreign_keys=[parent_section_id],
        backref="parent"
    )
    
    __table_args__ = (
        Index('ix_sections_act_number', 'act_id', 'section_number'),
        Index('ix_sections_search', 'search_vector', postgresql_using='gin'),
        UniqueConstraint('act_id', 'section_number', name='uq_act_section'),
    )


# ==================== Legal Concept / Topic ====================
class LegalConcept(Base):
    """
    Legal concepts for knowledge graph.
    
    Enables semantic understanding of legal topics.
    """
    
    __tablename__ = "legal_concepts"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    
    # Hierarchy
    parent_concept_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("legal_concepts.id", ondelete="SET NULL")
    )
    
    # Aliases
    aliases: Mapped[Optional[list]] = mapped_column(ARRAY(String(255)))
    
    # Related acts and sections
    relevant_acts: Mapped[Optional[list]] = mapped_column(ARRAY(String(255)))
    relevant_sections: Mapped[Optional[list]] = mapped_column(ARRAY(String(100)))
    
    # Landmark cases
    landmark_cases: Mapped[Optional[list]] = mapped_column(ARRAY(String(255)))
    
    # AI-generated content
    ai_explanation: Mapped[Optional[str]] = mapped_column(Text)
    
    # Embedding
    embedding_id: Mapped[Optional[str]] = mapped_column(String(100))
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )
    
    # Self-referential relationship
    sub_concepts: Mapped[List["LegalConcept"]] = relationship(
        "LegalConcept",
        foreign_keys=[parent_concept_id],
        backref="parent"
    )
