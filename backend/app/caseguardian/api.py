"""
CaseGuardian API Endpoints
==========================

REST API for:
- Deadline management
- Case status
- Telegram integration
- Google OAuth
- Dashboard data
"""

import logging
from datetime import datetime, timedelta, timezone
from typing import Annotated, List, Optional
from uuid import UUID

logger = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, HTTPException, status, Query, BackgroundTasks, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints.auth import get_current_active_user
from app.core.database import get_db
from app.core.audit import AuditAction, AuditLogger
from app.models.users import User
from app.caseguardian.models import (
    Deadline,
    DeadlineStatus,
    DeadlineType,
    DeadlineReminder,
    CalendarIntegration,
    TelegramSession,
    NotificationPreference,
    ReminderChannel,
    ReminderStatus,
)
from app.caseguardian.deadline_tracker import DeadlineTracker, get_deadline_tracker
from app.caseguardian.legal_parser import LegalParser, legal_parser

router = APIRouter(prefix="/caseguardian", tags=["CaseGuardian"])


# ==================== Dev-Mode Auth Bypass ====================
async def get_current_user_dev_mode(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)]
) -> User:
    """
    SUPER SIMPLE auth bypass for dev mode.
    Just grab any logged-in user from the JWT token.
    """
    import os
    import jwt
    from sqlalchemy import text
    
    print("=" * 60)
    print("DEV AUTH FUNCTION CALLED")
    print("=" * 60)
    
    try:
        # Get token
        auth_header = request.headers.get("Authorization", "")
        print(f"Auth header: {auth_header[:30] if len(auth_header) > 30 else auth_header}")
        
        if not auth_header or not auth_header.startswith("Bearer "):
            print("NO BEARER TOKEN FOUND")
            raise HTTPException(status_code=401, detail="No token")
        
        token = auth_header.split(" ")[1]
        print(f"Token: {token[:30]}...")
        
        # Decode JWT
        JWT_SECRET = os.getenv("JWT_SECRET_KEY", "jwt7a8f3c2e9d4b1a6f5e8c7d2b9a4e3f1c8d7b6a5e4f3c2d")
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        user_id = payload.get("sub")
        print(f"Decoded user_id: {user_id}")
        
        # Query database
        result = await db.execute(
            text("SELECT id, email, organization_id, is_active FROM users WHERE id = :id"),
            {"id": user_id}
        )
        user_data = result.fetchone()
        print(f"User query result: {user_data}")
        
        if not user_data:
            print("USER NOT FOUND IN DATABASE")
            raise HTTPException(status_code=401, detail="User not found")
        
        # Create mock user object
        class MockUser:
            def __init__(self, id, email, organization_id, is_active):
                self.id = id
                self.email = email
                self.organization_id = organization_id
                self.is_active = bool(is_active)
        
        mock_user = MockUser(user_data[0], user_data[1], user_data[2], user_data[3])
        print(f"Created MockUser: id={mock_user.id}, org={mock_user.organization_id}")
        print("=" * 60)
        return mock_user
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"ERROR IN DEV AUTH: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=401, detail=f"Auth error: {str(e)}")


# ==================== Document Upload & Processing ====================

from fastapi import File, UploadFile, Form


@router.post("/test-parse")
async def test_parse_document(
    file: UploadFile = File(...),
):
    """
    TEST ENDPOINT - Parse document without authentication.
    For testing document analysis workflow only.
    """
    from app.caseguardian.document_analyzer import get_document_analyzer
    
    # Read file content
    content = await file.read()
    if len(content) > 20 * 1024 * 1024:  # 20MB limit
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File too large. Maximum 20MB."
        )
    
    # Analyze document
    analyzer = await get_document_analyzer()
    result = await analyzer.analyze_document(
        file_content=content,
        filename=file.filename,
        mime_type=file.content_type
    )
    
    return {
        "success": result.success,
        "document_type": result.document_type,
        "case_number": result.case_number,
        "case_title": result.case_title,
        "court_name": result.court_name,
        "order_date": result.order_date.isoformat() if result.order_date else None,
        "deadlines": result.deadlines,
        "hearings": result.hearings,
        "confidence_score": result.confidence_score,
        "parsing_method": result.parsing_method,
        "warnings": result.warnings,
        "errors": result.errors,
    }


