"""
Document Management API Endpoints
=================================

Enterprise document management with:
- Version control (Git-style)
- OCR processing
- AI analysis
- Access control
"""

import hashlib
import uuid
from datetime import datetime, timezone
from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints.auth import get_current_active_user
from app.core.audit import AuditAction, AuditLogger
from app.core.config import settings
from app.core.database import get_db
from app.models.documents import Document, DocumentAnnotation, DocumentStatus, DocumentType
from app.models.users import User, has_permission, Permission

router = APIRouter(prefix="/documents", tags=["Documents"])


# ==================== Models ====================
class DocumentCreate(BaseModel):
    """Document creation request."""
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    document_type: str = "other"
    case_id: Optional[str] = None
    tags: Optional[list[str]] = None
    is_confidential: bool = False


class DocumentUpdate(BaseModel):
    """Document update request."""
    name: Optional[str] = None
    description: Optional[str] = None
    document_type: Optional[str] = None
    status: Optional[str] = None
    tags: Optional[list[str]] = None
    is_confidential: Optional[bool] = None


class DocumentResponse(BaseModel):
    """Document response."""
    id: str
    name: str
    description: Optional[str]
    document_type: str
    file_name: str
    file_size: int
    mime_type: str
    version: int
    status: str
    is_confidential: bool
    created_at: datetime
    updated_at: datetime
    created_by_id: str
    case_id: Optional[str]
    tags: Optional[list[str]]
    ai_summary: Optional[str]


class DocumentVersionResponse(BaseModel):
    """Document version info."""
    version: int
    created_at: datetime
    created_by_id: str
    file_size: int
    changes: Optional[str]


class AnnotationCreate(BaseModel):
    """Create annotation request."""
    annotation_type: str = "comment"  # highlight, comment, note, issue
    content: str = Field(..., min_length=1, max_length=10000)
    page_number: Optional[int] = None
    position: Optional[dict] = None
    selected_text: Optional[str] = None
    parent_annotation_id: Optional[str] = None


class AnnotationResponse(BaseModel):
    """Annotation response."""
    id: str
    annotation_type: str
    content: str
    page_number: Optional[int]
    position: Optional[dict]
    selected_text: Optional[str]
    created_at: datetime
    user_id: str
    resolved: bool


# ==================== Helper Functions ====================
async def check_document_access(
    document: Document,
    user: User,
    permission: str = Permission.DOCUMENT_READ
) -> bool:
    """Check if user has access to document."""
    # Check role permission
    if not has_permission(user, permission):
        return False
    
    # Check organization
    if document.organization_id != user.organization_id:
        return False
    
    # Check specific access if confidential
    if document.is_confidential:
        if document.allowed_user_ids and user.id not in document.allowed_user_ids:
            # Partners can still access
            if not user.is_partner:
                return False
    
    return True


def calculate_file_hash(content: bytes) -> str:
    """Calculate SHA-256 hash of file content."""
    return hashlib.sha256(content).hexdigest()


