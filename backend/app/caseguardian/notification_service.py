"""
Unified Notification Service
============================

Sends notifications through multiple channels:
- Telegram (via Bot API)
- Email (via Google OAuth Gmail)
- SMS (via Twilio)
- Push (placeholder for future)

All notifications are templated and legally-focused.
"""

import asyncio
import re
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from dataclasses import dataclass
from enum import Enum
import structlog
import httpx

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import async_session_factory
from app.services.email_service import GoogleOAuthEmailService

logger = structlog.get_logger(__name__)


class NotificationChannel(str, Enum):
    """Notification delivery channels."""
    TELEGRAM = "telegram"
    EMAIL = "email"
    SMS = "sms"
    PUSH = "push"


class NotificationType(str, Enum):
    """Types of notifications."""
    DEADLINE_REMINDER = "deadline_reminder"
    HEARING_REMINDER = "hearing_reminder"
    CASE_UPDATE = "case_update"
    DOCUMENT_PROCESSED = "document_processed"
    URGENT_ALERT = "urgent_alert"
    DAILY_DIGEST = "daily_digest"
    CASE_STATUS = "case_status"


@dataclass
class NotificationPayload:
    """Notification content."""
    notification_type: NotificationType
    title: str
    message: str
    data: Dict[str, Any]
    urgency: int = 3  # 1-5
    case_id: Optional[str] = None
    deadline_id: Optional[str] = None


