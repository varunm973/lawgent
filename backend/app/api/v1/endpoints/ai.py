"""
AI Research API Endpoints
=========================

Legal AI endpoints for:
- Legal research queries
- Contract analysis
- Case law search
- Document review
"""

from datetime import datetime
from typing import Annotated, Optional
from enum import Enum

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from app.ai.legal_agent import IndianLegalAgent, LegalResponse, QueryType, legal_agent
from app.ai.case_aware_agent import CaseAwareAgent
from app.ai.vector_store import semantic_search
from app.api.v1.endpoints.auth import get_current_active_user
from app.core.audit import AuditAction, AuditLogger
from app.core.database import get_db
from app.models.users import User

router = APIRouter(prefix="/ai", tags=["AI Research"])


# ==================== Request/Response Models ====================
class ResearchQuery(BaseModel):
    """Legal research query."""
    question: str = Field(..., min_length=10, max_length=5000)
    context: Optional[str] = Field(None, max_length=50000)
    query_type: Optional[str] = None
    stream: bool = False
    case_id: Optional[str] = Field(None, description="Case ID for context-aware responses")


class ResearchResponse(BaseModel):
    """Research response."""
    answer: str
    citations_verified: bool
    confidence: float
    query_type: str
    warnings: list[str]
    sources: list[dict]
    metadata: dict


class ContractAnalysisRequest(BaseModel):
    """Contract analysis request."""
    contract_text: str = Field(..., min_length=100, max_length=100000)
    analysis_type: str = "comprehensive"  # comprehensive, risks, compliance


class CaseLawSearchRequest(BaseModel):
    """Case law search request."""
    query: str = Field(..., min_length=5, max_length=1000)
    court: Optional[str] = None
    limit: int = Field(default=10, ge=1, le=50)


class StatuteSearchRequest(BaseModel):
    """Statute search request."""
    query: str = Field(..., min_length=5, max_length=1000)
    act_title: Optional[str] = None
    limit: int = Field(default=10, ge=1, le=50)


class SearchResult(BaseModel):
    """Search result item."""
    id: str
    content: str
    metadata: dict
    score: float


# ==================== Endpoints ====================
@router.post("/research", response_model=ResearchResponse)
async def legal_research(
    request: ResearchQuery,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """
    Perform legal research query.
    
    Features:
    - Indian law expertise
    - Citation verification
    - Source attribution
    - Zero hallucination safeguards
    - Case-aware responses when case_id is provided
    """
    # Determine query type
    query_type = None
    if request.query_type:
        try:
            query_type = QueryType(request.query_type)
        except ValueError:
            pass
    
    # Use case-aware agent if case_id is provided
    if request.case_id:
        try:
            case_uuid = UUID(request.case_id)
            case_aware_agent = CaseAwareAgent(db)
            result = await case_aware_agent.query(
                question=request.question,
                case_id=case_uuid,
                user_id=current_user.id,
                context=request.context
            )
        except ValueError:
            # Invalid UUID, fall back to standard agent
            result = await legal_agent.query(
                question=request.question,
                context=request.context,
                query_type=query_type
            )
    else:
        # Standard legal research without case context
        result = await legal_agent.query(
            question=request.question,
            context=request.context,
            query_type=query_type
        )
    
    # Audit log
    audit = AuditLogger(db)
    await audit.log(
        action=AuditAction.AI_RESEARCH,
        user_id=current_user.id,
        user_email=current_user.email,
        organization_id=current_user.organization_id,
        details={
            "query_type": result.query_type.value,
            "question_length": len(request.question),
            "confidence": result.confidence,
            "case_id": request.case_id
        }
    )
    
    return ResearchResponse(
        answer=result.answer,
        citations_verified=result.citations_verified,
        confidence=result.confidence,
        query_type=result.query_type.value,
        warnings=result.warnings,
        sources=[],  # Would include actual sources
        metadata=result.metadata
    )


@router.post("/research/stream")
async def legal_research_stream(
    request: ResearchQuery,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """
    Stream legal research response.
    
    Returns Server-Sent Events for real-time streaming.
    """
    async def generate():
        query_type = None
        if request.query_type:
            try:
                query_type = QueryType(request.query_type)
            except ValueError:
                pass
        
        async for token in legal_agent.query_stream(
            question=request.question,
            context=request.context,
            query_type=query_type
        ):
            yield f"data: {token}\n\n"
        
        yield "data: [DONE]\n\n"
    
    # Audit log
    audit = AuditLogger(db)
    await audit.log(
        action=AuditAction.AI_QUERY,
        user_id=current_user.id,
        organization_id=current_user.organization_id,
        details={"streaming": True}
    )
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        }
    )


