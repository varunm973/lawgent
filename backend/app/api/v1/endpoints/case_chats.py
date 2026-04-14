"""
Case Chat API Endpoints
=======================

Case-centric chat system where each chat = one case.
Lawyers upload documents and get AI-powered legal strategies.
"""

import uuid
from datetime import datetime, timezone
from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form, BackgroundTasks
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.v1.endpoints.auth import get_current_active_user
from app.core.audit import AuditAction, AuditLogger
from app.core.database import get_db
from app.models.users import User
from app.models.cases import (
    CaseChat, ChatMessage, CaseDocument, CaseActivity,
    ChatStatus, MessageRole, MessageType, ProcessingStatus, UploadSource
)
from app.ai.case_agent import case_agent, CaseContext, StrategyResponse

router = APIRouter(prefix="/case-chats", tags=["Case Chats"])


# ==================== Request/Response Models ====================
class CreateCaseChatRequest(BaseModel):
    """Request to create a new case chat."""
    title: str = Field(..., min_length=3, max_length=500)
    case_number: Optional[str] = Field(None, max_length=100)
    court_case_number: Optional[str] = Field(None, max_length=100)
    case_type: Optional[str] = Field(None, max_length=50)
    court_type: Optional[str] = Field(None, max_length=50)
    court_name: Optional[str] = Field(None, max_length=255)
    client_name: Optional[str] = Field(None, max_length=255)
    opposite_party: Optional[str] = Field(None, max_length=500)
    filing_date: Optional[datetime] = None
    next_hearing_date: Optional[datetime] = None
    tags: Optional[List[str]] = None


class UpdateCaseChatRequest(BaseModel):
    """Request to update case chat."""
    title: Optional[str] = Field(None, max_length=500)
    case_number: Optional[str] = Field(None, max_length=100)
    court_case_number: Optional[str] = Field(None, max_length=100)
    case_type: Optional[str] = Field(None, max_length=50)
    court_type: Optional[str] = Field(None, max_length=50)
    court_name: Optional[str] = Field(None, max_length=255)
    client_name: Optional[str] = Field(None, max_length=255)
    opposite_party: Optional[str] = Field(None, max_length=500)
    status: Optional[str] = None
    filing_date: Optional[datetime] = None
    next_hearing_date: Optional[datetime] = None
    tags: Optional[List[str]] = None


class SendMessageRequest(BaseModel):
    """Request to send a message in chat."""
    content: str = Field(..., min_length=1, max_length=10000)
    message_type: Optional[str] = "text"


class CaseChatResponse(BaseModel):
    """Case chat response model."""
    id: str
    title: str
    case_number: Optional[str]
    court_case_number: Optional[str]
    case_type: Optional[str]
    court_type: Optional[str]
    court_name: Optional[str]
    client_name: Optional[str]
    opposite_party: Optional[str]
    status: str
    documents_count: int
    messages_count: int
    ai_case_summary: Optional[str]
    ai_strength_score: Optional[float]
    filing_date: Optional[datetime]
    next_hearing_date: Optional[datetime]
    tags: Optional[List[str]]
    created_at: datetime
    updated_at: datetime
    last_message_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class ChatMessageResponse(BaseModel):
    """Chat message response model."""
    id: str
    role: str
    message_type: str
    content: str
    citations: Optional[dict]
    confidence: Optional[float]
    sources_used: Optional[List[str]]
    tokens_used: Optional[int]
    processing_time_ms: Optional[int]
    model_used: Optional[str]
    user_id: Optional[str]
    created_at: datetime
    
    class Config:
        from_attributes = True


class CaseDocumentResponse(BaseModel):
    """Case document response model."""
    id: str
    file_name: str
    file_size: int
    mime_type: str
    document_type: Optional[str]
    document_date: Optional[datetime]
    uploaded_via: str
    processing_status: str
    ai_summary: Optional[str]
    ai_document_type: Optional[str]
    ai_relevance_score: Optional[float]
    created_at: datetime
    
    class Config:
        from_attributes = True


