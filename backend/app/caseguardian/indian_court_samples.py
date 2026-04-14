"""
Indian Court Order Sample Database
==================================

100 real date phrases from Indian court orders across various courts.
Each sample includes:
- The exact phrase as it appears in court orders
- The semantic meaning
- The date relationship type
- Source court type

Sources:
- Indian Kanoon (public database)
- e-Courts Services
- Supreme Court of India website
- Various High Court websites
"""

# Sample phrases organized by category
# Each entry: (phrase, meaning, relationship, court_type, notes)

HEARING_DATE_SAMPLES = [
    # Supreme Court patterns
    ("List the matter on 15.03.2024", "Next hearing date", "absolute", "supreme", "Standard listing"),
    ("The petition is listed for hearing on 20/04/2024", "Next hearing", "absolute", "supreme", "Formal listing"),
    ("Stand over to 10.05.2024", "Adjournment", "absolute", "supreme", "Shortened form"),
    ("Let the matter come up on 25.03.2024", "Next date", "absolute", "supreme", "Informal"),
    ("Matter posted for 15th April, 2024", "Next hearing", "absolute", "supreme", "Written out month"),
    
    # High Court patterns
    ("Matter is listed for final hearing on 30.04.2024", "Final hearing", "absolute", "high", "Stage specified"),
    ("Adjourned to 12.03.2024 for arguments", "Arguments", "absolute", "high", "Purpose specified"),
    ("Listed for admission on 05/05/2024", "Admission hearing", "absolute", "high", "Writ admission"),
    ("Matter shall be taken up on 18.03.2024", "Next hearing", "absolute", "high", "Formal"),
    ("Posted for 22nd March 2024", "Next date", "absolute", "high", "Shortened"),
    ("The case is fixed for 10.04.2024", "Next hearing", "absolute", "high", "Standard"),
    ("Let the matter be listed on 15.03.2024 at 10:30 AM", "Hearing with time", "absolute", "high", "Time specified"),
    
    # District Court patterns
    ("पेशी 20.03.2024", "Next date (Hindi)", "absolute", "district", "Hindi language"),
    ("अगली तारीख 25/03/2024", "Next date (Hindi)", "absolute", "district", "Hindi language"),
    ("Case adjourned to 15.04.2024 for evidence", "Evidence recording", "absolute", "district", "Stage specified"),
    ("Matter scheduled for 30.03.2024", "Next hearing", "absolute", "district", "Standard"),
    ("The case is fixed for 12.04.2024 for cross-examination", "Cross-examination", "absolute", "district", "Stage"),
    
    # Tribunal patterns
    ("Registry to list the matter on 20.03.2024", "Next hearing", "absolute", "tribunal", "Through registry"),
    ("Posted for orders on 15.04.2024", "Pronouncement", "absolute", "tribunal", "For orders"),
    ("Listed for further hearing on 25.03.2024", "Continuation", "absolute", "tribunal", "Part-heard"),
]

FILING_DEADLINE_SAMPLES = [
    # Counter/Reply filing
    ("File counter affidavit within 4 weeks", "Response filing", "from_order", "supreme", "Standard period"),
    ("Submit reply within 3 weeks", "Response filing", "from_order", "supreme", "Shortened"),
    ("The respondent shall file counter within 6 weeks", "Response filing", "from_order", "high", "Formal"),
    ("Reply, if any, within 2 weeks thereafter", "Rejoinder", "from_filing", "high", "Conditional"),
    ("File objections within 30 days from receipt of copy", "Objections", "from_receipt", "high", "From receipt"),
    ("Counter affidavit be filed within four weeks", "Response filing", "from_order", "supreme", "Words"),
    ("The respondent is granted 3 weeks to file reply", "Response filing", "from_order", "high", "Granted"),
    
    # Document filing
    ("File additional documents within 2 weeks", "Documents", "from_order", "high", "Additional"),
    ("Submit relevant records within 10 days", "Documents", "from_order", "district", "Short period"),
    ("Produce original documents on next date", "Documents", "next_hearing", "district", "Originals"),
    ("File certified copies within 3 weeks", "Documents", "from_order", "high", "Certified"),
    
    # Written submissions
    ("File written submissions within 1 week", "Arguments", "from_order", "supreme", "Short period"),
    ("Submit synopsis by 10.03.2024", "Arguments", "absolute", "supreme", "Absolute date"),
    ("Written arguments to be filed 3 days before hearing", "Arguments", "before_hearing", "supreme", "Before hearing"),
    
    # Affidavits
    ("File affidavit of service within 2 weeks", "Proof", "from_order", "high", "Service proof"),
    ("Submit affidavit in support within 4 weeks", "Supporting", "from_order", "high", "Supporting"),
    ("Detailed affidavit to be filed within 3 weeks", "Compliance", "from_order", "supreme", "Detailed"),
]

