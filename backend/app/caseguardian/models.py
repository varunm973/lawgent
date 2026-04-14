"""
CaseGuardian Database Models
============================

Models for deadline tracking, reminders, and case guardian features.
Enterprise-grade security with encryption and audit logging.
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
from sqlalchemy.dialects.postgresql import UUID, JSONB, ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.cases import CaseChat, CaseDocument
    from app.models.users import User


# ==================== Enums ====================
class DeadlineStatus(str, Enum):
    """Deadline completion status."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    MISSED = "missed"
    EXTENDED = "extended"
    CANCELLED = "cancelled"


class DeadlineType(str, Enum):
    """Types of legal deadlines."""
    HEARING_DATE = "hearing_date"
    FILING_DEADLINE = "filing_deadline"
    LIMITATION_DATE = "limitation_date"
    COMPLIANCE_DATE = "compliance_date"
    REPLY_DEADLINE = "reply_deadline"
    EVIDENCE_DEADLINE = "evidence_deadline"
    APPEAL_DEADLINE = "appeal_deadline"
    CUSTOM = "custom"


class ReminderChannel(str, Enum):
    """Notification channels."""
    EMAIL = "email"
    SMS = "sms"
    WHATSAPP = "whatsapp"
    TELEGRAM = "telegram"
    PUSH = "push"
    IN_APP = "in_app"


class ReminderStatus(str, Enum):
    """Reminder delivery status."""
    SCHEDULED = "scheduled"
    SENT = "sent"
    DELIVERED = "delivered"
    FAILED = "failed"
    ACKNOWLEDGED = "acknowledged"
    SNOOZED = "snoozed"


class UrgencyLevel(int, Enum):
    """Urgency level (1-5)."""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    URGENT = 4
    CRITICAL = 5


# ==================== Deadline Model ====================
class Deadline(Base):
    """
    Legal deadline tracking.
    
    Each deadline is linked to a case and can have multiple reminders.
    Automatically extracted from uploaded documents or manually created.
    """
    
    __tablename__ = "deadlines"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    
    # Organization (multi-tenant)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False
    )
    
    # Link to case
    case_chat_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("case_chats.id", ondelete="CASCADE"),
        nullable=False
    )
    
    # Deadline details
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    deadline_type: Mapped[DeadlineType] = mapped_column(
        SQLEnum(DeadlineType), nullable=False
    )
    
    # Date and time
    deadline_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    reminder_start_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True)
    )  # When to start sending reminders
    
    # Status
    status: Mapped[DeadlineStatus] = mapped_column(
        SQLEnum(DeadlineStatus), default=DeadlineStatus.PENDING
    )
    urgency_level: Mapped[int] = mapped_column(Integer, default=2)
    
    # Assignment
    assigned_to_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    assigned_team_ids: Mapped[Optional[list]] = mapped_column(ARRAY(UUID(as_uuid=True)))
    
    # Source tracking
    source_document_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("case_documents.id", ondelete="SET NULL")
    )
    is_auto_extracted: Mapped[bool] = mapped_column(Boolean, default=False)
    extraction_confidence: Mapped[Optional[float]] = mapped_column(Float)
    source_context: Mapped[Optional[str]] = mapped_column(Text)  # Text around the date
    
    # Legal basis
    legal_basis: Mapped[Optional[str]] = mapped_column(String(500))
    parent_deadline_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("deadlines.id", ondelete="SET NULL")
    )  # For calculated deadlines
    
    # Related documents
    required_document_types: Mapped[Optional[list]] = mapped_column(ARRAY(String(100)))
    linked_document_ids: Mapped[Optional[list]] = mapped_column(ARRAY(UUID(as_uuid=True)))
    
    # Client notification
    notify_client: Mapped[bool] = mapped_column(Boolean, default=False)
    client_phone: Mapped[Optional[str]] = mapped_column(String(20))
    client_email: Mapped[Optional[str]] = mapped_column(String(255))
    last_client_update: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    
    # Completion tracking
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    completed_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    completion_notes: Mapped[Optional[str]] = mapped_column(Text)
    filed_document_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True))
    
    # Extension handling
    original_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    extension_reason: Mapped[Optional[str]] = mapped_column(Text)
    extension_count: Mapped[int] = mapped_column(Integer, default=0)
    
    # Calendar sync
    google_calendar_event_id: Mapped[Optional[str]] = mapped_column(String(255))
    outlook_event_id: Mapped[Optional[str]] = mapped_column(String(255))
    
    # Metadata
    tags: Mapped[Optional[list]] = mapped_column(ARRAY(String(50)))
    custom_fields: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)
    
    # Audit
    created_by_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"),
        nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )
    
    # Relationships
    reminders: Mapped[List["DeadlineReminder"]] = relationship(
        "DeadlineReminder", back_populates="deadline", cascade="all, delete-orphan"
    )
    
    __table_args__ = (
        Index('ix_deadlines_org', 'organization_id'),
        Index('ix_deadlines_case', 'case_chat_id'),
        Index('ix_deadlines_date', 'deadline_date'),
        Index('ix_deadlines_status', 'status'),
        Index('ix_deadlines_urgency', 'urgency_level'),
        Index('ix_deadlines_assigned', 'assigned_to_id'),
    )