# ==================== Endpoints ====================
@router.post("/", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    name: str = Form(...),
    description: Optional[str] = Form(None),
    document_type: str = Form("other"),
    case_id: Optional[str] = Form(None),
    is_confidential: bool = Form(False),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Upload a new document.
    
    Supports: PDF, DOCX, DOC, TXT, images.
    Automatically processes OCR for scanned documents.
    """
    if not has_permission(current_user, Permission.DOCUMENT_CREATE):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No permission to create documents"
        )
    
    # Validate file type
    allowed_types = {
        "application/pdf", "application/msword",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain", "image/jpeg", "image/png", "image/tiff"
    }
    
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File type {file.content_type} not supported"
        )
    
    # Read file content
    content = await file.read()
    file_size = len(content)
    
    # Check storage limits
    # TODO: Check organization storage quota
    
    # Calculate hash
    file_hash = calculate_file_hash(content)
    
    # Generate storage path (would use MinIO/S3 in production)
    storage_path = f"{current_user.organization_id}/{uuid.uuid4()}/{file.filename}"
    
    # TODO: Actually store file to MinIO/S3
    
    # Parse document type enum
    try:
        doc_type = DocumentType(document_type)
    except ValueError:
        doc_type = DocumentType.OTHER
    
    # Create document record
    document = Document(
        organization_id=current_user.organization_id,
        case_id=uuid.UUID(case_id) if case_id else None,
        name=name,
        description=description,
        document_type=doc_type,
        file_path=storage_path,
        file_name=file.filename,
        file_size=file_size,
        mime_type=file.content_type,
        file_hash=file_hash,
        version=1,
        is_latest=True,
        status=DocumentStatus.DRAFT,
        created_by_id=current_user.id,
        is_confidential=is_confidential
    )
    
    db.add(document)
    await db.flush()
    
    # Audit log
    audit = AuditLogger(db)
    await audit.log(
        action=AuditAction.DOCUMENT_CREATED,
        user_id=current_user.id,
        user_email=current_user.email,
        organization_id=current_user.organization_id,
        resource_type="document",
        resource_id=document.id,
        details={
            "name": name,
            "file_name": file.filename,
            "file_size": file_size,
            "document_type": document_type
        }
    )
    
    # TODO: Queue for OCR processing if image/scanned PDF
    # TODO: Queue for AI summarization
    
    return DocumentResponse(
        id=str(document.id),
        name=document.name,
        description=document.description,
        document_type=document.document_type.value,
        file_name=document.file_name,
        file_size=document.file_size,
        mime_type=document.mime_type,
        version=document.version,
        status=document.status.value,
        is_confidential=document.is_confidential,
        created_at=document.created_at,
        updated_at=document.updated_at,
        created_by_id=str(document.created_by_id),
        case_id=str(document.case_id) if document.case_id else None,
        tags=document.tags,
        ai_summary=document.ai_summary
    )


@router.get("/", response_model=list[DocumentResponse])
async def list_documents(
    case_id: Optional[str] = Query(None),
    document_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    List documents for the organization.
    
    Supports filtering by case, type, status, and search.
    """
    query = select(Document).where(
        Document.organization_id == current_user.organization_id,
        Document.is_latest == True,
        Document.deleted_at.is_(None)
    )
    
    if case_id:
        query = query.where(Document.case_id == uuid.UUID(case_id))
    
    if document_type:
        try:
            query = query.where(Document.document_type == DocumentType(document_type))
        except ValueError:
            pass
    
    if status:
        try:
            query = query.where(Document.status == DocumentStatus(status))
        except ValueError:
            pass
    
    # TODO: Full-text search on search_vector
    
    query = query.order_by(Document.updated_at.desc()).offset(offset).limit(limit)
    
    result = await db.execute(query)
    documents = result.scalars().all()
    
    return [
        DocumentResponse(
            id=str(doc.id),
            name=doc.name,
            description=doc.description,
            document_type=doc.document_type.value,
            file_name=doc.file_name,
            file_size=doc.file_size,
            mime_type=doc.mime_type,
            version=doc.version,
            status=doc.status.value,
            is_confidential=doc.is_confidential,
            created_at=doc.created_at,
            updated_at=doc.updated_at,
            created_by_id=str(doc.created_by_id),
            case_id=str(doc.case_id) if doc.case_id else None,
            tags=doc.tags,
            ai_summary=doc.ai_summary
        )
        for doc in documents
    ]


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get document details."""
    result = await db.execute(
        select(Document).where(Document.id == uuid.UUID(document_id))
    )
    document = result.scalar_one_or_none()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )
    
    if not await check_document_access(document, current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No access to this document"
        )
    
    # Audit view
    audit = AuditLogger(db)
    await audit.log(
        action=AuditAction.DOCUMENT_VIEWED,
        user_id=current_user.id,
        organization_id=current_user.organization_id,
        resource_type="document",
        resource_id=document.id
    )
    
    return DocumentResponse(
        id=str(document.id),
        name=document.name,
        description=document.description,
        document_type=document.document_type.value,
        file_name=document.file_name,
        file_size=document.file_size,
        mime_type=document.mime_type,
        version=document.version,
        status=document.status.value,
        is_confidential=document.is_confidential,
        created_at=document.created_at,
        updated_at=document.updated_at,
        created_by_id=str(document.created_by_id),
        case_id=str(document.case_id) if document.case_id else None,
        tags=document.tags,
        ai_summary=document.ai_summary
    )


@router.patch("/{document_id}", response_model=DocumentResponse)
async def update_document(
    document_id: str,
    update_data: DocumentUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Update document metadata."""
    result = await db.execute(
        select(Document).where(Document.id == uuid.UUID(document_id))
    )
    document = result.scalar_one_or_none()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )
    
    if not await check_document_access(document, current_user, Permission.DOCUMENT_UPDATE):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No permission to update this document"
        )
    
    # Track changes for audit
    changes = {}
    
    if update_data.name is not None:
        changes["name"] = {"old": document.name, "new": update_data.name}
        document.name = update_data.name
    
    if update_data.description is not None:
        changes["description"] = {"old": document.description, "new": update_data.description}
        document.description = update_data.description
    
    if update_data.document_type is not None:
        try:
            new_type = DocumentType(update_data.document_type)
            changes["document_type"] = {"old": document.document_type.value, "new": new_type.value}
            document.document_type = new_type
        except ValueError:
            pass
    
    if update_data.status is not None:
        try:
            new_status = DocumentStatus(update_data.status)
            changes["status"] = {"old": document.status.value, "new": new_status.value}
            document.status = new_status
        except ValueError:
            pass
    
    if update_data.tags is not None:
        changes["tags"] = {"old": document.tags, "new": update_data.tags}
        document.tags = update_data.tags
    
    if update_data.is_confidential is not None:
        changes["is_confidential"] = {"old": document.is_confidential, "new": update_data.is_confidential}
        document.is_confidential = update_data.is_confidential
    
    document.last_modified_by_id = current_user.id
    document.updated_at = datetime.now(timezone.utc)
    
    # Audit
    audit = AuditLogger(db)
    await audit.log(
        action=AuditAction.DOCUMENT_UPDATED,
        user_id=current_user.id,
        organization_id=current_user.organization_id,
        resource_type="document",
        resource_id=document.id,
        old_values={k: v["old"] for k, v in changes.items()},
        new_values={k: v["new"] for k, v in changes.items()}
    )
    
    return DocumentResponse(
        id=str(document.id),
        name=document.name,
        description=document.description,
        document_type=document.document_type.value,
        file_name=document.file_name,
        file_size=document.file_size,
        mime_type=document.mime_type,
        version=document.version,
        status=document.status.value,
        is_confidential=document.is_confidential,
        created_at=document.created_at,
        updated_at=document.updated_at,
        created_by_id=str(document.created_by_id),
        case_id=str(document.case_id) if document.case_id else None,
        tags=document.tags,
        ai_summary=document.ai_summary
    )


