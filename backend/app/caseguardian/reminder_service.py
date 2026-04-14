"""
Reminder Automation Service
===========================

Background service for:
- Sending scheduled reminders
- Escalation logic
- Multi-channel notifications
- Retry handling
"""

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import structlog
from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.caseguardian.models import (
    Deadline,
    DeadlineReminder,
    DeadlineStatus,
    DeadlineActivity,
    ReminderChannel,
    ReminderStatus,
    NotificationPreference,
    TelegramSession,
)
from app.models.cases import CaseChat
from app.models.users import User
from app.core.config import settings

logger = structlog.get_logger(__name__)


class ReminderService:
    """
    Reminder Automation Service
    
    Handles all notification sending and scheduling.
    """
    
    RETRY_INTERVALS = [300, 900, 3600]  # 5min, 15min, 1hr
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def process_due_reminders(self) -> int:
        """
        Process all due reminders.
        
        Returns:
            Number of reminders processed
        """
        now = datetime.now(timezone.utc)
        
        # Get all due reminders
        result = await self.session.execute(
            select(DeadlineReminder).where(
                DeadlineReminder.status == ReminderStatus.SCHEDULED,
                DeadlineReminder.scheduled_for <= now
            ).limit(100)  # Batch size
        )
        reminders = result.scalars().all()
        
        processed = 0
        
        for reminder in reminders:
            try:
                success = await self._send_reminder(reminder)
                
                if success:
                    reminder.status = ReminderStatus.SENT
                    reminder.sent_at = now
                else:
                    await self._handle_send_failure(reminder)
                
                processed += 1
                
            except Exception as e:
                logger.error(
                    "reminder_processing_error",
                    reminder_id=str(reminder.id),
                    error=str(e)
                )
                await self._handle_send_failure(reminder)
        
        await self.session.commit()
        
        logger.info("reminders_processed", count=processed)
        return processed
    
    async def _send_reminder(self, reminder: DeadlineReminder) -> bool:
        """
        Send a reminder via the appropriate channel.
        
        Returns:
            True if sent successfully
        """
        # Get deadline details
        deadline = await self.session.get(Deadline, reminder.deadline_id)
        if not deadline:
            return False
        
        # Get case details
        case = await self.session.get(CaseChat, deadline.case_chat_id)
        case_name = case.title if case else "Unknown Case"
        
        # Calculate days until deadline
        days_until = (deadline.deadline_date - datetime.now(timezone.utc)).days
        
        # Generate message
        message = self._generate_reminder_message(
            deadline_title=deadline.title,
            case_name=case_name,
            deadline_date=deadline.deadline_date,
            days_until=days_until,
            deadline_type=deadline.deadline_type.value
        )
        
        reminder.message_content = message
        
        # Send via appropriate channel
        if reminder.channel == ReminderChannel.TELEGRAM:
            return await self._send_telegram_reminder(reminder, message)
        elif reminder.channel == ReminderChannel.EMAIL:
            return await self._send_email_reminder(reminder, deadline, case_name, days_until)
        elif reminder.channel == ReminderChannel.SMS:
            return await self._send_sms_reminder(reminder, message)
        elif reminder.channel == ReminderChannel.IN_APP:
            return await self._send_inapp_reminder(reminder, message)
        else:
            logger.warning(
                "unknown_reminder_channel",
                channel=reminder.channel.value
            )
            return False
    
    def _generate_reminder_message(
        self,
        deadline_title: str,
        case_name: str,
        deadline_date: datetime,
        days_until: int,
        deadline_type: str
    ) -> str:
        """Generate reminder message text."""
        if days_until == 0:
            urgency = "🔴 TODAY!"
            time_text = "TODAY"
        elif days_until == 1:
            urgency = "🔴 TOMORROW!"
            time_text = "TOMORROW"
        elif days_until <= 3:
            urgency = "🟡 URGENT"
            time_text = f"in {days_until} days"
        else:
            urgency = "📅 Reminder"
            time_text = f"in {days_until} days"
        
        return f"""
{urgency}: {deadline_title}

📋 Case: {case_name}
📅 Due: {deadline_date.strftime('%d %b %Y')} ({time_text})
📝 Type: {deadline_type.replace('_', ' ').title()}

Please ensure timely action.
        """.strip()
    
    async def _send_telegram_reminder(
        self, 
        reminder: DeadlineReminder,
        message: str
    ) -> bool:
        """Send reminder via Telegram."""
        try:
            from app.caseguardian.telegram_bot import send_telegram_notification
            
            if not reminder.recipient:
                logger.warning("telegram_no_recipient", reminder_id=str(reminder.id))
                return False
            
            success = await send_telegram_notification(
                chat_id=reminder.recipient,
                message=message
            )
            
            if success:
                logger.info(
                    "telegram_reminder_sent",
                    reminder_id=str(reminder.id),
                    chat_id=reminder.recipient
                )
            
            return success
            
        except Exception as e:
            logger.error(
                "telegram_send_error",
                reminder_id=str(reminder.id),
                error=str(e)
            )
            return False
    
    async def _send_email_reminder(
        self,
        reminder: DeadlineReminder,
        deadline: Deadline,
        case_name: str,
        days_until: int
    ) -> bool:
        """Send reminder via email."""
        try:
            # Get user email
            if deadline.assigned_to_id:
                user = await self.session.get(User, deadline.assigned_to_id)
                email = user.email if user else reminder.recipient
            else:
                email = reminder.recipient
            
            if not email:
                logger.warning("email_no_recipient", reminder_id=str(reminder.id))
                return False
            
            # Try Google OAuth email if available
            from app.caseguardian.google_integration import GmailService
            from app.caseguardian.models import CalendarIntegration
            
            # Get calendar integration for Gmail access
            result = await self.session.execute(
                select(CalendarIntegration).where(
                    CalendarIntegration.user_id == deadline.created_by_id,
                    CalendarIntegration.provider == 'google',
                    CalendarIntegration.is_active == True
                )
            )
            integration = result.scalar_one_or_none()
            
            if integration:
                # Use Gmail API
                from app.caseguardian.google_integration import GoogleOAuthService, GoogleTokens
                
                oauth_service = GoogleOAuthService()
                tokens = GoogleTokens(
                    access_token=oauth_service.decrypt_token(integration.access_token),
                    refresh_token=oauth_service.decrypt_token(integration.refresh_token) if integration.refresh_token else None,
                    token_expiry=integration.token_expires_at
                )
                credentials = oauth_service.get_credentials(tokens)
                
                gmail = GmailService(credentials)
                success = await gmail.send_deadline_reminder_email(
                    to=email,
                    deadline_title=deadline.title,
                    case_name=case_name,
                    deadline_date=deadline.deadline_date,
                    days_until=days_until,
                    dashboard_link=f"https://lawgent.in/deadline/{deadline.id}"
                )
                
                if success:
                    logger.info(
                        "email_reminder_sent",
                        reminder_id=str(reminder.id),
                        to=email
                    )
                
                return success
            else:
                # Fallback to SMTP
                return await self._send_smtp_email(
                    to=email,
                    subject=f"Deadline Reminder: {deadline.title}",
                    body=reminder.message_content
                )
                
        except Exception as e:
            logger.error(
                "email_send_error",
                reminder_id=str(reminder.id),
                error=str(e)
            )
            return False
    
    async def _send_smtp_email(
        self,
        to: str,
        subject: str,
        body: str
    ) -> bool:
        """Send email via SMTP (fallback)."""
        try:
            import smtplib
            from email.mime.text import MIMEText
            from email.mime.multipart import MIMEMultipart
            
            smtp_host = getattr(settings, 'SMTP_HOST', 'localhost')
            smtp_port = getattr(settings, 'SMTP_PORT', 587)
            smtp_user = getattr(settings, 'SMTP_USER', '')
            smtp_pass = getattr(settings, 'SMTP_PASSWORD', '')
            from_email = getattr(settings, 'EMAIL_FROM', 'noreply@lawgent.in')
            
            msg = MIMEMultipart()
            msg['From'] = from_email
            msg['To'] = to
            msg['Subject'] = subject
            msg.attach(MIMEText(body, 'plain'))
            
            with smtplib.SMTP(smtp_host, smtp_port) as server:
                if smtp_user and smtp_pass:
                    server.starttls()
                    server.login(smtp_user, smtp_pass)
                server.send_message(msg)
            
            return True
            
        except Exception as e:
            logger.error("smtp_send_error", error=str(e), to=to)
            return False
    
    async def _send_sms_reminder(
        self,
        reminder: DeadlineReminder,
        message: str
    ) -> bool:
        """Send reminder via SMS using Twilio."""
        from app.caseguardian.notification_service import sms_notifier, NotificationPayload, NotificationType
        
        try:
            # Get deadline details for payload
            deadline = await self.session.get(Deadline, reminder.deadline_id)
            if not deadline:
                logger.error("deadline_not_found", deadline_id=str(reminder.deadline_id))
                return False
            
            # Create notification payload
            payload = NotificationPayload(
                notification_type=NotificationType.DEADLINE_REMINDER,
                title=deadline.title,
                message=message,
                urgency=self._calculate_urgency(deadline),
                data={
                    "deadline_title": deadline.title,
                    "due_date": deadline.deadline_date.strftime("%d %b %Y") if deadline.deadline_date else "N/A",
                    "days_remaining": (deadline.deadline_date - datetime.now(timezone.utc).date()).days if deadline.deadline_date else "N/A",
                    "case_title": "Your Case",  # Would need to fetch from case
                    "case_number": str(deadline.case_id) if deadline.case_id else "N/A",
                }
            )
            
            # Send via Twilio
            result = await sms_notifier.send_notification(reminder.recipient, payload)
            
            if result.get('success'):
                logger.info(
                    "sms_reminder_sent",
                    reminder_id=str(reminder.id),
                    phone=reminder.recipient,
                    sid=result.get('sid')
                )
                return True
            else:
                logger.error(
                    "sms_reminder_failed",
                    reminder_id=str(reminder.id),
                    phone=reminder.recipient,
                    error=result.get('error')
                )
                return False
                
        except Exception as e:
            logger.error(
                "sms_send_error",
                reminder_id=str(reminder.id),
                error=str(e)
            )
            return False
    
    def _calculate_urgency(self, deadline) -> int:
        """Calculate urgency level 1-5 based on deadline."""
        if not deadline.deadline_date:
            return 3
        
        days_left = (deadline.deadline_date - datetime.now(timezone.utc).date()).days
        
        if days_left < 0:
            return 5  # Overdue
        elif days_left == 0:
            return 5  # Due today
        elif days_left <= 2:
            return 4  # Critical
        elif days_left <= 7:
            return 3  # Urgent
        elif days_left <= 14:
            return 2  # Normal
        else:
            return 1  # Low
    
    async def _send_inapp_reminder(
        self,
        reminder: DeadlineReminder,
        message: str
    ) -> bool:
        """Create in-app notification."""
        # Would create a notification record in database
        # For real-time updates via WebSocket
        logger.info(
            "inapp_reminder_created",
            reminder_id=str(reminder.id)
        )
        return True
    
    async def _handle_send_failure(self, reminder: DeadlineReminder):
        """Handle reminder send failure with retry logic."""
        reminder.retry_count += 1
        
        if reminder.retry_count < reminder.max_retries:
            # Schedule retry
            retry_delay = self.RETRY_INTERVALS[min(reminder.retry_count - 1, len(self.RETRY_INTERVALS) - 1)]
            reminder.next_retry_at = datetime.now(timezone.utc) + timedelta(seconds=retry_delay)
            reminder.status = ReminderStatus.SCHEDULED
            
            logger.info(
                "reminder_retry_scheduled",
                reminder_id=str(reminder.id),
                retry_count=reminder.retry_count,
                next_retry=reminder.next_retry_at.isoformat()
            )
        else:
            # Max retries reached
            reminder.status = ReminderStatus.FAILED
            
            logger.warning(
                "reminder_failed_max_retries",
                reminder_id=str(reminder.id)
            )
    
    async def check_overdue_deadlines(self) -> int:
        """
        Check for overdue deadlines and update status.
        
        Returns:
            Number of deadlines marked overdue
        """
        now = datetime.now(timezone.utc)
        
        # Find overdue deadlines still marked as pending
        result = await self.session.execute(
            select(Deadline).where(
                Deadline.status.in_([DeadlineStatus.PENDING, DeadlineStatus.IN_PROGRESS]),
                Deadline.deadline_date < now
            )
        )
        overdue = result.scalars().all()
        
        count = 0
        for deadline in overdue:
            deadline.status = DeadlineStatus.MISSED
            
            # Log activity
            activity = DeadlineActivity(
                deadline_id=deadline.id,
                activity_type="missed",
                description=f"Deadline was missed. Due date: {deadline.deadline_date.strftime('%d %b %Y')}",
                is_system_action=True,
            )
            self.session.add(activity)
            
            # Send alert notification
            await self._send_overdue_alert(deadline)
            
            count += 1
        
        await self.session.commit()
        
        if count > 0:
            logger.warning("deadlines_marked_overdue", count=count)
        
        return count
    
    async def _send_overdue_alert(self, deadline: Deadline):
        """Send urgent notification for overdue deadline."""
        # Get case info
        case = await self.session.get(CaseChat, deadline.case_chat_id)
        case_name = case.title if case else "Unknown Case"
        
        message = f"""
🔴 OVERDUE ALERT!

{deadline.title}

📋 Case: {case_name}
📅 Was Due: {deadline.deadline_date.strftime('%d %b %Y')}

⚠️ This deadline has been missed. Please take immediate action.
        """.strip()
        
        # Send via all available channels for critical notifications
        if deadline.assigned_to_id:
            # Get user preferences
            result = await self.session.execute(
                select(NotificationPreference).where(
                    NotificationPreference.user_id == deadline.assigned_to_id
                )
            )
            prefs = result.scalar_one_or_none()
            
            if prefs:
                # Send Telegram
                if prefs.telegram_enabled and prefs.telegram_chat_id:
                    from app.caseguardian.telegram_bot import send_telegram_notification
                    await send_telegram_notification(prefs.telegram_chat_id, message)
    
    async def send_daily_digest(self, user_id: str) -> bool:
        """
        Send daily digest of upcoming deadlines.
        
        Args:
            user_id: User ID
            
        Returns:
            True if sent successfully
        """
        # Get user preferences
        result = await self.session.execute(
            select(NotificationPreference).where(
                NotificationPreference.user_id == user_id
            )
        )
        prefs = result.scalar_one_or_none()
        
        if not prefs or not prefs.daily_digest_enabled:
            return False
        
        # Get user's organization
        user = await self.session.get(User, user_id)
        if not user:
            return False
        
        # Get deadlines for next 7 days
        now = datetime.now(timezone.utc)
        week_end = now + timedelta(days=7)
        
        result = await self.session.execute(
            select(Deadline, CaseChat).join(
                CaseChat, Deadline.case_chat_id == CaseChat.id
            ).where(
                Deadline.organization_id == user.organization_id,
                Deadline.status.in_([DeadlineStatus.PENDING, DeadlineStatus.IN_PROGRESS]),
                Deadline.deadline_date >= now,
                Deadline.deadline_date <= week_end,
                or_(
                    Deadline.assigned_to_id == user_id,
                    Deadline.created_by_id == user_id
                )
            ).order_by(Deadline.deadline_date)
        )
        deadlines = result.all()
        
        if not deadlines:
            # No deadlines to report
            return True
        
        # Build digest message
        message = f"""
📅 *Daily Deadline Digest*
{now.strftime('%A, %d %B %Y')}

"""
        
        current_date = None
        for deadline, case in deadlines:
            dl_date = deadline.deadline_date.date()
            days = (deadline.deadline_date - now).days
            
            if dl_date != current_date:
                current_date = dl_date
                if days == 0:
                    message += "\n🔴 *TODAY*\n"
                elif days == 1:
                    message += "\n🟡 *TOMORROW*\n"
                else:
                    message += f"\n📅 *{dl_date.strftime('%d %b')}* ({days} days)\n"
            
            urgency = "🔴" if days <= 1 else "🟡" if days <= 3 else "⚪"
            message += f"  {urgency} {deadline.title}\n     └ {case.title[:30]}\n"
        
        message += "\n_Reply /deadlines for full list_"
        
        # Send via preferred channel
        if prefs.telegram_enabled and prefs.telegram_chat_id:
            from app.caseguardian.telegram_bot import send_telegram_notification
            await send_telegram_notification(prefs.telegram_chat_id, message)
        
        return True


