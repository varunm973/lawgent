"""Database models package."""
from app.models.users import (
    Organization,
    Department,
    User,
    UserSession,
    APIKey,
    UserRole,
    UserStatus,
    SubscriptionTier,
)

from app.models.documents import (
    Case,
    Document,
    DocumentAnnotation,
    Hearing,
    CaseNote,
    TimeEntry,
    DocumentType,
    DocumentStatus,
    CaseStatus,
    CaseType,
    CourtType,
)

from app.models.cases import (
    CaseChat,
    ChatMessage,
    CaseDocument,
    CaseActivity,
    LegalStatute,
    LegalJudgment,
    ChatStatus,
    MessageRole,
    MessageType,
    ProcessingStatus,
    UploadSource,
)

__all__ = [
    # Users
    "Organization",
    "Department", 
    "User",
    "UserSession",
    "APIKey",
    "UserRole",
    "UserStatus",
    "SubscriptionTier",
    # Documents
    "Case",
    "Document",
    "DocumentAnnotation",
    "Hearing",
    "CaseNote",
    "TimeEntry",
    "DocumentType",
    "DocumentStatus",
    "CaseStatus",
    "CaseType",
    "CourtType",
    # Case Chat
    "CaseChat",
    "ChatMessage",
    "CaseDocument",
    "CaseActivity",
    "LegalStatute",
    "LegalJudgment",
    "ChatStatus",
    "MessageRole",
    "MessageType",
    "ProcessingStatus",
    "UploadSource",
]