class StrategyRequest(BaseModel):
    """Request for AI strategy generation."""
    include_all_documents: bool = True
    focus_areas: Optional[List[str]] = None


class CriticalSituationRequest(BaseModel):
    """Request for critical situation handling."""
    situation: str = Field(..., min_length=10, max_length=5000)


# ==================== Helper Functions ====================
async def get_case_chat_or_404(
    chat_id: str,
    db: AsyncSession,
    user: User
) -> CaseChat:
    """Get case chat with access control."""
    result = await db.execute(
        select(CaseChat).where(
            and_(
                CaseChat.id == uuid.UUID(chat_id),
                CaseChat.organization_id == user.organization_id
            )
        )
    )
    chat = result.scalar_one_or_none()
    
    if not chat:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Case chat not found"
        )
    
    # Check access - creator or team member
    if chat.created_by_id != user.id:
        if chat.team_member_ids and user.id not in chat.team_member_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have access to this case"
            )
    
    return chat


async def get_case_context(chat: CaseChat, db: AsyncSession) -> CaseContext:
    """Build case context from chat and documents."""
    # Get all documents for this chat
    result = await db.execute(
        select(CaseDocument).where(
            CaseDocument.chat_id == chat.id
        ).order_by(CaseDocument.created_at)
    )
    documents = result.scalars().all()
    
    # Build document list
    doc_list = []
    for doc in documents:
        doc_list.append({
            "id": str(doc.id),
            "file_name": doc.file_name,
            "document_type": doc.document_type or doc.ai_document_type,
            "document_date": str(doc.document_date) if doc.document_date else None,
            "ai_summary": doc.ai_summary,
            "ai_key_points": doc.ai_key_points,
            "ocr_text": doc.ocr_text[:5000] if doc.ocr_text else None,
        })
    
    # Build key issues from AI analysis
    key_issues = []
    if chat.ai_key_issues:
        key_issues = chat.ai_key_issues.get("issues", [])
    
    return CaseContext(
        case_id=str(chat.id),
        case_type=chat.case_type,
        client_name=chat.client_name,
        opposite_party=chat.opposite_party,
        court_name=chat.court_name,
        status=chat.status.value if chat.status else "active",
        documents=doc_list,
        key_issues=key_issues,
        document_summaries=chat.ai_case_summary or ""
    )


async def log_activity(
    db: AsyncSession,
    chat_id: uuid.UUID,
    activity_type: str,
    description: str,
    user: User,
    metadata: Optional[dict] = None
):
    """Log activity to case."""
    activity = CaseActivity(
        chat_id=chat_id,
        activity_type=activity_type,
        description=description,
        user_id=user.id,
        actor_name=user.full_name,
        metadata=metadata or {}
    )
    db.add(activity)
    await db.flush()


# ==================== Endpoints ====================