@router.post("/contract/analyze")
async def analyze_contract(
    request: ContractAnalysisRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """
    Analyze a contract document.
    
    Analysis types:
    - comprehensive: Full analysis
    - risks: Risk assessment only
    - compliance: Compliance check
    """
    result = await legal_agent.analyze_contract(
        contract_text=request.contract_text,
        analysis_type=request.analysis_type
    )
    
    # Audit log
    audit = AuditLogger(db)
    await audit.log(
        action=AuditAction.AI_REVIEW,
        user_id=current_user.id,
        organization_id=current_user.organization_id,
        details={
            "analysis_type": request.analysis_type,
            "contract_length": len(request.contract_text)
        }
    )
    
    return result


@router.post("/search/cases", response_model=list[SearchResult])
async def search_case_law(
    request: CaseLawSearchRequest,
    current_user: Annotated[User, Depends(get_current_active_user)]
):
    """
    Search case law using semantic search.
    
    Returns relevant judgments ranked by relevance.
    """
    results = await semantic_search.search_judgments(
        query=request.query,
        court=request.court,
        limit=request.limit
    )
    
    return [
        SearchResult(
            id=r.id,
            content=r.content[:1000],  # Truncate for response
            metadata=r.metadata,
            score=r.score
        )
        for r in results
    ]


@router.post("/search/statutes", response_model=list[SearchResult])
async def search_statutes(
    request: StatuteSearchRequest,
    current_user: Annotated[User, Depends(get_current_active_user)]
):
    """
    Search statute sections using semantic search.
    
    Returns relevant sections ranked by relevance.
    """
    results = await semantic_search.search_statutes(
        query=request.query,
        act_title=request.act_title,
        limit=request.limit
    )
    
    return [
        SearchResult(
            id=r.id,
            content=r.content[:1000],
            metadata=r.metadata,
            score=r.score
        )
        for r in results
    ]


@router.get("/health")
async def ai_health():
    """Check AI services health."""
    from app.ai.engine import ai_engine
    
    health = await ai_engine.health_check()
    return health


# ==================== Indian Contract Act Specific ====================
@router.get("/contract-act/section/{section_number}")
async def get_contract_act_section(
    section_number: str,
    current_user: Annotated[User, Depends(get_current_active_user)]
):
    """
    Get specific section of Indian Contract Act, 1872.
    
    Returns section text with AI-generated summary.
    """
    # This would query the corpus database
    # For now, return structured response
    
    contract_act_sections = {
        "10": {
            "title": "What agreements are contracts",
            "text": """All agreements are contracts if they are made by the free consent 
            of parties competent to contract, for a lawful consideration and with a 
            lawful object, and are not hereby expressly declared to be void.""",
            "summary": "Section 10 defines the essential elements for a valid contract: "
                      "(1) Free consent, (2) Competent parties, (3) Lawful consideration, "
                      "(4) Lawful object, and (5) Not expressly declared void."
        },
        "2": {
            "title": "Interpretation clause",
            "text": """In this Act the following words and expressions are used in the 
            following senses, unless a contrary intention appears from the context:—
            (a) When one person signifies to another his willingness to do or to abstain 
            from doing anything, with a view to obtaining the assent of that other to 
            such act or abstinence, he is said to make a proposal...""",
            "summary": "Section 2 contains key definitions including: proposal, promise, "
                      "promisor, promisee, consideration, agreement, reciprocal promises, "
                      "void agreement, contract, and voidable contract."
        },
        "73": {
            "title": "Compensation for loss or damage caused by breach of contract",
            "text": """When a contract has been broken, the party who suffers by such 
            breach is entitled to receive, from the party who has broken the contract, 
            compensation for any loss or damage caused to him thereby, which naturally 
            arose in the usual course of things from such breach, or which the parties 
            knew, when they made the contract, to be likely to result from the breach of it.""",
            "summary": "Section 73 governs damages for breach of contract. Compensation "
                      "covers (1) natural consequences and (2) foreseeable losses known "
                      "to parties at contract formation. Based on Hadley v. Baxendale principle."
        }
    }
    
    section = contract_act_sections.get(section_number)
    
    if not section:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Section {section_number} not found"
        )
    
    return {
        "act": "Indian Contract Act, 1872",
        "section_number": section_number,
        **section
    }


@router.post("/contract-act/query")
async def query_contract_act(
    request: ResearchQuery,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """
    Query specifically about the Indian Contract Act, 1872.
    
    Specialized endpoint with enhanced Contract Act knowledge.
    """
    result = await legal_agent.query(
        question=request.question,
        context=request.context,
        query_type=QueryType.CONTRACT_REVIEW
    )
    
    # Audit
    audit = AuditLogger(db)
    await audit.log(
        action=AuditAction.AI_RESEARCH,
        user_id=current_user.id,
        organization_id=current_user.organization_id,
        details={
            "query_type": "contract_act",
            "question": request.question[:200]
        }
    )
    
    return ResearchResponse(
        answer=result.answer,
        citations_verified=result.citations_verified,
        confidence=result.confidence,
        query_type=result.query_type.value,
        warnings=result.warnings,
        sources=[],
        metadata=result.metadata
    )


# ==================== Case-Aware AI ====================
class CaseStatusRequest(BaseModel):
    """Request for case status."""
    case_id: str


class CaseSummaryResponse(BaseModel):
    """Case summary response."""
    summary: str
    status: str
    next_actions: list[str]
    confidence: float


@router.post("/case/status", response_model=CaseSummaryResponse)
async def get_case_status(
    request: CaseStatusRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """
    Get AI-generated case status summary.
    
    Returns a quick, conversational summary of the case status.
    """
    case_aware_agent = CaseAwareAgent(db)
    
    try:
        case_uuid = UUID(request.case_id)
        summary = await case_aware_agent.get_case_summary(case_uuid)
        suggestions = await case_aware_agent.suggest_next_actions(case_uuid)
        
        return CaseSummaryResponse(
            summary=summary,
            status="active",  # Would be fetched from case
            next_actions=[s.get("action", "") for s in suggestions],
            confidence=0.85
        )
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid case ID format"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )
