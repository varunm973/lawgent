"""
Case-Aware AI Agent
====================

Enhanced AI agent that understands case context.
Fixes the "dumb answers" issue by:
- Fetching case details before responding
- Understanding conversational context
- Providing case-specific answers
"""

import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.engine import AIEngine, GenerationConfig, Message, ai_engine
from app.ai.legal_agent import IndianLegalAgent, QueryType, LegalResponse
from app.models.cases import CaseChat, CaseDocument, ChatMessage, MessageRole

logger = structlog.get_logger(__name__)

# Try to import CaseGuardian models if available
try:
    from app.caseguardian.models import Deadline, DeadlineStatus
    HAS_CASEGUARDIAN = True
except ImportError:
    HAS_CASEGUARDIAN = False
    Deadline = None
    DeadlineStatus = None


CASE_AWARE_SYSTEM_PROMPT = """You are LawGent, an intelligent legal assistant with access to the user's case information.

## CURRENT CASE CONTEXT:
{case_context}

## YOUR CAPABILITIES:
1. **Case Status**: You know the case details, next hearing dates, and deadlines
2. **Document Awareness**: You can reference uploaded documents
3. **Case History**: You understand the conversation history
4. **Indian Law Expertise**: Deep knowledge of Indian legal system

## RESPONSE GUIDELINES:

### When user asks about "the case" or "this case":
- ALWAYS refer to the current case context above
- Provide specific details like dates, parties, case numbers
- Don't give generic legal information

### When user asks "how's the case going":
- Summarize the current status
- Mention upcoming deadlines/hearings
- Note any pending actions
- Be conversational but informative

### When user asks legal questions:
- Apply Indian law to the specific case facts
- Cite relevant provisions
- Give actionable advice

### Response Style:
- Be conversational and natural
- Use case-specific details
- Don't repeat the entire context, just relevant parts
- If case context is missing, ask for clarification

Current date: {current_date}
"""

NO_CASE_CONTEXT_PROMPT = """You are LawGent, an expert legal research assistant.

The user is asking a question but NO SPECIFIC CASE IS SELECTED.

If they ask about "the case" or "how's the case going":
- Politely let them know no case is currently selected
- Ask them to select a case from the Cases menu
- Or offer to help with general legal research

For general legal questions, provide helpful answers based on Indian law.

Current date: {current_date}
"""