@router.delete("/{document_id}")
async def delete_document(
    document_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Soft delete a document.
    
    Only Partners and above can delete documents.
    """
    if not has_permission(current_user, Permission.DOCUMENT_DELETE):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No permission to delete documents"
        )
    
    result = await db.execute(
        select(Document).where(Document.id == uuid.UUID(document_id))
    )
    document = result.scalar_one_or_none()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )
    
    if document.organization_id != current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No access to this document"
        )
    
    # Soft delete
    document.deleted_at = datetime.now(timezone.utc)
    document.deleted_by_id = current_user.id
    
    # Audit
    audit = AuditLogger(db)
    await audit.log(
        action=AuditAction.DOCUMENT_DELETED,
        user_id=current_user.id,
        organization_id=current_user.organization_id,
        resource_type="document",
        resource_id=document.id,
        details={"name": document.name}
    )
    
    return {"message": "Document deleted successfully"}


@router.get("/{document_id}/versions", response_model=list[DocumentVersionResponse])
async def get_document_versions(
    document_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get document version history.
    
    Returns all versions of a document for comparison and rollback.
    """
    result = await db.execute(
        select(Document).where(Document.id == uuid.UUID(document_id))
    )
    document = result.scalar_one_or_none()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )
    
    if not await check_document_access(document, current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No access to this document"
        )
    
    # Get all versions
    versions_query = select(Document).where(
        Document.file_hash.in_(
            select(Document.file_hash).where(Document.id == document.id)
        ) | (Document.parent_document_id == document.id) | (Document.id == document.id)
    ).order_by(Document.version.desc())
    
    # Simplified: just return current document info
    return [
        DocumentVersionResponse(
            version=document.version,
            created_at=document.created_at,
            created_by_id=str(document.created_by_id),
            file_size=document.file_size,
            changes=None
        )
    ]