@router.post("/upload-document")
async def upload_and_analyze_document(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    case_id: Optional[str] = Form(None),
    auto_create_deadlines: bool = Form(True),
    notify_telegram: bool = Form(True),
    notify_email: bool = Form(True),
):
    """
    Upload a court order/legal notice and extract all dates.
    
    This is the CORE CaseGuardian feature:
    1. Upload PDF/image of court order
    2. AI extracts ALL dates (hearings, filing deadlines, limitation periods)
    3. Auto-creates calendar entries + reminders
    4. Links each deadline to required documents
    
    Returns extracted dates and created deadlines.
    """
    from app.caseguardian.document_analyzer import get_document_analyzer
    from app.caseguardian.notification_service import (
        get_notification_service,
        NotificationPayload,
        NotificationType
    )
    from app.models.cases import CaseChat
    from app.models.documents import Document
    
    # Read file content
    content = await file.read()
    if len(content) > 20 * 1024 * 1024:  # 20MB limit
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File too large. Maximum 20MB."
        )
    
    # Analyze document
    analyzer = await get_document_analyzer()
    result = await analyzer.analyze_document(
        file_content=content,
        filename=file.filename,
        mime_type=file.content_type
    )
    
    if not result.success:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Failed to analyze document: {', '.join(result.errors)}"
        )
    
    # Find or match case
    case = None
    case_uuid = None
    if case_id:
        try:
            case_uuid = UUID(case_id)
            case = await db.get(CaseChat, case_uuid)
        except:
            pass
    
    # If no case specified, try to match by case number
    if not case and result.case_number:
        query = select(CaseChat).where(
            CaseChat.organization_id == current_user.organization_id,
            CaseChat.case_number.ilike(f"%{result.case_number}%")
        )
        res = await db.execute(query)
        case = res.scalar_one_or_none()
        if case:
            case_uuid = case.id
    
    # Create deadlines if auto_create enabled
    created_deadlines = []
    if auto_create_deadlines and case_uuid:
        tracker = await get_deadline_tracker(db)
        
        for deadline_data in result.deadlines + result.hearings:
            try:
                deadline_date = datetime.fromisoformat(deadline_data['date'].replace('Z', '+00:00'))
                if deadline_date.tzinfo is None:
                    deadline_date = deadline_date.replace(tzinfo=timezone.utc)
                
                # Skip past dates
                if deadline_date < datetime.now(timezone.utc):
                    continue
                
                # Determine deadline type
                dl_type = deadline_data.get('type', 'custom')
                try:
                    dl_type_enum = DeadlineType(dl_type)
                except ValueError:
                    dl_type_enum = DeadlineType.CUSTOM
                
                # Create deadline
                deadline = await tracker.create_deadline(
                    case_id=case_uuid,
                    organization_id=current_user.organization_id,
                    title=deadline_data.get('description', f"{dl_type} - {deadline_date.strftime('%d %b %Y')}"),
                    deadline_type=dl_type_enum,
                    deadline_date=deadline_date,
                    description=f"Auto-extracted from {file.filename}. {deadline_data.get('description', '')}",
                    is_auto_extracted=True,
                    extraction_confidence=deadline_data.get('confidence', 0.8),
                    source_document_id=None,  # TODO: Link to actual document
                    created_by_id=current_user.id,
                    linked_document_type=deadline_data.get('linked_document'),
                )
                
                created_deadlines.append({
                    "id": str(deadline.id),
                    "title": deadline.title,
                    "date": deadline.deadline_date.isoformat(),
                    "type": deadline.deadline_type.value,
                    "linked_document": deadline_data.get('linked_document'),
                })
                
            except Exception as e:
                import structlog
                structlog.get_logger().error("deadline_creation_failed", error=str(e))
    
    # Send notifications
    if (notify_telegram or notify_email) and created_deadlines:
        try:
            notifier = await get_notification_service()
            payload = NotificationPayload(
                notification_type=NotificationType.DOCUMENT_PROCESSED,
                title=f"Document Processed: {file.filename}",
                message=f"Extracted {len(created_deadlines)} deadlines from your uploaded document.",
                data={
                    "document_name": file.filename,
                    "case_title": case.title if case else result.case_title or "Unknown",
                    "case_number": case.case_number if case else result.case_number or "N/A",
                    "deadlines_count": len(created_deadlines),
                    "deadlines": created_deadlines[:5],  # First 5
                },
                urgency=3,
                case_id=str(case_uuid) if case_uuid else None,
            )
            
            channels = []
            from app.caseguardian.notification_service import NotificationChannel
            if notify_telegram:
                channels.append(NotificationChannel.TELEGRAM)
            if notify_email:
                channels.append(NotificationChannel.EMAIL)
            
            background_tasks.add_task(
                notifier.send_to_user,
                str(current_user.id),
                payload,
                channels
            )
        except Exception as e:
            import structlog
            structlog.get_logger().warning("notification_failed", error=str(e))
    
    return {
        "success": True,
        "document_type": result.document_type,
        "case_matched": case is not None,
        "case_info": {
            "id": str(case.id) if case else None,
            "title": case.title if case else result.case_title,
            "case_number": case.case_number if case else result.case_number,
            "court": case.court_name if case else result.court_name,
        } if case or result.case_title else None,
        "order_date": result.order_date.isoformat() if result.order_date else None,
        "extracted_dates": {
            "deadlines": result.deadlines,
            "hearings": result.hearings,
        },
        "created_deadlines": created_deadlines,
        "confidence_score": result.confidence_score,
        "warnings": result.warnings,
    }


# ==================== Case Status Bot Endpoint ====================

@router.get("/case-status/{case_identifier}")
async def get_case_status(
    case_identifier: str,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """
    Get comprehensive case status - exactly like the Telegram bot format.
    
    This returns the same format as /status command:
    - Case name
    - Last Order date and summary
    - Next Hearing date (with days remaining)
    - Pending items
    - Last filed document
    - Case age
    - Next step recommendation
    - Client last updated
    """
    from app.models.cases import CaseChat
    from app.models.documents import Document
    from sqlalchemy import or_, func
    from dateutil.relativedelta import relativedelta
    
    # Find case by number, title, or ID
    query = select(CaseChat).where(
        CaseChat.organization_id == current_user.organization_id,
        or_(
            CaseChat.case_number.ilike(f"%{case_identifier}%"),
            CaseChat.title.ilike(f"%{case_identifier}%"),
        )
    )
    
    # Try UUID first
    try:
        case_uuid = UUID(case_identifier)
        query = select(CaseChat).where(
            CaseChat.organization_id == current_user.organization_id,
            CaseChat.id == case_uuid
        )
    except:
        pass
    
    result = await db.execute(query)
    case = result.scalar_one_or_none()
    
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case '{case_identifier}' not found"
        )
    
    # Get pending deadlines
    pending_query = select(Deadline).where(
        Deadline.case_chat_id == case.id,
        Deadline.status.in_([DeadlineStatus.PENDING, DeadlineStatus.IN_PROGRESS]),
        Deadline.deadline_date >= datetime.now(timezone.utc)
    ).order_by(Deadline.deadline_date).limit(5)
    
    pending_result = await db.execute(pending_query)
    pending_deadlines = pending_result.scalars().all()
    
    # Get last order/document
    doc_query = select(Document).where(
        Document.case_id == case.id
    ).order_by(Document.created_at.desc()).limit(1)
    
    doc_result = await db.execute(doc_query)
    last_doc = doc_result.scalar_one_or_none()
    
    # Calculate case age
    case_age = "N/A"
    if case.created_at:
        delta = relativedelta(datetime.now(timezone.utc), case.created_at.replace(tzinfo=timezone.utc))
        parts = []
        if delta.years:
            parts.append(f"{delta.years} year{'s' if delta.years > 1 else ''}")
        if delta.months:
            parts.append(f"{delta.months} month{'s' if delta.months > 1 else ''}")
        if not parts and delta.days:
            parts.append(f"{delta.days} day{'s' if delta.days > 1 else ''}")
        case_age = ", ".join(parts) or "Less than a day"
    
    # Days to next hearing
    days_to_hearing = None
    if case.next_hearing_date:
        hearing_date = case.next_hearing_date
        if hearing_date.tzinfo is None:
            hearing_date = hearing_date.replace(tzinfo=timezone.utc)
        days_to_hearing = (hearing_date - datetime.now(timezone.utc)).days
    
    # Format pending items
    pending_items = []
    for d in pending_deadlines:
        days_left = (d.deadline_date.replace(tzinfo=timezone.utc) - datetime.now(timezone.utc)).days
        pending_items.append({
            "title": d.title,
            "type": d.deadline_type.value,
            "due_date": d.deadline_date.isoformat(),
            "days_left": days_left,
            "urgency": "critical" if days_left <= 1 else "high" if days_left <= 3 else "normal"
        })
    
    # Generate next step recommendation
    next_step = "Await further orders"
    if pending_deadlines:
        nearest = pending_deadlines[0]
        if "reply" in nearest.title.lower() or nearest.deadline_type == DeadlineType.REPLY_DEADLINE:
            next_step = f"Prepare and file {nearest.title} before {nearest.deadline_date.strftime('%d %b %Y')}"
        elif "hearing" in nearest.title.lower() or nearest.deadline_type == DeadlineType.HEARING_DATE:
            next_step = f"Prepare for hearing on {nearest.deadline_date.strftime('%d %b %Y')}"
        else:
            next_step = f"Complete: {nearest.title}"
    
    return {
        "case_title": case.title,
        "case_number": case.case_number or "N/A",
        "court_name": case.court_name or "N/A",
        "status": case.status.value if hasattr(case.status, 'value') else str(case.status),
        
        "last_order": {
            "date": case.updated_at.strftime('%d/%m/%Y') if case.updated_at else "N/A",
            "summary": case.description[:200] if case.description else "No summary available"
        },
        
        "next_hearing": {
            "date": case.next_hearing_date.strftime('%d/%m/%Y') if case.next_hearing_date else "Not scheduled",
            "days_remaining": days_to_hearing,
            "formatted": f"{days_to_hearing} days left" if days_to_hearing and days_to_hearing > 0 
                        else "TODAY!" if days_to_hearing == 0 
                        else f"{abs(days_to_hearing)} days ago" if days_to_hearing 
                        else "N/A"
        },
        
        "pending_items": pending_items,
        "pending_count": len(pending_items),
        
        "last_filed": {
            "document": last_doc.filename if last_doc else "None",
            "date": last_doc.created_at.strftime('%d/%m/%Y') if last_doc else "N/A",
            "type": last_doc.document_type if last_doc else None
        },
        
        "case_age": case_age,
        "next_step": next_step,
        
        "client_info": {
            "name": case.client_name or "N/A",
            "last_updated": case.client_last_contact.strftime('%d/%m/%Y') if hasattr(case, 'client_last_contact') and case.client_last_contact else "N/A"
        },
        
        "opposite_party": case.opposite_party or "N/A",
    }


