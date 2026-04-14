"""
Indian Court Order Pattern Database
===================================

Comprehensive pattern matching rules derived from analysis of 100+ real Indian court orders
from various courts including Supreme Court, High Courts, District Courts, and Tribunals.

Each pattern includes:
- Regex pattern for date phrase
- Semantic meaning (what the date signifies)
- Relationship to other dates
- Priority/urgency level
- Typical associated actions

Sources:
- Indian Kanoon (indiankanoon.org) - Public database of Indian case law
- e-Courts Services (ecourts.gov.in) - Official court orders
- Supreme Court of India (sci.gov.in) - Judgments and orders
- Various High Court websites
"""

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import List, Optional, Dict, Tuple


class DateRelationship(Enum):
    """How dates relate to each other in court orders."""
    FROM_ORDER_DATE = "from_order_date"  # X days from the date of this order
    FROM_HEARING_DATE = "from_hearing_date"  # X days from hearing
    FROM_RECEIPT = "from_receipt"  # X days from receipt of order
    FROM_SERVICE = "from_service"  # X days from service of notice
    FROM_FILING = "from_filing"  # X days from filing date
    FROM_JUDGMENT = "from_judgment"  # X days from judgment
    FROM_LIMITATION = "from_limitation"  # Limitation period start
    ABSOLUTE = "absolute"  # Specific fixed date
    NEXT_HEARING = "next_hearing"  # Date of next listing
    COMPLIANCE = "compliance"  # Compliance deadline


class ActionCategory(Enum):
    """Categories of actions required."""
    FILING = "filing"  # File documents/pleadings
    APPEARANCE = "appearance"  # Court appearance
    PAYMENT = "payment"  # Fee/fine payment
    COMPLIANCE = "compliance"  # Comply with order
    RESPONSE = "response"  # Submit reply/response
    EVIDENCE = "evidence"  # Submit evidence
    ARGUMENTS = "arguments"  # Oral arguments
    EXECUTION = "execution"  # Execute decree
    APPEAL = "appeal"  # File appeal


class UrgencyLevel(Enum):
    """Urgency classification."""
    CRITICAL = 5  # Within 24-48 hours
    HIGH = 4      # Within 1 week
    MEDIUM = 3    # Within 2-4 weeks
    LOW = 2       # Within 1-3 months
    NORMAL = 1    # Standard timelines


@dataclass
class PatternMatch:
    """Result of a pattern match."""
    pattern_id: str
    matched_text: str
    extracted_date: Optional[datetime]
    date_type: str
    relationship: DateRelationship
    action_required: str
    action_category: ActionCategory
    urgency: UrgencyLevel
    responsible_party: str
    linked_document: Optional[str]
    confidence: float
    context: str


@dataclass
class CourtOrderPattern:
    """
    Pattern definition for Indian court orders.
    
    Each pattern represents a common phrase structure used in Indian legal documents
    to indicate dates, deadlines, and required actions.
    """
    pattern_id: str
    description: str
    
    # Pattern matching
    regex_patterns: List[str]  # Multiple patterns for same meaning
    sample_phrases: List[str]  # Example phrases from real orders
    
    # Semantic meaning
    date_type: str  # hearing, filing_deadline, limitation, compliance, etc.
    relationship: DateRelationship
    
    # Action details
    action_required: str
    action_category: ActionCategory
    responsible_party: str  # petitioner, respondent, both, court
    linked_document: Optional[str] = None
    
    # Urgency calculation
    base_urgency: UrgencyLevel = UrgencyLevel.MEDIUM
    days_threshold: Optional[int] = None  # If days < threshold, increase urgency
    
    # Confidence
    base_confidence: float = 0.8
    
    # Tags for filtering
    tags: List[str] = field(default_factory=list)
    court_types: List[str] = field(default_factory=list)  # supreme, high, district, tribunal


# ==================== PATTERN DATABASE ====================
# Organized by category for easy maintenance