class TelegramNotifier:
    """Send notifications via Telegram Bot API."""
    
    API_BASE = "https://api.telegram.org/bot"
    
    def __init__(self, bot_token: str):
        self.bot_token = bot_token
        self.api_url = f"{self.API_BASE}{bot_token}"
        self._client: Optional[httpx.AsyncClient] = None
    
    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=30.0)
        return self._client
    
    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None
    
    async def send_message(
        self,
        chat_id: str,
        text: str,
        parse_mode: str = "HTML",
        reply_markup: Optional[Dict] = None
    ) -> bool:
        """Send a text message."""
        try:
            client = await self._get_client()
            
            payload = {
                "chat_id": chat_id,
                "text": text,
                "parse_mode": parse_mode,
            }
            if reply_markup:
                payload["reply_markup"] = reply_markup
            
            response = await client.post(
                f"{self.api_url}/sendMessage",
                json=payload
            )
            
            if response.status_code == 200:
                logger.info("telegram_message_sent", chat_id=chat_id)
                return True
            else:
                logger.error(
                    "telegram_send_failed",
                    status=response.status_code,
                    response=response.text
                )
                return False
                
        except Exception as e:
            logger.error("telegram_error", error=str(e))
            return False
    
    def format_deadline_reminder(self, payload: NotificationPayload) -> str:
        """Format deadline reminder message."""
        data = payload.data
        
        urgency_emoji = {1: "📋", 2: "📝", 3: "⚠️", 4: "🚨", 5: "🔴"}
        
        return f"""
{urgency_emoji.get(payload.urgency, '📋')} <b>DEADLINE REMINDER</b>

<b>Case:</b> {data.get('case_title', 'Unknown')}
<b>Case No:</b> {data.get('case_number', 'N/A')}
<b>Court:</b> {data.get('court_name', 'N/A')}

<b>Deadline:</b> {data.get('deadline_title', payload.title)}
<b>Due Date:</b> {data.get('due_date', 'N/A')}
<b>Days Left:</b> {data.get('days_remaining', 'N/A')} days

<b>Action Required:</b>
{data.get('action_required', payload.message)}

{f"<b>Linked Document:</b> {data.get('linked_document')}" if data.get('linked_document') else ""}

---
Reply /status {data.get('case_number', '')} for full case details
        """.strip()
    
    def format_hearing_reminder(self, payload: NotificationPayload) -> str:
        """Format hearing reminder message."""
        data = payload.data
        
        return f"""
🏛️ <b>HEARING REMINDER</b>

<b>Case:</b> {data.get('case_title', 'Unknown')}
<b>Case No:</b> {data.get('case_number', 'N/A')}
<b>Court:</b> {data.get('court_name', 'N/A')}

<b>Hearing Date:</b> {data.get('hearing_date', 'N/A')}
<b>Time:</b> {data.get('hearing_time', 'As per board')}
<b>Days Left:</b> {data.get('days_remaining', 'N/A')} days

<b>Purpose:</b> {data.get('purpose', 'Hearing')}
<b>Judge:</b> {data.get('judge_name', 'N/A')}

<b>Documents to Carry:</b>
{data.get('documents_needed', '• Vakalatnama\n• Case file\n• Previous orders')}

---
Reply /status {data.get('case_number', '')} for full case details
        """.strip()
    
    def format_case_status(self, payload: NotificationPayload) -> str:
        """Format case status response."""
        data = payload.data
        
        return f"""
📋 <b>CASE STATUS</b>

<b>{data.get('case_title', 'Case Details')}</b>
<b>Case No:</b> {data.get('case_number', 'N/A')}
<b>Court:</b> {data.get('court_name', 'N/A')}

<b>Last Order:</b> {data.get('last_order_date', 'N/A')}
{data.get('last_order_summary', '')}

<b>Next Hearing:</b> {data.get('next_hearing_date', 'N/A')}
({data.get('days_to_hearing', 'N/A')} days left)

<b>Pending Items:</b>
{data.get('pending_items', '• None')}

<b>Last Filed:</b> {data.get('last_filed', 'N/A')}
<b>Case Age:</b> {data.get('case_age', 'N/A')}

<b>Next Step:</b>
{data.get('next_step', 'Await further orders')}

<b>Client Last Updated:</b> {data.get('client_last_updated', 'N/A')}
        """.strip()
    
    def format_daily_digest(self, payload: NotificationPayload) -> str:
        """Format daily digest message."""
        data = payload.data
        
        deadlines_text = ""
        for dl in data.get('deadlines', [])[:10]:
            urgency = "🔴" if dl.get('urgency', 3) >= 4 else "🟡" if dl.get('urgency', 3) >= 3 else "🟢"
            deadlines_text += f"\n{urgency} {dl.get('title')} - {dl.get('due_date')} ({dl.get('case_number')})"
        
        hearings_text = ""
        for h in data.get('hearings', [])[:10]:
            hearings_text += f"\n🏛️ {h.get('case_title')} - {h.get('date')} ({h.get('court')})"
        
        return f"""
📊 <b>DAILY DIGEST - {data.get('date', datetime.now().strftime('%d %B %Y'))}</b>

<b>📋 Deadlines Overview:</b>
• Overdue: {data.get('overdue_count', 0)} 🔴
• Due Today: {data.get('today_count', 0)} 🟡
• Due This Week: {data.get('week_count', 0)} 🟢
• Total Active: {data.get('total_active', 0)}

<b>⚠️ Upcoming Deadlines:</b>
{deadlines_text or '• No urgent deadlines'}

<b>🏛️ Today's Hearings:</b>
{hearings_text or '• No hearings scheduled'}

---
Use /deadlines for full list
Use /today for today's schedule
        """.strip()
    
    async def send_notification(
        self,
        chat_id: str,
        payload: NotificationPayload
    ) -> bool:
        """Send formatted notification."""
        # Format based on type
        if payload.notification_type == NotificationType.DEADLINE_REMINDER:
            text = self.format_deadline_reminder(payload)
        elif payload.notification_type == NotificationType.HEARING_REMINDER:
            text = self.format_hearing_reminder(payload)
        elif payload.notification_type == NotificationType.CASE_STATUS:
            text = self.format_case_status(payload)
        elif payload.notification_type == NotificationType.DAILY_DIGEST:
            text = self.format_daily_digest(payload)
        else:
            text = f"<b>{payload.title}</b>\n\n{payload.message}"
        
        return await self.send_message(chat_id, text)