# ==================== Request/Response Models ====================

class DeadlineCreate(BaseModel):
    """Create deadline request."""
    case_id: UUID
    title: str = Field(..., min_length=3, max_length=500)
    description: Optional[str] = None
    deadline_type: str = "custom"
    deadline_date: datetime
    assigned_to_id: Optional[UUID] = None
    notify_client: bool = False
    client_phone: Optional[str] = None
    client_email: Optional[str] = None


class DeadlineUpdate(BaseModel):
    """Update deadline request."""
    title: Optional[str] = None
    description: Optional[str] = None
    deadline_date: Optional[datetime] = None
    status: Optional[str] = None
    assigned_to_id: Optional[UUID] = None


class DeadlineExtend(BaseModel):
    """Extend deadline request."""
    new_date: datetime
    reason: str = Field(..., min_length=5, max_length=500)


class DeadlineResponse(BaseModel):
    """Deadline response."""
    id: UUID
    case_id: UUID
    title: str
    description: Optional[str]
    deadline_type: str
    deadline_date: datetime
    status: str
    urgency_level: int
    assigned_to_id: Optional[UUID]
    is_auto_extracted: bool
    extraction_confidence: Optional[float]
    created_at: datetime
    completed_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class DashboardStats(BaseModel):
    """Dashboard statistics."""
    total_deadlines: int
    completed: int
    missed: int
    overdue: int
    upcoming_week: int
    completion_rate: float
    today_count: int
    critical_count: int


class DocumentParseRequest(BaseModel):
    """Document parsing request."""
    document_text: str = Field(..., min_length=50)
    case_id: UUID
    document_id: Optional[UUID] = None
    order_date: Optional[datetime] = None


class ParsedDateResponse(BaseModel):
    """Parsed date from document."""
    date: datetime
    date_type: str
    confidence: float
    context: str
    is_calculated: bool


class NotificationPreferenceUpdate(BaseModel):
    """Update notification preferences."""
    email_enabled: Optional[bool] = None
    telegram_enabled: Optional[bool] = None
    sms_enabled: Optional[bool] = None
    push_enabled: Optional[bool] = None
    telegram_chat_id: Optional[str] = None
    phone_number: Optional[str] = None
    reminder_days: Optional[List[int]] = None
    daily_digest_enabled: Optional[bool] = None


class TelegramLinkRequest(BaseModel):
    """Link Telegram account."""
    verification_code: str = Field(..., min_length=6, max_length=10)


# ==================== Dashboard Endpoints ====================

@router.get("/dashboard")
async def get_dashboard(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user_dev_mode)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """
    Get combined dashboard data - stats + upcoming deadlines.
    This is the main endpoint used by the frontend dashboard.
    """
    from app.models.cases import CaseChat
    
    tracker = await get_deadline_tracker(db)
    
    # Get stats
    stats_data = await tracker.get_deadline_stats(current_user.organization_id, 30)
    today_deadlines = await tracker.get_today_deadlines(current_user.organization_id)
    overdue = await tracker.get_overdue_deadlines(current_user.organization_id)
    
    # Get upcoming deadlines
    upcoming = await tracker.get_upcoming_deadlines(
        organization_id=current_user.organization_id,
        days_ahead=30,
        limit=20
    )
    
    # Enrich deadlines with case info
    upcoming_list = []
    for d in upcoming:
        case = await db.get(CaseChat, d.case_chat_id)
        days_remaining = (d.deadline_date.replace(tzinfo=timezone.utc) - datetime.now(timezone.utc)).days
        
        # Count reminders sent
        result = await db.execute(
            select(DeadlineReminder).where(
                DeadlineReminder.deadline_id == d.id,
                DeadlineReminder.status == 'sent'
            )
        )
        reminders_sent = len(result.scalars().all())
        
        upcoming_list.append({
            "id": str(d.id),
            "title": d.title,
            "description": d.description,
            "deadline_date": d.deadline_date.isoformat(),
            "deadline_type": d.deadline_type.value,
            "status": d.status.value,
            "priority": "critical" if d.urgency_level >= 4 else "high" if d.urgency_level >= 3 else "medium" if d.urgency_level >= 2 else "low",
            "case_title": case.title if case else "Unknown",
            "case_number": case.case_number if case else "",
            "case_id": str(case.id) if case else None,
            "days_remaining": days_remaining,
            "reminders_sent": reminders_sent,
        })
    
    return {
        "stats": {
            "total_deadlines": stats_data.get('total', 0),
            "overdue": len(overdue),
            "due_today": len(today_deadlines),
            "due_this_week": stats_data.get('upcoming_week', 0),
            "due_this_month": stats_data.get('upcoming_month', stats_data.get('total', 0)),
            "completed_this_month": stats_data.get('completed', 0),
        },
        "upcoming_deadlines": upcoming_list,
    }


