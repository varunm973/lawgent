"""
Enterprise Audit Logging System
===============================

Immutable audit logs with blockchain-style integrity verification.
Compliant with legal retention requirements (7+ years).
"""

import hashlib
import json
import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

import structlog
from sqlalchemy import Column, DateTime, Index, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import Base


logger = structlog.get_logger(__name__)


class AuditAction(str, Enum):
    """Audit action types."""
    # Authentication
    LOGIN_SUCCESS = "auth.login.success"
    LOGIN_FAILED = "auth.login.failed"
    LOGOUT = "auth.logout"
    MFA_ENABLED = "auth.mfa.enabled"
    MFA_DISABLED = "auth.mfa.disabled"
    PASSWORD_CHANGED = "auth.password.changed"
    PASSWORD_RESET = "auth.password.reset"
    
    # Document Actions
    DOCUMENT_CREATED = "document.created"
    DOCUMENT_VIEWED = "document.viewed"
    DOCUMENT_UPDATED = "document.updated"
    DOCUMENT_DELETED = "document.deleted"
    DOCUMENT_DOWNLOADED = "document.downloaded"
    DOCUMENT_SHARED = "document.shared"
    DOCUMENT_VERSION_CREATED = "document.version.created"
    
    # Case Actions
    CASE_CREATED = "case.created"
    CASE_UPDATED = "case.updated"
    CASE_CLOSED = "case.closed"
    CASE_ASSIGNED = "case.assigned"
    
    # AI Actions
    AI_QUERY = "ai.query"
    AI_RESEARCH = "ai.research"
    AI_DRAFT = "ai.draft"
    AI_REVIEW = "ai.review"
    
    # Admin Actions
    USER_CREATED = "admin.user.created"
    USER_UPDATED = "admin.user.updated"
    USER_DELETED = "admin.user.deleted"
    ROLE_ASSIGNED = "admin.role.assigned"
    PERMISSION_CHANGED = "admin.permission.changed"
    SETTINGS_CHANGED = "admin.settings.changed"
    
    # Security Events
    SUSPICIOUS_ACTIVITY = "security.suspicious"
    ACCESS_DENIED = "security.access_denied"
    RATE_LIMIT_EXCEEDED = "security.rate_limit"
    IP_BLOCKED = "security.ip_blocked"
    
    # System Events
    SYSTEM_ERROR = "system.error"
    BACKUP_CREATED = "system.backup.created"
    EXPORT_GENERATED = "system.export"


class AuditLog(Base):
    """
    Audit log entry with blockchain-style integrity.
    
    Each entry contains a hash of the previous entry,
    creating an immutable chain of records.
    """
    
    __tablename__ = "audit_logs"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Timestamp with timezone
    timestamp = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True
    )
    
    # Actor information
    user_id = Column(UUID(as_uuid=True), nullable=True, index=True)
    user_email = Column(String(255), nullable=True)
    user_role = Column(String(50), nullable=True)
    organization_id = Column(UUID(as_uuid=True), nullable=True, index=True)
    
    # Action details
    action = Column(String(100), nullable=False, index=True)
    resource_type = Column(String(50), nullable=True)  # document, case, user, etc.
    resource_id = Column(UUID(as_uuid=True), nullable=True, index=True)
    
    # Request context
    ip_address = Column(String(45), nullable=True)  # IPv6 support
    user_agent = Column(String(500), nullable=True)
    session_id = Column(String(100), nullable=True)
    request_id = Column(String(100), nullable=True)
    
    # Change details
    details = Column(JSONB, nullable=True)  # Action-specific details
    old_values = Column(JSONB, nullable=True)  # Previous state
    new_values = Column(JSONB, nullable=True)  # New state
    
    # Integrity chain
    previous_hash = Column(String(64), nullable=True)  # SHA-256 of previous entry
    entry_hash = Column(String(64), nullable=False, unique=True)  # SHA-256 of this entry
    
    # Additional metadata
    severity = Column(String(20), default="info")  # info, warning, critical
    
    __table_args__ = (
        Index('ix_audit_logs_timestamp_action', 'timestamp', 'action'),
        Index('ix_audit_logs_user_timestamp', 'user_id', 'timestamp'),
        Index('ix_audit_logs_org_timestamp', 'organization_id', 'timestamp'),
    )
    
    def calculate_hash(self) -> str:
        """Calculate SHA-256 hash of this entry for integrity verification."""
        hash_content = {
            "id": str(self.id),
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "user_id": str(self.user_id) if self.user_id else None,
            "action": self.action,
            "resource_type": self.resource_type,
            "resource_id": str(self.resource_id) if self.resource_id else None,
            "details": self.details,
            "previous_hash": self.previous_hash,
        }
        
        content_str = json.dumps(hash_content, sort_keys=True, default=str)
        return hashlib.sha256(content_str.encode()).hexdigest()