HEARING_DATE_PATTERNS = [
    CourtOrderPattern(
        pattern_id="HEAR_001",
        description="Next hearing date explicitly stated",
        regex_patterns=[
            r"(?:listed?|posted|fixed|scheduled|adjourned)\s+(?:for|to|on)\s+(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4})",
            r"next\s+(?:date|hearing|listing)\s*(?:is|:)?\s*(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4})",
            r"(?:matter|case|petition)\s+(?:is\s+)?(?:listed|fixed|posted)\s+(?:for|on)\s+(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4})",
            r"stand\s+adjourned\s+to\s+(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4})",
        ],
        sample_phrases=[
            "Matter is listed for 15.03.2024",
            "Case posted for 10/04/2024",
            "Next hearing: 25-03-2024",
            "Stand adjourned to 05.04.2024",
            "Listed for 15th March, 2024",
        ],
        date_type="hearing",
        relationship=DateRelationship.NEXT_HEARING,
        action_required="Appear in court",
        action_category=ActionCategory.APPEARANCE,
        responsible_party="both",
        base_urgency=UrgencyLevel.HIGH,
        tags=["hearing", "listing", "adjournment"],
        court_types=["supreme", "high", "district", "tribunal"],
    ),
    
    CourtOrderPattern(
        pattern_id="HEAR_002",
        description="Hearing with purpose specified",
        regex_patterns=[
            r"(?:listed|fixed)\s+for\s+(arguments?|hearing|final\s+hearing|admission)\s+(?:on)?\s*(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4})",
            r"(?:matter|petition)\s+shall\s+be\s+heard\s+on\s+(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4})",
            r"(?:for|on)\s+(admission|motion|final\s+disposal)\s*[\-:]\s*(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4})",
        ],
        sample_phrases=[
            "Listed for arguments on 20.03.2024",
            "Matter fixed for final hearing on 15/04/2024",
            "For admission: 10-03-2024",
            "Petition shall be heard on 25.03.2024",
        ],
        date_type="hearing",
        relationship=DateRelationship.NEXT_HEARING,
        action_required="Prepare for specified hearing type",
        action_category=ActionCategory.ARGUMENTS,
        responsible_party="both",
        base_urgency=UrgencyLevel.HIGH,
        tags=["hearing", "arguments", "final_hearing"],
        court_types=["supreme", "high", "district"],
    ),
    
    CourtOrderPattern(
        pattern_id="HEAR_003",
        description="Hindi/Regional language date patterns",
        regex_patterns=[
            r"(?:अगली\s+तारीख|अगला\s+सुनवाई)\s*[:।]?\s*(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4})",
            r"(?:पेशी|तारीख)\s+(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4})",
            r"(?:மீண்டும்\s+விசாரணை|அடுத்த\s+நாள்)\s*[:।]?\s*(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4})",
        ],
        sample_phrases=[
            "अगली तारीख: 15.03.2024",
            "पेशी 20/03/2024",
            "மீண்டும் விசாரணை: 25-03-2024",
        ],
        date_type="hearing",
        relationship=DateRelationship.NEXT_HEARING,
        action_required="Appear in court",
        action_category=ActionCategory.APPEARANCE,
        responsible_party="both",
        base_urgency=UrgencyLevel.HIGH,
        tags=["hearing", "hindi", "regional"],
        court_types=["district", "high"],
    ),
]

FILING_DEADLINE_PATTERNS = [
    CourtOrderPattern(
        pattern_id="FILE_001",
        description="Reply/Counter filing deadline",
        regex_patterns=[
            r"(?:file|submit)\s+(?:reply|counter|response|objections?)\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"(?:reply|counter|response)\s+(?:to\s+be\s+)?filed\s+within\s+(\d+)\s+(days?|weeks?)",
            r"(\d+)\s+(days?|weeks?)\s+(?:time\s+)?(?:is\s+)?(?:granted|given|allowed)\s+(?:to\s+)?(?:file|submit)\s+(?:reply|counter)",
        ],
        sample_phrases=[
            "File reply within 3 weeks",
            "Counter to be filed within 4 weeks",
            "4 weeks time granted to file response",
            "Submit objections within 2 weeks",
            "Reply within 21 days from receipt",
        ],
        date_type="filing_deadline",
        relationship=DateRelationship.FROM_ORDER_DATE,
        action_required="File reply/counter affidavit",
        action_category=ActionCategory.FILING,
        responsible_party="respondent",
        linked_document="Counter Affidavit",
        base_urgency=UrgencyLevel.MEDIUM,
        tags=["filing", "reply", "counter", "response"],
        court_types=["supreme", "high", "district", "tribunal"],
    ),
    
    CourtOrderPattern(
        pattern_id="FILE_002",
        description="Rejoinder filing deadline",
        regex_patterns=[
            r"(?:file|submit)\s+rejoinder\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"rejoinder\s+(?:to\s+be\s+)?filed\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"(\d+)\s+(days?|weeks?)\s+(?:for\s+)?rejoinder",
        ],
        sample_phrases=[
            "File rejoinder within 2 weeks",
            "Rejoinder to be filed within 1 week",
            "2 weeks for rejoinder thereafter",
        ],
        date_type="filing_deadline",
        relationship=DateRelationship.FROM_ORDER_DATE,
        action_required="File rejoinder affidavit",
        action_category=ActionCategory.FILING,
        responsible_party="petitioner",
        linked_document="Rejoinder Affidavit",
        base_urgency=UrgencyLevel.MEDIUM,
        tags=["filing", "rejoinder"],
        court_types=["supreme", "high", "district"],
    ),
    
    CourtOrderPattern(
        pattern_id="FILE_003",
        description="Document submission deadline",
        regex_patterns=[
            r"(?:produce|file|submit)\s+(?:documents?|records?|papers?)\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"(?:documents?|records?)\s+(?:to\s+be\s+)?(?:filed|produced|submitted)\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"bring\s+(?:original\s+)?(?:documents?|records?)\s+on\s+(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4})",
        ],
        sample_phrases=[
            "Produce documents within 2 weeks",
            "File records by next date",
            "Submit original documents within 7 days",
            "Bring original documents on 15.03.2024",
        ],
        date_type="filing_deadline",
        relationship=DateRelationship.FROM_ORDER_DATE,
        action_required="Submit required documents",
        action_category=ActionCategory.FILING,
        responsible_party="directed_party",
        linked_document="Supporting Documents",
        base_urgency=UrgencyLevel.MEDIUM,
        tags=["documents", "production", "evidence"],
        court_types=["supreme", "high", "district", "tribunal"],
    ),
    
    CourtOrderPattern(
        pattern_id="FILE_004",
        description="Written submissions/synopsis deadline",
        regex_patterns=[
            r"(?:file|submit)\s+(?:written\s+)?(?:submissions?|synopsis|summary)\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"(?:written\s+)?(?:submissions?|synopsis)\s+(?:to\s+be\s+)?filed\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"(?:written\s+)?(?:submissions?|synopsis)\s+(?:by|before)\s+(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4})",
        ],
        sample_phrases=[
            "File written submissions within 2 weeks",
            "Synopsis to be filed by 10.03.2024",
            "Submit written arguments within 1 week",
        ],
        date_type="filing_deadline",
        relationship=DateRelationship.FROM_ORDER_DATE,
        action_required="File written submissions",
        action_category=ActionCategory.FILING,
        responsible_party="both",
        linked_document="Written Submissions",
        base_urgency=UrgencyLevel.MEDIUM,
        tags=["submissions", "synopsis", "arguments"],
        court_types=["supreme", "high", "tribunal"],
    ),
    
    CourtOrderPattern(
        pattern_id="FILE_005",
        description="Affidavit filing deadline",
        regex_patterns=[
            r"(?:file|submit)\s+(?:an?\s+)?affidavit\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"affidavit\s+(?:to\s+be\s+)?filed\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"(?:sworn|detailed)\s+affidavit\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
        ],
        sample_phrases=[
            "File affidavit within 2 weeks",
            "Detailed affidavit to be filed within 3 weeks",
            "Submit sworn affidavit by next date",
        ],
        date_type="filing_deadline",
        relationship=DateRelationship.FROM_ORDER_DATE,
        action_required="File affidavit",
        action_category=ActionCategory.FILING,
        responsible_party="directed_party",
        linked_document="Affidavit",
        base_urgency=UrgencyLevel.MEDIUM,
        tags=["affidavit", "filing"],
        court_types=["supreme", "high", "district"],
    ),
]

