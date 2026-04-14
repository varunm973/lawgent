"""
Google OAuth Integration for CaseGuardian
==========================================

Handles OAuth2 authentication for:
- Google Calendar (create/sync events)
- Gmail (send email reminders)

Enterprise-grade security with encrypted token storage.
"""

import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass

import structlog
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from cryptography.fernet import Fernet

from app.core.config import settings

logger = structlog.get_logger(__name__)


# Google OAuth scopes
GOOGLE_SCOPES = [
    'https://www.googleapis.com/auth/calendar',
    'https://www.googleapis.com/auth/calendar.events',
    'https://www.googleapis.com/auth/gmail.send',
    'https://www.googleapis.com/auth/gmail.compose',
    'openid',
    'https://www.googleapis.com/auth/userinfo.email',
    'https://www.googleapis.com/auth/userinfo.profile',
]

# OAuth configuration
GOOGLE_CLIENT_ID = "354227009682-eq7k9c4raa91gotpsrco06tph22uaeca.apps.googleusercontent.com"
GOOGLE_CLIENT_SECRET = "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"
GOOGLE_REDIRECT_URI = "http://localhost:8000/api/v1/integrations/google/callback"


@dataclass
class GoogleTokens:
    """Google OAuth tokens."""
    access_token: str
    refresh_token: Optional[str]
    token_expiry: Optional[datetime]
    id_token: Optional[str] = None


@dataclass
class CalendarEvent:
    """Calendar event data."""
    id: Optional[str] = None
    title: str = ""
    description: str = ""
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    location: str = ""
    reminders: List[Dict[str, Any]] = None
    attendees: List[str] = None
    color_id: Optional[str] = None


class GoogleOAuthService:
    """
    Google OAuth2 Service
    
    Handles authentication flow and token management.
    """
    
    def __init__(self):
        self.client_config = {
            "web": {
                "client_id": GOOGLE_CLIENT_ID,
                "client_secret": GOOGLE_CLIENT_SECRET,
                "redirect_uris": [GOOGLE_REDIRECT_URI],
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
            }
        }
        
        # Encryption key for token storage
        self._encryption_key = self._get_encryption_key()
    
    def _get_encryption_key(self) -> bytes:
        """Get or generate encryption key for tokens."""
        # In production, this should come from secure config
        key = getattr(settings, 'ENCRYPTION_KEY', None)
        if key:
            return key.get_secret_value().encode()[:32].ljust(32, b'0')
        # Fallback for development
        return Fernet.generate_key()
    
    def get_authorization_url(self, state: str = None) -> Tuple[str, str]:
        """
        Generate OAuth authorization URL.
        
        Returns:
            Tuple of (authorization_url, state)
        """
        flow = Flow.from_client_config(
            self.client_config,
            scopes=GOOGLE_SCOPES,
            redirect_uri=GOOGLE_REDIRECT_URI
        )
        
        authorization_url, state = flow.authorization_url(
            access_type='offline',
            include_granted_scopes='true',
            prompt='consent',
            state=state
        )
        
        return authorization_url, state
    
    async def exchange_code(self, code: str) -> GoogleTokens:
        """
        Exchange authorization code for tokens.
        
        Args:
            code: Authorization code from OAuth callback
            
        Returns:
            GoogleTokens with access and refresh tokens
        """
        flow = Flow.from_client_config(
            self.client_config,
            scopes=GOOGLE_SCOPES,
            redirect_uri=GOOGLE_REDIRECT_URI
        )
        
        try:
            flow.fetch_token(code=code)
            credentials = flow.credentials
            
            return GoogleTokens(
                access_token=credentials.token,
                refresh_token=credentials.refresh_token,
                token_expiry=credentials.expiry,
                id_token=getattr(credentials, 'id_token', None)
            )
        except Exception as e:
            logger.error("google_token_exchange_error", error=str(e))
            raise
    
    def encrypt_token(self, token: str) -> str:
        """Encrypt a token for storage."""
        fernet = Fernet(self._encryption_key)
        return fernet.encrypt(token.encode()).decode()
    
    def decrypt_token(self, encrypted: str) -> str:
        """Decrypt a stored token."""
        fernet = Fernet(self._encryption_key)
        return fernet.decrypt(encrypted.encode()).decode()
    
    def get_credentials(self, tokens: GoogleTokens) -> Credentials:
        """
        Get Google credentials object from tokens.
        
        Args:
            tokens: GoogleTokens object
            
        Returns:
            Google Credentials object
        """
        return Credentials(
            token=tokens.access_token,
            refresh_token=tokens.refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=GOOGLE_CLIENT_ID,
            client_secret=GOOGLE_CLIENT_SECRET,
            expiry=tokens.token_expiry
        )
    
    async def refresh_tokens(self, credentials: Credentials) -> GoogleTokens:
        """
        Refresh expired tokens.
        
        Args:
            credentials: Google Credentials object
            
        Returns:
            Updated GoogleTokens
        """
        try:
            credentials.refresh(Request())
            
            return GoogleTokens(
                access_token=credentials.token,
                refresh_token=credentials.refresh_token,
                token_expiry=credentials.expiry
            )
        except Exception as e:
            logger.error("google_token_refresh_error", error=str(e))
            raise


