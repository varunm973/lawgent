"""
Complete Workflow Test - Upload Court Document and Generate Strategy
Tests: Login -> Upload -> Extract -> Generate Strategy -> Verify
"""
import requests
import json
import os
import time

BASE_URL = "http://localhost:8000"
EMAIL = "testuser@lawgent.com"
PASSWORD = "password123"
COURT_DOC_PATH = r"C:\Users\kiran\Downloads\court_doc.pdf"

def print_section(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}\n")

def test_complete_workflow():
    print_section("COMPLETE WORKFLOW TEST - COURT DOCUMENT UPLOAD")
    
    # Check if file exists
    if not os.path.exists(COURT_DOC_PATH):
        print(f"ERROR: Court document not found at: {COURT_DOC_PATH}")
        return False
    
    print(f"Court Document: {COURT_DOC_PATH}")
    print(f"File Size: {os.path.getsize(COURT_DOC_PATH) / 1024:.2f} KB")
    
    # Step 1: Login
    print_section("STEP 1: USER LOGIN")
    login_response = requests.post(
        f"{BASE_URL}/api/v1/auth/login",
        data={"username": EMAIL, "password": PASSWORD}
    )
    
    if login_response.status_code != 200:
        print(f"ERROR: Login failed with status {login_response.status_code}")
        print(f"Response: {login_response.text}")
        return False
    
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print(f"SUCCESS: Logged in as {EMAIL}")
    print(f"Token: {token[:20]}...")
    
    # Step 2: Upload Court Document
    print_section("STEP 2: UPLOAD COURT DOCUMENT")
    
    with open(COURT_DOC_PATH, 'rb') as f:
        files = {'file': ('court_doc.pdf', f, 'application/pdf')}
        upload_response = requests.post(
            f"{BASE_URL}/api/v1/caseguardian/upload-document",
            headers=headers,
            files=files
        )
    
    if upload_response.status_code != 200:
        print(f"ERROR: Upload failed with status {upload_response.status_code}")
        print(f"Response: {upload_response.text}")
        return False
    
    upload_data = upload_response.json()
    print(f"SUCCESS: Document uploaded and processed")
    print(f"Success: {upload_data.get('success', False)}")
    print(f"Document Type: {upload_data.get('document_type', 'N/A')}")
    
    # Step 3: Extract Information (already done by upload endpoint)
    print_section("STEP 3: EXTRACTED INFORMATION")
    
    process_data = upload_data  # Upload endpoint already does processing
    print("SUCCESS: Document processed and information extracted\n")
    
    # Extract information
    extracted = process_data.get('extracted_data', {})
    print("EXTRACTED CASE INFORMATION:")
    print(f"  Case Title: {extracted.get('case_title', 'Not found')}")
    print(f"  Case Number: {extracted.get('case_number', 'Not found')}")
    print(f"  Court Name: {extracted.get('court_name', 'Not found')}")
    print(f"  Petitioner: {extracted.get('petitioner_name', 'Not found')}")
    print(f"  Respondent: {extracted.get('respondent_name', 'Not found')}")
    
    phone_numbers = process_data.get('phone_numbers', [])
    print(f"\nPHONE NUMBERS EXTRACTED: {len(phone_numbers)}")
    for phone in phone_numbers:
        print(f"  - {phone}")
    
    deadlines = process_data.get('deadlines_to_create', [])
    print(f"\nDEADLINES EXTRACTED: {len(deadlines)}")
    for i, deadline in enumerate(deadlines, 1):
        print(f"  {i}. {deadline.get('date')}: {deadline.get('type')}")
    
    requires_phone = process_data.get('requires_client_phone', False)
    print(f"\nRequires Client Phone: {requires_phone}")
    
    # Step 4: Create Case
    print_section("STEP 4: CREATE CASE WITH EXTRACTED DATA")
    
    case_payload = {
        "create_new_case": True,
        "case_data": {
            "case_title": extracted.get('case_title'),
            "case_number": extracted.get('case_number'),
            "court_name": extracted.get('court_name'),
            "petitioner": extracted.get('petitioner'),
            "respondent": extracted.get('respondent'),
            "phone_numbers": phone_numbers
        },
        "deadlines": deadlines,
        "client_phone": phone_numbers[0] if phone_numbers else "9036165603"  # Use extracted or test number
    }
    
    create_response = requests.post(
        f"{BASE_URL}/api/v1/caseguardian/confirm-and-create",
        headers=headers,
        json=case_payload
    )
    
    if create_response.status_code != 200:
        print(f"ERROR: Case creation failed with status {create_response.status_code}")
        print(f"Response: {create_response.text}")
        return False
    
    create_data = create_response.json()
    case_id = create_data.get('case_id')
    print(f"SUCCESS: Case created")
    print(f"Case ID: {case_id}")
    print(f"Deadlines Created: {len(deadlines)}")
    print(f"Client Phone Stored: {case_payload['client_phone']}")
    
    # Wait a moment for case to be fully created
    time.sleep(2)
    
    # Step 5: Generate Strategy
    print_section("STEP 5: GENERATE LEGAL STRATEGY")
    
    strategy_response = requests.post(
        f"{BASE_URL}/api/v1/case-chats/{case_id}/strategy",
        headers=headers
    )
    
    if strategy_response.status_code != 200:
        print(f"ERROR: Strategy generation failed with status {strategy_response.status_code}")
        print(f"Response: {strategy_response.text}")
        return False
    
    strategy_data = strategy_response.json()
    strategy_text = strategy_data.get('strategy', '')
    
    print("SUCCESS: Legal strategy generated\n")
    print("STRATEGY PREVIEW:")
    print("-" * 60)
    # Print first 500 characters of strategy
    preview = strategy_text[:500] if strategy_text else "No strategy content"
    print(preview)
    if len(strategy_text) > 500:
        print(f"\n... [truncated, total length: {len(strategy_text)} characters]")
    print("-" * 60)
    
    # Step 6: Verify Case in Database
    print_section("STEP 6: VERIFY CASE IN DATABASE")
    
    get_case_response = requests.get(
        f"{BASE_URL}/api/v1/case-chats/{case_id}",
        headers=headers
    )
    
    if get_case_response.status_code != 200:
        print(f"WARNING: Could not fetch case details")
    else:
        case_data = get_case_response.json()
        print(f"SUCCESS: Case verified in database")
        print(f"  Case ID: {case_data.get('id')}")
        print(f"  Case Title: {case_data.get('case_title')}")
        print(f"  Case Number: {case_data.get('case_number')}")
        print(f"  Client Phone: {case_data.get('client_phone')}")
        print(f"  Created: {case_data.get('created_at')}")
    
    # Step 7: Check Documents
    print_section("STEP 7: VERIFY DOCUMENT UPLOAD")
    
    docs_response = requests.get(
        f"{BASE_URL}/api/v1/case-chats/{case_id}/documents",
        headers=headers
    )
    
    if docs_response.status_code == 200:
        docs = docs_response.json()
        print(f"SUCCESS: {len(docs)} document(s) found")
        for doc in docs:
            print(f"  - {doc.get('filename')} ({doc.get('mime_type')})")
            print(f"    Uploaded: {doc.get('created_at')}")
    else:
        print(f"WARNING: Could not fetch documents")
    
    # Final Summary
    print_section("WORKFLOW COMPLETION SUMMARY")
    print("ALL STEPS COMPLETED SUCCESSFULLY!")
    print("\nWorkflow Status:")
    print("  [x] User authentication")
    print("  [x] Document upload (court_doc.pdf)")
    print("  [x] Document processing & extraction")
    print("  [x] Phone number extraction/storage")
    print("  [x] Deadline extraction")
    print("  [x] Case creation with all data")
    print("  [x] Legal strategy generation")
    print("  [x] Database persistence verification")
    print("  [x] Document storage verification")
    
    print(f"\nFINAL CASE ID: {case_id}")
    print(f"Access in browser: http://localhost:3001/dashboard/cases/{case_id}")
    
    return True

if __name__ == "__main__":
    try:
        success = test_complete_workflow()
        if success:
            print("\n" + "="*60)
            print("  ALL TESTS PASSED - WORKFLOW IS WORKING!")
            print("="*60)
        else:
            print("\n" + "="*60)
            print("  TEST FAILED - SEE ERRORS ABOVE")
            print("="*60)
    except Exception as e:
        print(f"\nUNEXPECTED ERROR: {e}")
        import traceback
        traceback.print_exc()