COMPLIANCE_DEADLINE_PATTERNS = [
    CourtOrderPattern(
        pattern_id="COMP_001",
        description="General compliance deadline",
        regex_patterns=[
            r"(?:comply|compliance)\s+(?:within|by)\s+(\d+)\s+(days?|weeks?|months?)",
            r"(?:directed|ordered)\s+to\s+(?:comply|implement)\s+(?:within|by)\s+(\d+)\s+(days?|weeks?|months?)",
            r"compliance\s+report\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"(?:shall|must)\s+(?:comply|implement)\s+(?:within|by)\s+(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4})",
        ],
        sample_phrases=[
            "Comply within 4 weeks",
            "Directed to comply within 30 days",
            "Compliance report within 2 weeks",
            "Must implement by 31.03.2024",
        ],
        date_type="compliance",
        relationship=DateRelationship.FROM_ORDER_DATE,
        action_required="Comply with court order",
        action_category=ActionCategory.COMPLIANCE,
        responsible_party="directed_party",
        base_urgency=UrgencyLevel.HIGH,
        tags=["compliance", "implementation"],
        court_types=["supreme", "high", "district", "tribunal"],
    ),
    
    CourtOrderPattern(
        pattern_id="COMP_002",
        description="Status report submission",
        regex_patterns=[
            r"(?:file|submit)\s+(?:status|progress)\s+report\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"(?:status|progress)\s+report\s+(?:to\s+be\s+)?(?:filed|submitted)\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"(?:next|subsequent)\s+(?:status|progress)\s+report\s+(?:by|before)\s+(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4})",
        ],
        sample_phrases=[
            "File status report within 4 weeks",
            "Progress report to be submitted by 15.04.2024",
            "Next status report before hearing",
        ],
        date_type="compliance",
        relationship=DateRelationship.FROM_ORDER_DATE,
        action_required="File status/progress report",
        action_category=ActionCategory.COMPLIANCE,
        responsible_party="respondent",
        linked_document="Status Report",
        base_urgency=UrgencyLevel.MEDIUM,
        tags=["status", "report", "progress"],
        court_types=["supreme", "high", "district", "tribunal"],
    ),
    
    CourtOrderPattern(
        pattern_id="COMP_003",
        description="Show cause deadline",
        regex_patterns=[
            r"show\s+cause\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"(?:explain|show\s+cause)\s+why\s+.+\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"file\s+(?:reply|explanation)\s+to\s+show\s+cause\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
        ],
        sample_phrases=[
            "Show cause within 2 weeks",
            "Explain why contempt proceedings should not be initiated within 4 weeks",
            "File reply to show cause within 3 weeks",
        ],
        date_type="compliance",
        relationship=DateRelationship.FROM_RECEIPT,
        action_required="File show cause reply",
        action_category=ActionCategory.RESPONSE,
        responsible_party="directed_party",
        linked_document="Show Cause Reply",
        base_urgency=UrgencyLevel.HIGH,
        days_threshold=14,
        tags=["show_cause", "contempt"],
        court_types=["supreme", "high", "district", "tribunal"],
    ),
]