class TwilioSMSNotifier:
    """Send SMS notifications via Twilio API."""
    
    def __init__(
        self,
        account_sid: str = None,
        auth_token: str = None,
        messaging_service_sid: str = None,
        from_number: str = None
    ):
        # Twilio credentials - can be overridden
        self.account_sid = account_sid or "ACf9c6060d278d9887bfaf12273d486a24"
        self.auth_token = auth_token or "4cefef6fa3cabfb1c842076d459b78f3"
        self.messaging_service_sid = messaging_service_sid or "MG45d4f9ee08ac6a90d870c2d32949a18a"
        self.from_number = from_number  # Optional if using messaging service
        self.api_url = f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Messages.json"
        self._client: Optional[httpx.AsyncClient] = None
    
    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=30.0,
                auth=(self.account_sid, self.auth_token)
            )
        return self._client
    
    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None
    
    def _format_phone(self, phone: str) -> str:
        """Format phone number for Twilio (E.164 format)."""
        # Remove spaces, dashes, etc.
        phone = re.sub(r'[\s\-\(\)]', '', phone)
        
        # Add India country code if not present
        if not phone.startswith('+'):
            if phone.startswith('91'):
                phone = '+' + phone
            elif phone.startswith('0'):
                phone = '+91' + phone[1:]
            else:
                phone = '+91' + phone
        
        return phone
    
    async def send_sms(
        self,
        to_phone: str,
        message: str
    ) -> Dict[str, Any]:
        """
        Send an SMS via Twilio.
        
        Args:
            to_phone: Recipient phone number
            message: SMS message (max 1600 chars)
            
        Returns:
            Dict with 'success', 'sid', 'error' keys
        """
        try:
            client = await self._get_client()
            
            # Format phone number
            to_phone = self._format_phone(to_phone)
            
            # Prepare request data
            data = {
                'To': to_phone,
                'Body': message[:1600],  # Twilio limit
                'MessagingServiceSid': self.messaging_service_sid
            }
            
            # Add From number if specified (otherwise uses messaging service)
            if self.from_number:
                data['From'] = self.from_number
            
            response = await client.post(
                self.api_url,
                data=data
            )
            
            result = response.json()
            
            if response.status_code in [200, 201]:
                logger.info(
                    "sms_sent_successfully",
                    to=to_phone,
                    sid=result.get('sid'),
                    status=result.get('status')
                )
                return {
                    'success': True,
                    'sid': result.get('sid'),
                    'status': result.get('status'),
                    'to': to_phone
                }
            else:
                logger.error(
                    "sms_send_failed",
                    to=to_phone,
                    status=response.status_code,
                    error=result.get('message', str(result))
                )
                return {
                    'success': False,
                    'error': result.get('message', 'SMS send failed'),
                    'code': result.get('code')
                }
                
        except Exception as e:
            logger.error("sms_error", error=str(e), to=to_phone)
            return {
                'success': False,
                'error': str(e)
            }
    
    def format_deadline_sms(self, payload: NotificationPayload) -> str:
        """Format deadline reminder as SMS (short format)."""
        data = payload.data
        
        urgency_prefix = {1: "", 2: "", 3: "⚠️ ", 4: "🚨 ", 5: "🔴 URGENT: "}
        prefix = urgency_prefix.get(payload.urgency, "")
        
        msg = f"""{prefix}DEADLINE REMINDER
Case: {data.get('case_title', 'Unknown')[:30]}
Due: {data.get('due_date', 'N/A')}
Days left: {data.get('days_remaining', 'N/A')}
Action: {data.get('deadline_title', payload.title)[:50]}
- LawGent CaseGuardian"""
        
        return msg
    
    def format_hearing_sms(self, payload: NotificationPayload) -> str:
        """Format hearing reminder as SMS."""
        data = payload.data
        
        msg = f"""🏛️ HEARING REMINDER
Case: {data.get('case_title', 'Unknown')[:30]}
Date: {data.get('hearing_date', 'N/A')}
Court: {data.get('court_name', 'N/A')[:30]}
Days left: {data.get('days_remaining', 'N/A')}
- LawGent CaseGuardian"""
        
        return msg
    
    def format_urgent_sms(self, payload: NotificationPayload) -> str:
        """Format urgent alert as SMS."""
        data = payload.data
        
        msg = f"""🔴 URGENT ALERT
{payload.title}
{payload.message[:100]}
Case: {data.get('case_number', 'N/A')}
Action required immediately!
- LawGent"""
        
        return msg
    
    async def send_notification(
        self,
        phone: str,
        payload: NotificationPayload
    ) -> Dict[str, Any]:
        """Send formatted notification via SMS."""
        # Format based on type
        if payload.notification_type == NotificationType.DEADLINE_REMINDER:
            message = self.format_deadline_sms(payload)
        elif payload.notification_type == NotificationType.HEARING_REMINDER:
            message = self.format_hearing_sms(payload)
        elif payload.notification_type == NotificationType.URGENT_ALERT:
            message = self.format_urgent_sms(payload)
        else:
            message = f"{payload.title}\n{payload.message[:120]}\n- LawGent"
        
        return await self.send_sms(phone, message)


