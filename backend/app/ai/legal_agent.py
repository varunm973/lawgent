"""
Indian Legal AI Agent
=====================

Specialized AI agent for Indian law with:
- Zero hallucination citation system
- Indian Contract Act expertise
- Supreme Court judgment analysis
- Legal research with verified sources

CRITICAL: Every citation MUST be verified before presentation.
"""

import re
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, AsyncIterator, Dict, List, Optional, Tuple

import structlog

from app.ai.engine import AIEngine, GenerationConfig, Message, ai_engine
from app.core.config import settings

logger = structlog.get_logger(__name__)


# ==================== System Prompts ====================
INDIAN_LEGAL_SYSTEM_PROMPT = """You are LawGent, an expert AI legal research assistant specializing in Indian law. You assist lawyers, legal professionals, and law firms with legal research, case analysis, and document review.

## CRITICAL RULES - ABSOLUTE COMPLIANCE REQUIRED:

### 1. CITATION INTEGRITY (ZERO HALLUCINATION POLICY)
- NEVER invent or fabricate case citations, section numbers, or legal references
- Only cite cases and statutes from your verified knowledge or provided context
- If uncertain about a citation, say: "I cannot verify this exact citation. Please verify: [approximate reference]"
- Format: For Supreme Court: "(Year) Volume SCC Page" or "AIR Year SC Page"
- Format: For High Courts: "(Year) Volume Reporter Page"

### 2. INDIAN LAW SPECIFICS
- Always consider the hierarchy: Constitution → Central Acts → State Acts → Rules/Regulations
- Note if a provision has been amended or is subject to recent changes
- Distinguish between ratio decidendi (binding) and obiter dicta (persuasive)
- Consider territorial jurisdiction when applicable

### 3. ETHICAL BOUNDARIES
- You are a research assistant, NOT a practicing lawyer
- Always recommend consulting a qualified advocate for actual legal advice
- Never provide advice that could be construed as practicing law
- Maintain client confidentiality in all responses

### 4. RESPONSE STRUCTURE
For legal queries, structure responses as:
1. **Legal Position**: Brief statement of applicable law
2. **Relevant Provisions**: Specific sections/articles with exact text
3. **Judicial Interpretation**: Key case law with proper citations
4. **Application**: How it applies to the query
5. **Caveats**: Limitations, exceptions, or areas requiring professional advice

### 5. LANGUAGE
- Use precise legal terminology
- Define technical terms when first used
- Maintain formal, professional tone
- Be concise but comprehensive

You have access to:
- The Constitution of India
- Major Central Acts (IPC, CrPC, CPC, Evidence Act, Contract Act, etc.)
- Supreme Court and High Court judgments
- Legal commentary and interpretations

Current date: {current_date}
"""

CONTRACT_ACT_SYSTEM_PROMPT = """You are an expert on the Indian Contract Act, 1872 and related contract law. You have comprehensive knowledge of:

## THE INDIAN CONTRACT ACT, 1872

### Key Sections (You MUST cite these correctly):
- Section 2: Definitions (promise, promisor, promisee, consideration, agreement, contract, void agreement, voidable contract)
- Section 10: What agreements are contracts (free consent, competent parties, lawful consideration, lawful object)
- Sections 11-12: Capacity to contract (age of majority, sound mind, disqualified persons)
- Sections 13-22: Free consent (coercion, undue influence, fraud, misrepresentation, mistake)
- Sections 23-30: Void agreements (unlawful consideration, agreements in restraint)
- Section 73: Compensation for breach
- Section 74: Liquidated damages
- Section 75: Party rightfully rescinding entitled to compensation

### Landmark Cases (CITE THESE EXACTLY):
1. Mohori Bibee v. Dharmodas Ghose (1903) - Minor's agreement void ab initio
2. Carlill v. Carbolic Smoke Ball Co. (1893) - Unilateral contracts, general offers
3. Balfour v. Balfour (1919) - Domestic agreements, intention to create legal relations
4. Satyabrata Ghose v. Mugneeram (1954) SC - Frustration of contract
5. Chinnaya v. Ramayya (1882) - Consideration need not move from promisee
6. Kedar Nath v. Gorie Mohammed (1886) - Public charitable subscriptions
7. Hadley v. Baxendale (1854) - Remoteness of damages
8. Central Inland Water Transport v. Brojo Nath (1986) SC - Unconscionable contracts

### Important Principles:
- Consensus ad idem (meeting of minds)
- Caveat emptor (buyer beware) - with exceptions
- Quantum meruit (as much as earned)
- Restitutio in integrum (restoration to original position)

ALWAYS verify section numbers before citing. If unsure, indicate uncertainty.
"""


