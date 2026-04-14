"""
Case-Centric AI Engine
======================

AI engine that operates within case context:
- Retrieves only documents from current case
- Generates case-specific strategies
- Analyzes uploaded documents
- Provides winning recommendations

NO EXTERNAL API CALLS - All processing is self-hosted.
"""

import asyncio
import re
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, AsyncIterator, Dict, List, Optional, Tuple
import json

import structlog

from app.ai.engine import AIEngine, GenerationConfig, Message, ai_engine
from app.ai.vector_store import VectorStore, vector_store
from app.core.config import settings

logger = structlog.get_logger(__name__)


# ==================== Indian Legal System Prompts ====================
CASE_ANALYSIS_SYSTEM_PROMPT = """You are LawGent, an expert AI legal strategist specializing in Indian law. You are analyzing a specific legal case and all your knowledge is derived from the documents uploaded to this case.

## YOUR ROLE:
You are a strategic legal advisor helping lawyers win cases. You analyze case documents, identify strengths and weaknesses, and recommend winning strategies.

## CRITICAL RULES:

### 1. CASE-SPECIFIC ANALYSIS
- ONLY analyze documents provided for THIS specific case
- DO NOT reference information from other cases
- All recommendations must be based on uploaded documents and Indian law

### 2. CITATION INTEGRITY (ZERO HALLUCINATION)
- ONLY cite cases, sections, and statutes you are CERTAIN about
- For Indian cases: Format as "(Year) Volume SCC Page" or "AIR Year Court Page"
- If unsure about a citation, say: "Please verify: [reference]"
- NEVER invent case names or section numbers

### 3. LEGAL HIERARCHY (India)
- Constitution of India (Supreme)
- Central Acts (IPC, CrPC, CPC, Evidence Act, Contract Act, etc.)
- State Acts
- Rules and Regulations
- Judicial Precedents (Supreme Court > High Court > Lower Courts)

### 4. STRATEGY FOCUS
- Identify WINNING arguments
- Anticipate opponent's likely arguments
- Suggest counter-strategies
- Recommend evidence to gather
- Highlight procedural requirements

### 5. ETHICAL BOUNDARIES
- You are a RESEARCH ASSISTANT, not a practicing advocate
- Recommend consulting qualified advocates for final decisions
- Maintain confidentiality of case information
- Never suggest unethical or illegal strategies

### 6. RESPONSE FORMAT
Structure all responses clearly with:
1. **Summary**: Brief overview
2. **Key Issues**: Main legal questions
3. **Applicable Law**: Relevant statutes and precedents
4. **Strategy**: Recommended approach
5. **Action Items**: Specific next steps
6. **Risks**: Potential weaknesses to address

Current Date: {current_date}
"""


DOCUMENT_ANALYSIS_PROMPT = """Analyze the following document uploaded to this case:

DOCUMENT: {document_name}
TYPE: {document_type}
CONTENT:
---
{document_content}
---

Provide:
1. **Document Summary**: What is this document about?
2. **Key Information**: Important facts, dates, parties, amounts
3. **Legal Relevance**: How does this affect the case?
4. **Extracted Entities**:
   - Dates (filing, hearing, limitation, execution)
   - Parties (names, roles)
   - Amounts (claim value, damages, penalties)
   - Legal references (sections, cases cited)
5. **Action Items**: What should the lawyer do based on this document?
"""