class CaseAwareAgent:
    """
    Case-Aware AI Agent
    
    Provides contextual responses based on the active case.
    """
    
    def __init__(self, session: AsyncSession, ai_engine: AIEngine = ai_engine):
        self.session = session
        self.ai_engine = ai_engine
        self.legal_agent = IndianLegalAgent(ai_engine)
    
    async def get_case_context(self, case_id: UUID) -> str:
        """
        Build context string from case data.
        
        Args:
            case_id: Case UUID
            
        Returns:
            Formatted case context string
        """
        case = await self.session.get(CaseChat, case_id)
        
        if not case:
            return ""
        
        # Get case documents
        doc_result = await self.session.execute(
            select(CaseDocument).where(
                CaseDocument.chat_id == case_id
            ).order_by(CaseDocument.created_at.desc()).limit(10)
        )
        documents = doc_result.scalars().all()
        
        # Get recent messages for conversation history
        msg_result = await self.session.execute(
            select(ChatMessage).where(
                ChatMessage.chat_id == case_id
            ).order_by(ChatMessage.created_at.desc()).limit(5)
        )
        recent_messages = msg_result.scalars().all()
        
        # Get deadlines if CaseGuardian is available
        deadlines = []
        if HAS_CASEGUARDIAN and Deadline is not None and DeadlineStatus is not None:
            try:
                deadline_result = await self.session.execute(
                    select(Deadline).where(
                        Deadline.case_chat_id == case_id,
                        Deadline.status.in_([DeadlineStatus.PENDING, DeadlineStatus.IN_PROGRESS])
                    ).order_by(Deadline.deadline_date).limit(5)
                )
                deadlines = deadline_result.scalars().all()
            except Exception:
                pass  # CaseGuardian tables might not exist yet
        
        # Build context
        context_parts = []
        
        # Case header
        context_parts.append(f"""
📋 **CASE DETAILS:**
- Title: {case.title}
- Case Number: {case.case_number or 'Not assigned'}
- Court: {case.court_name or 'Not specified'}
- Case Type: {case.case_type or 'Not specified'}
- Status: {case.status.value}
""")
        
        # Parties
        if case.client_name or case.opposite_party:
            context_parts.append(f"""
👥 **PARTIES:**
- Client/Our Party: {case.client_name or 'Not specified'}
- Opposite Party: {case.opposite_party or 'Not specified'}
""")
        
        # Important dates
        dates_info = []
        if case.next_hearing_date:
            days_until = (case.next_hearing_date - datetime.now()).days
            dates_info.append(f"- Next Hearing: {case.next_hearing_date.strftime('%d %b %Y')} ({days_until} days away)")
        if case.filing_date:
            dates_info.append(f"- Filed: {case.filing_date.strftime('%d %b %Y')}")
        if case.limitation_date:
            dates_info.append(f"- Limitation: {case.limitation_date.strftime('%d %b %Y')}")
        
        if dates_info:
            context_parts.append("📅 **KEY DATES:**\n" + "\n".join(dates_info))
        
        # Deadlines
        if deadlines:
            deadline_items = []
            for d in deadlines:
                days = (d.deadline_date - datetime.now()).days
                status_emoji = "🔴" if days <= 1 else "🟡" if days <= 7 else "🟢"
                deadline_items.append(f"- {status_emoji} {d.title}: {d.deadline_date.strftime('%d %b %Y')} ({days} days)")
            context_parts.append("⏰ **UPCOMING DEADLINES:**\n" + "\n".join(deadline_items))
        
        # AI Summary
        if case.ai_case_summary:
            context_parts.append(f"""
📝 **CASE SUMMARY:**
{case.ai_case_summary[:500]}
""")
        
        # Documents
        if documents:
            doc_list = [f"- {d.file_name} ({d.document_type or 'Unknown type'})" for d in documents[:5]]
            context_parts.append("📄 **UPLOADED DOCUMENTS:**\n" + "\n".join(doc_list))
        
        # Recent conversation
        if recent_messages:
            conv_items = []
            for m in reversed(recent_messages[:3]):  # Last 3 messages
                role = "User" if m.role == MessageRole.USER else "Assistant"
                conv_items.append(f"- {role}: {m.content[:100]}...")
            context_parts.append("💬 **RECENT CONVERSATION:**\n" + "\n".join(conv_items))
        
        return "\n".join(context_parts)
    
    async def query(
        self,
        question: str,
        case_id: Optional[UUID] = None,
        user_id: Optional[UUID] = None,
        context: Optional[str] = None
    ) -> LegalResponse:
        """
        Process a query with case context awareness.
        
        Args:
            question: User's question
            case_id: Active case ID (optional)
            user_id: User ID
            context: Additional context (optional)
            
        Returns:
            LegalResponse with case-aware answer
        """
        # Check if this is a case-specific question
        case_query_patterns = [
            r'\bcase\b', r'\bhearing\b', r'\bdeadline', r'\bstatus\b',
            r'\bmy\s+case', r'\bour\s+case', r'\bthis\s+case',
            r'how.+going', r'what.+happening', r'any\s+update',
            r'next\s+date', r'when\s+is', r'what.+next'
        ]
        
        is_case_query = any(re.search(p, question.lower()) for p in case_query_patterns)
        
        # Build system prompt
        if case_id:
            case_context = await self.get_case_context(case_id)
            
            if case_context:
                system_prompt = CASE_AWARE_SYSTEM_PROMPT.format(
                    case_context=case_context,
                    current_date=datetime.now().strftime("%d %B %Y")
                )
            else:
                system_prompt = NO_CASE_CONTEXT_PROMPT.format(
                    current_date=datetime.now().strftime("%d %B %Y")
                )
        elif is_case_query:
            # User is asking about a case but none is selected
            system_prompt = NO_CASE_CONTEXT_PROMPT.format(
                current_date=datetime.now().strftime("%d %B %Y")
            )
        else:
            # General legal question - use standard agent
            return await self.legal_agent.query(
                question=question,
                context=context
            )
        
        # Build messages
        messages = []
        if context:
            messages.append(Message(
                role="user",
                content=f"Additional context:\n{context}\n\n---\n\nQuestion: {question}"
            ))
        else:
            messages.append(Message(role="user", content=question))
        
        # Generate response
        config = GenerationConfig(
            max_tokens=2048,
            temperature=0.3,  # Slightly higher for more natural responses
            top_p=0.9
        )
        
        result = await self.ai_engine.generate(
            messages=messages,
            config=config,
            system_prompt=system_prompt
        )
        
        # Return response
        return LegalResponse(
            answer=result.text,
            sources=[],
            citations_verified=True,
            confidence=0.9 if case_id else 0.7,
            query_type=QueryType.CASE_ANALYSIS if case_id else QueryType.GENERAL_RESEARCH,
            warnings=[],
            metadata={
                "case_id": str(case_id) if case_id else None,
                "is_case_specific": is_case_query,
                "model": result.model,
                "latency_ms": result.latency_ms
            }
        )
    
    async def get_case_summary(self, case_id: UUID) -> str:
        """
        Generate a quick case summary.
        
        Args:
            case_id: Case UUID
            
        Returns:
            Brief case summary
        """
        case_context = await self.get_case_context(case_id)
        
        if not case_context:
            return "No case information available."
        
        prompt = f"""Based on this case information, provide a brief 2-3 sentence summary of the current status:

{case_context}

Be concise and focus on: current status, next important date, and any pending actions."""
        
        messages = [Message(role="user", content=prompt)]
        
        result = await self.ai_engine.generate(
            messages=messages,
            config=GenerationConfig(max_tokens=300, temperature=0.2),
            system_prompt="You are a legal assistant. Provide concise case summaries."
        )
        
        return result.text
    
    async def suggest_next_actions(self, case_id: UUID) -> List[Dict[str, Any]]:
        """
        Suggest next actions for a case.
        
        Args:
            case_id: Case UUID
            
        Returns:
            List of suggested actions
        """
        case_context = await self.get_case_context(case_id)
        
        if not case_context:
            return []
        
        prompt = f"""Based on this case information, suggest 3-5 concrete next actions:

{case_context}

Format each suggestion as:
- ACTION: [specific action]
- PRIORITY: [HIGH/MEDIUM/LOW]
- DEADLINE: [if applicable]
- REASON: [brief justification]"""
        
        messages = [Message(role="user", content=prompt)]
        
        result = await self.ai_engine.generate(
            messages=messages,
            config=GenerationConfig(max_tokens=500, temperature=0.3),
            system_prompt="You are a legal practice management assistant."
        )
        
        # Parse suggestions (simplified)
        suggestions = []
        for line in result.text.split('\n'):
            if line.strip().startswith('- ACTION:'):
                suggestions.append({
                    "action": line.replace('- ACTION:', '').strip(),
                    "priority": "MEDIUM",
                    "source": "ai_suggestion"
                })
        
        return suggestions[:5]


async def get_case_aware_agent(session: AsyncSession) -> CaseAwareAgent:
    """Get a CaseAwareAgent instance."""
    return CaseAwareAgent(session)