# Global SMS notifier instance
sms_notifier = TwilioSMSNotifier()


class EmailNotifier:
    """Send notifications via Gmail OAuth."""
    
    def __init__(self):
        self.email_service = GoogleOAuthEmailService()
    
    def _format_deadline_html(self, payload: NotificationPayload) -> str:
        """Format deadline reminder as HTML email."""
        data = payload.data
        
        urgency_color = {1: "#28a745", 2: "#17a2b8", 3: "#ffc107", 4: "#fd7e14", 5: "#dc3545"}
        color = urgency_color.get(payload.urgency, "#6c757d")
        
        return f"""
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{ background: {color}; color: white; padding: 20px; border-radius: 8px 8px 0 0; }}
        .content {{ background: #f9f9f9; padding: 20px; border: 1px solid #ddd; border-top: none; border-radius: 0 0 8px 8px; }}
        .label {{ font-weight: bold; color: #555; }}
        .value {{ margin-bottom: 15px; }}
        .urgent {{ color: {color}; font-weight: bold; }}
        .footer {{ margin-top: 20px; padding-top: 20px; border-top: 1px solid #ddd; font-size: 12px; color: #666; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h2 style="margin:0;">⚠️ DEADLINE REMINDER</h2>
        </div>
        <div class="content">
            <p class="label">Case:</p>
            <p class="value">{data.get('case_title', 'Unknown')}</p>
            
            <p class="label">Case Number:</p>
            <p class="value">{data.get('case_number', 'N/A')}</p>
            
            <p class="label">Court:</p>
            <p class="value">{data.get('court_name', 'N/A')}</p>
            
            <hr>
            
            <p class="label">Deadline:</p>
            <p class="value urgent">{data.get('deadline_title', payload.title)}</p>
            
            <p class="label">Due Date:</p>
            <p class="value urgent">{data.get('due_date', 'N/A')}</p>
            
            <p class="label">Days Remaining:</p>
            <p class="value urgent">{data.get('days_remaining', 'N/A')} days</p>
            
            <p class="label">Action Required:</p>
            <p class="value">{data.get('action_required', payload.message)}</p>
            
            {f'<p class="label">Linked Document:</p><p class="value">{data.get("linked_document")}</p>' if data.get('linked_document') else ''}
            
            <div class="footer">
                <p>This is an automated reminder from LawGent CaseGuardian.</p>
                <p>Login to your dashboard for full case details: <a href="http://localhost:3000/dashboard/caseguardian">View Dashboard</a></p>
            </div>
        </div>
    </div>
</body>
</html>
        """
    
    def _format_hearing_html(self, payload: NotificationPayload) -> str:
        """Format hearing reminder as HTML email."""
        data = payload.data
        
        return f"""
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{ background: #1a365d; color: white; padding: 20px; border-radius: 8px 8px 0 0; }}
        .content {{ background: #f9f9f9; padding: 20px; border: 1px solid #ddd; border-top: none; border-radius: 0 0 8px 8px; }}
        .label {{ font-weight: bold; color: #555; }}
        .value {{ margin-bottom: 15px; }}
        .highlight {{ background: #fff3cd; padding: 15px; border-radius: 4px; margin: 15px 0; }}
        .footer {{ margin-top: 20px; padding-top: 20px; border-top: 1px solid #ddd; font-size: 12px; color: #666; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h2 style="margin:0;">🏛️ HEARING REMINDER</h2>
        </div>
        <div class="content">
            <p class="label">Case:</p>
            <p class="value">{data.get('case_title', 'Unknown')}</p>
            
            <p class="label">Case Number:</p>
            <p class="value">{data.get('case_number', 'N/A')}</p>
            
            <p class="label">Court:</p>
            <p class="value">{data.get('court_name', 'N/A')}</p>
            
            <div class="highlight">
                <p class="label">Hearing Date:</p>
                <p class="value" style="font-size: 18px; font-weight: bold;">{data.get('hearing_date', 'N/A')}</p>
                
                <p class="label">Time:</p>
                <p class="value">{data.get('hearing_time', 'As per board')}</p>
                
                <p class="label">Days Remaining:</p>
                <p class="value">{data.get('days_remaining', 'N/A')} days</p>
            </div>
            
            <p class="label">Purpose:</p>
            <p class="value">{data.get('purpose', 'Hearing')}</p>
            
            <p class="label">Judge:</p>
            <p class="value">{data.get('judge_name', 'N/A')}</p>
            
            <p class="label">Documents to Carry:</p>
            <p class="value">{data.get('documents_needed', '• Vakalatnama<br>• Case file<br>• Previous orders').replace(chr(10), '<br>')}</p>
            
            <div class="footer">
                <p>This is an automated reminder from LawGent CaseGuardian.</p>
                <p>Login to your dashboard for full case details: <a href="http://localhost:3000/dashboard/caseguardian">View Dashboard</a></p>
            </div>
        </div>
    </div>
</body>
</html>
        """
    
    def _format_daily_digest_html(self, payload: NotificationPayload) -> str:
        """Format daily digest as HTML email."""
        data = payload.data
        
        deadlines_rows = ""
        for dl in data.get('deadlines', [])[:10]:
            urgency = dl.get('urgency', 3)
            color = "#dc3545" if urgency >= 4 else "#ffc107" if urgency >= 3 else "#28a745"
            deadlines_rows += f"""
            <tr>
                <td style="padding: 8px; border-bottom: 1px solid #eee;">
                    <span style="color: {color};">●</span> {dl.get('title')}
                </td>
                <td style="padding: 8px; border-bottom: 1px solid #eee;">{dl.get('due_date')}</td>
                <td style="padding: 8px; border-bottom: 1px solid #eee;">{dl.get('case_number')}</td>
            </tr>
            """
        
        hearings_rows = ""
        for h in data.get('hearings', [])[:10]:
            hearings_rows += f"""
            <tr>
                <td style="padding: 8px; border-bottom: 1px solid #eee;">{h.get('case_title')}</td>
                <td style="padding: 8px; border-bottom: 1px solid #eee;">{h.get('date')}</td>
                <td style="padding: 8px; border-bottom: 1px solid #eee;">{h.get('court')}</td>
            </tr>
            """
        
        return f"""
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 700px; margin: 0 auto; padding: 20px; }}
        .header {{ background: linear-gradient(135deg, #1a365d, #2c5282); color: white; padding: 20px; border-radius: 8px 8px 0 0; }}
        .content {{ background: white; padding: 20px; border: 1px solid #ddd; border-top: none; border-radius: 0 0 8px 8px; }}
        .stats {{ display: flex; justify-content: space-around; margin: 20px 0; }}
        .stat {{ text-align: center; padding: 15px; }}
        .stat-value {{ font-size: 24px; font-weight: bold; }}
        .stat-label {{ font-size: 12px; color: #666; }}
        table {{ width: 100%; border-collapse: collapse; margin: 15px 0; }}
        th {{ background: #f1f5f9; padding: 10px; text-align: left; }}
        .section-title {{ font-size: 16px; font-weight: bold; margin: 20px 0 10px; padding-bottom: 5px; border-bottom: 2px solid #e2e8f0; }}
        .footer {{ margin-top: 20px; padding-top: 20px; border-top: 1px solid #ddd; font-size: 12px; color: #666; text-align: center; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h2 style="margin:0;">📊 Daily Digest - {data.get('date', datetime.now().strftime('%d %B %Y'))}</h2>
        </div>
        <div class="content">
            <div class="stats">
                <div class="stat">
                    <div class="stat-value" style="color: #dc3545;">{data.get('overdue_count', 0)}</div>
                    <div class="stat-label">Overdue</div>
                </div>
                <div class="stat">
                    <div class="stat-value" style="color: #ffc107;">{data.get('today_count', 0)}</div>
                    <div class="stat-label">Due Today</div>
                </div>
                <div class="stat">
                    <div class="stat-value" style="color: #28a745;">{data.get('week_count', 0)}</div>
                    <div class="stat-label">This Week</div>
                </div>
                <div class="stat">
                    <div class="stat-value" style="color: #17a2b8;">{data.get('total_active', 0)}</div>
                    <div class="stat-label">Total Active</div>
                </div>
            </div>
            
            <div class="section-title">⚠️ Upcoming Deadlines</div>
            <table>
                <tr>
                    <th>Deadline</th>
                    <th>Due Date</th>
                    <th>Case</th>
                </tr>
                {deadlines_rows or '<tr><td colspan="3" style="padding: 15px; text-align: center; color: #666;">No urgent deadlines</td></tr>'}
            </table>
            
            <div class="section-title">🏛️ Today's Hearings</div>
            <table>
                <tr>
                    <th>Case</th>
                    <th>Date</th>
                    <th>Court</th>
                </tr>
                {hearings_rows or '<tr><td colspan="3" style="padding: 15px; text-align: center; color: #666;">No hearings scheduled today</td></tr>'}
            </table>
            
            <div class="footer">
                <p>This is your daily digest from LawGent CaseGuardian.</p>
                <p><a href="http://localhost:3000/dashboard/caseguardian">View Full Dashboard</a></p>
            </div>
        </div>
    </div>
</body>
</html>
        """
    
    async def send_notification(
        self,
        to_email: str,
        payload: NotificationPayload
    ) -> bool:
        """Send formatted email notification."""
        try:
            # Determine subject and body based on type
            if payload.notification_type == NotificationType.DEADLINE_REMINDER:
                subject = f"⚠️ Deadline Reminder: {payload.title}"
                body_html = self._format_deadline_html(payload)
            elif payload.notification_type == NotificationType.HEARING_REMINDER:
                subject = f"🏛️ Hearing Reminder: {payload.title}"
                body_html = self._format_hearing_html(payload)
            elif payload.notification_type == NotificationType.DAILY_DIGEST:
                subject = f"📊 Daily Legal Digest - {datetime.now().strftime('%d %B %Y')}"
                body_html = self._format_daily_digest_html(payload)
            else:
                subject = payload.title
                body_html = f"<h2>{payload.title}</h2><p>{payload.message}</p>"
            
            # Send email
            result = await self.email_service.send_email(
                to=to_email,
                subject=subject,
                body_html=body_html
            )
            
            logger.info("email_notification_sent", to=to_email, type=payload.notification_type)
            return True
            
        except Exception as e:
            logger.error("email_notification_failed", error=str(e))
            return False