class GoogleCalendarService:
    """
    Google Calendar Integration
    
    Create, update, and sync calendar events for deadlines.
    """
    
    def __init__(self, credentials: Credentials):
        self.credentials = credentials
        self.service = build('calendar', 'v3', credentials=credentials)
    
    async def create_event(self, event: CalendarEvent) -> str:
        """
        Create a calendar event.
        
        Args:
            event: CalendarEvent object
            
        Returns:
            Created event ID
        """
        event_body = {
            'summary': event.title,
            'description': event.description,
            'start': {
                'dateTime': event.start_time.isoformat(),
                'timeZone': 'Asia/Kolkata',
            },
            'end': {
                'dateTime': event.end_time.isoformat() if event.end_time else (event.start_time + timedelta(hours=1)).isoformat(),
                'timeZone': 'Asia/Kolkata',
            },
            'reminders': {
                'useDefault': False,
                'overrides': event.reminders or [
                    {'method': 'email', 'minutes': 24 * 60 * 7},  # 7 days
                    {'method': 'email', 'minutes': 24 * 60 * 3},  # 3 days
                    {'method': 'popup', 'minutes': 24 * 60},      # 1 day
                    {'method': 'popup', 'minutes': 60},           # 1 hour
                ],
            },
        }
        
        if event.location:
            event_body['location'] = event.location
        
        if event.attendees:
            event_body['attendees'] = [{'email': e} for e in event.attendees]
        
        if event.color_id:
            event_body['colorId'] = event.color_id
        
        try:
            created = self.service.events().insert(
                calendarId='primary',
                body=event_body,
                sendNotifications=True
            ).execute()
            
            logger.info(
                "google_calendar_event_created",
                event_id=created.get('id'),
                title=event.title
            )
            
            return created.get('id')
        except HttpError as e:
            logger.error("google_calendar_create_error", error=str(e))
            raise
    
    async def update_event(self, event_id: str, event: CalendarEvent) -> bool:
        """
        Update an existing calendar event.
        
        Args:
            event_id: Google Calendar event ID
            event: Updated CalendarEvent object
            
        Returns:
            True if successful
        """
        event_body = {
            'summary': event.title,
            'description': event.description,
        }
        
        if event.start_time:
            event_body['start'] = {
                'dateTime': event.start_time.isoformat(),
                'timeZone': 'Asia/Kolkata',
            }
        
        if event.end_time:
            event_body['end'] = {
                'dateTime': event.end_time.isoformat(),
                'timeZone': 'Asia/Kolkata',
            }
        
        try:
            self.service.events().patch(
                calendarId='primary',
                eventId=event_id,
                body=event_body
            ).execute()
            
            logger.info("google_calendar_event_updated", event_id=event_id)
            return True
        except HttpError as e:
            logger.error("google_calendar_update_error", error=str(e), event_id=event_id)
            return False
    
    async def delete_event(self, event_id: str) -> bool:
        """
        Delete a calendar event.
        
        Args:
            event_id: Google Calendar event ID
            
        Returns:
            True if successful
        """
        try:
            self.service.events().delete(
                calendarId='primary',
                eventId=event_id
            ).execute()
            
            logger.info("google_calendar_event_deleted", event_id=event_id)
            return True
        except HttpError as e:
            logger.error("google_calendar_delete_error", error=str(e), event_id=event_id)
            return False
    
    async def get_event(self, event_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a calendar event.
        
        Args:
            event_id: Google Calendar event ID
            
        Returns:
            Event data or None
        """
        try:
            event = self.service.events().get(
                calendarId='primary',
                eventId=event_id
            ).execute()
            return event
        except HttpError:
            return None
    
    async def list_events(
        self,
        time_min: datetime = None,
        time_max: datetime = None,
        max_results: int = 100
    ) -> List[Dict[str, Any]]:
        """
        List calendar events.
        
        Args:
            time_min: Start of time range
            time_max: End of time range
            max_results: Maximum number of events
            
        Returns:
            List of events
        """
        if not time_min:
            time_min = datetime.now(timezone.utc)
        
        try:
            events_result = self.service.events().list(
                calendarId='primary',
                timeMin=time_min.isoformat(),
                timeMax=time_max.isoformat() if time_max else None,
                maxResults=max_results,
                singleEvents=True,
                orderBy='startTime'
            ).execute()
            
            return events_result.get('items', [])
        except HttpError as e:
            logger.error("google_calendar_list_error", error=str(e))
            return []


class GmailService:
    """
    Gmail Integration for sending email reminders.
    """
    
    def __init__(self, credentials: Credentials):
        self.credentials = credentials
        self.service = build('gmail', 'v1', credentials=credentials)
    
    async def send_email(
        self,
        to: str,
        subject: str,
        body: str,
        html_body: Optional[str] = None,
        cc: List[str] = None,
        bcc: List[str] = None
    ) -> bool:
        """
        Send an email via Gmail.
        
        Args:
            to: Recipient email
            subject: Email subject
            body: Plain text body
            html_body: Optional HTML body
            cc: CC recipients
            bcc: BCC recipients
            
        Returns:
            True if sent successfully
        """
        import base64
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart
        
        try:
            message = MIMEMultipart('alternative')
            message['to'] = to
            message['subject'] = subject
            
            if cc:
                message['cc'] = ', '.join(cc)
            if bcc:
                message['bcc'] = ', '.join(bcc)
            
            # Add plain text
            message.attach(MIMEText(body, 'plain'))
            
            # Add HTML if provided
            if html_body:
                message.attach(MIMEText(html_body, 'html'))
            
            # Encode
            raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
            
            # Send
            self.service.users().messages().send(
                userId='me',
                body={'raw': raw}
            ).execute()
            
            logger.info("gmail_sent", to=to, subject=subject)
            return True
            
        except HttpError as e:
            logger.error("gmail_send_error", error=str(e), to=to)
            return False
    
    async def send_deadline_reminder_email(
        self,
        to: str,
        deadline_title: str,
        case_name: str,
        deadline_date: datetime,
        days_until: int,
        dashboard_link: str
    ) -> bool:
        """
        Send a deadline reminder email.
        
        Args:
            to: Recipient email
            deadline_title: Title of the deadline
            case_name: Name of the case
            deadline_date: Deadline date
            days_until: Days until deadline
            dashboard_link: Link to dashboard
            
        Returns:
            True if sent successfully
        """
        urgency = "🔴 URGENT" if days_until <= 1 else "⚠️ Reminder"
        time_text = "TODAY" if days_until == 0 else f"in {days_until} days"
        
        subject = f"{urgency}: {deadline_title} due {time_text} - {case_name}"
        
        body = f"""
Deadline Reminder

{deadline_title}
Case: {case_name}
Due: {deadline_date.strftime('%d %B %Y')} ({time_text})

Please ensure all required documents are prepared and filed on time.

View Details: {dashboard_link}

---
LawGent - Your Legal Practice Assistant
This is an automated reminder. Do not reply to this email.
        """
        
        html_body = f"""
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{ background: {'#dc2626' if days_until <= 1 else '#f59e0b'}; color: white; padding: 20px; text-align: center; border-radius: 8px 8px 0 0; }}
        .content {{ background: #f9fafb; padding: 20px; border: 1px solid #e5e7eb; }}
        .deadline-box {{ background: white; padding: 15px; border-radius: 8px; margin: 15px 0; border-left: 4px solid {'#dc2626' if days_until <= 1 else '#f59e0b'}; }}
        .btn {{ display: inline-block; background: #1e40af; color: white; padding: 12px 24px; text-decoration: none; border-radius: 6px; margin-top: 15px; }}
        .footer {{ text-align: center; padding: 20px; color: #6b7280; font-size: 12px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>{urgency}</h1>
            <p>Deadline Reminder</p>
        </div>
        <div class="content">
            <div class="deadline-box">
                <h2>{deadline_title}</h2>
                <p><strong>Case:</strong> {case_name}</p>
                <p><strong>Due:</strong> {deadline_date.strftime('%d %B %Y')} ({time_text})</p>
            </div>
            <p>Please ensure all required documents are prepared and filed on time.</p>
            <a href="{dashboard_link}" class="btn">View Details →</a>
        </div>
        <div class="footer">
            <p>LawGent - Your Legal Practice Assistant</p>
            <p>This is an automated reminder.</p>
        </div>
    </div>
</body>
</html>
        """
        
        return await self.send_email(to, subject, body, html_body)


# ==================== Helper Functions ====================

async def create_deadline_calendar_event(
    user_id: str,
    deadline_title: str,
    deadline_date: datetime,
    case_name: str,
    description: str = ""
) -> Optional[str]:
    """
    Create a calendar event for a deadline.
    
    Args:
        user_id: User ID
        deadline_title: Title of the deadline
        deadline_date: Deadline datetime
        case_name: Name of the case
        description: Optional description
        
    Returns:
        Google Calendar event ID if created
    """
    from sqlalchemy import select
    from app.core.database import async_session_factory
    from app.caseguardian.models import CalendarIntegration
    
    async with async_session_factory() as session:
        result = await session.execute(
            select(CalendarIntegration).where(
                CalendarIntegration.user_id == user_id,
                CalendarIntegration.provider == 'google',
                CalendarIntegration.is_active == True
            )
        )
        integration = result.scalar_one_or_none()
        
        if not integration:
            return None
        
        try:
            oauth_service = GoogleOAuthService()
            tokens = GoogleTokens(
                access_token=oauth_service.decrypt_token(integration.access_token),
                refresh_token=oauth_service.decrypt_token(integration.refresh_token) if integration.refresh_token else None,
                token_expiry=integration.token_expires_at
            )
            
            credentials = oauth_service.get_credentials(tokens)
            
            # Refresh if expired
            if credentials.expired and credentials.refresh_token:
                new_tokens = await oauth_service.refresh_tokens(credentials)
                integration.access_token = oauth_service.encrypt_token(new_tokens.access_token)
                integration.token_expires_at = new_tokens.token_expiry
                await session.commit()
                credentials = oauth_service.get_credentials(new_tokens)
            
            calendar_service = GoogleCalendarService(credentials)
            
            event = CalendarEvent(
                title=f"📅 {deadline_title}",
                description=f"Case: {case_name}\n\n{description}\n\n[Generated by LawGent CaseGuardian]",
                start_time=deadline_date,
                end_time=deadline_date + timedelta(hours=1),
                reminders=[
                    {'method': 'email', 'minutes': 24 * 60 * 7},  # 7 days
                    {'method': 'email', 'minutes': 24 * 60 * 3},  # 3 days
                    {'method': 'popup', 'minutes': 24 * 60},      # 1 day
                ],
                color_id='11' if (deadline_date - datetime.now(timezone.utc)).days <= 3 else '9'  # Red for urgent
            )
            
            event_id = await calendar_service.create_event(event)
            
            integration.last_sync = datetime.now(timezone.utc)
            await session.commit()
            
            return event_id
            
        except Exception as e:
            logger.error("calendar_event_creation_error", error=str(e), user_id=user_id)
            return None


# Singleton instances
google_oauth_service = GoogleOAuthService()
