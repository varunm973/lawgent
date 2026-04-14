"""
Email Service with Google OAuth
===============================

Send emails using Google OAuth 2.0 instead of SMTP.
More secure and reliable for production use.
"""

import base64
import os
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional, List
import logging

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

logger = logging.getLogger(__name__)


class GoogleOAuthEmailService:
    """
    Email service using Google OAuth 2.0.
    
    Uses Gmail API with OAuth credentials instead of SMTP.
    More secure - no password stored, uses refresh tokens.
    """
    
    def __init__(
        self,
        client_id: str = None,
        client_secret: str = None,
        refresh_token: str = None,
        token_uri: str = "https://oauth2.googleapis.com/token"
    ):
        """
        Initialize Google OAuth email service.
        
        Args:
            client_id: Google OAuth Client ID
            client_secret: Google OAuth Client Secret
            refresh_token: OAuth refresh token (obtained after initial authorization)
            token_uri: Google token endpoint
        """
        self.client_id = client_id or os.getenv("GOOGLE_CLIENT_ID")
        self.client_secret = client_secret or os.getenv("GOOGLE_CLIENT_SECRET")
        self.refresh_token = refresh_token or os.getenv("GOOGLE_REFRESH_TOKEN")
        self.token_uri = token_uri or os.getenv("GOOGLE_TOKEN_URI", "https://oauth2.googleapis.com/token")
        
        self.from_email = os.getenv("EMAIL_FROM", "noreply@lawgent.in")
        self.from_name = os.getenv("EMAIL_FROM_NAME", "LawGent")
        
        self._service = None
        self._credentials = None
    
    def _get_credentials(self) -> Credentials:
        """Get or refresh OAuth credentials."""
        if self._credentials and self._credentials.valid:
            return self._credentials
        
        if not self.refresh_token:
            raise ValueError(
                "Google refresh token not configured. "
                "Please complete OAuth flow first to obtain refresh token."
            )
        
        self._credentials = Credentials(
            token=None,
            refresh_token=self.refresh_token,
            client_id=self.client_id,
            client_secret=self.client_secret,
            token_uri=self.token_uri,
            scopes=["https://www.googleapis.com/auth/gmail.send"]
        )
        
        # Refresh the token
        if not self._credentials.valid:
            self._credentials.refresh(Request())
        
        return self._credentials
    
    def _get_service(self):
        """Get Gmail API service."""
        if self._service:
            return self._service
        
        credentials = self._get_credentials()
        self._service = build("gmail", "v1", credentials=credentials)
        return self._service
    
    def _create_message(
        self,
        to: str,
        subject: str,
        body_html: str,
        body_text: Optional[str] = None,
        cc: Optional[List[str]] = None,
        bcc: Optional[List[str]] = None
    ) -> dict:
        """
        Create an email message.
        
        Args:
            to: Recipient email
            subject: Email subject
            body_html: HTML body content
            body_text: Plain text body (fallback)
            cc: CC recipients
            bcc: BCC recipients
        
        Returns:
            Encoded message dict for Gmail API
        """
        message = MIMEMultipart("alternative")
        message["to"] = to
        message["from"] = f"{self.from_name} <{self.from_email}>"
        message["subject"] = subject
        
        if cc:
            message["cc"] = ", ".join(cc)
        if bcc:
            message["bcc"] = ", ".join(bcc)
        
        # Add plain text version
        if body_text:
            message.attach(MIMEText(body_text, "plain"))
        
        # Add HTML version
        message.attach(MIMEText(body_html, "html"))
        
        # Encode the message
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
        return {"raw": raw}
    
    async def send_email(
        self,
        to: str,
        subject: str,
        body_html: str,
        body_text: Optional[str] = None,
        cc: Optional[List[str]] = None,
        bcc: Optional[List[str]] = None
    ) -> dict:
        """
        Send an email using Gmail API.
        
        Args:
            to: Recipient email address
            subject: Email subject
            body_html: HTML email body
            body_text: Plain text fallback
            cc: CC recipients
            bcc: BCC recipients
        
        Returns:
            Gmail API response with message ID
        """
        try:
            service = self._get_service()
            message = self._create_message(to, subject, body_html, body_text, cc, bcc)
            
            result = service.users().messages().send(
                userId="me",
                body=message
            ).execute()
            
            logger.info(f"Email sent successfully. Message ID: {result['id']}")
            return {"success": True, "message_id": result["id"]}
            
        except HttpError as error:
            logger.error(f"Gmail API error: {error}")
            return {"success": False, "error": str(error)}
        except Exception as e:
            logger.error(f"Failed to send email: {e}")
            return {"success": False, "error": str(e)}
    
    async def send_password_reset_email(self, to: str, reset_token: str, user_name: str):
        """Send password reset email."""
        reset_link = f"{os.getenv('APP_URL', 'http://localhost:3000')}/reset-password?token={reset_token}"
        
        subject = "Reset Your LawGent Password"
        body_html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: 'Arial', sans-serif; line-height: 1.6; color: #333; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                .header {{ background: #1e40af; color: white; padding: 20px; text-align: center; }}
                .content {{ padding: 30px; background: #f9fafb; }}
                .button {{ 
                    display: inline-block; 
                    padding: 12px 24px; 
                    background: #1e40af; 
                    color: white; 
                    text-decoration: none; 
                    border-radius: 6px;
                    margin: 20px 0;
                }}
                .footer {{ text-align: center; padding: 20px; color: #6b7280; font-size: 12px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>🏛️ LawGent</h1>
                </div>
                <div class="content">
                    <h2>Password Reset Request</h2>
                    <p>Hello {user_name},</p>
                    <p>We received a request to reset your password. Click the button below to create a new password:</p>
                    <a href="{reset_link}" class="button">Reset Password</a>
                    <p>This link will expire in 1 hour for security reasons.</p>
                    <p>If you didn't request this, please ignore this email or contact support if you have concerns.</p>
                    <p>Best regards,<br>The LawGent Team</p>
                </div>
                <div class="footer">
                    <p>© 2024 LawGent. All rights reserved.</p>
                    <p>This is an automated message from LawGent Enterprise Legal AI Platform.</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        body_text = f"""
        Password Reset Request
        
        Hello {user_name},
        
        We received a request to reset your password. Click the link below:
        {reset_link}
        
        This link will expire in 1 hour.
        
        If you didn't request this, please ignore this email.
        
        Best regards,
        The LawGent Team
        """
        
        return await self.send_email(to, subject, body_html, body_text)
    
    async def send_verification_email(self, to: str, verification_token: str, user_name: str):
        """Send email verification link."""
        verify_link = f"{os.getenv('APP_URL', 'http://localhost:3000')}/verify-email?token={verification_token}"
        
        subject = "Verify Your LawGent Account"
        body_html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: 'Arial', sans-serif; line-height: 1.6; color: #333; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                .header {{ background: #1e40af; color: white; padding: 20px; text-align: center; }}
                .content {{ padding: 30px; background: #f9fafb; }}
                .button {{ 
                    display: inline-block; 
                    padding: 12px 24px; 
                    background: #1e40af; 
                    color: white; 
                    text-decoration: none; 
                    border-radius: 6px;
                    margin: 20px 0;
                }}
                .footer {{ text-align: center; padding: 20px; color: #6b7280; font-size: 12px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>🏛️ LawGent</h1>
                </div>
                <div class="content">
                    <h2>Welcome to LawGent!</h2>
                    <p>Hello {user_name},</p>
                    <p>Thank you for creating your LawGent account. Please verify your email address by clicking the button below:</p>
                    <a href="{verify_link}" class="button">Verify Email</a>
                    <p>This link will expire in 24 hours.</p>
                    <p>Best regards,<br>The LawGent Team</p>
                </div>
                <div class="footer">
                    <p>© 2024 LawGent. All rights reserved.</p>
                    <p>Enterprise Legal AI Platform for Indian Law Firms</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        body_text = f"""
        Welcome to LawGent!
        
        Hello {user_name},
        
        Please verify your email address by clicking the link below:
        {verify_link}
        
        This link will expire in 24 hours.
        
        Best regards,
        The LawGent Team
        """
        
        return await self.send_email(to, subject, body_html, body_text)
    
    async def send_mfa_code_email(self, to: str, code: str, user_name: str):
        """Send MFA verification code."""
        subject = "Your LawGent Verification Code"
        body_html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: 'Arial', sans-serif; line-height: 1.6; color: #333; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                .header {{ background: #1e40af; color: white; padding: 20px; text-align: center; }}
                .content {{ padding: 30px; background: #f9fafb; }}
                .code {{ 
                    font-size: 32px; 
                    font-weight: bold; 
                    color: #1e40af; 
                    letter-spacing: 8px;
                    text-align: center;
                    padding: 20px;
                    background: white;
                    border: 2px dashed #1e40af;
                    margin: 20px 0;
                }}
                .footer {{ text-align: center; padding: 20px; color: #6b7280; font-size: 12px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>🏛️ LawGent</h1>
                </div>
                <div class="content">
                    <h2>Verification Code</h2>
                    <p>Hello {user_name},</p>
                    <p>Your verification code is:</p>
                    <div class="code">{code}</div>
                    <p>This code will expire in 10 minutes.</p>
                    <p>If you didn't request this code, please secure your account immediately.</p>
                </div>
                <div class="footer">
                    <p>© 2024 LawGent. All rights reserved.</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        return await self.send_email(to, subject, body_html)


# ==================== OAuth Flow Helper ====================
def get_oauth_authorization_url(client_id: str, redirect_uri: str) -> str:
    """
    Get the Google OAuth authorization URL.
    
    Use this to initiate OAuth flow and get the refresh token.
    """
    from urllib.parse import urlencode
    
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "https://www.googleapis.com/auth/gmail.send",
        "access_type": "offline",
        "prompt": "consent"
    }
    
    return f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"


async def exchange_code_for_tokens(
    code: str,
    client_id: str,
    client_secret: str,
    redirect_uri: str
) -> dict:
    """
    Exchange authorization code for tokens.
    
    Call this with the code received after user authorization.
    """
    import httpx
    
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code"
            }
        )
        
        if response.status_code == 200:
            tokens = response.json()
            return {
                "success": True,
                "access_token": tokens.get("access_token"),
                "refresh_token": tokens.get("refresh_token"),
                "expires_in": tokens.get("expires_in")
            }
        else:
            return {
                "success": False,
                "error": response.text
            }


# ==================== Singleton Instance ====================
_email_service: Optional[GoogleOAuthEmailService] = None

def get_email_service() -> GoogleOAuthEmailService:
    """Get singleton email service instance."""
    global _email_service
    
    if _email_service is None:
        _email_service = GoogleOAuthEmailService()
    
    return _email_service
