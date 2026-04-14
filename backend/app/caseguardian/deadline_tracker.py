"""
Deadline Tracker Service
========================

Core service for tracking and managing legal deadlines.
Features:
- Automatic deadline extraction from documents
- Deadline status management
- Calendar synchronization
- Team assignment
"""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import structlog
from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.caseguardian.models import (
    Deadline,
    DeadlineReminder,
    DeadlineStatus,
    DeadlineType,
    DeadlineActivity,
    ReminderChannel,
    ReminderStatus,
    NotificationPreference,
)
from app.caseguardian.legal_parser import LegalParser, ParseResult, ExtractedDate, DateType
from app.models.cases import CaseChat, CaseDocument

logger = structlog.get_logger(__name__)


class DeadlineTracker:
    """
    Deadline Tracker Service
    
    Manages the full lifecycle of legal deadlines.
    """
    
    # Mapping from parser date types to deadline types
    DATE_TYPE_MAPPING = {
        DateType.HEARING_DATE: DeadlineType.HEARING_DATE,
        DateType.FILING_DEADLINE: DeadlineType.FILING_DEADLINE,
        DateType.LIMITATION_DATE: DeadlineType.LIMITATION_DATE,
        DateType.COMPLIANCE_DATE: DeadlineType.COMPLIANCE_DATE,
        DateType.REPLY_DEADLINE: DeadlineType.REPLY_DEADLINE,
        DateType.EVIDENCE_DEADLINE: DeadlineType.EVIDENCE_DEADLINE,
        DateType.APPEAL_DEADLINE: DeadlineType.FILING_DEADLINE,
    }
    
    # Default reminder days before deadline
    DEFAULT_REMINDER_DAYS = [7, 3, 1, 0]
    
    def __init__(self, session: AsyncSession, parser: LegalParser = None):
        self.session = session
        self.parser = parser or LegalParser()
    
    async def extract_deadlines_from_document(
        self,
        document_id: uuid.UUID,
        document_text: str,
        case_id: uuid.UUID,
        organization_id: uuid.UUID,
        user_id: uuid.UUID,
        order_date: Optional[datetime] = None
    ) -> List[Deadline]:
        """
        Extract deadlines from a document and create them.
        
        Args:
            document_id: ID of the source document
            document_text: OCR/extracted text from document
            case_id: Associated case ID
            organization_id: Organization ID
            user_id: User who uploaded
            order_date: Known order date (optional)
            
        Returns:
            List of created Deadline objects
        """
        # Parse document
        parse_result = self.parser.parse_document(document_text, order_date)
        
        created_deadlines = []
        
        # Get case info for titles
        case = await self.session.get(CaseChat, case_id)
        case_name = case.title if case else "Unknown Case"
        
        for extracted_date in parse_result.dates_found:
            # Skip past dates
            if extracted_date.date < datetime.now(timezone.utc):
                continue
            
            # Create deadline
            deadline_type = self.DATE_TYPE_MAPPING.get(
                extracted_date.date_type, 
                DeadlineType.CUSTOM
            )
            
            title = self._generate_deadline_title(extracted_date, case_name)
            
            deadline = Deadline(
                organization_id=organization_id,
                case_chat_id=case_id,
                title=title,
                description=extracted_date.context,
                deadline_type=deadline_type,
                deadline_date=extracted_date.date,
                status=DeadlineStatus.PENDING,
                urgency_level=extracted_date.urgency_level,
                source_document_id=document_id,
                is_auto_extracted=True,
                extraction_confidence=extracted_date.confidence,
                source_context=extracted_date.context,
                legal_basis=extracted_date.legal_basis,
                created_by_id=user_id,
            )
            
            self.session.add(deadline)
            created_deadlines.append(deadline)
        
        await self.session.flush()
        
        # Create reminders for each deadline
        for deadline in created_deadlines:
            await self._create_default_reminders(deadline, user_id)
            
            # Log activity
            activity = DeadlineActivity(
                deadline_id=deadline.id,
                activity_type="created",
                description=f"Deadline automatically extracted from document",
                user_id=user_id,
                is_system_action=True,
                metadata={
                    "source": "document_extraction",
                    "confidence": deadline.extraction_confidence,
                    "document_id": str(document_id)
                }
            )
            self.session.add(activity)
        
        await self.session.commit()
        
        logger.info(
            "deadlines_extracted",
            document_id=str(document_id),
            count=len(created_deadlines)
        )
        
        return created_deadlines
    
    def _generate_deadline_title(
        self, 
        extracted: ExtractedDate, 
        case_name: str
    ) -> str:
        """Generate a descriptive title for the deadline."""
        type_titles = {
            DateType.HEARING_DATE: "Hearing",
            DateType.FILING_DEADLINE: "Filing Deadline",
            DateType.LIMITATION_DATE: "Limitation Period Expires",
            DateType.COMPLIANCE_DATE: "Compliance Due",
            DateType.REPLY_DEADLINE: "Reply/Written Statement Due",
            DateType.EVIDENCE_DEADLINE: "Evidence",
            DateType.APPEAL_DEADLINE: "Appeal Filing Deadline",
        }
        
        base_title = type_titles.get(extracted.date_type, "Deadline")
        
        # Add context if available
        context_lower = extracted.source_phrase.lower() if extracted.source_phrase else ""
        
        if "written statement" in context_lower:
            return f"File Written Statement - {case_name}"
        elif "reply" in context_lower:
            return f"File Reply - {case_name}"
        elif "evidence" in context_lower:
            return f"Evidence Recording - {case_name}"
        elif "compliance" in context_lower:
            return f"Compliance Report - {case_name}"
        elif "hearing" in context_lower or "next date" in context_lower:
            return f"Next Hearing - {case_name}"
        
        return f"{base_title} - {case_name}"
    
    async def _create_default_reminders(
        self, 
        deadline: Deadline,
        user_id: uuid.UUID
    ):
        """Create default reminders for a deadline."""
        # Get user preferences
        result = await self.session.execute(
            select(NotificationPreference).where(
                NotificationPreference.user_id == user_id
            )
        )
        prefs = result.scalar_one_or_none()
        
        reminder_days = prefs.reminder_days if prefs else self.DEFAULT_REMINDER_DAYS
        
        # Determine channels
        channels = []
        if prefs:
            if prefs.email_enabled:
                channels.append(ReminderChannel.EMAIL)
            if prefs.telegram_enabled and prefs.telegram_chat_id:
                channels.append(ReminderChannel.TELEGRAM)
            if prefs.sms_enabled and prefs.phone_number:
                channels.append(ReminderChannel.SMS)
            if prefs.push_enabled:
                channels.append(ReminderChannel.PUSH)
        else:
            channels = [ReminderChannel.EMAIL, ReminderChannel.IN_APP]
        
        # Create reminders
        for days in reminder_days:
            reminder_date = deadline.deadline_date - timedelta(days=days)
            
            # Skip if reminder date is in the past
            if reminder_date < datetime.now(timezone.utc):
                continue
            
            for channel in channels:
                reminder = DeadlineReminder(
                    deadline_id=deadline.id,
                    scheduled_for=reminder_date,
                    days_before=days,
                    channel=channel,
                    recipient=self._get_recipient_for_channel(channel, prefs),
                    recipient_name="",  # Will be filled during send
                    status=ReminderStatus.SCHEDULED,
                )
                self.session.add(reminder)
    
    def _get_recipient_for_channel(
        self, 
        channel: ReminderChannel,
        prefs: Optional[NotificationPreference]
    ) -> str:
        """Get recipient address for a channel."""
        if not prefs:
            return ""
        
        if channel == ReminderChannel.EMAIL:
            return ""  # Will use user's email
        elif channel == ReminderChannel.TELEGRAM:
            return prefs.telegram_chat_id or ""
        elif channel == ReminderChannel.SMS:
            return prefs.phone_number or ""
        elif channel == ReminderChannel.WHATSAPP:
            return prefs.whatsapp_number or ""
        
        return ""
    
    async def create_deadline(
        self,
        case_id: uuid.UUID,
        organization_id: uuid.UUID,
        user_id: uuid.UUID,
        title: str,
        deadline_date: datetime,
        deadline_type: DeadlineType = DeadlineType.CUSTOM,
        description: str = "",
        assigned_to_id: Optional[uuid.UUID] = None,
        notify_client: bool = False,
        client_phone: str = None,
        client_email: str = None,
    ) -> Deadline:
        """
        Create a new deadline manually.
        
        Args:
            case_id: Associated case ID
            organization_id: Organization ID
            user_id: Creating user ID
            title: Deadline title
            deadline_date: Deadline datetime
            deadline_type: Type of deadline
            description: Optional description
            assigned_to_id: Assigned lawyer/staff
            notify_client: Whether to notify client
            client_phone: Client phone for notifications
            client_email: Client email for notifications
            
        Returns:
            Created Deadline object
        """
        # Calculate urgency
        days_until = (deadline_date - datetime.now(timezone.utc)).days
        urgency = 5 if days_until <= 1 else 4 if days_until <= 3 else 3 if days_until <= 7 else 2 if days_until <= 14 else 1
        
        deadline = Deadline(
            organization_id=organization_id,
            case_chat_id=case_id,
            title=title,
            description=description,
            deadline_type=deadline_type,
            deadline_date=deadline_date,
            status=DeadlineStatus.PENDING,
            urgency_level=urgency,
            assigned_to_id=assigned_to_id,
            notify_client=notify_client,
            client_phone=client_phone,
            client_email=client_email,
            is_auto_extracted=False,
            created_by_id=user_id,
        )
        
        self.session.add(deadline)
        await self.session.flush()
        
        # Create reminders
        await self._create_default_reminders(deadline, user_id)
        
        # Log activity
        activity = DeadlineActivity(
            deadline_id=deadline.id,
            activity_type="created",
            description=f"Deadline created manually: {title}",
            user_id=user_id,
            is_system_action=False,
        )
        self.session.add(activity)
        
        await self.session.commit()
        
        # Create calendar event
        from app.caseguardian.google_integration import create_deadline_calendar_event
        
        event_id = await create_deadline_calendar_event(
            user_id=str(user_id),
            deadline_title=title,
            deadline_date=deadline_date,
            case_name="",  # Would get from case
            description=description
        )
        
        if event_id:
            deadline.google_calendar_event_id = event_id
            await self.session.commit()
        
        logger.info(
            "deadline_created",
            deadline_id=str(deadline.id),
            title=title,
            date=deadline_date.isoformat()
        )
        
        return deadline
    
    async def update_deadline_status(
        self,
        deadline_id: uuid.UUID,
        new_status: DeadlineStatus,
        user_id: uuid.UUID,
        notes: str = ""
    ) -> Deadline:
        """
        Update deadline status.
        
        Args:
            deadline_id: Deadline ID
            new_status: New status
            user_id: User making the change
            notes: Optional notes
            
        Returns:
            Updated Deadline object
        """
        deadline = await self.session.get(Deadline, deadline_id)
        
        if not deadline:
            raise ValueError(f"Deadline {deadline_id} not found")
        
        old_status = deadline.status
        deadline.status = new_status
        
        if new_status == DeadlineStatus.COMPLETED:
            deadline.completed_at = datetime.now(timezone.utc)
            deadline.completed_by_id = user_id
            deadline.completion_notes = notes
        
        # Log activity
        activity = DeadlineActivity(
            deadline_id=deadline_id,
            activity_type="status_changed",
            description=f"Status changed from {old_status.value} to {new_status.value}",
            user_id=user_id,
            old_value=old_status.value,
            new_value=new_status.value,
            metadata={"notes": notes} if notes else None,
        )
        self.session.add(activity)
        
        await self.session.commit()
        
        logger.info(
            "deadline_status_updated",
            deadline_id=str(deadline_id),
            old_status=old_status.value,
            new_status=new_status.value
        )
        
        return deadline
    
    async def extend_deadline(
        self,
        deadline_id: uuid.UUID,
        new_date: datetime,
        user_id: uuid.UUID,
        reason: str
    ) -> Deadline:
        """
        Extend a deadline.
        
        Args:
            deadline_id: Deadline ID
            new_date: New deadline date
            user_id: User making the change
            reason: Reason for extension
            
        Returns:
            Updated Deadline object
        """
        deadline = await self.session.get(Deadline, deadline_id)
        
        if not deadline:
            raise ValueError(f"Deadline {deadline_id} not found")
        
        old_date = deadline.deadline_date
        
        # Store original if first extension
        if not deadline.original_date:
            deadline.original_date = old_date
        
        deadline.deadline_date = new_date
        deadline.status = DeadlineStatus.EXTENDED
        deadline.extension_reason = reason
        deadline.extension_count += 1
        
        # Recalculate urgency
        days_until = (new_date - datetime.now(timezone.utc)).days
        deadline.urgency_level = 5 if days_until <= 1 else 4 if days_until <= 3 else 3 if days_until <= 7 else 2 if days_until <= 14 else 1
        
        # Update reminders
        await self._update_reminders_for_extension(deadline, user_id)
        
        # Log activity
        activity = DeadlineActivity(
            deadline_id=deadline_id,
            activity_type="extended",
            description=f"Deadline extended from {old_date.strftime('%d %b %Y')} to {new_date.strftime('%d %b %Y')}",
            user_id=user_id,
            old_value=old_date.isoformat(),
            new_value=new_date.isoformat(),
            metadata={"reason": reason, "extension_count": deadline.extension_count},
        )
        self.session.add(activity)
        
        await self.session.commit()
        
        # Update calendar event
        if deadline.google_calendar_event_id:
            from app.caseguardian.google_integration import GoogleCalendarService, CalendarEvent
            # Would update the calendar event here
        
        logger.info(
            "deadline_extended",
            deadline_id=str(deadline_id),
            old_date=old_date.isoformat(),
            new_date=new_date.isoformat()
        )
        
        return deadline
    
    async def _update_reminders_for_extension(
        self, 
        deadline: Deadline,
        user_id: uuid.UUID
    ):
        """Update reminders after deadline extension."""
        # Cancel existing pending reminders
        result = await self.session.execute(
            select(DeadlineReminder).where(
                DeadlineReminder.deadline_id == deadline.id,
                DeadlineReminder.status == ReminderStatus.SCHEDULED
            )
        )
        reminders = result.scalars().all()
        
        for reminder in reminders:
            # Recalculate reminder date
            new_reminder_date = deadline.deadline_date - timedelta(days=reminder.days_before)
            
            if new_reminder_date > datetime.now(timezone.utc):
                reminder.scheduled_for = new_reminder_date
            else:
                # Cancel if in past
                await self.session.delete(reminder)
    
    async def get_upcoming_deadlines(
        self,
        organization_id: uuid.UUID,
        user_id: Optional[uuid.UUID] = None,
        case_id: Optional[uuid.UUID] = None,
        days_ahead: int = 30,
        limit: int = 50
    ) -> List[Deadline]:
        """
        Get upcoming deadlines.
        
        Args:
            organization_id: Organization ID
            user_id: Filter by assigned user (optional)
            case_id: Filter by case (optional)
            days_ahead: Number of days to look ahead
            limit: Maximum results
            
        Returns:
            List of Deadline objects
        """
        now = datetime.now(timezone.utc)
        end_date = now + timedelta(days=days_ahead)
        
        query = select(Deadline).where(
            Deadline.organization_id == organization_id,
            Deadline.status.in_([DeadlineStatus.PENDING, DeadlineStatus.IN_PROGRESS, DeadlineStatus.EXTENDED]),
            Deadline.deadline_date >= now,
            Deadline.deadline_date <= end_date
        ).order_by(Deadline.deadline_date).limit(limit)
        
        if user_id:
            query = query.where(Deadline.assigned_to_id == user_id)
        
        if case_id:
            query = query.where(Deadline.case_chat_id == case_id)
        
        result = await self.session.execute(query)
        return list(result.scalars().all())
    
    async def get_overdue_deadlines(
        self,
        organization_id: uuid.UUID
    ) -> List[Deadline]:
        """Get all overdue deadlines."""
        now = datetime.now(timezone.utc)
        
        result = await self.session.execute(
            select(Deadline).where(
                Deadline.organization_id == organization_id,
                Deadline.status.in_([DeadlineStatus.PENDING, DeadlineStatus.IN_PROGRESS]),
                Deadline.deadline_date < now
            ).order_by(Deadline.deadline_date)
        )
        
        return list(result.scalars().all())
    
    async def get_today_deadlines(
        self,
        organization_id: uuid.UUID
    ) -> List[Deadline]:
        """Get today's deadlines."""
        today = datetime.now(timezone.utc).date()
        tomorrow = today + timedelta(days=1)
        
        result = await self.session.execute(
            select(Deadline).where(
                Deadline.organization_id == organization_id,
                Deadline.status.in_([DeadlineStatus.PENDING, DeadlineStatus.IN_PROGRESS]),
                func.date(Deadline.deadline_date) == today
            ).order_by(Deadline.deadline_date)
        )
        
        return list(result.scalars().all())
    
    async def get_deadline_stats(
        self,
        organization_id: uuid.UUID,
        days: int = 30
    ) -> Dict[str, Any]:
        """
        Get deadline statistics.
        
        Returns:
            Dictionary with stats
        """
        now = datetime.now(timezone.utc)
        start_date = now - timedelta(days=days)
        
        # Total deadlines
        total_result = await self.session.execute(
            select(func.count(Deadline.id)).where(
                Deadline.organization_id == organization_id,
                Deadline.created_at >= start_date
            )
        )
        total = total_result.scalar()
        
        # Completed
        completed_result = await self.session.execute(
            select(func.count(Deadline.id)).where(
                Deadline.organization_id == organization_id,
                Deadline.status == DeadlineStatus.COMPLETED,
                Deadline.completed_at >= start_date
            )
        )
        completed = completed_result.scalar()
        
        # Missed
        missed_result = await self.session.execute(
            select(func.count(Deadline.id)).where(
                Deadline.organization_id == organization_id,
                Deadline.status == DeadlineStatus.MISSED,
            )
        )
        missed = missed_result.scalar()
        
        # Overdue
        overdue_result = await self.session.execute(
            select(func.count(Deadline.id)).where(
                Deadline.organization_id == organization_id,
                Deadline.status.in_([DeadlineStatus.PENDING, DeadlineStatus.IN_PROGRESS]),
                Deadline.deadline_date < now
            )
        )
        overdue = overdue_result.scalar()
        
        # Upcoming this week
        week_end = now + timedelta(days=7)
        upcoming_result = await self.session.execute(
            select(func.count(Deadline.id)).where(
                Deadline.organization_id == organization_id,
                Deadline.status.in_([DeadlineStatus.PENDING, DeadlineStatus.IN_PROGRESS]),
                Deadline.deadline_date >= now,
                Deadline.deadline_date <= week_end
            )
        )
        upcoming = upcoming_result.scalar()
        
        return {
            "total": total,
            "completed": completed,
            "missed": missed,
            "overdue": overdue,
            "upcoming_week": upcoming,
            "completion_rate": (completed / total * 100) if total > 0 else 0,
            "period_days": days
        }
    
    async def get_case_timeline(
        self,
        case_id: uuid.UUID
    ) -> List[Dict[str, Any]]:
        """
        Get timeline of all deadlines and activities for a case.
        
        Returns:
            List of timeline events
        """
        # Get deadlines
        result = await self.session.execute(
            select(Deadline).where(
                Deadline.case_chat_id == case_id
            ).order_by(Deadline.deadline_date)
        )
        deadlines = result.scalars().all()
        
        timeline = []
        
        for deadline in deadlines:
            # Get activities for this deadline
            activity_result = await self.session.execute(
                select(DeadlineActivity).where(
                    DeadlineActivity.deadline_id == deadline.id
                ).order_by(DeadlineActivity.created_at.desc())
            )
            activities = activity_result.scalars().all()
            
            # Status color
            status_colors = {
                DeadlineStatus.PENDING: "yellow",
                DeadlineStatus.IN_PROGRESS: "blue",
                DeadlineStatus.COMPLETED: "green",
                DeadlineStatus.MISSED: "red",
                DeadlineStatus.EXTENDED: "orange",
                DeadlineStatus.CANCELLED: "gray",
            }
            
            timeline.append({
                "type": "deadline",
                "id": str(deadline.id),
                "title": deadline.title,
                "date": deadline.deadline_date.isoformat(),
                "status": deadline.status.value,
                "color": status_colors.get(deadline.status, "gray"),
                "urgency": deadline.urgency_level,
                "deadline_type": deadline.deadline_type.value,
                "activities": [
                    {
                        "type": a.activity_type,
                        "description": a.description,
                        "date": a.created_at.isoformat(),
                        "actor": a.actor_name
                    }
                    for a in activities[:5]  # Last 5 activities
                ]
            })
        
        return timeline


# Utility functions
async def get_deadline_tracker(session: AsyncSession) -> DeadlineTracker:
    """Get a DeadlineTracker instance."""
    return DeadlineTracker(session)