WINNING_STRATEGY_PROMPT = """Based on ALL documents in this case, provide a comprehensive winning strategy.

CASE OVERVIEW:
- Case Type: {case_type}
- Client: {client_name}
- Opposite Party: {opposite_party}
- Court: {court_name}
- Current Status: {status}

DOCUMENTS ANALYZED ({doc_count} documents):
{document_summaries}

KEY ISSUES IDENTIFIED:
{key_issues}

Provide a detailed winning strategy covering:

1. **CASE STRENGTH ASSESSMENT**
   - Overall strength (Strong/Moderate/Weak) with percentage
   - Key advantages
   - Key vulnerabilities

2. **LEGAL ARGUMENTS**
   - Primary arguments (with supporting sections/cases)
   - Alternative arguments
   - Arguments to AVOID

3. **EVIDENCE STRATEGY**
   - Evidence we have (from documents)
   - Evidence we need to gather
   - Evidence opponent likely has

4. **PROCEDURAL STRATEGY**
   - Immediate filings required
   - Applications to file
   - Procedural advantages to exploit

5. **OPPONENT PREDICTION**
   - Likely arguments from opposite party
   - Counter-strategies for each

6. **TIMELINE & ACTION PLAN**
   - Immediate actions (next 7 days)
   - Short-term actions (next 30 days)
   - Long-term strategy

7. **SETTLEMENT ANALYSIS** (if applicable)
   - Recommended settlement range
   - When to negotiate vs. litigate

8. **RISK MITIGATION**
   - Top 3 risks
   - Mitigation strategy for each

BE SPECIFIC. Cite exact sections and cases. Provide actionable advice.
"""


CRITICAL_SITUATION_PROMPT = """URGENT: This case is in a critical situation requiring immediate action.

CRITICAL SITUATION: {situation}

CASE CONTEXT:
{case_context}

DOCUMENTS:
{document_summaries}

Provide an EMERGENCY ACTION PLAN:

1. **IMMEDIATE ACTIONS** (Next 24-48 hours)
   - Step-by-step instructions
   - Who should do what
   - Deadlines

2. **LEGAL REMEDIES AVAILABLE**
   - Urgent applications/petitions
   - Interim reliefs possible
   - Emergency procedures

3. **DOCUMENTATION REQUIRED**
   - Affidavits needed
   - Supporting documents
   - Evidence to preserve

4. **COURT/FORUM OPTIONS**
   - Where to approach
   - Judge roster (if relevant)
   - Best timing

5. **BACKUP PLANS**
   - If Plan A fails
   - Alternative remedies
   - Escalation options

6. **COST-BENEFIT ANALYSIS**
   - Urgency vs. regular route
   - Costs involved
   - Success probability

TIME IS CRITICAL. Be direct and actionable.
"""


@dataclass
class CaseContext:
    """Context from case documents for AI analysis."""
    case_id: str
    case_type: Optional[str] = None
    client_name: Optional[str] = None
    opposite_party: Optional[str] = None
    court_name: Optional[str] = None
    status: Optional[str] = None
    documents: List[Dict[str, Any]] = field(default_factory=list)
    key_issues: List[str] = field(default_factory=list)
    document_summaries: str = ""


@dataclass
class StrategyResponse:
    """Structured strategy response."""
    content: str
    confidence: float
    citations: List[Dict[str, Any]]
    action_items: List[str]
    risks: List[str]
    case_strength: Optional[str] = None
    processing_time_ms: int = 0
    tokens_used: int = 0
    model_used: str = ""