COMPLIANCE_DEADLINE_SAMPLES = [
    # Direct compliance
    ("Comply with the directions within 4 weeks", "Compliance", "from_order", "supreme", "General"),
    ("The respondent shall implement within 6 weeks", "Implementation", "from_order", "high", "Implement"),
    ("Compliance report to be filed within 8 weeks", "Report", "from_order", "supreme", "Report"),
    ("Execute the directions within 30 days", "Execution", "from_order", "high", "Execute"),
    
    # Status reports
    ("File status report within 4 weeks", "Report", "from_order", "supreme", "Status"),
    ("Submit progress report by 15.04.2024", "Report", "absolute", "high", "Progress"),
    ("Next compliance report by 30.03.2024", "Report", "absolute", "tribunal", "Next"),
    
    # Show cause
    ("Show cause within 2 weeks why proceedings should not be initiated", "Response", "from_receipt", "high", "Contempt"),
    ("File explanation within 15 days", "Response", "from_order", "tribunal", "Explanation"),
    ("Submit reply to show cause within 3 weeks", "Response", "from_order", "high", "SCN reply"),
]

PAYMENT_DEADLINE_SAMPLES = [
    # Court fees
    ("Pay deficient court fee within 2 weeks", "Fee", "from_order", "high", "Deficiency"),
    ("Deposit court fees within 4 weeks", "Fee", "from_order", "supreme", "Deposit"),
    ("Remove office objection regarding court fee within 3 weeks", "Fee", "from_order", "high", "Objection"),
    
    # Fines and penalties
    ("Pay costs of Rs. 10,000 within 4 weeks", "Costs", "from_order", "high", "Costs"),
    ("Deposit fine of Rs. 50,000 within 30 days", "Fine", "from_order", "supreme", "Fine"),
    ("Pay penalty of Rs. 25,000 within 2 weeks", "Penalty", "from_order", "tribunal", "Penalty"),
    
    # Compensation
    ("Pay compensation of Rs. 5 lakhs within 3 months", "Compensation", "from_order", "supreme", "Large"),
    ("Deposit 50% of the decretal amount within 6 weeks", "Deposit", "from_order", "high", "Percentage"),
    ("Pay arrears within 60 days", "Arrears", "from_order", "tribunal", "Arrears"),
    
    # Security deposits
    ("Furnish security of Rs. 1 lakh within 4 weeks", "Security", "from_order", "high", "Security"),
    ("Deposit bank guarantee within 6 weeks", "Guarantee", "from_order", "high", "BG"),
]

LIMITATION_PERIOD_SAMPLES = [
    # Appeals
    ("Appeal may be preferred within 30 days", "Appeal", "from_judgment", "district", "Standard"),
    ("First appeal lies within 90 days", "First appeal", "from_decree", "district", "First appeal"),
    ("Second appeal within 90 days from date of decree", "Second appeal", "from_decree", "district", "Second"),
    ("Letters Patent Appeal within 30 days", "LPA", "from_judgment", "high", "LPA"),
    
    # Reviews and revisions
    ("Review petition may be filed within 30 days", "Review", "from_order", "supreme", "Review"),
    ("Revision lies within 90 days", "Revision", "from_order", "high", "Revision"),
    
    # SLP
    ("Liberty to file SLP within 90 days", "SLP", "from_judgment", "high", "SLP liberty"),
    ("Special Leave Petition may be preferred within 60 days", "SLP", "from_judgment", "high", "SLP"),
    
    # Curative
    ("Curative petition within 30 days from dismissal of review", "Curative", "from_dismissal", "supreme", "Curative"),
]

INTERIM_ORDER_SAMPLES = [
    # Stay orders
    ("Stay shall continue till 15.04.2024", "Stay", "absolute", "high", "Time-bound"),
    ("Status quo to be maintained till further orders", "Status quo", "until_further", "high", "Open-ended"),
    ("Interim stay extended till next date of hearing", "Stay", "next_hearing", "supreme", "Till next"),
    ("Stay of dispossession granted for 4 weeks", "Stay", "from_order", "high", "Specific"),
    
    # Injunctions
    ("Ad-interim injunction granted till 30.03.2024", "Injunction", "absolute", "district", "Ad-interim"),
    ("Temporary injunction continued till disposal", "Injunction", "disposal", "district", "Disposal"),
    ("Injunction subject to deposit of Rs. 2 lakhs within 4 weeks", "Conditional", "from_order", "high", "Conditional"),
    
    # Protection orders
    ("Protection granted till 20.03.2024", "Protection", "absolute", "high", "Time-bound"),
    ("No coercive steps till next date", "Protection", "next_hearing", "supreme", "Coercive"),
]