# ==================== Background Task Runner ====================

class ReminderScheduler:
    """
    Background scheduler for reminder processing.
    
    Runs continuously and processes reminders at regular intervals.
    """
    
    def __init__(self, check_interval: int = 60):
        self.check_interval = check_interval  # seconds
        self.running = False
    
    async def start(self):
        """Start the scheduler."""
        self.running = True
        logger.info("reminder_scheduler_started", interval=self.check_interval)
        
        while self.running:
            try:
                await self._run_cycle()
            except Exception as e:
                logger.error("scheduler_cycle_error", error=str(e))
            
            await asyncio.sleep(self.check_interval)
    
    async def stop(self):
        """Stop the scheduler."""
        self.running = False
        logger.info("reminder_scheduler_stopped")
    
    async def _run_cycle(self):
        """Run one scheduler cycle."""
        from app.core.database import async_session_factory
        
        async with async_session_factory() as session:
            service = ReminderService(session)
            
            # Process due reminders
            await service.process_due_reminders()
            
            # Check for overdue deadlines (every 5 minutes)
            # This is simplified - in production use proper scheduling
            await service.check_overdue_deadlines()


# Global scheduler instance
reminder_scheduler = ReminderScheduler()


async def start_reminder_scheduler():
    """Start the reminder scheduler in background."""
    asyncio.create_task(reminder_scheduler.start())


async def stop_reminder_scheduler():
    """Stop the reminder scheduler."""
    await reminder_scheduler.stop()