@router.post("", response_model=CaseChatResponse, status_code=status.HTTP_201_CREATED)
async def create_case_chat(
    request: CreateCaseChatRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """
    Create a new case chat.
    
    Each chat represents one legal case. All documents and conversations
    will be scoped to this case.
    """
    # Generate case number if not provided
    case_number = request.case_number
    if not case_number:
        # Generate: ORG-YEAR-SEQUENCE
        count_result = await db.execute(
            select(func.count(CaseChat.id)).where(
                CaseChat.organization_id == current_user.organization_id
            )
        )
        count = count_result.scalar() + 1
        case_number = f"CASE-{datetime.now().year}-{count:04d}"
    
    chat = CaseChat(
        organization_id=current_user.organization_id,
        title=request.title,
        case_number=case_number,
        court_case_number=request.court_case_number,
        case_type=request.case_type,
        court_type=request.court_type,
        court_name=request.court_name,
        client_name=request.client_name,
        opposite_party=request.opposite_party,
        filing_date=request.filing_date,
        next_hearing_date=request.next_hearing_date,
        tags=request.tags,
        status=ChatStatus.ACTIVE,
        created_by_id=current_user.id,
        team_member_ids=[current_user.id]
    )
    
    db.add(chat)
    await db.flush()
    
    # Log activity
    await log_activity(
        db, chat.id, "case_created",
        f"Case '{request.title}' created",
        current_user
    )
    
    # Audit log
    audit = AuditLogger(db)
    await audit.log(
        action=AuditAction.DOCUMENT_CREATED,
        user_id=current_user.id,
        user_email=current_user.email,
        organization_id=current_user.organization_id,
        details={"case_chat_id": str(chat.id), "title": request.title}
    )
    
    await db.commit()
    await db.refresh(chat)
    
    return CaseChatResponse(
        id=str(chat.id),
        title=chat.title,
        case_number=chat.case_number,
        court_case_number=chat.court_case_number,
        case_type=chat.case_type,
        court_type=chat.court_type,
        court_name=chat.court_name,
        client_name=chat.client_name,
        opposite_party=chat.opposite_party,
        status=chat.status.value,
        documents_count=chat.documents_count,
        messages_count=chat.messages_count,
        ai_case_summary=chat.ai_case_summary,
        ai_strength_score=chat.ai_strength_score,
        filing_date=chat.filing_date,
        next_hearing_date=chat.next_hearing_date,
        tags=chat.tags,
        created_at=chat.created_at,
        updated_at=chat.updated_at,
        last_message_at=chat.last_message_at
    )


@router.get("", response_model=List[CaseChatResponse])
async def list_case_chats(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    status: Optional[str] = None,
    case_type: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 50,
    offset: int = 0
):
    """List all case chats accessible to the user."""
    query = select(CaseChat).where(
        and_(
            CaseChat.organization_id == current_user.organization_id,
            or_(
                CaseChat.created_by_id == current_user.id,
                CaseChat.team_member_ids.contains([current_user.id])
            )
        )
    )
    
    if status:
        query = query.where(CaseChat.status == ChatStatus(status))
    
    if case_type:
        query = query.where(CaseChat.case_type == case_type)
    
    if search:
        search_filter = or_(
            CaseChat.title.ilike(f"%{search}%"),
            CaseChat.case_number.ilike(f"%{search}%"),
            CaseChat.client_name.ilike(f"%{search}%")
        )
        query = query.where(search_filter)
    
    query = query.order_by(CaseChat.updated_at.desc()).offset(offset).limit(limit)
    
    result = await db.execute(query)
    chats = result.scalars().all()
    
    return [
        CaseChatResponse(
            id=str(chat.id),
            title=chat.title,
            case_number=chat.case_number,
            court_case_number=chat.court_case_number,
            case_type=chat.case_type,
            court_type=chat.court_type,
            court_name=chat.court_name,
            client_name=chat.client_name,
            opposite_party=chat.opposite_party,
            status=chat.status.value,
            documents_count=chat.documents_count,
            messages_count=chat.messages_count,
            ai_case_summary=chat.ai_case_summary,
            ai_strength_score=chat.ai_strength_score,
            filing_date=chat.filing_date,
            next_hearing_date=chat.next_hearing_date,
            tags=chat.tags,
            created_at=chat.created_at,
            updated_at=chat.updated_at,
            last_message_at=chat.last_message_at
        )
        for chat in chats
    ]


@router.get("/{chat_id}", response_model=CaseChatResponse)
async def get_case_chat(
    chat_id: str,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Get a specific case chat."""
    chat = await get_case_chat_or_404(chat_id, db, current_user)
    
    return CaseChatResponse(
        id=str(chat.id),
        title=chat.title,
        case_number=chat.case_number,
        court_case_number=chat.court_case_number,
        case_type=chat.case_type,
        court_type=chat.court_type,
        court_name=chat.court_name,
        client_name=chat.client_name,
        opposite_party=chat.opposite_party,
        status=chat.status.value,
        documents_count=chat.documents_count,
        messages_count=chat.messages_count,
        ai_case_summary=chat.ai_case_summary,
        ai_strength_score=chat.ai_strength_score,
        filing_date=chat.filing_date,
        next_hearing_date=chat.next_hearing_date,
        tags=chat.tags,
        created_at=chat.created_at,
        updated_at=chat.updated_at,
        last_message_at=chat.last_message_at
    )


@router.patch("/{chat_id}", response_model=CaseChatResponse)
async def update_case_chat(
    chat_id: str,
    request: UpdateCaseChatRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Update case chat details."""
    chat = await get_case_chat_or_404(chat_id, db, current_user)
    
    update_data = request.model_dump(exclude_unset=True)
    
    for field, value in update_data.items():
        if field == "status" and value:
            setattr(chat, field, ChatStatus(value))
        else:
            setattr(chat, field, value)
    
    chat.updated_at = datetime.now(timezone.utc)
    
    await log_activity(
        db, chat.id, "case_updated",
        f"Case details updated",
        current_user,
        {"fields_updated": list(update_data.keys())}
    )
    
    await db.commit()
    await db.refresh(chat)
    
    return CaseChatResponse(
        id=str(chat.id),
        title=chat.title,
        case_number=chat.case_number,
        court_case_number=chat.court_case_number,
        case_type=chat.case_type,
        court_type=chat.court_type,
        court_name=chat.court_name,
        client_name=chat.client_name,
        opposite_party=chat.opposite_party,
        status=chat.status.value,
        documents_count=chat.documents_count,
        messages_count=chat.messages_count,
        ai_case_summary=chat.ai_case_summary,
        ai_strength_score=chat.ai_strength_score,
        filing_date=chat.filing_date,
        next_hearing_date=chat.next_hearing_date,
        tags=chat.tags,
        created_at=chat.created_at,
        updated_at=chat.updated_at,
        last_message_at=chat.last_message_at
    )


# ==================== Messages ====================

@router.get("/{chat_id}/messages", response_model=List[ChatMessageResponse])
async def get_chat_messages(
    chat_id: str,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: int = 100,
    offset: int = 0
):
    """Get messages for a case chat."""
    chat = await get_case_chat_or_404(chat_id, db, current_user)
    
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.chat_id == chat.id)
        .order_by(ChatMessage.created_at)
        .offset(offset)
        .limit(limit)
    )
    messages = result.scalars().all()
    
    return [
        ChatMessageResponse(
            id=str(msg.id),
            role=msg.role.value,
            message_type=msg.message_type.value,
            content=msg.content,
            citations=msg.citations,
            confidence=msg.confidence,
            sources_used=msg.sources_used,
            tokens_used=msg.tokens_used,
            processing_time_ms=msg.processing_time_ms,
            model_used=msg.model_used,
            user_id=str(msg.user_id) if msg.user_id else None,
            created_at=msg.created_at
        )
        for msg in messages
    ]


