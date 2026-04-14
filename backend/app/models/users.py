"""
Enterprise User & Organization Models
======================================

Multi-tier role-based access control for law firms.
Supports: Senior Partners, Associates, Paralegals, Clients, Interns.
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
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.documents import Document, Case


# ==================== Enums ====================
class UserRole(str, Enum):
    """
    Enterprise role hierarchy for law firms.
    
    Permission levels (highest to lowest):
    1. SUPER_ADMIN - Platform administrators
    2. FIRM_ADMIN - Law firm administrators
    3. SENIOR_PARTNER - Full access, can delete
    4. PARTNER - Full access, limited deletion
    5. SENIOR_ASSOCIATE - Case management, no firm settings
    6. ASSOCIATE - Document access, limited case management
    7. PARALEGAL - Read + notes, no deletion
    8. CLIENT - Portal access to their documents only
    9. INTERN - Watermarked view only
    """
    SUPER_ADMIN = "super_admin"
    FIRM_ADMIN = "firm_admin"
    SENIOR_PARTNER = "senior_partner"
    PARTNER = "partner"
    SENIOR_ASSOCIATE = "senior_associate"
    ASSOCIATE = "associate"
    PARALEGAL = "paralegal"
    CLIENT = "client"
    INTERN = "intern"


class SubscriptionTier(str, Enum):
    """Subscription tiers for pricing."""
    TRIAL = "trial"
    STARTER = "starter"  # Small firms < 20 lawyers
    PROFESSIONAL = "professional"  # Medium firms 20-100
    ENTERPRISE = "enterprise"  # Large firms 100+
    ON_PREMISE = "on_premise"  # Self-hosted
    GOVERNMENT = "government"  # Government departments


class UserStatus(str, Enum):
    """User account status."""
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"
    PENDING_VERIFICATION = "pending_verification"
    LOCKED = "locked"


# ==================== Organization / Law Firm ====================
class Organization(Base):
    """
    Law firm or organization entity.
    
    Supports multi-tenancy with complete data isolation.
    """
    
    __tablename__ = "organizations"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    
    # Firm details
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    
    # Contact
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(20))
    website: Mapped[Optional[str]] = mapped_column(String(255))
    
    # Address
    address_line1: Mapped[Optional[str]] = mapped_column(String(255))
    address_line2: Mapped[Optional[str]] = mapped_column(String(255))
    city: Mapped[Optional[str]] = mapped_column(String(100))
    state: Mapped[Optional[str]] = mapped_column(String(100))
    postal_code: Mapped[Optional[str]] = mapped_column(String(20))
    country: Mapped[str] = mapped_column(String(2), default="IN")  # ISO 3166-1 alpha-2
    
    # Subscription & Limits
    subscription_tier: Mapped[SubscriptionTier] = mapped_column(
        SQLEnum(SubscriptionTier), default=SubscriptionTier.TRIAL
    )
    max_users: Mapped[int] = mapped_column(Integer, default=5)
    max_storage_gb: Mapped[int] = mapped_column(Integer, default=10)
    storage_used_bytes: Mapped[int] = mapped_column(Integer, default=0)
    
    # Features
    features: Mapped[dict] = mapped_column(JSONB, default=dict)
    custom_domain: Mapped[Optional[str]] = mapped_column(String(255))
    
    # Compliance
    bar_council_registration: Mapped[Optional[str]] = mapped_column(String(100))
    gstin: Mapped[Optional[str]] = mapped_column(String(15))
    
    # Security settings
    enforce_mfa: Mapped[bool] = mapped_column(Boolean, default=True)
    allowed_ip_ranges: Mapped[Optional[list]] = mapped_column(ARRAY(String(45)))
    session_timeout_minutes: Mapped[int] = mapped_column(Integer, default=15)
    
    # Branding
    logo_url: Mapped[Optional[str]] = mapped_column(String(500))
    primary_color: Mapped[Optional[str]] = mapped_column(String(7))  # Hex color
    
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
    users: Mapped[List["User"]] = relationship("User", back_populates="organization")
    departments: Mapped[List["Department"]] = relationship(
        "Department", back_populates="organization"
    )
    
    __table_args__ = (
        Index('ix_organizations_slug', 'slug'),
        Index('ix_organizations_subscription', 'subscription_tier'),
    )


class Department(Base):
    """
    Department within a law firm.
    
    E.g., Litigation, Corporate, IP, Tax, Real Estate.
    """
    
    __tablename__ = "departments"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE")
    )
    
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    head_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    
    # Relationships
    organization: Mapped["Organization"] = relationship(
        "Organization", back_populates="departments"
    )
    users: Mapped[List["User"]] = relationship(
        "User", back_populates="department", foreign_keys="[User.department_id]"
    )
    
    __table_args__ = (
        UniqueConstraint('organization_id', 'name', name='uq_dept_org_name'),
    )


# ==================== User ====================
class User(Base):
    """
    Enterprise user model with full profile and security.
    """
    
    __tablename__ = "users"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    
    # Organization
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE")
    )
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("departments.id", ondelete="SET NULL")
    )
    
    # Authentication
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    
    # Profile
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(20))
    avatar_url: Mapped[Optional[str]] = mapped_column(String(500))
    
    # Professional details
    designation: Mapped[Optional[str]] = mapped_column(String(100))
    bar_council_id: Mapped[Optional[str]] = mapped_column(String(50))
    enrollment_date: Mapped[Optional[datetime]] = mapped_column(DateTime)
    specializations: Mapped[Optional[list]] = mapped_column(ARRAY(String(100)))
    
    # Role & Permissions
    role: Mapped[UserRole] = mapped_column(
        SQLEnum(UserRole), default=UserRole.ASSOCIATE
    )
    custom_permissions: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)
    
    # Status
    status: Mapped[UserStatus] = mapped_column(
        SQLEnum(UserStatus), default=UserStatus.PENDING_VERIFICATION
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # MFA
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    mfa_secret: Mapped[Optional[str]] = mapped_column(String(255))  # Encrypted
    backup_codes: Mapped[Optional[list]] = mapped_column(ARRAY(String(20)))
    
    # Security tracking
    failed_login_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_login: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_password_change: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True)
    )
    password_history: Mapped[Optional[list]] = mapped_column(ARRAY(String(255)))
    
    # Notification preferences
    notification_preferences: Mapped[dict] = mapped_column(
        JSONB, default=lambda: {
            "email_notifications": True,
            "push_notifications": True,
            "case_updates": True,
            "document_shares": True,
            "ai_alerts": True
        }
    )
    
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
    organization: Mapped["Organization"] = relationship(
        "Organization", back_populates="users"
    )
    department: Mapped[Optional["Department"]] = relationship(
        "Department", back_populates="users", foreign_keys=[department_id]
    )
    sessions: Mapped[List["UserSession"]] = relationship(
        "UserSession", back_populates="user", cascade="all, delete-orphan"
    )
    api_keys: Mapped[List["APIKey"]] = relationship(
        "APIKey", back_populates="user", cascade="all, delete-orphan"
    )
    
    __table_args__ = (
        Index('ix_users_email', 'email'),
        Index('ix_users_org_role', 'organization_id', 'role'),
        Index('ix_users_status', 'status'),
    )
    
    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"
    
    @property
    def is_partner(self) -> bool:
        return self.role in [UserRole.SENIOR_PARTNER, UserRole.PARTNER]
    
    @property
    def can_delete_documents(self) -> bool:
        return self.role in [
            UserRole.SUPER_ADMIN, UserRole.FIRM_ADMIN,
            UserRole.SENIOR_PARTNER, UserRole.PARTNER
        ]
    
    @property
    def can_manage_users(self) -> bool:
        return self.role in [
            UserRole.SUPER_ADMIN, UserRole.FIRM_ADMIN, UserRole.SENIOR_PARTNER
        ]


# ==================== Session Management ====================
class UserSession(Base):
    """
    Active user sessions with device tracking.
    """
    
    __tablename__ = "user_sessions"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE")
    )
    
    # Session token (hashed)
    refresh_token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    
    # Device info
    device_fingerprint: Mapped[str] = mapped_column(String(64))
    device_name: Mapped[Optional[str]] = mapped_column(String(100))
    device_type: Mapped[Optional[str]] = mapped_column(String(50))  # desktop, mobile, tablet
    browser: Mapped[Optional[str]] = mapped_column(String(100))
    os: Mapped[Optional[str]] = mapped_column(String(100))
    
    # Location
    ip_address: Mapped[str] = mapped_column(String(45))
    location_city: Mapped[Optional[str]] = mapped_column(String(100))
    location_country: Mapped[Optional[str]] = mapped_column(String(2))
    
    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    last_activity: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    
    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="sessions")
    
    __table_args__ = (
        Index('ix_sessions_user_active', 'user_id', 'is_active'),
        Index('ix_sessions_expires', 'expires_at'),
    )


# ==================== API Keys ====================
class APIKey(Base):
    """
    API keys for programmatic access.
    """
    
    __tablename__ = "api_keys"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE")
    )
    
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    key_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    key_prefix: Mapped[str] = mapped_column(String(10), nullable=False)  # For identification
    
    # Permissions
    scopes: Mapped[list] = mapped_column(ARRAY(String(50)), default=list)
    
    # Rate limiting
    rate_limit_per_minute: Mapped[int] = mapped_column(Integer, default=60)
    
    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_used: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    
    # Expiry
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    
    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="api_keys")
    
    __table_args__ = (
        Index('ix_api_keys_user', 'user_id'),
        Index('ix_api_keys_hash', 'key_hash'),
    )


# ==================== Permission Definitions ====================
class Permission:
    """
    Permission constants for role-based access.
    """
    
    # Document permissions
    DOCUMENT_CREATE = "document:create"
    DOCUMENT_READ = "document:read"
    DOCUMENT_UPDATE = "document:update"
    DOCUMENT_DELETE = "document:delete"
    DOCUMENT_DOWNLOAD = "document:download"
    DOCUMENT_SHARE = "document:share"
    
    # Case permissions
    CASE_CREATE = "case:create"
    CASE_READ = "case:read"
    CASE_UPDATE = "case:update"
    CASE_DELETE = "case:delete"
    CASE_ASSIGN = "case:assign"
    
    # AI permissions
    AI_QUERY = "ai:query"
    AI_RESEARCH = "ai:research"
    AI_DRAFT = "ai:draft"
    AI_REVIEW = "ai:review"
    
    # User management
    USER_CREATE = "user:create"
    USER_READ = "user:read"
    USER_UPDATE = "user:update"
    USER_DELETE = "user:delete"
    
    # Organization
    ORG_SETTINGS = "org:settings"
    ORG_BILLING = "org:billing"
    ORG_AUDIT = "org:audit"
    
    # System
    SYSTEM_ADMIN = "system:admin"


# Role -> Permissions mapping
ROLE_PERMISSIONS = {
    UserRole.SUPER_ADMIN: ["*"],  # All permissions
    
    UserRole.FIRM_ADMIN: [
        Permission.DOCUMENT_CREATE, Permission.DOCUMENT_READ,
        Permission.DOCUMENT_UPDATE, Permission.DOCUMENT_DELETE,
        Permission.DOCUMENT_DOWNLOAD, Permission.DOCUMENT_SHARE,
        Permission.CASE_CREATE, Permission.CASE_READ,
        Permission.CASE_UPDATE, Permission.CASE_DELETE, Permission.CASE_ASSIGN,
        Permission.AI_QUERY, Permission.AI_RESEARCH, Permission.AI_DRAFT, Permission.AI_REVIEW,
        Permission.USER_CREATE, Permission.USER_READ, Permission.USER_UPDATE, Permission.USER_DELETE,
        Permission.ORG_SETTINGS, Permission.ORG_BILLING, Permission.ORG_AUDIT,
    ],
    
    UserRole.SENIOR_PARTNER: [
        Permission.DOCUMENT_CREATE, Permission.DOCUMENT_READ,
        Permission.DOCUMENT_UPDATE, Permission.DOCUMENT_DELETE,
        Permission.DOCUMENT_DOWNLOAD, Permission.DOCUMENT_SHARE,
        Permission.CASE_CREATE, Permission.CASE_READ,
        Permission.CASE_UPDATE, Permission.CASE_DELETE, Permission.CASE_ASSIGN,
        Permission.AI_QUERY, Permission.AI_RESEARCH, Permission.AI_DRAFT, Permission.AI_REVIEW,
        Permission.USER_CREATE, Permission.USER_READ, Permission.USER_UPDATE,
        Permission.ORG_SETTINGS, Permission.ORG_AUDIT,
    ],
    
    UserRole.PARTNER: [
        Permission.DOCUMENT_CREATE, Permission.DOCUMENT_READ,
        Permission.DOCUMENT_UPDATE, Permission.DOCUMENT_DELETE,
        Permission.DOCUMENT_DOWNLOAD, Permission.DOCUMENT_SHARE,
        Permission.CASE_CREATE, Permission.CASE_READ,
        Permission.CASE_UPDATE, Permission.CASE_ASSIGN,
        Permission.AI_QUERY, Permission.AI_RESEARCH, Permission.AI_DRAFT, Permission.AI_REVIEW,
        Permission.USER_READ,
    ],
    
    UserRole.SENIOR_ASSOCIATE: [
        Permission.DOCUMENT_CREATE, Permission.DOCUMENT_READ,
        Permission.DOCUMENT_UPDATE, Permission.DOCUMENT_DOWNLOAD, Permission.DOCUMENT_SHARE,
        Permission.CASE_CREATE, Permission.CASE_READ, Permission.CASE_UPDATE,
        Permission.AI_QUERY, Permission.AI_RESEARCH, Permission.AI_DRAFT, Permission.AI_REVIEW,
    ],
    
    UserRole.ASSOCIATE: [
        Permission.DOCUMENT_CREATE, Permission.DOCUMENT_READ,
        Permission.DOCUMENT_UPDATE, Permission.DOCUMENT_DOWNLOAD,
        Permission.CASE_READ, Permission.CASE_UPDATE,
        Permission.AI_QUERY, Permission.AI_RESEARCH, Permission.AI_DRAFT,
    ],
    
    UserRole.PARALEGAL: [
        Permission.DOCUMENT_READ, Permission.DOCUMENT_DOWNLOAD,
        Permission.CASE_READ,
        Permission.AI_QUERY, Permission.AI_RESEARCH,
    ],
    
    UserRole.CLIENT: [
        Permission.DOCUMENT_READ,  # Only their documents
        Permission.CASE_READ,  # Only their cases
    ],
    
    UserRole.INTERN: [
        Permission.DOCUMENT_READ,  # Watermarked view
        Permission.CASE_READ,
    ],
}


def has_permission(user: User, permission: str) -> bool:
    """
    Check if user has specific permission.
    
    Args:
        user: User object
        permission: Permission string
        
    Returns:
        True if user has permission
    """
    role_perms = ROLE_PERMISSIONS.get(user.role, [])
    
    # Super admin has all permissions
    if "*" in role_perms:
        return True
    
    # Check role permissions
    if permission in role_perms:
        return True
    
    # Check custom permissions
    if user.custom_permissions:
        return permission in user.custom_permissions.get("granted", [])
    
    return False