@router.get("/dashboard/stats", response_model=DashboardStats)
async def get_dashboard_stats(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    days: int = Query(default=30, ge=7, le=90)
):
    """Get dashboard statistics."""
    tracker = await get_deadline_tracker(db)
    stats = await tracker.get_deadline_stats(current_user.organization_id, days)
    
    # Get additional stats
    today = await tracker.get_today_deadlines(current_user.organization_id)
    
    # Count critical deadlines (urgency 4-5)
    result = await db.execute(
        select(Deadline).where(
            Deadline.organization_id == current_user.organization_id,
            Deadline.status.in_(['pending', 'in_progress']),
            Deadline.urgency_level >= 4
        )
    )
    critical = len(result.scalars().all())
    
    return DashboardStats(
        total_deadlines=stats['total'],
        completed=stats['completed'],
        missed=stats['missed'],
        overdue=stats['overdue'],
        upcoming_week=stats['upcoming_week'],
        completion_rate=stats['completion_rate'],
        today_count=len(today),
        critical_count=critical
    )


@router.get("/dashboard/upcoming")
async def get_upcoming_deadlines(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    days: int = Query(default=30, ge=1, le=90),
    case_id: Optional[UUID] = None,
    limit: int = Query(default=50, ge=1, le=100)
):
    """Get upcoming deadlines with case info."""
    from app.models.cases import CaseChat
    
    tracker = await get_deadline_tracker(db)
    deadlines = await tracker.get_upcoming_deadlines(
        organization_id=current_user.organization_id,
        case_id=case_id,
        days_ahead=days,
        limit=limit
    )
    
    # Enrich with case data
    result = []
    for deadline in deadlines:
        case = await db.get(CaseChat, deadline.case_chat_id)
        days_until = (deadline.deadline_date - datetime.now(timezone.utc)).days
        
        result.append({
            "id": str(deadline.id),
            "title": deadline.title,
            "description": deadline.description,
            "deadline_type": deadline.deadline_type.value,
            "deadline_date": deadline.deadline_date.isoformat(),
            "status": deadline.status.value,
            "urgency_level": deadline.urgency_level,
            "days_until": days_until,
            "case": {
                "id": str(case.id) if case else None,
                "title": case.title if case else "Unknown",
                "case_number": case.case_number if case else None,
            },
            "is_auto_extracted": deadline.is_auto_extracted,
            "assigned_to_id": str(deadline.assigned_to_id) if deadline.assigned_to_id else None,
        })
    
    return {"deadlines": result}