@router.post("/{chat_id}/messages", response_model=ChatMessageResponse)
async def send_message(
    chat_id: str,
    request: SendMessageRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    background_tasks: BackgroundTasks
):
    """
    Send a message in case chat and get AI response.
    
    The AI will analyze the question in context of all case documents
    and provide relevant legal advice.
    """
    chat = await get_case_chat_or_404(chat_id, db, current_user)
    
    # Save user message
    user_message = ChatMessage(
        chat_id=chat.id,
        role=MessageRole.USER,
        message_type=MessageType(request.message_type) if request.message_type else MessageType.TEXT,
        content=request.content,
        user_id=current_user.id
    )
    db.add(user_message)
    await db.flush()
    
    # Get case context
    case_context = await get_case_context(chat, db)
    
    # Get conversation history
    history_result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.chat_id == chat.id)
        .order_by(ChatMessage.created_at.desc())
        .limit(10)
    )
    history_messages = history_result.scalars().all()
    conversation_history = [
        {"role": msg.role.value, "content": msg.content}
        for msg in reversed(history_messages)
    ]
    
    # Generate AI response
    try:
        response = await case_agent.chat(
            question=request.content,
            case_context=case_context,
            conversation_history=conversation_history
        )
        
        # Save AI response
        ai_message = ChatMessage(
            chat_id=chat.id,
            role=MessageRole.ASSISTANT,
            message_type=MessageType.TEXT,
            content=response.content,
            citations={"citations": response.citations} if response.citations else None,
            confidence=response.confidence,
            sources_used=[str(doc.get("id")) for doc in case_context.documents[:5]],
            tokens_used=response.tokens_used,
            processing_time_ms=response.processing_time_ms,
            model_used=response.model_used
        )
        db.add(ai_message)
        
        # Update chat
        chat.messages_count += 2
        chat.last_message_at = datetime.now(timezone.utc)
        chat.updated_at = datetime.now(timezone.utc)
        
        await db.commit()
        await db.refresh(ai_message)
        
        return ChatMessageResponse(
            id=str(ai_message.id),
            role=ai_message.role.value,
            message_type=ai_message.message_type.value,
            content=ai_message.content,
            citations=ai_message.citations,
            confidence=ai_message.confidence,
            sources_used=ai_message.sources_used,
            tokens_used=ai_message.tokens_used,
            processing_time_ms=ai_message.processing_time_ms,
            model_used=ai_message.model_used,
            user_id=None,
            created_at=ai_message.created_at
        )
        
    except Exception as e:
        # Save error message
        error_message = ChatMessage(
            chat_id=chat.id,
            role=MessageRole.ASSISTANT,
            message_type=MessageType.ERROR,
            content=f"I apologize, but I encountered an error processing your request. Please try again.",
            error_message=str(e)
        )
        db.add(error_message)
        chat.messages_count += 2
        await db.commit()
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"AI processing error: {str(e)}"
        )