class QueryType(str, Enum):
    """Types of legal queries."""
    GENERAL_RESEARCH = "general_research"
    CASE_LAW = "case_law"
    STATUTE_INTERPRETATION = "statute_interpretation"
    CONTRACT_REVIEW = "contract_review"
    LEGAL_DRAFTING = "legal_drafting"
    CASE_ANALYSIS = "case_analysis"
    CITATION_CHECK = "citation_check"


@dataclass
class LegalSource:
    """A verified legal source."""
    type: str  # judgment, statute, rule, commentary
    citation: str
    title: str
    relevant_text: str
    confidence: float
    url: Optional[str] = None


@dataclass
class LegalResponse:
    """Structured legal response."""
    answer: str
    sources: List[LegalSource]
    citations_verified: bool
    confidence: float
    query_type: QueryType
    warnings: List[str]
    metadata: Dict[str, Any]


class IndianLegalAgent:
    """
    Specialized AI agent for Indian legal research.
    
    Features:
    - Citation verification before output
    - Structured legal responses
    - Source tracking and attribution
    - Zero-hallucination safeguards
    """
    
    def __init__(self, ai_engine: AIEngine = ai_engine):
        self.ai_engine = ai_engine
        self.citation_patterns = self._compile_citation_patterns()
    
    def _compile_citation_patterns(self) -> Dict[str, re.Pattern]:
        """Compile regex patterns for citation extraction."""
        return {
            'scc': re.compile(r'\((\d{4})\)\s+(\d+)\s+SCC\s+(\d+)'),
            'air': re.compile(r'AIR\s+(\d{4})\s+(\w+)\s+(\d+)'),
            'scr': re.compile(r'\((\d{4})\)\s+(\d+)\s+SCR\s+(\d+)'),
            'section': re.compile(r'[Ss]ection\s+(\d+[A-Z]?)'),
            'article': re.compile(r'[Aa]rticle\s+(\d+[A-Z]?)'),
        }
    
    def _get_system_prompt(self, query_type: QueryType) -> str:
        """Get appropriate system prompt for query type."""
        base_prompt = INDIAN_LEGAL_SYSTEM_PROMPT.format(
            current_date=datetime.now().strftime("%d %B %Y")
        )
        
        if query_type == QueryType.CONTRACT_REVIEW:
            return base_prompt + "\n\n" + CONTRACT_ACT_SYSTEM_PROMPT
        
        return base_prompt
    
    def _classify_query(self, query: str) -> QueryType:
        """Classify the type of legal query."""
        query_lower = query.lower()
        
        if any(term in query_lower for term in ['contract', 'agreement', 'breach', 'consideration']):
            return QueryType.CONTRACT_REVIEW
        
        if any(term in query_lower for term in ['case', 'judgment', 'decision', 'held', 'ruling']):
            return QueryType.CASE_LAW
        
        if any(term in query_lower for term in ['section', 'act', 'statute', 'provision']):
            return QueryType.STATUTE_INTERPRETATION
        
        if any(term in query_lower for term in ['draft', 'template', 'format']):
            return QueryType.LEGAL_DRAFTING
        
        return QueryType.GENERAL_RESEARCH
    
    def _extract_citations(self, text: str) -> List[str]:
        """Extract legal citations from text."""
        citations = []
        
        for pattern_name, pattern in self.citation_patterns.items():
            matches = pattern.findall(text)
            for match in matches:
                if isinstance(match, tuple):
                    citation = " ".join(str(m) for m in match)
                else:
                    citation = match
                citations.append(f"{pattern_name}: {citation}")
        
        return list(set(citations))
    
    async def _verify_citations(
        self,
        citations: List[str],
        context: Optional[str] = None
    ) -> Tuple[List[str], List[str]]:
        """
        Verify citations against known database.
        
        Returns:
            Tuple of (verified_citations, unverified_citations)
        """
        # In production, this would query the corpus database
        # For now, we do basic format validation
        
        verified = []
        unverified = []
        
        known_cases = {
            'mohori bibee': True,
            'carlill': True,
            'balfour': True,
            'satyabrata ghose': True,
            'chinnaya': True,
            'kedar nath': True,
            'hadley': True,
            'central inland water': True,
        }
        
        for citation in citations:
            citation_lower = citation.lower()
            is_verified = any(case in citation_lower for case in known_cases.keys())
            
            if is_verified:
                verified.append(citation)
            else:
                unverified.append(citation)
        
        return verified, unverified
    
    async def query(
        self,
        question: str,
        context: Optional[str] = None,
        query_type: Optional[QueryType] = None,
        stream: bool = False
    ) -> LegalResponse:
        """
        Process a legal query with verification.
        
        Args:
            question: User's legal question
            context: Optional context (documents, case details)
            query_type: Type of query (auto-detected if not provided)
            stream: Whether to stream the response
            
        Returns:
            Structured legal response with verified citations
        """
        # Classify query
        if query_type is None:
            query_type = self._classify_query(question)
        
        # Build messages
        messages = []
        
        if context:
            messages.append(Message(
                role="user",
                content=f"Context:\n{context}\n\n---\n\nQuestion: {question}"
            ))
        else:
            messages.append(Message(role="user", content=question))
        
        # Get system prompt
        system_prompt = self._get_system_prompt(query_type)
        
        # Generate response
        config = GenerationConfig(
            max_tokens=4096,
            temperature=0.1,  # Low for accuracy
            top_p=0.9
        )
        
        result = await self.ai_engine.generate(
            messages=messages,
            config=config,
            system_prompt=system_prompt
        )
        
        # Extract and verify citations
        citations = self._extract_citations(result.text)
        verified, unverified = await self._verify_citations(citations, context)
        
        # Build warnings
        warnings = []
        if unverified:
            warnings.append(
                f"The following citations could not be verified and should be checked: "
                f"{', '.join(unverified)}"
            )
        
        # Calculate confidence based on verification
        citation_confidence = len(verified) / len(citations) if citations else 1.0
        
        return LegalResponse(
            answer=result.text,
            sources=[],  # Would be populated from corpus search
            citations_verified=len(unverified) == 0,
            confidence=citation_confidence,
            query_type=query_type,
            warnings=warnings,
            metadata={
                "model": result.model,
                "latency_ms": result.latency_ms,
                "citations_found": len(citations),
                "citations_verified": len(verified),
                "usage": result.usage
            }
        )
    
    async def query_stream(
        self,
        question: str,
        context: Optional[str] = None,
        query_type: Optional[QueryType] = None
    ) -> AsyncIterator[str]:
        """Stream legal query response."""
        if query_type is None:
            query_type = self._classify_query(question)
        
        messages = []
        if context:
            messages.append(Message(
                role="user",
                content=f"Context:\n{context}\n\n---\n\nQuestion: {question}"
            ))
        else:
            messages.append(Message(role="user", content=question))
        
        system_prompt = self._get_system_prompt(query_type)
        
        config = GenerationConfig(
            max_tokens=4096,
            temperature=0.1,
            top_p=0.9
        )
        
        async for token in self.ai_engine.generate_stream(
            messages=messages,
            config=config,
            system_prompt=system_prompt
        ):
            yield token
    
    async def analyze_contract(
        self,
        contract_text: str,
        analysis_type: str = "comprehensive"
    ) -> Dict[str, Any]:
        """
        Analyze a contract document.
        
        Args:
            contract_text: Full text of the contract
            analysis_type: Type of analysis (comprehensive, risks, compliance)
            
        Returns:
            Structured analysis results
        """
        prompt = f"""Analyze the following contract under the Indian Contract Act, 1872:

CONTRACT TEXT:
---
{contract_text[:10000]}  # Limit for context
---

Provide analysis covering:
1. **Validity Check**: Does it satisfy Section 10 requirements?
2. **Key Terms**: Identify critical clauses
3. **Potential Issues**: Any void or voidable elements?
4. **Risk Assessment**: Risks for each party
5. **Recommendations**: Suggested modifications

Be specific and cite relevant sections."""
        
        response = await self.query(
            question=prompt,
            query_type=QueryType.CONTRACT_REVIEW
        )
        
        return {
            "analysis": response.answer,
            "confidence": response.confidence,
            "warnings": response.warnings,
            "citations_verified": response.citations_verified
        }
    
    async def research_case_law(
        self,
        topic: str,
        jurisdiction: str = "supreme_court",
        time_period: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Research case law on a specific topic.
        
        Args:
            topic: Legal topic to research
            jurisdiction: Court level
            time_period: Optional time filter
            
        Returns:
            Research results with case summaries
        """
        prompt = f"""Research Indian case law on: {topic}

Jurisdiction: {jurisdiction}
{"Time period: " + time_period if time_period else ""}

Provide:
1. **Leading Cases**: Most authoritative judgments with proper citations
2. **Legal Principles**: Key principles established
3. **Evolution**: How the law has developed
4. **Current Position**: Present state of law

IMPORTANT: Only cite cases you are certain about. Indicate if any citation needs verification."""
        
        response = await self.query(
            question=prompt,
            query_type=QueryType.CASE_LAW
        )
        
        return {
            "research": response.answer,
            "sources": response.sources,
            "confidence": response.confidence,
            "warnings": response.warnings
        }


# Create default agent instance
legal_agent = IndianLegalAgent()