class UnifiedNotificationService:
    """
    Unified notification service that sends through all configured channels.
    """
    
    def __init__(self):
        self.telegram = TelegramNotifier(settings.TELEGRAM_BOT_TOKEN) if hasattr(settings, 'TELEGRAM_BOT_TOKEN') and settings.TELEGRAM_BOT_TOKEN else None
        self.email = EmailNotifier()
    
    async def close(self):
        """Close all clients."""
        if self.telegram:
            await self.telegram.close()
    
    async def send_to_user(
        self,
        user_id: str,
        payload: NotificationPayload,
        channels: Optional[List[NotificationChannel]] = None
    ) -> Dict[NotificationChannel, bool]:
        """
        Send notification to user through their preferred channels.
        
        Args:
            user_id: User ID
            payload: Notification content
            channels: Override channels (if None, uses user preferences)
            
        Returns:
            Dict of channel -> success status
        """
        results = {}
        
        async with async_session_factory() as session:
            # Get user and their preferences
            from app.models.users import User
            from app.caseguardian.models import NotificationPreference, TelegramSession
            
            user_result = await session.execute(
                select(User).where(User.id == user_id)
            )
            user = user_result.scalar_one_or_none()
            
            if not user:
                logger.warning("notification_user_not_found", user_id=user_id)
                return results
            
            # Get preferences
            pref_result = await session.execute(
                select(NotificationPreference).where(
                    NotificationPreference.user_id == user_id
                )
            )
            prefs = pref_result.scalar_one_or_none()
            
            # Determine channels to use
            if channels is None:
                channels = []
                if prefs:
                    if prefs.telegram_enabled:
                        channels.append(NotificationChannel.TELEGRAM)
                    if prefs.email_enabled:
                        channels.append(NotificationChannel.EMAIL)
                else:
                    # Default to email
                    channels = [NotificationChannel.EMAIL]
            
            # Send through each channel
            for channel in channels:
                if channel == NotificationChannel.TELEGRAM and self.telegram:
                    # Get Telegram session
                    tg_result = await session.execute(
                        select(TelegramSession).where(
                            TelegramSession.user_id == user_id,
                            TelegramSession.is_verified == True
                        )
                    )
                    tg_session = tg_result.scalar_one_or_none()
                    
                    if tg_session:
                        results[channel] = await self.telegram.send_notification(
                            tg_session.telegram_chat_id,
                            payload
                        )
                    else:
                        results[channel] = False
                        logger.warning("telegram_not_linked", user_id=user_id)
                
                elif channel == NotificationChannel.EMAIL:
                    results[channel] = await self.email.send_notification(
                        user.email,
                        payload
                    )
        
        return results
    
    async def send_direct_telegram(
        self,
        chat_id: str,
        payload: NotificationPayload
    ) -> bool:
        """Send directly to a Telegram chat ID."""
        if not self.telegram:
            return False
        return await self.telegram.send_notification(chat_id, payload)
    
    async def send_direct_email(
        self,
        email: str,
        payload: NotificationPayload
    ) -> bool:
        """Send directly to an email address."""
        return await self.email.send_notification(email, payload)
    
    async def broadcast_deadline_reminder(
        self,
        deadline_data: Dict[str, Any],
        user_ids: List[str]
    ) -> Dict[str, Dict[NotificationChannel, bool]]:
        """Broadcast deadline reminder to multiple users."""
        payload = NotificationPayload(
            notification_type=NotificationType.DEADLINE_REMINDER,
            title=deadline_data.get('title', 'Deadline Reminder'),
            message=deadline_data.get('description', ''),
            data=deadline_data,
            urgency=deadline_data.get('urgency', 3),
            case_id=deadline_data.get('case_id'),
            deadline_id=deadline_data.get('deadline_id')
        )
        
        results = {}
        for user_id in user_ids:
            results[user_id] = await self.send_to_user(user_id, payload)
        
        return results


# Global instance
_notification_service: Optional[UnifiedNotificationService] = None


async def get_notification_service() -> UnifiedNotificationService:
    """Get or create notification service."""
    global _notification_service
    if _notification_service is None:
        _notification_service = UnifiedNotificationService()
    return _notification_service