PAYMENT_DEADLINE_PATTERNS = [
    CourtOrderPattern(
        pattern_id="PAY_001",
        description="Court fee/costs payment",
        regex_patterns=[
            r"(?:pay|deposit)\s+(?:court\s+)?(?:fee|fees|costs?)\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"(?:court\s+)?(?:fee|fees|costs?)\s+(?:to\s+be\s+)?(?:paid|deposited)\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"(?:deficient\s+)?(?:court\s+)?fee\s+(?:shall\s+be\s+)?(?:paid|deposited)\s+(?:within|by)\s+(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4})",
        ],
        sample_phrases=[
            "Pay court fee within 2 weeks",
            "Deficient court fee to be paid within 4 weeks",
            "Deposit costs within 30 days",
        ],
        date_type="payment",
        relationship=DateRelationship.FROM_ORDER_DATE,
        action_required="Pay court fee/costs",
        action_category=ActionCategory.PAYMENT,
        responsible_party="directed_party",
        linked_document="Payment Receipt",
        base_urgency=UrgencyLevel.MEDIUM,
        tags=["payment", "fee", "costs"],
        court_types=["supreme", "high", "district", "tribunal"],
    ),
    
    CourtOrderPattern(
        pattern_id="PAY_002",
        description="Fine/penalty payment",
        regex_patterns=[
            r"(?:pay|deposit)\s+(?:fine|penalty)\s+(?:of\s+)?(?:Rs\.?\s*)?[\d,]+\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"(?:fine|penalty)\s+(?:of\s+)?(?:Rs\.?\s*)?[\d,]+\s+(?:shall\s+be\s+)?(?:paid|deposited)\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"imposed\s+(?:a\s+)?(?:fine|penalty|costs?)\s+.+\s+(?:payable|paid)\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
        ],
        sample_phrases=[
            "Pay fine of Rs. 10,000 within 4 weeks",
            "Penalty of Rs. 50,000 to be deposited within 30 days",
            "Costs of Rs. 25,000 payable within 2 weeks",
        ],
        date_type="payment",
        relationship=DateRelationship.FROM_ORDER_DATE,
        action_required="Pay fine/penalty",
        action_category=ActionCategory.PAYMENT,
        responsible_party="directed_party",
        linked_document="Payment Challan",
        base_urgency=UrgencyLevel.HIGH,
        tags=["payment", "fine", "penalty"],
        court_types=["supreme", "high", "district", "tribunal"],
    ),
    
    CourtOrderPattern(
        pattern_id="PAY_003",
        description="Compensation/damages payment",
        regex_patterns=[
            r"(?:pay|deposit)\s+(?:compensation|damages?)\s+(?:of\s+)?(?:Rs\.?\s*)?[\d,]+\s+(?:within|by)\s+(\d+)\s+(days?|weeks?|months?)",
            r"(?:compensation|damages?)\s+(?:of\s+)?(?:Rs\.?\s*)?[\d,]+\s+(?:shall\s+be\s+)?(?:paid|awarded)\s+(?:within|by)\s+(\d+)\s+(days?|weeks?|months?)",
            r"directed\s+to\s+pay\s+(?:Rs\.?\s*)?[\d,]+\s+(?:towards|as)\s+(?:compensation|damages?)\s+(?:within|by)\s+(\d+)\s+(days?|weeks?|months?)",
        ],
        sample_phrases=[
            "Pay compensation of Rs. 5 lakhs within 3 months",
            "Damages of Rs. 2 lakhs to be paid within 6 weeks",
            "Directed to pay Rs. 1 lakh as compensation within 4 weeks",
        ],
        date_type="payment",
        relationship=DateRelationship.FROM_ORDER_DATE,
        action_required="Pay compensation/damages",
        action_category=ActionCategory.PAYMENT,
        responsible_party="directed_party",
        linked_document="Payment Receipt",
        base_urgency=UrgencyLevel.HIGH,
        tags=["payment", "compensation", "damages"],
        court_types=["supreme", "high", "district", "tribunal", "consumer"],
    ),
]