class AuditLogger:
    """
    Enterprise audit logger with integrity chain.
    
    Usage:
        audit = AuditLogger(db_session)
        await audit.log(
            action=AuditAction.DOCUMENT_VIEWED,
            user_id=user.id,
            resource_type="document",
            resource_id=document.id,
            details={"document_name": "Contract.pdf"}
        )
    """
    
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def _get_previous_hash(self) -> Optional[str]:
        """Get hash of the most recent audit entry."""
        from sqlalchemy import select
        
        result = await self.db.execute(
            select(AuditLog.entry_hash)
            .order_by(AuditLog.timestamp.desc())
            .limit(1)
        )
        row = result.scalar_one_or_none()
        return row
    
    async def log(
        self,
        action: AuditAction | str,
        user_id: Optional[uuid.UUID] = None,
        user_email: Optional[str] = None,
        user_role: Optional[str] = None,
        organization_id: Optional[uuid.UUID] = None,
        resource_type: Optional[str] = None,
        resource_id: Optional[uuid.UUID] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        session_id: Optional[str] = None,
        request_id: Optional[str] = None,
        details: Optional[dict[str, Any]] = None,
        old_values: Optional[dict[str, Any]] = None,
        new_values: Optional[dict[str, Any]] = None,
        severity: str = "info"
    ) -> AuditLog:
        """
        Create an immutable audit log entry.
        
        Args:
            action: Action type (from AuditAction enum)
            user_id: Acting user's ID
            user_email: Acting user's email
            user_role: Acting user's role
            organization_id: Organization/firm ID
            resource_type: Type of resource affected
            resource_id: ID of resource affected
            ip_address: Client IP address
            user_agent: Client user agent
            session_id: Session identifier
            request_id: Request correlation ID
            details: Additional action details
            old_values: Previous state (for updates)
            new_values: New state (for updates)
            severity: Log severity level
            
        Returns:
            Created AuditLog entry
        """
        # Get previous hash for chain integrity
        previous_hash = await self._get_previous_hash()
        
        # Create entry
        entry = AuditLog(
            id=uuid.uuid4(),
            timestamp=datetime.now(timezone.utc),
            user_id=user_id,
            user_email=user_email,
            user_role=user_role,
            organization_id=organization_id,
            action=action.value if isinstance(action, AuditAction) else action,
            resource_type=resource_type,
            resource_id=resource_id,
            ip_address=ip_address,
            user_agent=user_agent,
            session_id=session_id,
            request_id=request_id,
            details=details,
            old_values=old_values,
            new_values=new_values,
            previous_hash=previous_hash,
            severity=severity
        )
        
        # Calculate entry hash
        entry.entry_hash = entry.calculate_hash()
        
        # Persist
        self.db.add(entry)
        await self.db.flush()
        
        # Also log to structured logger
        logger.info(
            "audit_event",
            action=entry.action,
            user_id=str(user_id) if user_id else None,
            resource_type=resource_type,
            resource_id=str(resource_id) if resource_id else None,
            severity=severity
        )
        
        return entry
    
    async def verify_chain_integrity(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> dict[str, Any]:
        """
        Verify the integrity of the audit log chain.
        
        Returns:
            Dict with verification results
        """
        from sqlalchemy import select
        
        query = select(AuditLog).order_by(AuditLog.timestamp)
        
        if start_date:
            query = query.where(AuditLog.timestamp >= start_date)
        if end_date:
            query = query.where(AuditLog.timestamp <= end_date)
        
        result = await self.db.execute(query)
        entries = result.scalars().all()
        
        if not entries:
            return {"verified": True, "entries_checked": 0}
        
        broken_links = []
        hash_mismatches = []
        previous_hash = None
        
        for entry in entries:
            # Verify previous hash link
            if entry.previous_hash != previous_hash:
                broken_links.append({
                    "entry_id": str(entry.id),
                    "timestamp": entry.timestamp.isoformat(),
                    "expected_previous": previous_hash,
                    "actual_previous": entry.previous_hash
                })
            
            # Verify entry hash
            calculated_hash = entry.calculate_hash()
            if entry.entry_hash != calculated_hash:
                hash_mismatches.append({
                    "entry_id": str(entry.id),
                    "timestamp": entry.timestamp.isoformat(),
                    "stored_hash": entry.entry_hash,
                    "calculated_hash": calculated_hash
                })
            
            previous_hash = entry.entry_hash
        
        return {
            "verified": len(broken_links) == 0 and len(hash_mismatches) == 0,
            "entries_checked": len(entries),
            "broken_links": broken_links,
            "hash_mismatches": hash_mismatches
        }


# ==================== Audit Context Manager ====================
class AuditContext:
    """
    Context manager for automatic audit logging.
    
    Usage:
        async with AuditContext(db, user_id=user.id) as audit:
            await audit.log(AuditAction.DOCUMENT_CREATED, ...)
    """
    
    def __init__(
        self,
        db: AsyncSession,
        user_id: Optional[uuid.UUID] = None,
        user_email: Optional[str] = None,
        organization_id: Optional[uuid.UUID] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        request_id: Optional[str] = None
    ):
        self.db = db
        self.user_id = user_id
        self.user_email = user_email
        self.organization_id = organization_id
        self.ip_address = ip_address
        self.user_agent = user_agent
        self.request_id = request_id
        self._logger = AuditLogger(db)
    
    async def __aenter__(self) -> "AuditContext":
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass
    
    async def log(
        self,
        action: AuditAction | str,
        resource_type: Optional[str] = None,
        resource_id: Optional[uuid.UUID] = None,
        details: Optional[dict] = None,
        **kwargs
    ) -> AuditLog:
        """Log with pre-filled context."""
        return await self._logger.log(
            action=action,
            user_id=kwargs.get("user_id", self.user_id),
            user_email=kwargs.get("user_email", self.user_email),
            organization_id=kwargs.get("organization_id", self.organization_id),
            ip_address=kwargs.get("ip_address", self.ip_address),
            user_agent=kwargs.get("user_agent", self.user_agent),
            request_id=kwargs.get("request_id", self.request_id),
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
            **{k: v for k, v in kwargs.items() if k not in [
                "user_id", "user_email", "organization_id",
                "ip_address", "user_agent", "request_id"
            ]}
        )