# ==================== Deadline Reminder ====================
class DeadlineReminder(Base):
    """
    Individual reminder for a deadline.
    
    Supports multiple channels (email, SMS, WhatsApp, Telegram).
    Tracks delivery status and acknowledgment.
    """
    
    __tablename__ = "deadline_reminders"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    
    deadline_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("deadlines.id", ondelete="CASCADE"),
        nullable=False
    )
    
    # Reminder timing
    scheduled_for: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    days_before: Mapped[int] = mapped_column(Integer, nullable=False)  # e.g., 7, 3, 1, 0
    
    # Channel
    channel: Mapped[ReminderChannel] = mapped_column(
        SQLEnum(ReminderChannel), nullable=False
    )
    recipient: Mapped[str] = mapped_column(String(255), nullable=False)  # Email/phone/chat_id
    recipient_name: Mapped[Optional[str]] = mapped_column(String(255))
    
    # Content
    message_template: Mapped[Optional[str]] = mapped_column(String(100))  # Template name
    message_content: Mapped[Optional[str]] = mapped_column(Text)  # Actual message sent
    
    # Status
    status: Mapped[ReminderStatus] = mapped_column(
        SQLEnum(ReminderStatus), default=ReminderStatus.SCHEDULED
    )
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    
    # Retry handling
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, default=3)
    last_error: Mapped[Optional[str]] = mapped_column(Text)
    next_retry_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    
    # External references
    external_message_id: Mapped[Optional[str]] = mapped_column(String(255))  # Twilio/Telegram message ID
    
    # Extra Data
    extra_data: Mapped[Optional[dict]] = mapped_column(JSONB)
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    
    # Relationships
    deadline: Mapped["Deadline"] = relationship("Deadline", back_populates="reminders")
    
    __table_args__ = (
        Index('ix_reminders_deadline', 'deadline_id'),
        Index('ix_reminders_scheduled', 'scheduled_for'),
        Index('ix_reminders_status', 'status'),
        Index('ix_reminders_channel', 'channel'),
    )


# ==================== User Notification Preferences ====================
class NotificationPreference(Base):
    """
    User preferences for notifications.
    
    Each user can configure their preferred channels and timing.
    """
    
    __tablename__ = "notification_preferences"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, unique=True
    )
    
    # Enabled channels
    email_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    sms_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    whatsapp_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    telegram_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    push_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    
    # Contact details
    phone_number: Mapped[Optional[str]] = mapped_column(String(20))
    telegram_chat_id: Mapped[Optional[str]] = mapped_column(String(50))
    whatsapp_number: Mapped[Optional[str]] = mapped_column(String(20))
    
    # Reminder timing (days before deadline)
    reminder_days: Mapped[list] = mapped_column(
        ARRAY(Integer), default=[7, 3, 1, 0]
    )  # Days before to send reminders
    
    # Quiet hours
    quiet_hours_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    quiet_hours_start: Mapped[int] = mapped_column(Integer, default=22)  # 10 PM
    quiet_hours_end: Mapped[int] = mapped_column(Integer, default=7)  # 7 AM
    timezone: Mapped[str] = mapped_column(String(50), default="Asia/Kolkata")
    
    # Urgency thresholds
    critical_always_notify: Mapped[bool] = mapped_column(Boolean, default=True)
    min_urgency_for_sms: Mapped[int] = mapped_column(Integer, default=3)
    
    # Digest preferences
    daily_digest_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    daily_digest_time: Mapped[int] = mapped_column(Integer, default=9)  # 9 AM
    weekly_summary_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    weekly_summary_day: Mapped[int] = mapped_column(Integer, default=1)  # Monday
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )
    
    __table_args__ = (
        Index('ix_notif_prefs_user', 'user_id'),
    )


