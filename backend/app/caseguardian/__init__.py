"""
CaseGuardian Module
===================

AI-powered deadline and document tracker for lawyers.
Features:
- Legal document date extraction
- Automated deadline tracking
- Telegram/WhatsApp notifications
- Calendar integration
- Real-time case status
"""

from app.caseguardian.legal_parser import LegalParser
from app.caseguardian.deadline_tracker import DeadlineTracker
from app.caseguardian.reminder_service import ReminderService

__all__ = [
    "LegalParser",
    "DeadlineTracker", 
    "ReminderService"
]