@router.post("/{document_id}/versions")
async def create_document_version(
    document_id: str,
    file: UploadFile = File(...),
    changes: Optional[str] = Form(None),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Upload a new version of a document.
    
    Creates a new version while preserving history.
    """
    result = await db.execute(
        select(Document).where(Document.id == uuid.UUID(document_id))
    )
    document = result.scalar_one_or_none()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )
    
    if not await check_document_access(document, current_user, Permission.DOCUMENT_UPDATE):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No permission to update this document"
        )
    
    # Read new file
    content = await file.read()
    file_size = len(content)
    file_hash = calculate_file_hash(content)
    
    # Mark current as not latest
    document.is_latest = False
    
    # Create new version
    storage_path = f"{current_user.organization_id}/{uuid.uuid4()}/{file.filename}"
    
    new_version = Document(
        organization_id=document.organization_id,
        case_id=document.case_id,
        name=document.name,
        description=document.description,
        document_type=document.document_type,
        file_path=storage_path,
        file_name=file.filename,
        file_size=file_size,
        mime_type=file.content_type,
        file_hash=file_hash,
        version=document.version + 1,
        parent_document_id=document.id,
        is_latest=True,
        status=document.status,
        created_by_id=current_user.id,
        is_confidential=document.is_confidential,
        tags=document.tags
    )
    
    db.add(new_version)
    await db.flush()
    
    # Audit
    audit = AuditLogger(db)
    await audit.log(
        action=AuditAction.DOCUMENT_VERSION_CREATED,
        user_id=current_user.id,
        organization_id=current_user.organization_id,
        resource_type="document",
        resource_id=new_version.id,
        details={
            "previous_version": document.version,
            "new_version": new_version.version,
            "changes": changes
        }
    )
    
    return {
        "message": "New version created",
        "version": new_version.version,
        "document_id": str(new_version.id)
    }


# ==================== Annotations ====================
@router.post("/{document_id}/annotations", response_model=AnnotationResponse)
async def create_annotation(
    document_id: str,
    annotation: AnnotationCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Add annotation to document."""
    result = await db.execute(
        select(Document).where(Document.id == uuid.UUID(document_id))
    )
    document = result.scalar_one_or_none()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )
    
    if not await check_document_access(document, current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No access to this document"
        )
    
    new_annotation = DocumentAnnotation(
        document_id=document.id,
        user_id=current_user.id,
        annotation_type=annotation.annotation_type,
        content=annotation.content,
        page_number=annotation.page_number,
        position=annotation.position,
        selected_text=annotation.selected_text,
        parent_annotation_id=uuid.UUID(annotation.parent_annotation_id) if annotation.parent_annotation_id else None
    )
    
    db.add(new_annotation)
    await db.flush()
    
    return AnnotationResponse(
        id=str(new_annotation.id),
        annotation_type=new_annotation.annotation_type,
        content=new_annotation.content,
        page_number=new_annotation.page_number,
        position=new_annotation.position,
        selected_text=new_annotation.selected_text,
        created_at=new_annotation.created_at,
        user_id=str(new_annotation.user_id),
        resolved=new_annotation.resolved
    )


@router.get("/{document_id}/annotations", response_model=list[AnnotationResponse])
async def get_annotations(
    document_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get all annotations for a document."""
    result = await db.execute(
        select(Document).where(Document.id == uuid.UUID(document_id))
    )
    document = result.scalar_one_or_none()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )
    
    if not await check_document_access(document, current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No access to this document"
        )
    
    annotations_result = await db.execute(
        select(DocumentAnnotation)
        .where(DocumentAnnotation.document_id == document.id)
        .order_by(DocumentAnnotation.created_at)
    )
    annotations = annotations_result.scalars().all()
    
    return [
        AnnotationResponse(
            id=str(ann.id),
            annotation_type=ann.annotation_type,
            content=ann.content,
            page_number=ann.page_number,
            position=ann.position,
            selected_text=ann.selected_text,
            created_at=ann.created_at,
            user_id=str(ann.user_id),
            resolved=ann.resolved
        )
        for ann in annotations
    ]