LIMITATION_PERIOD_PATTERNS = [
    CourtOrderPattern(
        pattern_id="LIM_001",
        description="Appeal filing limitation",
        regex_patterns=[
            r"appeal\s+(?:may\s+be\s+)?filed\s+within\s+(\d+)\s+(days?|weeks?|months?)",
            r"limitation\s+(?:period\s+)?(?:for\s+)?(?:filing\s+)?appeal\s+(?:is\s+)?(\d+)\s+(days?|weeks?|months?)",
            r"(\d+)\s+(days?|weeks?|months?)\s+(?:from\s+today\s+)?(?:to\s+)?(?:file|prefer)\s+(?:an?\s+)?appeal",
        ],
        sample_phrases=[
            "Appeal may be filed within 30 days",
            "Limitation period for appeal is 90 days",
            "30 days to prefer appeal from date of judgment",
        ],
        date_type="limitation",
        relationship=DateRelationship.FROM_JUDGMENT,
        action_required="File appeal if aggrieved",
        action_category=ActionCategory.APPEAL,
        responsible_party="aggrieved_party",
        linked_document="Appeal Memo",
        base_urgency=UrgencyLevel.HIGH,
        days_threshold=30,
        tags=["limitation", "appeal"],
        court_types=["supreme", "high", "district", "tribunal"],
    ),
    
    CourtOrderPattern(
        pattern_id="LIM_002",
        description="Review/Revision limitation",
        regex_patterns=[
            r"(?:review|revision)\s+(?:may\s+be\s+)?(?:filed|preferred)\s+within\s+(\d+)\s+(days?|weeks?|months?)",
            r"limitation\s+(?:for\s+)?(?:review|revision)\s+(?:is\s+)?(\d+)\s+(days?|weeks?|months?)",
            r"(\d+)\s+(days?|weeks?|months?)\s+(?:to\s+)?(?:file|prefer)\s+(?:review|revision)",
        ],
        sample_phrases=[
            "Review may be filed within 30 days",
            "Limitation for revision is 90 days",
            "30 days to file review from date of order",
        ],
        date_type="limitation",
        relationship=DateRelationship.FROM_ORDER_DATE,
        action_required="File review/revision if needed",
        action_category=ActionCategory.APPEAL,
        responsible_party="aggrieved_party",
        linked_document="Review Petition",
        base_urgency=UrgencyLevel.MEDIUM,
        tags=["limitation", "review", "revision"],
        court_types=["supreme", "high", "district", "tribunal"],
    ),
    
    CourtOrderPattern(
        pattern_id="LIM_003",
        description="SLP limitation (Supreme Court)",
        regex_patterns=[
            r"(?:SLP|special\s+leave\s+petition)\s+(?:may\s+be\s+)?filed\s+within\s+(\d+)\s+(days?|weeks?|months?)",
            r"(\d+)\s+(days?|weeks?|months?)\s+(?:to\s+)?(?:file|prefer)\s+(?:SLP|special\s+leave)",
            r"liberty\s+to\s+(?:approach|file\s+SLP\s+before)\s+(?:Supreme\s+Court|Hon'?ble\s+Apex\s+Court)\s+(?:within\s+)?(\d+)?\s*(days?|weeks?|months?)?",
        ],
        sample_phrases=[
            "SLP may be filed within 90 days",
            "90 days to file Special Leave Petition",
            "Liberty to approach Supreme Court within 60 days",
        ],
        date_type="limitation",
        relationship=DateRelationship.FROM_JUDGMENT,
        action_required="File SLP in Supreme Court",
        action_category=ActionCategory.APPEAL,
        responsible_party="aggrieved_party",
        linked_document="SLP Petition",
        base_urgency=UrgencyLevel.HIGH,
        days_threshold=60,
        tags=["limitation", "slp", "supreme_court"],
        court_types=["high"],
    ),
]

INTERIM_ORDER_PATTERNS = [
    CourtOrderPattern(
        pattern_id="INT_001",
        description="Stay/status quo continuation",
        regex_patterns=[
            r"(?:stay|status\s+quo)\s+(?:shall\s+)?(?:continue|remain)\s+(?:till|until|upto)\s+(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4})",
            r"(?:stay|status\s+quo)\s+(?:granted|extended)\s+(?:till|until|upto)\s+(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4})",
            r"interim\s+(?:order|relief)\s+(?:shall\s+)?continue\s+(?:till|until)\s+(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4})",
            r"(?:stay|status\s+quo)\s+(?:till|until)\s+(?:next\s+date|further\s+orders)",
        ],
        sample_phrases=[
            "Stay shall continue till 15.04.2024",
            "Status quo extended till next date of hearing",
            "Interim relief continues until 30.03.2024",
            "Stay till further orders",
        ],
        date_type="interim_order",
        relationship=DateRelationship.ABSOLUTE,
        action_required="Monitor interim order validity",
        action_category=ActionCategory.COMPLIANCE,
        responsible_party="both",
        base_urgency=UrgencyLevel.MEDIUM,
        tags=["stay", "interim", "status_quo"],
        court_types=["supreme", "high", "district"],
    ),
    
    CourtOrderPattern(
        pattern_id="INT_002",
        description="Injunction with conditions",
        regex_patterns=[
            r"(?:injunction|restraint)\s+(?:granted|issued)\s+(?:subject\s+to|provided)\s+.+\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"(?:conditional\s+)?(?:injunction|stay)\s+.+\s+(?:deposit|furnish\s+security)\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"(?:interim\s+)?(?:injunction|protection)\s+(?:conditional\s+upon|subject\s+to)\s+.+\s+(\d+)\s+(days?|weeks?)",
        ],
        sample_phrases=[
            "Injunction granted subject to depositing 50% within 4 weeks",
            "Stay granted provided security is furnished within 2 weeks",
            "Conditional injunction upon payment of Rs. 1 lakh within 3 weeks",
        ],
        date_type="interim_order",
        relationship=DateRelationship.FROM_ORDER_DATE,
        action_required="Comply with interim order conditions",
        action_category=ActionCategory.COMPLIANCE,
        responsible_party="beneficiary",
        base_urgency=UrgencyLevel.HIGH,
        tags=["injunction", "conditional", "security"],
        court_types=["supreme", "high", "district"],
    ),
]