@router.get("/dashboard/today")
async def get_today_deadlines(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Get today's deadlines."""
    tracker = await get_deadline_tracker(db)
    deadlines = await tracker.get_today_deadlines(current_user.organization_id)
    
    return {
        "count": len(deadlines),
        "deadlines": [
            {
                "id": str(d.id),
                "title": d.title,
                "deadline_type": d.deadline_type.value,
                "status": d.status.value,
                "urgency_level": d.urgency_level,
            }
            for d in deadlines
        ]
    }


@router.get("/dashboard/overdue")
async def get_overdue_deadlines(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Get overdue deadlines."""
    tracker = await get_deadline_tracker(db)
    deadlines = await tracker.get_overdue_deadlines(current_user.organization_id)
    
    from app.models.cases import CaseChat
    
    result = []
    for d in deadlines:
        case = await db.get(CaseChat, d.case_chat_id)
        days_overdue = (datetime.now(timezone.utc) - d.deadline_date).days
        
        result.append({
            "id": str(d.id),
            "title": d.title,
            "deadline_date": d.deadline_date.isoformat(),
            "days_overdue": days_overdue,
            "case": {
                "id": str(case.id) if case else None,
                "title": case.title if case else "Unknown",
            },
        })
    
    return {"count": len(result), "deadlines": result}


# ==================== Deadline CRUD Endpoints ====================

@router.get("/deadlines")
async def list_deadlines(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    deadline_type: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    case_id: Optional[UUID] = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0)
):
    """List deadlines with filters."""
    from sqlalchemy import or_
    from app.models.cases import CaseChat
    
    query = select(Deadline).where(
        Deadline.organization_id == current_user.organization_id
    )
    
    if deadline_type:
        try:
            dt = DeadlineType(deadline_type)
            query = query.where(Deadline.deadline_type == dt)
        except ValueError:
            pass
    
    if status:
        if status == "overdue":
            query = query.where(
                Deadline.deadline_date < datetime.now(timezone.utc),
                Deadline.status.in_([DeadlineStatus.PENDING, DeadlineStatus.IN_PROGRESS])
            )
        else:
            try:
                st = DeadlineStatus(status)
                query = query.where(Deadline.status == st)
            except ValueError:
                pass
    
    if case_id:
        query = query.where(Deadline.case_chat_id == case_id)
    
    if search:
        query = query.where(
            or_(
                Deadline.title.ilike(f"%{search}%"),
                Deadline.description.ilike(f"%{search}%")
            )
        )
    
    query = query.order_by(Deadline.deadline_date).offset(offset).limit(limit)
    
    result = await db.execute(query)
    deadlines = result.scalars().all()
    
    # Enrich with case info
    response = []
    for d in deadlines:
        case = await db.get(CaseChat, d.case_chat_id)
        days_remaining = (d.deadline_date.replace(tzinfo=timezone.utc) - datetime.now(timezone.utc)).days
        
        # Count reminders
        rem_result = await db.execute(
            select(DeadlineReminder).where(
                DeadlineReminder.deadline_id == d.id,
                DeadlineReminder.status == 'sent'
            )
        )
        reminders_sent = len(rem_result.scalars().all())
        
        response.append({
            "id": str(d.id),
            "title": d.title,
            "description": d.description,
            "deadline_date": d.deadline_date.isoformat(),
            "deadline_type": d.deadline_type.value,
            "status": d.status.value,
            "priority": "critical" if d.urgency_level >= 4 else "high" if d.urgency_level >= 3 else "medium" if d.urgency_level >= 2 else "low",
            "case_title": case.title if case else "Unknown",
            "case_number": case.case_number if case else "",
            "case_id": str(case.id) if case else None,
            "days_remaining": days_remaining,
            "reminders_sent": reminders_sent,
            "created_at": d.created_at.isoformat(),
        })
    
    return response


@router.post("/deadlines/{deadline_id}/complete")
async def complete_deadline(
    deadline_id: UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Mark a deadline as completed."""
    deadline = await db.get(Deadline, deadline_id)
    
    if not deadline or deadline.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Deadline not found")
    
    deadline.status = DeadlineStatus.COMPLETED
    deadline.completed_at = datetime.now(timezone.utc)
    await db.commit()
    
    return {"success": True, "status": "completed"}


@router.post("/deadlines", response_model=DeadlineResponse)
async def create_deadline(
    request: DeadlineCreate,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    background_tasks: BackgroundTasks
):
    """Create a new deadline."""
    try:
        deadline_type = DeadlineType(request.deadline_type)
    except ValueError:
        deadline_type = DeadlineType.CUSTOM
    
    tracker = await get_deadline_tracker(db)
    deadline = await tracker.create_deadline(
        case_id=request.case_id,
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        title=request.title,
        deadline_date=request.deadline_date,
        deadline_type=deadline_type,
        description=request.description or "",
        assigned_to_id=request.assigned_to_id,
        notify_client=request.notify_client,
        client_phone=request.client_phone,
        client_email=request.client_email,
    )
    
    # Audit log
    audit = AuditLogger(db)
    await audit.log(
        action=AuditAction.CREATE,
        user_id=current_user.id,
        user_email=current_user.email,
        organization_id=current_user.organization_id,
        resource_type="deadline",
        resource_id=str(deadline.id),
        details={"title": deadline.title, "deadline_date": deadline.deadline_date.isoformat()}
    )
    
    return DeadlineResponse(
        id=deadline.id,
        case_id=deadline.case_chat_id,
        title=deadline.title,
        description=deadline.description,
        deadline_type=deadline.deadline_type.value,
        deadline_date=deadline.deadline_date,
        status=deadline.status.value,
        urgency_level=deadline.urgency_level,
        assigned_to_id=deadline.assigned_to_id,
        is_auto_extracted=deadline.is_auto_extracted,
        extraction_confidence=deadline.extraction_confidence,
        created_at=deadline.created_at,
        completed_at=deadline.completed_at,
    )


@router.get("/deadlines/{deadline_id}")
async def get_deadline(
    deadline_id: UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Get deadline details."""
    deadline = await db.get(Deadline, deadline_id)
    
    if not deadline or deadline.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Deadline not found")
    
    from app.models.cases import CaseChat
    from app.caseguardian.models import DeadlineActivity
    
    case = await db.get(CaseChat, deadline.case_chat_id)
    
    # Get activities
    result = await db.execute(
        select(DeadlineActivity).where(
            DeadlineActivity.deadline_id == deadline_id
        ).order_by(DeadlineActivity.created_at.desc()).limit(10)
    )
    activities = result.scalars().all()
    
    # Get reminders
    result = await db.execute(
        select(DeadlineReminder).where(
            DeadlineReminder.deadline_id == deadline_id
        ).order_by(DeadlineReminder.scheduled_for)
    )
    reminders = result.scalars().all()
    
    return {
        "deadline": {
            "id": str(deadline.id),
            "title": deadline.title,
            "description": deadline.description,
            "deadline_type": deadline.deadline_type.value,
            "deadline_date": deadline.deadline_date.isoformat(),
            "status": deadline.status.value,
            "urgency_level": deadline.urgency_level,
            "is_auto_extracted": deadline.is_auto_extracted,
            "extraction_confidence": deadline.extraction_confidence,
            "source_context": deadline.source_context,
            "legal_basis": deadline.legal_basis,
            "completed_at": deadline.completed_at.isoformat() if deadline.completed_at else None,
            "original_date": deadline.original_date.isoformat() if deadline.original_date else None,
            "extension_count": deadline.extension_count,
        },
        "case": {
            "id": str(case.id) if case else None,
            "title": case.title if case else "Unknown",
            "case_number": case.case_number if case else None,
        },
        "activities": [
            {
                "type": a.activity_type,
                "description": a.description,
                "created_at": a.created_at.isoformat(),
            }
            for a in activities
        ],
        "reminders": [
            {
                "scheduled_for": r.scheduled_for.isoformat(),
                "days_before": r.days_before,
                "channel": r.channel.value,
                "status": r.status.value,
            }
            for r in reminders
        ]
    }


@router.patch("/deadlines/{deadline_id}/status")
async def update_deadline_status(
    deadline_id: UUID,
    new_status: str,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    notes: str = ""
):
    """Update deadline status."""
    try:
        status = DeadlineStatus(new_status)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid status")
    
    deadline = await db.get(Deadline, deadline_id)
    
    if not deadline or deadline.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Deadline not found")
    
    tracker = await get_deadline_tracker(db)
    updated = await tracker.update_deadline_status(
        deadline_id=deadline_id,
        new_status=status,
        user_id=current_user.id,
        notes=notes
    )
    
    return {"success": True, "status": updated.status.value}


@router.post("/deadlines/{deadline_id}/extend")
async def extend_deadline(
    deadline_id: UUID,
    request: DeadlineExtend,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Extend a deadline."""
    deadline = await db.get(Deadline, deadline_id)
    
    if not deadline or deadline.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Deadline not found")
    
    tracker = await get_deadline_tracker(db)
    updated = await tracker.extend_deadline(
        deadline_id=deadline_id,
        new_date=request.new_date,
        user_id=current_user.id,
        reason=request.reason
    )
    
    return {
        "success": True,
        "new_date": updated.deadline_date.isoformat(),
        "extension_count": updated.extension_count
    }


@router.delete("/deadlines/{deadline_id}")
async def delete_deadline(
    deadline_id: UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Delete/cancel a deadline."""
    deadline = await db.get(Deadline, deadline_id)
    
    if not deadline or deadline.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Deadline not found")
    
    deadline.status = DeadlineStatus.CANCELLED
    await db.commit()
    
    return {"success": True}


@router.patch("/deadlines/{deadline_id}")
async def update_deadline(
    deadline_id: UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    title: Optional[str] = None,
    description: Optional[str] = None,
    deadline_date: Optional[datetime] = None,
):
    """Update deadline details."""
    deadline = await db.get(Deadline, deadline_id)
    
    if not deadline or deadline.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Deadline not found")
    
    if title:
        deadline.title = title
    if description is not None:
        deadline.description = description
    if deadline_date:
        deadline.deadline_date = deadline_date
    
    deadline.updated_at = datetime.now(timezone.utc)
    await db.commit()
    
    return {"success": True, "updated": True}


# ==================== Reminder Management Endpoints ====================

class ReminderCreate(BaseModel):
    """Create reminder request."""
    scheduled_for: datetime
    channel: str = "sms"
    message: Optional[str] = None
    days_before: Optional[int] = None


class ReminderUpdate(BaseModel):
    """Update reminder request."""
    scheduled_for: Optional[datetime] = None
    message: Optional[str] = None


@router.get("/deadlines/{deadline_id}/reminders")
async def list_deadline_reminders(
    deadline_id: UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """List all reminders for a deadline."""
    deadline = await db.get(Deadline, deadline_id)
    
    if not deadline or deadline.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Deadline not found")
    
    result = await db.execute(
        select(DeadlineReminder).where(
            DeadlineReminder.deadline_id == deadline_id
        ).order_by(DeadlineReminder.scheduled_for)
    )
    reminders = result.scalars().all()
    
    return [
        {
            "id": str(r.id),
            "scheduled_for": r.scheduled_for.isoformat(),
            "days_before": r.days_before,
            "channel": r.channel.value,
            "status": r.status.value,
            "message": r.message_content,
            "sent_at": r.sent_at.isoformat() if r.sent_at else None,
        }
        for r in reminders
    ]


@router.post("/deadlines/{deadline_id}/reminders")
async def create_deadline_reminder(
    deadline_id: UUID,
    request: ReminderCreate,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Create a new reminder for a deadline."""
    deadline = await db.get(Deadline, deadline_id)
    
    if not deadline or deadline.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Deadline not found")
    
    # Determine channel enum
    try:
        channel = ReminderChannel(request.channel.lower())
    except ValueError:
        channel = ReminderChannel.SMS
    
    # Calculate days_before if not provided
    days_before = request.days_before
    if days_before is None:
        delta = deadline.deadline_date.replace(tzinfo=timezone.utc) - request.scheduled_for.replace(tzinfo=timezone.utc)
        days_before = max(0, delta.days)
    
    # Get recipient based on channel
    recipient = current_user.email
    if channel == ReminderChannel.SMS:
        # Get phone from notification preferences
        pref_result = await db.execute(
            select(NotificationPreference).where(
                NotificationPreference.user_id == current_user.id
            )
        )
        pref = pref_result.scalar_one_or_none()
        recipient = pref.phone_number if pref and pref.phone_number else "Not set"
    elif channel == ReminderChannel.TELEGRAM:
        pref_result = await db.execute(
            select(NotificationPreference).where(
                NotificationPreference.user_id == current_user.id
            )
        )
        pref = pref_result.scalar_one_or_none()
        recipient = pref.telegram_chat_id if pref and pref.telegram_chat_id else "Not set"
    
    reminder = DeadlineReminder(
        deadline_id=deadline_id,
        scheduled_for=request.scheduled_for,
        days_before=days_before,
        channel=channel,
        recipient=recipient,
        message_content=request.message,
        status=ReminderStatus.SCHEDULED,
    )
    
    db.add(reminder)
    await db.commit()
    await db.refresh(reminder)
    
    return {
        "success": True,
        "reminder": {
            "id": str(reminder.id),
            "scheduled_for": reminder.scheduled_for.isoformat(),
            "days_before": reminder.days_before,
            "channel": reminder.channel.value,
            "status": reminder.status.value,
        }
    }


@router.patch("/deadlines/{deadline_id}/reminders/{reminder_id}")
async def update_deadline_reminder(
    deadline_id: UUID,
    reminder_id: UUID,
    request: ReminderUpdate,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Update a reminder's schedule or message."""
    deadline = await db.get(Deadline, deadline_id)
    
    if not deadline or deadline.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Deadline not found")
    
    reminder = await db.get(DeadlineReminder, reminder_id)
    
    if not reminder or reminder.deadline_id != deadline_id:
        raise HTTPException(status_code=404, detail="Reminder not found")
    
    if reminder.status != ReminderStatus.SCHEDULED:
        raise HTTPException(status_code=400, detail="Can only update scheduled reminders")
    
    if request.scheduled_for:
        reminder.scheduled_for = request.scheduled_for
        # Recalculate days_before
        delta = deadline.deadline_date.replace(tzinfo=timezone.utc) - request.scheduled_for.replace(tzinfo=timezone.utc)
        reminder.days_before = max(0, delta.days)
    
    if request.message is not None:
        reminder.message_content = request.message
    
    await db.commit()
    
    return {
        "success": True,
        "reminder": {
            "id": str(reminder.id),
            "scheduled_for": reminder.scheduled_for.isoformat(),
            "days_before": reminder.days_before,
            "status": reminder.status.value,
        }
    }


@router.delete("/deadlines/{deadline_id}/reminders/{reminder_id}")
async def delete_deadline_reminder(
    deadline_id: UUID,
    reminder_id: UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Delete a scheduled reminder."""
    deadline = await db.get(Deadline, deadline_id)
    
    if not deadline or deadline.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Deadline not found")
    
    reminder = await db.get(DeadlineReminder, reminder_id)
    
    if not reminder or reminder.deadline_id != deadline_id:
        raise HTTPException(status_code=404, detail="Reminder not found")
    
    await db.delete(reminder)
    await db.commit()
    
    return {"success": True}


# ==================== Document Parsing Endpoints ====================

@router.post("/parse-document")
async def parse_document_for_dates(
    request: DocumentParseRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """
    Parse document text to extract dates and deadlines.
    
    This endpoint uses AI to extract legal dates from documents.
    """
    # Parse the document
    result = legal_parser.parse_document(
        text=request.document_text,
        order_date=request.order_date
    )
    
    # Return parsed results
    return {
        "order_date": result.order_date.isoformat() if result.order_date else None,
        "court_type": result.court_type.value if result.court_type else None,
        "case_number": result.case_number,
        "parties": result.parties,
        "confidence_score": result.confidence_score,
        "dates_found": [
            {
                "date": d.date.isoformat(),
                "date_type": d.date_type.value,
                "confidence": d.confidence,
                "context": d.context[:200] if d.context else "",
                "source_phrase": d.source_phrase,
                "is_calculated": d.is_calculated,
                "legal_basis": d.legal_basis,
                "urgency_level": d.urgency_level,
            }
            for d in result.dates_found
        ],
        "parsing_errors": result.parsing_errors,
    }


@router.post("/extract-and-create")
async def extract_and_create_deadlines(
    request: DocumentParseRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """
    Parse document and automatically create deadlines.
    """
    tracker = await get_deadline_tracker(db)
    
    deadlines = await tracker.extract_deadlines_from_document(
        document_id=request.document_id or current_user.id,  # Use user ID as fallback
        document_text=request.document_text,
        case_id=request.case_id,
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        order_date=request.order_date
    )
    
    return {
        "created_count": len(deadlines),
        "deadlines": [
            {
                "id": str(d.id),
                "title": d.title,
                "deadline_date": d.deadline_date.isoformat(),
                "deadline_type": d.deadline_type.value,
                "confidence": d.extraction_confidence,
            }
            for d in deadlines
        ]
    }


# ==================== Integration Endpoints ====================

@router.get("/integrations/google/auth")
async def get_google_auth_url(
    current_user: Annotated[User, Depends(get_current_active_user)]
):
    """Get Google OAuth authorization URL."""
    from app.caseguardian.google_integration import google_oauth_service
    
    state = str(current_user.id)  # Use user ID as state
    auth_url, state = google_oauth_service.get_authorization_url(state)
    
    return {"auth_url": auth_url, "state": state}


@router.get("/integrations/google/callback")
async def google_oauth_callback(
    code: str,
    state: str,
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Handle Google OAuth callback."""
    from app.caseguardian.google_integration import google_oauth_service
    
    try:
        # Exchange code for tokens
        tokens = await google_oauth_service.exchange_code(code)
        
        # Get user ID from state
        user_id = UUID(state)
        
        # Store tokens
        result = await db.execute(
            select(CalendarIntegration).where(
                CalendarIntegration.user_id == user_id,
                CalendarIntegration.provider == 'google'
            )
        )
        integration = result.scalar_one_or_none()
        
        encrypted_access = google_oauth_service.encrypt_token(tokens.access_token)
        encrypted_refresh = google_oauth_service.encrypt_token(tokens.refresh_token) if tokens.refresh_token else None
        
        if integration:
            integration.access_token = encrypted_access
            integration.refresh_token = encrypted_refresh
            integration.token_expires_at = tokens.token_expiry
            integration.is_active = True
        else:
            integration = CalendarIntegration(
                user_id=user_id,
                provider='google',
                access_token=encrypted_access,
                refresh_token=encrypted_refresh,
                token_expires_at=tokens.token_expiry,
                is_active=True
            )
            db.add(integration)
        
        await db.commit()
        
        # Redirect to dashboard
        return RedirectResponse(url="/dashboard/settings?google=connected")
        
    except Exception as e:
        return RedirectResponse(url=f"/dashboard/settings?error={str(e)}")


@router.post("/integrations/telegram/link")
async def link_telegram_account(
    request: TelegramLinkRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Link Telegram account using verification code."""
    # Find session with matching code
    result = await db.execute(
        select(TelegramSession).where(
            TelegramSession.verification_code == request.verification_code.upper(),
            TelegramSession.verification_expires > datetime.now(timezone.utc)
        )
    )
    session = result.scalar_one_or_none()
    
    if not session:
        raise HTTPException(status_code=400, detail="Invalid or expired verification code")
    
    # Link account
    session.user_id = current_user.id
    session.organization_id = current_user.organization_id
    session.is_verified = True
    session.verification_code = None
    
    # Update notification preferences
    result = await db.execute(
        select(NotificationPreference).where(
            NotificationPreference.user_id == current_user.id
        )
    )
    prefs = result.scalar_one_or_none()
    
    if prefs:
        prefs.telegram_enabled = True
        prefs.telegram_chat_id = session.telegram_chat_id
    else:
        prefs = NotificationPreference(
            user_id=current_user.id,
            telegram_enabled=True,
            telegram_chat_id=session.telegram_chat_id
        )
        db.add(prefs)
    
    await db.commit()
    
    # Send confirmation via Telegram
    from app.caseguardian.telegram_bot import send_telegram_notification
    await send_telegram_notification(
        session.telegram_chat_id,
        "✅ Your Telegram account has been linked to LawGent!\n\n"
        "You will now receive deadline reminders here."
    )
    
    return {"success": True, "telegram_username": session.telegram_username}


@router.get("/integrations/status")
async def get_integration_status(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Get status of all integrations."""
    # Google Calendar
    result = await db.execute(
        select(CalendarIntegration).where(
            CalendarIntegration.user_id == current_user.id,
            CalendarIntegration.provider == 'google'
        )
    )
    google_cal = result.scalar_one_or_none()
    
    # Telegram
    result = await db.execute(
        select(TelegramSession).where(
            TelegramSession.user_id == current_user.id,
            TelegramSession.is_verified == True
        )
    )
    telegram = result.scalar_one_or_none()
    
    return {
        "google_calendar": {
            "connected": google_cal is not None and google_cal.is_active,
            "last_sync": google_cal.last_sync.isoformat() if google_cal and google_cal.last_sync else None,
        },
        "telegram": {
            "connected": telegram is not None,
            "username": telegram.telegram_username if telegram else None,
        }
    }


# ==================== Quick Status Endpoints for Frontend ====================

@router.get("/telegram/status")
async def get_telegram_status(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Get Telegram connection status."""
    result = await db.execute(
        select(TelegramSession).where(
            TelegramSession.user_id == current_user.id,
            TelegramSession.is_verified == True
        )
    )
    session = result.scalar_one_or_none()
    
    return {
        "linked": session is not None,
        "chat_id": session.telegram_chat_id if session else None,
        "username": session.telegram_username if session else None,
    }


@router.post("/telegram/link")
async def generate_telegram_link_code(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Generate a code for linking Telegram account.
    
    Creates a pending TelegramSession with a verification code that the user 
    should send to the Telegram bot. When the bot receives the code, it will
    complete the linking process.
    """
    import secrets
    
    # Generate 6-character code
    code = secrets.token_hex(3).upper()
    expiry = datetime.now(timezone.utc) + timedelta(minutes=10)
    
    # Check if user already has a pending session
    result = await db.execute(
        select(TelegramSession).where(
            TelegramSession.user_id == current_user.id,
            TelegramSession.is_verified == False
        )
    )
    existing = result.scalar_one_or_none()
    
    if existing:
        # Update existing pending session with new code
        existing.verification_code = code
        existing.verification_expires = expiry
    else:
        # Create a placeholder session that will be completed by the bot
        # The bot will update telegram_user_id and telegram_chat_id when user sends the code
        session = TelegramSession(
            telegram_user_id=f"pending_{current_user.id}",  # Placeholder
            telegram_chat_id=f"pending_{current_user.id}",  # Placeholder
            user_id=current_user.id,
            organization_id=current_user.organization_id,
            is_verified=False,
            verification_code=code,
            verification_expires=expiry,
        )
        db.add(session)
    
    await db.commit()
    
    return {
        "link_code": code,
        "expires_in": 600,  # 10 minutes
        "instructions": f"Send /link {code} to @LawGentBot on Telegram",
        "bot_username": "LawGentBot",
    }


@router.get("/google/status")
async def get_google_status(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Get Google Calendar/Gmail connection status."""
    result = await db.execute(
        select(CalendarIntegration).where(
            CalendarIntegration.user_id == current_user.id,
            CalendarIntegration.provider == 'google'
        )
    )
    integration = result.scalar_one_or_none()
    
    return {
        "connected": integration is not None and integration.is_active,
        "email": None,  # Would be stored in integration
        "calendar_enabled": integration.calendar_sync_enabled if integration else False,
    }


@router.get("/google/auth-url")
async def get_google_auth_url(
    current_user: Annotated[User, Depends(get_current_active_user)]
):
    """Get Google OAuth authorization URL."""
    from app.caseguardian.google_integration import GoogleOAuthService
    
    oauth_service = GoogleOAuthService()
    auth_url, state = oauth_service.get_authorization_url(state=str(current_user.id))
    
    return {"auth_url": auth_url, "state": state}


# ==================== Notification Preferences ====================

@router.get("/notification-preferences")
async def get_notification_preferences_v2(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Get user's notification preferences (frontend endpoint)."""
    result = await db.execute(
        select(NotificationPreference).where(
            NotificationPreference.user_id == current_user.id
        )
    )
    prefs = result.scalar_one_or_none()
    
    if not prefs:
        return {
            "telegram_enabled": False,
            "email_enabled": True,
            "sms_enabled": False,
            "in_app_enabled": True,
            "reminder_days": [7, 3, 1, 0],
            "quiet_hours_start": "22:00",
            "quiet_hours_end": "07:00",
            "daily_digest": True,
            "digest_time": "08:00",
            "critical_always": True,
        }
    
    return {
        "telegram_enabled": prefs.telegram_enabled,
        "email_enabled": prefs.email_enabled,
        "sms_enabled": prefs.sms_enabled,
        "in_app_enabled": prefs.push_enabled,
        "reminder_days": prefs.reminder_days or [7, 3, 1, 0],
        "quiet_hours_start": prefs.quiet_hours_start or "22:00",
        "quiet_hours_end": prefs.quiet_hours_end or "07:00",
        "daily_digest": prefs.daily_digest_enabled,
        "digest_time": f"{prefs.daily_digest_time:02d}:00" if prefs.daily_digest_time else "08:00",
        "critical_always": True,
    }


@router.put("/notification-preferences")
async def update_notification_preferences_v2(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    telegram_enabled: bool = True,
    email_enabled: bool = True,
    sms_enabled: bool = False,
    in_app_enabled: bool = True,
    reminder_days: List[int] = [7, 3, 1, 0],
    quiet_hours_start: str = "22:00",
    quiet_hours_end: str = "07:00",
    daily_digest: bool = True,
    digest_time: str = "08:00",
    critical_always: bool = True,
):
    """Update user's notification preferences (frontend endpoint)."""
    result = await db.execute(
        select(NotificationPreference).where(
            NotificationPreference.user_id == current_user.id
        )
    )
    prefs = result.scalar_one_or_none()
    
    if not prefs:
        prefs = NotificationPreference(user_id=current_user.id)
        db.add(prefs)
    
    prefs.telegram_enabled = telegram_enabled
    prefs.email_enabled = email_enabled
    prefs.sms_enabled = sms_enabled
    prefs.push_enabled = in_app_enabled
    prefs.reminder_days = reminder_days
    prefs.quiet_hours_start = quiet_hours_start
    prefs.quiet_hours_end = quiet_hours_end
    prefs.daily_digest_enabled = daily_digest
    
    # Parse digest time
    try:
        hour = int(digest_time.split(":")[0])
        prefs.daily_digest_time = hour
    except:
        prefs.daily_digest_time = 8
    
    await db.commit()
    
    return {"success": True}


@router.get("/preferences")
async def get_notification_preferences(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Get user's notification preferences."""
    result = await db.execute(
        select(NotificationPreference).where(
            NotificationPreference.user_id == current_user.id
        )
    )
    prefs = result.scalar_one_or_none()
    
    if not prefs:
        # Return defaults
        return {
            "email_enabled": True,
            "telegram_enabled": False,
            "sms_enabled": False,
            "push_enabled": True,
            "telegram_chat_id": None,
            "phone_number": None,
            "reminder_days": [7, 3, 1, 0],
            "daily_digest_enabled": True,
            "daily_digest_time": 9,
        }
    
    return {
        "email_enabled": prefs.email_enabled,
        "telegram_enabled": prefs.telegram_enabled,
        "sms_enabled": prefs.sms_enabled,
        "push_enabled": prefs.push_enabled,
        "telegram_chat_id": prefs.telegram_chat_id,
        "phone_number": prefs.phone_number,
        "reminder_days": prefs.reminder_days,
        "daily_digest_enabled": prefs.daily_digest_enabled,
        "daily_digest_time": prefs.daily_digest_time,
    }


@router.patch("/preferences")
async def update_notification_preferences(
    request: NotificationPreferenceUpdate,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Update notification preferences."""
    result = await db.execute(
        select(NotificationPreference).where(
            NotificationPreference.user_id == current_user.id
        )
    )
    prefs = result.scalar_one_or_none()
    
    if not prefs:
        prefs = NotificationPreference(user_id=current_user.id)
        db.add(prefs)
    
    # Update fields
    for field, value in request.dict(exclude_unset=True).items():
        if value is not None:
            setattr(prefs, field, value)
    
    await db.commit()
    
    return {"success": True}


# ==================== Case Timeline ====================

@router.get("/cases/{case_id}/timeline")
async def get_case_timeline(
    case_id: UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Get timeline of deadlines and activities for a case."""
    from app.models.cases import CaseChat
    
    # Verify case access
    case = await db.get(CaseChat, case_id)
    if not case or case.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Case not found")
    
    tracker = await get_deadline_tracker(db)
    timeline = await tracker.get_case_timeline(case_id)
    
    return {
        "case": {
            "id": str(case.id),
            "title": case.title,
            "case_number": case.case_number,
            "next_hearing_date": case.next_hearing_date.isoformat() if case.next_hearing_date else None,
        },
        "timeline": timeline
    }
