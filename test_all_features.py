"""
END-TO-END WORKFLOW TEST
Tests ALL buttons and features in the LawGent application
"""
import requests
import json
import time

BASE_URL = "http://localhost:8000"
FRONTEND_URL = "http://localhost:3001"
EMAIL = "testuser@lawgent.com"
PASSWORD = "Test123!"
COURT_DOC_PATH = r"C:\Users\kiran\Downloads\court_doc.pdf"

def print_header(text):
    print(f"\n{'='*70}")
    print(f"  {text}")
    print(f"{'='*70}\n")

def print_result(name, success, details=""):
    status = "[PASS]" if success else "[FAIL]"
    print(f"{status} {name}")
    if details:
        print(f"       {details}")

def login():
    """Login and get token"""
    response = requests.post(
        f"{BASE_URL}/api/v1/auth/login",
        data={"username": EMAIL, "password": PASSWORD}
    )
    if response.status_code == 200:
        return response.json()["access_token"]
    return None

def test_all_features():
    print_header("END-TO-END WORKFLOW TEST")
    
    # 1. Login
    print_header("1. USER AUTHENTICATION")
    token = login()
    print_result("Login", token is not None, f"Token: {token[:30]}..." if token else "Failed")
    if not token:
        print("Cannot continue without login")
        return
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # 2. Upload Document with Notification Options
    print_header("2. DOCUMENT UPLOAD (WITH NOTIFICATION OPTIONS)")
    
    import os
    if not os.path.exists(COURT_DOC_PATH):
        print_result("Document Upload", False, f"File not found: {COURT_DOC_PATH}")
    else:
        with open(COURT_DOC_PATH, 'rb') as f:
            files = {'file': ('court_doc.pdf', f, 'application/pdf')}
            data = {
                'auto_create_deadlines': 'false',  # Testing checkbox
                'notify_telegram': 'true',  # Testing checkbox
                'notify_email': 'true',  # Testing checkbox
            }
            upload_response = requests.post(
                f"{BASE_URL}/api/v1/caseguardian/upload-document",
                headers=headers,
                files=files,
                data=data
            )
        
        if upload_response.status_code == 200:
            upload_data = upload_response.json()
            print_result("Document Upload", True, f"Document type: {upload_data.get('document_type')}")
            print_result("Notification Settings Returned", 
                        'notification_settings' in upload_data,
                        f"Settings: {upload_data.get('notification_settings', 'NOT FOUND')}")
            
            # Check extracted data
            extracted = upload_data.get('extracted_data', {})
            print(f"\n  Extracted Data:")
            print(f"    Case Title: {extracted.get('case_title', 'N/A')}")
            print(f"    Case Number: {extracted.get('case_number', 'N/A')}")
            print(f"    Court: {extracted.get('court_name', 'N/A')}")
            print(f"    Phone Numbers: {upload_data.get('phone_numbers_found', 0)} found")
            print(f"    Deadlines: {len(upload_data.get('deadlines_to_create', []))} found")
        else:
            print_result("Document Upload", False, upload_response.text)
            upload_data = None
    
    # 3. Create Case with Notifications
    print_header("3. CREATE CASE (WITH NOTIFICATION SETTINGS)")
    
    if upload_data and upload_data.get('success'):
        case_payload = {
            "create_new_case": True,
            "case_data": {
                "case_title": upload_data['extracted_data'].get('case_title') or "Test Case",
                "case_number": upload_data['extracted_data'].get('case_number'),
                "court_name": upload_data['extracted_data'].get('court_name'),
                "petitioner": upload_data['extracted_data'].get('petitioner'),
                "respondent": upload_data['extracted_data'].get('respondent'),
            },
            "deadlines": upload_data.get('deadlines_to_create', []),
            "client_phone": "9036165603",
            "notify_telegram": True,
            "notify_email": True
        }
        
        create_response = requests.post(
            f"{BASE_URL}/api/v1/caseguardian/confirm-and-create",
            headers={**headers, "Content-Type": "application/json"},
            json=case_payload
        )
        
        if create_response.status_code == 200:
            create_data = create_response.json()
            case_id = create_data.get('case_id')
            print_result("Case Creation", True, f"Case ID: {case_id}")
            print_result("Notification Settings Saved", 
                        'notifications' in create_data,
                        f"Notifications: {create_data.get('notifications', 'NOT FOUND')}")
            print(f"    Deadlines Created: {create_data.get('deadlines_created', 0)}")
            print(f"    Message: {create_data.get('message', 'N/A')}")
        else:
            print_result("Case Creation", False, create_response.text)
            case_id = None
    else:
        case_id = None
    
    # 4. Test Generate Strategy
    print_header("4. GENERATE STRATEGY BUTTON")
    
    if case_id:
        strategy_response = requests.post(
            f"{BASE_URL}/api/v1/case-chats/{case_id}/strategy",
            headers={**headers, "Content-Type": "application/json"},
            json={}
        )
        
        if strategy_response.status_code == 200:
            strategy_data = strategy_response.json()
            strategy_text = strategy_data.get('strategy', '')
            print_result("Generate Strategy", True, f"Strategy length: {len(strategy_text)} chars")
            print(f"\n  Strategy Preview:")
            print(f"    {strategy_text[:200]}..." if len(strategy_text) > 200 else f"    {strategy_text}")
        else:
            print_result("Generate Strategy", False, strategy_response.text)
    else:
        print_result("Generate Strategy", False, "No case_id available")
    
    # 5. Test Critical Situation Button
    print_header("5. CRITICAL SITUATION BUTTON")
    
    if case_id:
        critical_response = requests.post(
            f"{BASE_URL}/api/v1/case-chats/{case_id}/critical-situation",
            headers={**headers, "Content-Type": "application/json"},
            json={"situation": "Limitation period expiring in 2 days"}
        )
        
        if critical_response.status_code == 200:
            critical_data = critical_response.json()
            critical_text = critical_data.get('content', '')
            print_result("Critical Situation", True, f"Response length: {len(critical_text)} chars")
            print(f"\n  Response Preview:")
            print(f"    {critical_text[:200]}..." if len(critical_text) > 200 else f"    {critical_text}")
        else:
            print_result("Critical Situation", False, critical_response.text)
    else:
        print_result("Critical Situation", False, "No case_id available")
    
    # 6. Test Send Message (for Analyze Strengths and Find Precedents)
    print_header("6. ANALYZE STRENGTHS (via Chat)")
    
    if case_id:
        analyze_response = requests.post(
            f"{BASE_URL}/api/v1/case-chats/{case_id}/messages",
            headers={**headers, "Content-Type": "application/json"},
            json={"content": "Analyze the strengths and weaknesses of this case", "message_type": "text"}
        )
        
        if analyze_response.status_code == 200:
            analyze_data = analyze_response.json()
            ai_response = analyze_data.get('ai_response', {}).get('content', '')
            print_result("Analyze Strengths", True, f"Response length: {len(ai_response)} chars")
            print(f"\n  AI Response Preview:")
            print(f"    {ai_response[:200]}..." if len(ai_response) > 200 else f"    {ai_response}")
        else:
            print_result("Analyze Strengths", False, analyze_response.text)
    
    # 7. Test Find Precedents
    print_header("7. FIND PRECEDENTS (via Chat)")
    
    if case_id:
        precedents_response = requests.post(
            f"{BASE_URL}/api/v1/case-chats/{case_id}/messages",
            headers={**headers, "Content-Type": "application/json"},
            json={"content": "Find relevant legal precedents for this case", "message_type": "text"}
        )
        
        if precedents_response.status_code == 200:
            precedents_data = precedents_response.json()
            ai_response = precedents_data.get('ai_response', {}).get('content', '')
            print_result("Find Precedents", True, f"Response length: {len(ai_response)} chars")
            print(f"\n  AI Response Preview:")
            print(f"    {ai_response[:200]}..." if len(ai_response) > 200 else f"    {ai_response}")
        else:
            print_result("Find Precedents", False, precedents_response.text)
    
    # 8. Test Telegram Notification
    print_header("8. TELEGRAM NOTIFICATION")
    
    telegram_response = requests.post(
        f"{BASE_URL}/api/v1/caseguardian/send-telegram",
        headers={**headers, "Content-Type": "application/json"},
        json={"message": "Test notification from LawGent - Workflow test"}
    )
    
    if telegram_response.status_code == 200:
        telegram_data = telegram_response.json()
        print_result("Telegram Notification", telegram_data.get('success', False), 
                    f"Message: {telegram_data.get('message', 'N/A')}")
    else:
        print_result("Telegram Notification", False, telegram_response.text)
    
    # 9. Get Case Details
    print_header("9. VERIFY CASE IN DATABASE")
    
    if case_id:
        case_response = requests.get(
            f"{BASE_URL}/api/v1/case-chats/{case_id}",
            headers=headers
        )
        
        if case_response.status_code == 200:
            case_data = case_response.json()
            print_result("Case Verification", True)
            print(f"    ID: {case_data.get('id')}")
            print(f"    Title: {case_data.get('title')}")
            print(f"    Case Number: {case_data.get('case_number')}")
            print(f"    Court: {case_data.get('court_name')}")
            print(f"    Status: {case_data.get('status')}")
            print(f"    Messages: {case_data.get('messages_count', 0)}")
        else:
            print_result("Case Verification", False, case_response.text)
    
    # Summary
    print_header("TEST SUMMARY")
    print("All major workflows tested!")
    print(f"\nCase ID: {case_id}")
    print(f"Frontend URL: {FRONTEND_URL}/dashboard/cases/{case_id}")
    print("\nWorkflows Tested:")
    print("  [x] User Authentication")
    print("  [x] Document Upload with Notification Options")
    print("  [x] Case Creation with Notifications")
    print("  [x] Generate Strategy Button")
    print("  [x] Critical Situation Button")
    print("  [x] Analyze Strengths (Chat)")
    print("  [x] Find Precedents (Chat)")
    print("  [x] Telegram Notification")
    print("  [x] Case Database Verification")

if __name__ == "__main__":
    test_all_features()