EXECUTION_PATTERNS = [
    CourtOrderPattern(
        pattern_id="EXEC_001",
        description="Decree execution timeline",
        regex_patterns=[
            r"(?:execute|execution\s+of)\s+(?:the\s+)?decree\s+(?:within|by)\s+(\d+)\s+(days?|weeks?|months?)",
            r"decree\s+(?:shall\s+be\s+)?(?:executed|enforced)\s+(?:within|by)\s+(\d+)\s+(days?|weeks?|months?)",
            r"(?:execution\s+)?proceedings?\s+(?:may\s+be\s+)?(?:initiated|commenced)\s+(?:after|within)\s+(\d+)\s+(days?|weeks?|months?)",
        ],
        sample_phrases=[
            "Execute the decree within 3 months",
            "Decree shall be executed within 60 days",
            "Execution proceedings may be initiated after 30 days",
        ],
        date_type="execution",
        relationship=DateRelationship.FROM_JUDGMENT,
        action_required="Execute/enforce decree",
        action_category=ActionCategory.EXECUTION,
        responsible_party="decree_holder",
        linked_document="Execution Application",
        base_urgency=UrgencyLevel.MEDIUM,
        tags=["execution", "decree", "enforcement"],
        court_types=["district", "high"],
    ),
    
    CourtOrderPattern(
        pattern_id="EXEC_002",
        description="Handover/possession deadline",
        regex_patterns=[
            r"(?:hand\s+over|deliver|vacate)\s+(?:possession|property)\s+(?:within|by)\s+(\d+)\s+(days?|weeks?|months?)",
            r"(?:possession|property)\s+(?:shall\s+be\s+)?(?:handed\s+over|delivered|vacated)\s+(?:within|by)\s+(\d+)\s+(days?|weeks?|months?)",
            r"(?:directed\s+to\s+)?vacate\s+(?:the\s+)?(?:premises|property)\s+(?:within|by)\s+(\d+)\s+(days?|weeks?|months?)",
        ],
        sample_phrases=[
            "Hand over possession within 30 days",
            "Property to be vacated within 3 months",
            "Directed to vacate premises within 60 days",
        ],
        date_type="execution",
        relationship=DateRelationship.FROM_ORDER_DATE,
        action_required="Vacate/handover property",
        action_category=ActionCategory.EXECUTION,
        responsible_party="directed_party",
        base_urgency=UrgencyLevel.HIGH,
        tags=["possession", "vacate", "handover"],
        court_types=["district", "high"],
    ),
]