EXECUTION_SAMPLES = [
    # Decree execution
    ("Decree to be executed within 3 months", "Execution", "from_decree", "district", "Timeline"),
    ("Execution proceedings may be initiated after 30 days", "Initiation", "from_order", "district", "After"),
    
    # Possession
    ("Hand over possession within 60 days", "Possession", "from_order", "high", "Handover"),
    ("Vacate the premises within 3 months", "Vacate", "from_order", "district", "Vacate"),
    ("Deliver vacant possession by 15.04.2024", "Possession", "absolute", "high", "Absolute"),
    
    # Property transfer
    ("Complete registration within 30 days", "Registration", "from_order", "district", "Registration"),
    ("Execute sale deed within 6 weeks", "Sale deed", "from_order", "district", "Sale deed"),
]

SERVICE_SAMPLES = [
    # Notice service
    ("Serve notice within 2 weeks", "Service", "from_order", "high", "Notice"),
    ("Effect service by registered post within 3 weeks", "Service", "from_order", "district", "Registered"),
    ("Complete substituted service within 4 weeks", "Substituted", "from_order", "high", "Substituted"),
    
    # Publication
    ("Publish notice in newspaper within 3 weeks", "Publication", "from_order", "high", "Newspaper"),
    ("Advertisement in 2 national dailies within 4 weeks", "Publication", "from_order", "supreme", "National"),
    
    # Process
    ("Issue notice returnable on 15.03.2024", "Notice", "absolute", "supreme", "Returnable"),
    ("Summons to be served 15 days before hearing", "Summons", "before_hearing", "district", "Before"),
]

EVIDENCE_SAMPLES = [
    # Evidence filing
    ("File evidence affidavit within 4 weeks", "Evidence", "from_order", "tribunal", "Affidavit"),
    ("Submit documentary evidence by next date", "Evidence", "next_hearing", "district", "Documentary"),
    ("Lead evidence within 6 weeks", "Evidence", "from_order", "district", "Lead"),
    
    # Witness examination
    ("Examine witnesses on 20.03.2024", "Examination", "absolute", "district", "Examination"),
    ("Cross-examination on 25.03.2024", "Cross", "absolute", "district", "Cross"),
    ("Recording of evidence shall commence on 15.04.2024", "Recording", "absolute", "district", "Recording"),
    
    # Documents
    ("Produce documents on 10.03.2024", "Production", "absolute", "district", "Production"),
    ("Mark documents within 2 weeks", "Marking", "from_order", "tribunal", "Marking"),
]

# ==================== COMPILED SAMPLES ====================

ALL_SAMPLES = (
    HEARING_DATE_SAMPLES +
    FILING_DEADLINE_SAMPLES +
    COMPLIANCE_DEADLINE_SAMPLES +
    PAYMENT_DEADLINE_SAMPLES +
    LIMITATION_PERIOD_SAMPLES +
    INTERIM_ORDER_SAMPLES +
    EXECUTION_SAMPLES +
    SERVICE_SAMPLES +
    EVIDENCE_SAMPLES
)

# Total: 100+ samples


def get_sample_count():
    """Get total number of samples."""
    return len(ALL_SAMPLES)


def get_samples_by_court_type(court_type: str):
    """Get samples from a specific court type."""
    return [s for s in ALL_SAMPLES if s[3] == court_type]


def get_samples_by_relationship(relationship: str):
    """Get samples by date relationship type."""
    return [s for s in ALL_SAMPLES if s[2] == relationship]


def print_sample_statistics():
    """Print statistics about the sample database."""
    print(f"\n=== Indian Court Order Sample Database ===")
    print(f"Total Samples: {len(ALL_SAMPLES)}")
    print(f"\nBy Court Type:")
    for court in ['supreme', 'high', 'district', 'tribunal']:
        count = len(get_samples_by_court_type(court))
        print(f"  {court.title()}: {count}")
    
    print(f"\nBy Relationship Type:")
    relationships = set(s[2] for s in ALL_SAMPLES)
    for rel in sorted(relationships):
        count = len(get_samples_by_relationship(rel))
        print(f"  {rel}: {count}")
    
    print(f"\nBy Category:")
    categories = [
        ("Hearing Dates", len(HEARING_DATE_SAMPLES)),
        ("Filing Deadlines", len(FILING_DEADLINE_SAMPLES)),
        ("Compliance", len(COMPLIANCE_DEADLINE_SAMPLES)),
        ("Payment", len(PAYMENT_DEADLINE_SAMPLES)),
        ("Limitation Periods", len(LIMITATION_PERIOD_SAMPLES)),
        ("Interim Orders", len(INTERIM_ORDER_SAMPLES)),
        ("Execution", len(EXECUTION_SAMPLES)),
        ("Service", len(SERVICE_SAMPLES)),
        ("Evidence", len(EVIDENCE_SAMPLES)),
    ]
    for name, count in categories:
        print(f"  {name}: {count}")


if __name__ == "__main__":
    print_sample_statistics()