# ==================== Documents ====================

@router.get("/{chat_id}/documents", response_model=List[CaseDocumentResponse])
async def get_case_documents(
    chat_id: str,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Get all documents uploaded to this case chat."""
    chat = await get_case_chat_or_404(chat_id, db, current_user)
    
    result = await db.execute(
        select(CaseDocument)
        .where(CaseDocument.chat_id == chat.id)
        .order_by(CaseDocument.created_at.desc())
    )
    documents = result.scalars().all()
    
    return [
        CaseDocumentResponse(
            id=str(doc.id),
            file_name=doc.file_name,
            file_size=doc.file_size,
            mime_type=doc.mime_type,
            document_type=doc.document_type,
            document_date=doc.document_date,
            uploaded_via=doc.uploaded_via.value,
            processing_status=doc.processing_status.value,
            ai_summary=doc.ai_summary,
            ai_document_type=doc.ai_document_type,
            ai_relevance_score=doc.ai_relevance_score,
            created_at=doc.created_at
        )
        for doc in documents
    ]


@router.post("/{chat_id}/documents")
async def upload_document(
    chat_id: str,
    file: UploadFile = File(...),
    document_type: Optional[str] = Form(None),
    document_date: Optional[str] = Form(None),
    current_user: Annotated[User, Depends(get_current_active_user)] = None,
    db: Annotated[AsyncSession, Depends(get_db)] = None,
    background_tasks: BackgroundTasks = None
):
    """
    Upload a document to the case chat.
    
    Supported formats: PDF, DOCX, DOC, TXT, images (JPEG, PNG, TIFF)
    
    The document will be processed in background:
    1. OCR for scanned documents
    2. Text extraction
    3. AI analysis and summarization
    4. Entity extraction
    5. Vector embedding for search
    """
    chat = await get_case_chat_or_404(chat_id, db, current_user)
    
    # Validate file
    allowed_types = [
        "application/pdf",
        "application/msword",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain",
        "image/jpeg",
        "image/png",
        "image/tiff"
    ]
    
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File type {file.content_type} not supported"
        )
    
    # Read file
    content = await file.read()
    file_size = len(content)
    
    # Generate storage path
    file_ext = file.filename.split(".")[-1] if "." in file.filename else "bin"
    storage_path = f"cases/{chat.id}/documents/{uuid.uuid4()}.{file_ext}"
    
    # Save to storage (simplified - in production use proper storage service)
    import os
    upload_dir = f"uploads/cases/{chat.id}/documents"
    os.makedirs(upload_dir, exist_ok=True)
    file_path = f"{upload_dir}/{uuid.uuid4()}.{file_ext}"
    
    with open(file_path, "wb") as f:
        f.write(content)
    
    # Parse document date if provided
    parsed_date = None
    if document_date:
        try:
            parsed_date = datetime.fromisoformat(document_date)
        except:
            pass
    
    # Create document record
    case_doc = CaseDocument(
        chat_id=chat.id,
        file_name=file.filename,
        file_size=file_size,
        mime_type=file.content_type,
        file_path=file_path,
        document_type=document_type,
        document_date=parsed_date,
        uploaded_via=UploadSource.CHAT,
        uploaded_by_id=current_user.id,
        processing_status=ProcessingStatus.PENDING
    )
    db.add(case_doc)
    
    # Update chat
    chat.documents_count += 1
    chat.updated_at = datetime.now(timezone.utc)
    
    # Log activity
    await log_activity(
        db, chat.id, "document_uploaded",
        f"Document '{file.filename}' uploaded",
        current_user,
        {"file_name": file.filename, "file_size": file_size}
    )
    
    await db.commit()
    await db.refresh(case_doc)
    
    # Queue background processing
    background_tasks.add_task(process_document, str(case_doc.id))
    
    return CaseDocumentResponse(
        id=str(case_doc.id),
        file_name=case_doc.file_name,
        file_size=case_doc.file_size,
        mime_type=case_doc.mime_type,
        document_type=case_doc.document_type,
        document_date=case_doc.document_date,
        uploaded_via=case_doc.uploaded_via.value,
        processing_status=case_doc.processing_status.value,
        ai_summary=case_doc.ai_summary,
        ai_document_type=case_doc.ai_document_type,
        ai_relevance_score=case_doc.ai_relevance_score,
        created_at=case_doc.created_at
    )


async def process_document(document_id: str):
    """Background task to process uploaded document."""
    from app.core.database import get_db_context
    from app.services.document_processor import process_case_document
    
    async with get_db_context() as db:
        try:
            await process_case_document(document_id, db)
        except Exception as e:
            # Update document status to failed
            result = await db.execute(
                select(CaseDocument).where(CaseDocument.id == uuid.UUID(document_id))
            )
            doc = result.scalar_one_or_none()
            if doc:
                doc.processing_status = ProcessingStatus.FAILED
                doc.processing_error = str(e)
                await db.commit()


# ==================== Strategy Generation ====================

@router.post("/{chat_id}/strategy", response_model=ChatMessageResponse)
async def generate_strategy(
    chat_id: str,
    request: StrategyRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """
    Generate comprehensive winning strategy for the case.
    
    Analyzes ALL uploaded documents and provides:
    - Case strength assessment
    - Primary and alternative legal arguments
    - Evidence strategy
    - Procedural recommendations
    - Opponent prediction
    - Timeline and action plan
    - Risk mitigation
    """
    chat = await get_case_chat_or_404(chat_id, db, current_user)
    
    # Get case context with all documents
    case_context = await get_case_context(chat, db)
    
    if not case_context.documents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please upload case documents before requesting strategy"
        )
    
    # Save strategy request message
    request_message = ChatMessage(
        chat_id=chat.id,
        role=MessageRole.USER,
        message_type=MessageType.STRATEGY_REQUEST,
        content=f"Generate winning strategy for this case. Focus areas: {', '.join(request.focus_areas) if request.focus_areas else 'All aspects'}",
        user_id=current_user.id
    )
    db.add(request_message)
    await db.flush()
    
    try:
        # Generate strategy
        response = await case_agent.generate_strategy(case_context)
        
        # Save strategy response
        strategy_message = ChatMessage(
            chat_id=chat.id,
            role=MessageRole.ASSISTANT,
            message_type=MessageType.ANALYSIS_RESULT,
            content=response.content,
            citations={"citations": response.citations} if response.citations else None,
            confidence=response.confidence,
            sources_used=[doc.get("id") for doc in case_context.documents],
            tokens_used=response.tokens_used,
            processing_time_ms=response.processing_time_ms,
            model_used=response.model_used
        )
        db.add(strategy_message)
        
        # Update chat with AI analysis
        chat.ai_strength_score = response.confidence
        chat.last_ai_analysis = datetime.now(timezone.utc)
        chat.messages_count += 2
        chat.updated_at = datetime.now(timezone.utc)
        
        # Log activity
        await log_activity(
            db, chat.id, "strategy_generated",
            "AI strategy generated for case",
            current_user,
            {"confidence": response.confidence}
        )
        
        await db.commit()
        await db.refresh(strategy_message)
        
        return ChatMessageResponse(
            id=str(strategy_message.id),
            role=strategy_message.role.value,
            message_type=strategy_message.message_type.value,
            content=strategy_message.content,
            citations=strategy_message.citations,
            confidence=strategy_message.confidence,
            sources_used=strategy_message.sources_used,
            tokens_used=strategy_message.tokens_used,
            processing_time_ms=strategy_message.processing_time_ms,
            model_used=strategy_message.model_used,
            user_id=None,
            created_at=strategy_message.created_at
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Strategy generation failed: {str(e)}"
        )


@router.post("/{chat_id}/critical-situation", response_model=ChatMessageResponse)
async def handle_critical_situation(
    chat_id: str,
    request: CriticalSituationRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """
    Handle critical/urgent situation requiring immediate action.
    
    Use this when:
    - Limitation period expiring soon
    - Emergency hearing scheduled
    - Adverse order passed
    - Urgent interim relief needed
    - Any time-sensitive situation
    
    Returns emergency action plan with specific steps.
    """
    chat = await get_case_chat_or_404(chat_id, db, current_user)
    
    # Get case context
    case_context = await get_case_context(chat, db)
    
    # Save critical situation request
    request_message = ChatMessage(
        chat_id=chat.id,
        role=MessageRole.USER,
        message_type=MessageType.STRATEGY_REQUEST,
        content=f"CRITICAL SITUATION: {request.situation}",
        user_id=current_user.id
    )
    db.add(request_message)
    await db.flush()
    
    try:
        # Generate emergency response
        response = await case_agent.handle_critical_situation(
            situation_description=request.situation,
            case_context=case_context
        )
        
        # Save emergency response
        emergency_message = ChatMessage(
            chat_id=chat.id,
            role=MessageRole.ASSISTANT,
            message_type=MessageType.ANALYSIS_RESULT,
            content=response.content,
            citations={"citations": response.citations} if response.citations else None,
            confidence=response.confidence,
            tokens_used=response.tokens_used,
            processing_time_ms=response.processing_time_ms,
            model_used=response.model_used
        )
        db.add(emergency_message)
        
        # Update chat
        chat.messages_count += 2
        chat.updated_at = datetime.now(timezone.utc)
        
        # Log activity
        await log_activity(
            db, chat.id, "critical_situation",
            f"Critical situation handled: {request.situation[:100]}",
            current_user
        )
        
        await db.commit()
        await db.refresh(emergency_message)
        
        return ChatMessageResponse(
            id=str(emergency_message.id),
            role=emergency_message.role.value,
            message_type=emergency_message.message_type.value,
            content=emergency_message.content,
            citations=emergency_message.citations,
            confidence=emergency_message.confidence,
            sources_used=None,
            tokens_used=emergency_message.tokens_used,
            processing_time_ms=emergency_message.processing_time_ms,
            model_used=emergency_message.model_used,
            user_id=None,
            created_at=emergency_message.created_at
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Emergency response failed: {str(e)}"
        )


# ==================== Activities ====================

@router.get("/{chat_id}/activities")
async def get_case_activities(
    chat_id: str,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: int = 50,
    offset: int = 0
):
    """Get activity feed for a case."""
    chat = await get_case_chat_or_404(chat_id, db, current_user)
    
    result = await db.execute(
        select(CaseActivity)
        .where(CaseActivity.chat_id == chat.id)
        .order_by(CaseActivity.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    activities = result.scalars().all()
    
    return [
        {
            "id": str(activity.id),
            "activity_type": activity.activity_type,
            "description": activity.description,
            "actor_name": activity.actor_name,
            "metadata": activity.metadata,
            "created_at": activity.created_at
        }
        for activity in activities
    ]