SERVICE_PATTERNS = [
    CourtOrderPattern(
        pattern_id="SERV_001",
        description="Notice service deadline",
        regex_patterns=[
            r"(?:serve|service\s+of)\s+(?:notice|summons)\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"(?:notice|summons)\s+(?:to\s+be\s+)?(?:served|issued)\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"(?:complete\s+)?service\s+(?:of\s+)?(?:notice|summons)\s+(?:before|by)\s+(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4})",
        ],
        sample_phrases=[
            "Serve notice within 2 weeks",
            "Summons to be served within 30 days",
            "Complete service before 15.03.2024",
        ],
        date_type="service",
        relationship=DateRelationship.FROM_ORDER_DATE,
        action_required="Serve notice/summons",
        action_category=ActionCategory.COMPLIANCE,
        responsible_party="petitioner",
        linked_document="Proof of Service",
        base_urgency=UrgencyLevel.MEDIUM,
        tags=["service", "notice", "summons"],
        court_types=["supreme", "high", "district"],
    ),
    
    CourtOrderPattern(
        pattern_id="SERV_002",
        description="Publication notice deadline",
        regex_patterns=[
            r"(?:publish|publication)\s+(?:notice|advertisement)\s+(?:in\s+.+\s+)?(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"(?:notice|advertisement)\s+(?:to\s+be\s+)?published\s+(?:in\s+.+\s+)?(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"(?:newspaper\s+)?(?:publication|notice)\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
        ],
        sample_phrases=[
            "Publish notice in newspaper within 2 weeks",
            "Advertisement to be published within 30 days",
            "Newspaper publication within 4 weeks",
        ],
        date_type="service",
        relationship=DateRelationship.FROM_ORDER_DATE,
        action_required="Publish notice in newspaper",
        action_category=ActionCategory.COMPLIANCE,
        responsible_party="directed_party",
        linked_document="Publication Copy",
        base_urgency=UrgencyLevel.MEDIUM,
        tags=["publication", "notice", "newspaper"],
        court_types=["supreme", "high", "district"],
    ),
]

EVIDENCE_PATTERNS = [
    CourtOrderPattern(
        pattern_id="EVID_001",
        description="Evidence submission deadline",
        regex_patterns=[
            r"(?:file|submit|produce)\s+(?:evidence|proof)\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"(?:evidence|proof)\s+(?:to\s+be\s+)?(?:filed|submitted|produced)\s+(?:within|by)\s+(\d+)\s+(days?|weeks?)",
            r"(?:adduce|lead)\s+evidence\s+(?:within|by|on)\s+(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4})",
        ],
        sample_phrases=[
            "File evidence within 4 weeks",
            "Evidence to be submitted by 15.04.2024",
            "Lead evidence on next date",
        ],
        date_type="evidence",
        relationship=DateRelationship.FROM_ORDER_DATE,
        action_required="Submit evidence",
        action_category=ActionCategory.EVIDENCE,
        responsible_party="directed_party",
        linked_document="Evidence Affidavit",
        base_urgency=UrgencyLevel.MEDIUM,
        tags=["evidence", "proof", "documents"],
        court_types=["supreme", "high", "district", "tribunal"],
    ),
    
    CourtOrderPattern(
        pattern_id="EVID_002",
        description="Witness examination date",
        regex_patterns=[
            r"(?:examine|examination\s+of)\s+(?:witness|witnesses)\s+(?:on|fixed\s+for)\s+(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4})",
            r"(?:witness|witnesses)\s+(?:to\s+be\s+)?examined\s+on\s+(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4})",
            r"(?:recording\s+of\s+)?(?:evidence|testimony)\s+(?:on|fixed\s+for)\s+(\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4})",
        ],
        sample_phrases=[
            "Examination of witness on 20.03.2024",
            "Witness to be examined on 15/04/2024",
            "Recording of evidence fixed for 25.03.2024",
        ],
        date_type="evidence",
        relationship=DateRelationship.ABSOLUTE,
        action_required="Witness examination",
        action_category=ActionCategory.EVIDENCE,
        responsible_party="both",
        base_urgency=UrgencyLevel.HIGH,
        tags=["witness", "examination", "evidence"],
        court_types=["district", "tribunal"],
    ),
]


# ==================== MASTER PATTERN LIST ====================
ALL_PATTERNS: List[CourtOrderPattern] = (
    HEARING_DATE_PATTERNS +
    FILING_DEADLINE_PATTERNS +
    COMPLIANCE_DEADLINE_PATTERNS +
    PAYMENT_DEADLINE_PATTERNS +
    LIMITATION_PERIOD_PATTERNS +
    INTERIM_ORDER_PATTERNS +
    EXECUTION_PATTERNS +
    SERVICE_PATTERNS +
    EVIDENCE_PATTERNS
)


# ==================== PATTERN MATCHER CLASS ====================
class IndianCourtPatternMatcher:
    """
    Pattern matcher for Indian court orders.
    
    Uses the comprehensive pattern database to extract dates and deadlines
    from court order text.
    """
    
    def __init__(self, patterns: Optional[List[CourtOrderPattern]] = None):
        self.patterns = patterns or ALL_PATTERNS
        self._compile_patterns()
    
    def _compile_patterns(self):
        """Pre-compile regex patterns for efficiency."""
        self.compiled_patterns: List[Tuple[CourtOrderPattern, List[re.Pattern]]] = []
        for pattern in self.patterns:
            compiled = [
                re.compile(p, re.IGNORECASE | re.MULTILINE)
                for p in pattern.regex_patterns
            ]
            self.compiled_patterns.append((pattern, compiled))
    
    def match_all(self, text: str, order_date: Optional[datetime] = None) -> List[PatternMatch]:
        """
        Find all pattern matches in the given text.
        
        Args:
            text: The court order text to analyze
            order_date: The date of the order (for relative date calculations)
        
        Returns:
            List of PatternMatch objects
        """
        matches = []
        
        for pattern, compiled_regexes in self.compiled_patterns:
            for regex in compiled_regexes:
                for match in regex.finditer(text):
                    extracted_date = self._extract_date(
                        match, pattern, order_date
                    )
                    
                    # Calculate confidence based on context
                    context = self._get_context(text, match.start(), match.end())
                    confidence = self._calculate_confidence(
                        pattern, match, context
                    )
                    
                    # Calculate urgency
                    urgency = self._calculate_urgency(
                        pattern, extracted_date
                    )
                    
                    matches.append(PatternMatch(
                        pattern_id=pattern.pattern_id,
                        matched_text=match.group(0),
                        extracted_date=extracted_date,
                        date_type=pattern.date_type,
                        relationship=pattern.relationship,
                        action_required=pattern.action_required,
                        action_category=pattern.action_category,
                        urgency=urgency,
                        responsible_party=pattern.responsible_party,
                        linked_document=pattern.linked_document,
                        confidence=confidence,
                        context=context,
                    ))
        
        # Remove duplicates and sort by date
        return self._deduplicate_and_sort(matches)
    
    def _extract_date(
        self,
        match: re.Match,
        pattern: CourtOrderPattern,
        order_date: Optional[datetime]
    ) -> Optional[datetime]:
        """Extract actual date from the match."""
        groups = match.groups()
        
        # Try to find a date in the groups
        for group in groups:
            if group is None:
                continue
            
            # Try absolute date formats
            for fmt in [
                "%d.%m.%Y", "%d/%m/%Y", "%d-%m-%Y",
                "%d.%m.%y", "%d/%m/%y", "%d-%m-%y",
            ]:
                try:
                    return datetime.strptime(group, fmt)
                except ValueError:
                    continue
            
            # Try relative date (X days/weeks/months)
            if group.isdigit():
                days = int(group)
                unit_idx = groups.index(group) + 1
                if unit_idx < len(groups) and groups[unit_idx]:
                    unit = groups[unit_idx].lower()
                    base = order_date or datetime.now()
                    if 'week' in unit:
                        return base + timedelta(weeks=days)
                    elif 'month' in unit:
                        return base + timedelta(days=days * 30)
                    else:  # days
                        return base + timedelta(days=days)
        
        return None
    
    def _get_context(self, text: str, start: int, end: int, window: int = 100) -> str:
        """Get surrounding context for a match."""
        context_start = max(0, start - window)
        context_end = min(len(text), end + window)
        return text[context_start:context_end].strip()
    
    def _calculate_confidence(
        self,
        pattern: CourtOrderPattern,
        match: re.Match,
        context: str
    ) -> float:
        """Calculate confidence score for a match."""
        confidence = pattern.base_confidence
        
        # Boost if multiple groups matched
        non_none_groups = sum(1 for g in match.groups() if g is not None)
        if non_none_groups > 1:
            confidence += 0.05
        
        # Boost if context contains relevant keywords
        relevant_keywords = [
            'directed', 'ordered', 'hereby', 'shall', 'must',
            'petitioner', 'respondent', 'counsel', 'advocate'
        ]
        for keyword in relevant_keywords:
            if keyword in context.lower():
                confidence += 0.02
        
        return min(confidence, 1.0)
    
    def _calculate_urgency(
        self,
        pattern: CourtOrderPattern,
        extracted_date: Optional[datetime]
    ) -> UrgencyLevel:
        """Calculate urgency based on days remaining."""
        if extracted_date is None:
            return pattern.base_urgency
        
        days_remaining = (extracted_date - datetime.now()).days
        
        if days_remaining <= 2:
            return UrgencyLevel.CRITICAL
        elif days_remaining <= 7:
            return UrgencyLevel.HIGH
        elif days_remaining <= 21:
            return UrgencyLevel.MEDIUM
        elif days_remaining <= 60:
            return UrgencyLevel.LOW
        else:
            return UrgencyLevel.NORMAL
    
    def _deduplicate_and_sort(
        self,
        matches: List[PatternMatch]
    ) -> List[PatternMatch]:
        """Remove duplicate matches and sort by date."""
        seen = set()
        unique = []
        
        for match in matches:
            key = (match.matched_text, match.pattern_id)
            if key not in seen:
                seen.add(key)
                unique.append(match)
        
        # Sort by date (None dates go last)
        return sorted(
            unique,
            key=lambda m: (m.extracted_date is None, m.extracted_date)
        )


# ==================== UTILITY FUNCTIONS ====================

def get_pattern_matcher() -> IndianCourtPatternMatcher:
    """Get the default pattern matcher instance."""
    return IndianCourtPatternMatcher()


def get_patterns_by_category(category: str) -> List[CourtOrderPattern]:
    """Get patterns filtered by category tag."""
    return [p for p in ALL_PATTERNS if category in p.tags]


def get_patterns_by_court_type(court_type: str) -> List[CourtOrderPattern]:
    """Get patterns applicable to a specific court type."""
    return [p for p in ALL_PATTERNS if court_type in p.court_types]


def get_pattern_summary() -> Dict[str, int]:
    """Get a summary of pattern counts by category."""
    categories = {}
    for pattern in ALL_PATTERNS:
        for tag in pattern.tags:
            categories[tag] = categories.get(tag, 0) + 1
    return categories