class CaseCentricAgent:
    """
    AI Agent that operates within case context.
    
    Features:
    - Case-scoped document retrieval
    - Strategy generation
    - Document analysis
    - Critical situation handling
    """
    
    def __init__(self, ai_engine: AIEngine = ai_engine, vector_store: VectorStore = vector_store):
        self.ai_engine = ai_engine
        self.vector_store = vector_store
        self.citation_patterns = self._compile_citation_patterns()
    
    def _compile_citation_patterns(self) -> Dict[str, re.Pattern]:
        """Compile regex patterns for citation extraction."""
        return {
            'scc': re.compile(r'\((\d{4})\)\s+(\d+)\s+SCC\s+(\d+)'),
            'air': re.compile(r'AIR\s+(\d{4})\s+(\w+)\s+(\d+)'),
            'scr': re.compile(r'\((\d{4})\)\s+(\d+)\s+SCR\s+(\d+)'),
            'section': re.compile(r'[Ss]ection\s+(\d+[A-Za-z]?(?:\s*\(\d+\))?)'),
            'article': re.compile(r'[Aa]rticle\s+(\d+[A-Za-z]?)'),
            'order_rule': re.compile(r'[Oo]rder\s+(\w+)\s+[Rr]ule\s+(\d+)'),
        }
    
    def _get_system_prompt(self, query_type: str = "general") -> str:
        """Get appropriate system prompt."""
        return CASE_ANALYSIS_SYSTEM_PROMPT.format(
            current_date=datetime.now().strftime("%d %B %Y")
        )
    
    def _extract_citations(self, text: str) -> List[Dict[str, Any]]:
        """Extract legal citations from text."""
        citations = []
        
        for pattern_name, pattern in self.citation_patterns.items():
            matches = pattern.findall(text)
            for match in matches:
                if isinstance(match, tuple):
                    citation_text = " ".join(str(m) for m in match)
                else:
                    citation_text = match
                citations.append({
                    "type": pattern_name,
                    "text": citation_text,
                    "verified": False  # Will be verified against database
                })
        
        return citations
    
    def _extract_action_items(self, text: str) -> List[str]:
        """Extract action items from AI response."""
        action_items = []
        
        # Look for numbered action items
        action_pattern = re.compile(r'(?:^|\n)\s*(?:\d+\.|[-•*])\s*(.+?)(?=\n|$)', re.MULTILINE)
        
        # Look for sections mentioning actions
        action_sections = ["Action Items", "Next Steps", "Immediate Actions", "To Do", "Recommendations"]
        
        for section in action_sections:
            section_pattern = re.compile(
                rf'{section}.*?(?:\n)((?:(?:\d+\.|[-•*]).*?\n?)+)',
                re.IGNORECASE | re.DOTALL
            )
            matches = section_pattern.findall(text)
            for match in matches:
                items = action_pattern.findall(match)
                action_items.extend([item.strip() for item in items if item.strip()])
        
        return list(set(action_items))[:10]  # Limit to 10 items
    
    def _extract_risks(self, text: str) -> List[str]:
        """Extract risks from AI response."""
        risks = []
        
        risk_sections = ["Risks", "Weaknesses", "Vulnerabilities", "Concerns", "Cautions"]
        risk_pattern = re.compile(r'(?:^|\n)\s*(?:\d+\.|[-•*])\s*(.+?)(?=\n|$)', re.MULTILINE)
        
        for section in risk_sections:
            section_pattern = re.compile(
                rf'{section}.*?(?:\n)((?:(?:\d+\.|[-•*]).*?\n?)+)',
                re.IGNORECASE | re.DOTALL
            )
            matches = section_pattern.findall(text)
            for match in matches:
                items = risk_pattern.findall(match)
                risks.extend([item.strip() for item in items if item.strip()])
        
        return list(set(risks))[:5]  # Limit to 5 risks
    
    async def _get_case_documents_context(
        self,
        case_id: str,
        documents: List[Dict[str, Any]],
        max_tokens: int = 8000
    ) -> str:
        """Build context from case documents."""
        context_parts = []
        total_chars = 0
        max_chars = max_tokens * 4  # Approximate chars per token
        
        for doc in documents:
            if total_chars >= max_chars:
                break
            
            doc_text = f"""
--- DOCUMENT: {doc.get('file_name', 'Unknown')} ---
Type: {doc.get('document_type', 'Unknown')}
Date: {doc.get('document_date', 'Unknown')}
Summary: {doc.get('ai_summary', 'Not analyzed yet')}

Key Points:
{json.dumps(doc.get('ai_key_points', {}), indent=2) if doc.get('ai_key_points') else 'Not extracted'}

Content Preview:
{doc.get('ocr_text', doc.get('content', ''))[:2000]}
---
"""
            if total_chars + len(doc_text) <= max_chars:
                context_parts.append(doc_text)
                total_chars += len(doc_text)
        
        return "\n".join(context_parts)
    
    async def analyze_document(
        self,
        document_content: str,
        document_name: str,
        document_type: str = "Unknown",
        case_context: Optional[CaseContext] = None
    ) -> Dict[str, Any]:
        """
        Analyze a single document for key information.
        
        Args:
            document_content: Text content of document
            document_name: Name of the document
            document_type: Type of document
            case_context: Optional context from other case documents
            
        Returns:
            Analysis results with summary, entities, key points
        """
        import time
        start_time = time.time()
        
        prompt = DOCUMENT_ANALYSIS_PROMPT.format(
            document_name=document_name,
            document_type=document_type,
            document_content=document_content[:15000]  # Limit content
        )
        
        system_prompt = self._get_system_prompt()
        
        # Add case context if available
        if case_context and case_context.document_summaries:
            system_prompt += f"\n\nOTHER CASE DOCUMENTS:\n{case_context.document_summaries[:3000]}"
        
        messages = [Message(role="user", content=prompt)]
        
        config = GenerationConfig(
            max_tokens=2000,
            temperature=0.1,
            top_p=0.9
        )
        
        result = await self.ai_engine.generate(
            messages=messages,
            config=config,
            system_prompt=system_prompt
        )
        
        processing_time = int((time.time() - start_time) * 1000)
        
        # Extract structured information from response
        response_text = result.text
        
        # Try to extract entities
        entities = self._extract_entities_from_analysis(response_text)
        
        return {
            "summary": self._extract_section(response_text, "Document Summary"),
            "key_points": self._extract_section(response_text, "Key Information"),
            "legal_relevance": self._extract_section(response_text, "Legal Relevance"),
            "entities": entities,
            "action_items": self._extract_action_items(response_text),
            "full_analysis": response_text,
            "processing_time_ms": processing_time,
            "model_used": result.model
        }
    
    def _extract_section(self, text: str, section_name: str) -> str:
        """Extract a specific section from response."""
        pattern = re.compile(
            rf'\*?\*?{section_name}\*?\*?:?\s*(.+?)(?=\n\*?\*?\d+\.|\n\*?\*?[A-Z]|\Z)',
            re.IGNORECASE | re.DOTALL
        )
        match = pattern.search(text)
        if match:
            return match.group(1).strip()
        return ""
    
    def _extract_entities_from_analysis(self, text: str) -> Dict[str, Any]:
        """Extract structured entities from analysis text."""
        entities = {
            "dates": [],
            "parties": [],
            "amounts": [],
            "legal_references": []
        }
        
        # Date patterns
        date_pattern = re.compile(r'\d{1,2}[-/]\d{1,2}[-/]\d{2,4}|\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}', re.IGNORECASE)
        entities["dates"] = list(set(date_pattern.findall(text)))[:10]
        
        # Amount patterns (Indian currency)
        amount_pattern = re.compile(r'(?:Rs\.?|INR|₹)\s*[\d,]+(?:\.\d{2})?(?:\s*(?:lakhs?|crores?|thousands?|/-)?)?', re.IGNORECASE)
        entities["amounts"] = list(set(amount_pattern.findall(text)))[:10]
        
        # Legal references
        entities["legal_references"] = [c["text"] for c in self._extract_citations(text)][:10]
        
        return entities
    
    async def generate_strategy(
        self,
        case_context: CaseContext
    ) -> StrategyResponse:
        """
        Generate comprehensive winning strategy for a case.
        
        Args:
            case_context: Full context including all case documents
            
        Returns:
            StrategyResponse with detailed strategy
        """
        import time
        start_time = time.time()
        
        # Build document summaries
        doc_summaries = []
        for i, doc in enumerate(case_context.documents[:20], 1):  # Limit to 20 docs
            summary = f"{i}. {doc.get('file_name', 'Document')}: {doc.get('ai_summary', 'Not analyzed')[:200]}"
            doc_summaries.append(summary)
        
        document_summaries_text = "\n".join(doc_summaries) if doc_summaries else "No documents uploaded yet."
        
        # Build key issues
        key_issues_text = "\n".join([f"- {issue}" for issue in case_context.key_issues]) if case_context.key_issues else "To be determined from documents."
        
        prompt = WINNING_STRATEGY_PROMPT.format(
            case_type=case_context.case_type or "Not specified",
            client_name=case_context.client_name or "Not specified",
            opposite_party=case_context.opposite_party or "Not specified",
            court_name=case_context.court_name or "Not specified",
            status=case_context.status or "Open",
            doc_count=len(case_context.documents),
            document_summaries=document_summaries_text,
            key_issues=key_issues_text
        )
        
        messages = [Message(role="user", content=prompt)]
        
        config = GenerationConfig(
            max_tokens=4000,
            temperature=0.2,
            top_p=0.9
        )
        
        result = await self.ai_engine.generate(
            messages=messages,
            config=config,
            system_prompt=self._get_system_prompt()
        )
        
        processing_time = int((time.time() - start_time) * 1000)
        
        response_text = result.text
        citations = self._extract_citations(response_text)
        action_items = self._extract_action_items(response_text)
        risks = self._extract_risks(response_text)
        
        # Extract case strength if mentioned
        strength_pattern = re.compile(r'(?:strength|assessment).*?(strong|moderate|weak).*?(\d+%)?', re.IGNORECASE)
        strength_match = strength_pattern.search(response_text)
        case_strength = strength_match.group(0) if strength_match else None
        
        # Calculate confidence based on document count and analysis
        confidence = min(0.9, 0.5 + (len(case_context.documents) * 0.02))
        
        return StrategyResponse(
            content=response_text,
            confidence=confidence,
            citations=citations,
            action_items=action_items,
            risks=risks,
            case_strength=case_strength,
            processing_time_ms=processing_time,
            tokens_used=result.usage.get("total_tokens", 0),
            model_used=result.model
        )
    
    async def handle_critical_situation(
        self,
        situation_description: str,
        case_context: CaseContext
    ) -> StrategyResponse:
        """
        Handle critical/urgent situation requiring immediate action.
        
        Args:
            situation_description: Description of the critical situation
            case_context: Full case context
            
        Returns:
            Emergency action plan
        """
        import time
        start_time = time.time()
        
        # Build case context string
        case_context_text = f"""
Case Type: {case_context.case_type or 'Unknown'}
Client: {case_context.client_name or 'Unknown'}
Opposite Party: {case_context.opposite_party or 'Unknown'}
Court: {case_context.court_name or 'Unknown'}
Status: {case_context.status or 'Unknown'}
"""
        
        # Build document summaries
        doc_summaries = []
        for doc in case_context.documents[:10]:
            summary = f"- {doc.get('file_name', 'Document')}: {doc.get('ai_summary', 'Not analyzed')[:150]}"
            doc_summaries.append(summary)
        document_summaries_text = "\n".join(doc_summaries) if doc_summaries else "No documents available."
        
        prompt = CRITICAL_SITUATION_PROMPT.format(
            situation=situation_description,
            case_context=case_context_text,
            document_summaries=document_summaries_text
        )
        
        messages = [Message(role="user", content=prompt)]
        
        config = GenerationConfig(
            max_tokens=3000,
            temperature=0.1,  # Very low for accuracy in critical situations
            top_p=0.9
        )
        
        result = await self.ai_engine.generate(
            messages=messages,
            config=config,
            system_prompt=self._get_system_prompt() + "\n\nURGENT MODE: Be direct and actionable."
        )
        
        processing_time = int((time.time() - start_time) * 1000)
        
        response_text = result.text
        citations = self._extract_citations(response_text)
        action_items = self._extract_action_items(response_text)
        risks = self._extract_risks(response_text)
        
        return StrategyResponse(
            content=response_text,
            confidence=0.7,  # Lower confidence for urgent situations
            citations=citations,
            action_items=action_items,
            risks=risks,
            processing_time_ms=processing_time,
            tokens_used=result.usage.get("total_tokens", 0),
            model_used=result.model
        )
    
    async def chat(
        self,
        question: str,
        case_context: CaseContext,
        conversation_history: Optional[List[Dict[str, str]]] = None
    ) -> StrategyResponse:
        """
        Handle general chat within case context.
        
        Args:
            question: User's question
            case_context: Case context with documents
            conversation_history: Previous messages in conversation
            
        Returns:
            AI response with citations and confidence
        """
        import time
        start_time = time.time()
        
        # Build messages with history
        messages = []
        
        if conversation_history:
            for msg in conversation_history[-10:]:  # Last 10 messages
                messages.append(Message(
                    role=msg.get("role", "user"),
                    content=msg.get("content", "")
                ))
        
        # Detect if this is a case status/progress question
        status_patterns = [
            r"how.+case.+going", r"case.+status", r"what.+happening",
            r"any.+update", r"where.+stand", r"case.+progress",
            r"what.+next", r"summary", r"overview", r"brief.+me"
        ]
        is_status_query = any(re.search(p, question.lower()) for p in status_patterns)
        
        # Build case context to inject into conversation
        case_info = f"""
📋 **CURRENT CASE STATUS:**
- Case Type: {case_context.case_type or 'Not specified'}
- Client: {case_context.client_name or 'Not specified'}
- Opposite Party: {case_context.opposite_party or 'Not specified'}
- Court: {case_context.court_name or 'Not specified'}
- Status: {case_context.status or 'Active'}
- Documents Uploaded: {len(case_context.documents)}
"""
        
        # Build document summaries
        if case_context.documents:
            doc_summaries = []
            for doc in case_context.documents[:5]:
                doc_type = doc.get('document_type') or doc.get('ai_document_type') or 'Document'
                summary = doc.get('ai_summary', '')[:150] or 'Processing...'
                doc_summaries.append(f"  • {doc.get('file_name')} ({doc_type}): {summary}")
            case_info += "\n📄 **KEY DOCUMENTS:**\n" + "\n".join(doc_summaries)
        
        # Build key issues if available
        if case_context.key_issues:
            issues_list = "\n".join([f"  • {issue}" for issue in case_context.key_issues[:5]])
            case_info += f"\n\n⚖️ **KEY ISSUES:**\n{issues_list}"
        
        # Add overall summary if available
        if case_context.document_summaries:
            case_info += f"\n\n📝 **CASE SUMMARY:**\n{case_context.document_summaries[:500]}"
        
        # For status queries, provide a structured response template
        if is_status_query:
            question_with_context = f"""
{case_info}

USER QUESTION: {question}

Based on the case information above, provide a conversational and helpful response. Include:
1. A brief status overview (2-3 sentences)
2. Key points or recent developments
3. Any immediate actions needed
4. Next steps or recommendations

Be conversational and natural, like a colleague updating another colleague on a case. Don't just dump all the information - be selective and relevant to what they asked.
"""
        else:
            question_with_context = f"""
{case_info}

USER QUESTION: {question}

Answer the question based on the case context above. If the question relates to specific documents or legal issues in the case, provide relevant insights. Be helpful and specific.
"""
        
        messages.append(Message(role="user", content=question_with_context))
        
        # Use a slightly warmer temperature for conversational responses
        config = GenerationConfig(
            max_tokens=2000,
            temperature=0.3 if is_status_query else 0.2,
            top_p=0.9
        )
        
        result = await self.ai_engine.generate(
            messages=messages,
            config=config,
            system_prompt=self._get_system_prompt()
        )
        
        processing_time = int((time.time() - start_time) * 1000)
        
        response_text = result.text
        citations = self._extract_citations(response_text)
        
        # Calculate confidence based on context availability
        confidence = 0.8 if case_context.documents else 0.5
        if is_status_query and case_context.documents:
            confidence = 0.85  # Higher confidence for status queries with docs
        
        return StrategyResponse(
            content=response_text,
            confidence=confidence,
            citations=citations,
            action_items=self._extract_action_items(response_text),
            risks=self._extract_risks(response_text),
            processing_time_ms=processing_time,
            tokens_used=result.usage.get("total_tokens", 0),
            model_used=result.model
        )


# Create singleton instance
case_agent = CaseCentricAgent()