# ==================== Telegram Bot Session ====================
class TelegramSession(Base):
    """
    Telegram bot user sessions.
    
    Links Telegram users to LawGent accounts for bot interactions.
    """
    
    __tablename__ = "telegram_sessions"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    
    # Telegram details
    telegram_user_id: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    telegram_chat_id: Mapped[str] = mapped_column(String(50), nullable=False)
    telegram_username: Mapped[Optional[str]] = mapped_column(String(100))
    telegram_first_name: Mapped[Optional[str]] = mapped_column(String(100))
    telegram_last_name: Mapped[Optional[str]] = mapped_column(String(100))
    
    # Link to LawGent user
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    organization_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="SET NULL")
    )
    
    # Session state
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    verification_code: Mapped[Optional[str]] = mapped_column(String(10))
    verification_expires: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    
    # Current context
    current_case_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True))
    conversation_state: Mapped[Optional[str]] = mapped_column(String(50))  # FSM state
    conversation_data: Mapped[Optional[dict]] = mapped_column(JSONB)
    
    # Activity
    last_active: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    message_count: Mapped[int] = mapped_column(Integer, default=0)
    
    # Security
    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False)
    block_reason: Mapped[Optional[str]] = mapped_column(String(255))
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    
    __table_args__ = (
        Index('ix_telegram_user', 'telegram_user_id'),
        Index('ix_telegram_lawgent_user', 'user_id'),
    )


# ==================== Calendar Integration ====================
class CalendarIntegration(Base):
    """
    External calendar integrations (Google Calendar, Outlook).
    
    Stores OAuth tokens and sync status.
    """
    
    __tablename__ = "calendar_integrations"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False
    )
    
    # Provider
    provider: Mapped[str] = mapped_column(String(50), nullable=False)  # google, outlook
    calendar_id: Mapped[Optional[str]] = mapped_column(String(255))  # Specific calendar
    calendar_name: Mapped[Optional[str]] = mapped_column(String(255))
    
    # OAuth tokens (encrypted)
    access_token: Mapped[str] = mapped_column(Text, nullable=False)  # Encrypted
    refresh_token: Mapped[Optional[str]] = mapped_column(Text)  # Encrypted
    token_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    
    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_sync: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    sync_error: Mapped[Optional[str]] = mapped_column(Text)
    
    # Settings
    sync_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    auto_create_events: Mapped[bool] = mapped_column(Boolean, default=True)
    event_color: Mapped[Optional[str]] = mapped_column(String(20))
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )
    
    __table_args__ = (
        Index('ix_calendar_user', 'user_id'),
        UniqueConstraint('user_id', 'provider', name='uq_user_provider'),
    )


# ==================== Activity Timeline ====================
class DeadlineActivity(Base):
    """
    Activity log for deadlines.
    
    Tracks all changes, reminders sent, and status updates.
    """
    
    __tablename__ = "deadline_activities"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    
    deadline_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("deadlines.id", ondelete="CASCADE"),
        nullable=False
    )
    
    # Activity type
    activity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    # Types: created, updated, status_changed, reminder_sent, reminder_acknowledged,
    #        extended, completed, assigned, calendar_synced, client_notified
    
    # Description
    description: Mapped[str] = mapped_column(Text, nullable=False)
    
    # Actor
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    actor_name: Mapped[Optional[str]] = mapped_column(String(200))
    is_system_action: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # Details
    old_value: Mapped[Optional[str]] = mapped_column(Text)
    new_value: Mapped[Optional[str]] = mapped_column(Text)
    extra_data: Mapped[Optional[dict]] = mapped_column(JSONB)
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    
    __table_args__ = (
        Index('ix_deadline_activities_deadline', 'deadline_id'),
        Index('ix_deadline_activities_created', 'created_at'),
        Index('ix_deadline_activities_type', 'activity_type'),
    )
