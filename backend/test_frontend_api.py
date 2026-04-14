#!/usr/bin/env python
"""
Comprehensive Frontend API Test
Tests all endpoints that the frontend calls
"""
import httpx
import json
from datetime import datetime, timedelta

BASE_URL = "http://localhost:8000"
CREDENTIALS = {"username": "testuser@lawgent.com", "password": "Test123!"}

def test_endpoint(name, method, url, token=None, data=None, json_data=None, files=None, expected_status=200):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        if method == "GET":
            r = httpx.get(url, headers=headers, timeout=30)
        elif method == "POST":
            if files:
                r = httpx.post(url, headers=headers, data=data, files=files, timeout=60)
            elif json_data:
                headers["Content-Type"] = "application/json"
                r = httpx.post(url, headers=headers, json=json_data, timeout=30)
            else:
                r = httpx.post(url, headers=headers, data=data, timeout=30)
        elif method == "PATCH":
            headers["Content-Type"] = "application/json"
            r = httpx.patch(url, headers=headers, json=json_data, timeout=30)
        elif method == "DELETE":
            r = httpx.delete(url, headers=headers, timeout=30)
        else:
            return False, "Unknown method"
        
        success = r.status_code == expected_status
        return success, f"{r.status_code} - {r.text[:100] if not success else 'OK'}"
    except Exception as e:
        return False, str(e)

def main():
    print("=" * 70)
    print("LAWGENT FRONTEND API COMPREHENSIVE TEST")
    print("=" * 70)
    
    results = []
    
    # 1. Authentication
    print("\n🔐 AUTHENTICATION")
    
    # Login
    r = httpx.post(f"{BASE_URL}/api/v1/auth/login", data=CREDENTIALS)
    if r.status_code != 200:
        print(f"❌ Login failed: {r.status_code}")
        return
    token = r.json()["access_token"]
    print(f"✅ Login successful")
    results.append(("Login", True))
    
    # Get current user
    ok, msg = test_endpoint("Get Current User", "GET", f"{BASE_URL}/api/v1/auth/me", token)
    print(f"{'✅' if ok else '❌'} Get Current User: {msg}")
    results.append(("Get Current User", ok))
    
    # 2. Cases (Case Chats)
    print("\n📁 CASES")
    
    # List cases
    ok, msg = test_endpoint("List Cases", "GET", f"{BASE_URL}/api/v1/case-chats", token)
    print(f"{'✅' if ok else '❌'} List Cases: {msg}")
    results.append(("List Cases", ok))
    
    # Create case
    ok, msg = test_endpoint("Create Case", "POST", f"{BASE_URL}/api/v1/case-chats", token, 
        json_data={"title": "Test Case", "case_type": "civil", "client_name": "Test Client"})
    print(f"{'✅' if ok else '❌'} Create Case: {msg}")
    results.append(("Create Case", ok))
    
    # Get case list to get ID
    r = httpx.get(f"{BASE_URL}/api/v1/case-chats", headers={"Authorization": f"Bearer {token}"})
    cases = r.json()
    case_id = cases[0]["id"] if cases else None
    
    if case_id:
        # Get single case
        ok, msg = test_endpoint("Get Case", "GET", f"{BASE_URL}/api/v1/case-chats/{case_id}", token)
        print(f"{'✅' if ok else '❌'} Get Case: {msg}")
        results.append(("Get Case", ok))
        
        # Send message
        ok, msg = test_endpoint("Send Message", "POST", f"{BASE_URL}/api/v1/case-chats/{case_id}/messages", token,
            json_data={"content": "What are the key legal issues?"})
        print(f"{'✅' if ok else '❌'} Send Message: {msg}")
        results.append(("Send Message", ok))
        
        # Get case documents
        ok, msg = test_endpoint("Get Case Documents", "GET", f"{BASE_URL}/api/v1/case-chats/{case_id}/documents", token)
        print(f"{'✅' if ok else '❌'} Get Case Documents: {msg}")
        results.append(("Get Case Documents", ok))
    
    # 3. Documents
    print("\n📄 DOCUMENTS")
    
    ok, msg = test_endpoint("List Documents", "GET", f"{BASE_URL}/api/v1/documents", token)
    print(f"{'✅' if ok else '❌'} List Documents: {msg}")
    results.append(("List Documents", ok))
    
    # 4. CaseGuardian
    print("\n⏰ CASEGUARDIAN")
    
    ok, msg = test_endpoint("Dashboard", "GET", f"{BASE_URL}/api/v1/caseguardian/dashboard", token)
    print(f"{'✅' if ok else '❌'} Dashboard: {msg}")
    results.append(("CaseGuardian Dashboard", ok))
    
    ok, msg = test_endpoint("List Deadlines", "GET", f"{BASE_URL}/api/v1/caseguardian/deadlines", token)
    print(f"{'✅' if ok else '❌'} List Deadlines: {msg}")
    results.append(("List Deadlines", ok))
    
    # Create deadline
    dl_date = (datetime.now() + timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%S")
    ok, msg = test_endpoint("Create Deadline", "POST", f"{BASE_URL}/api/v1/caseguardian/deadlines", token,
        data={"title": "Test Hearing", "deadline_date": dl_date, "deadline_type": "hearing", "priority": "high"})
    print(f"{'✅' if ok else '❌'} Create Deadline: {msg}")
    results.append(("Create Deadline", ok))
    
    ok, msg = test_endpoint("Telegram Status", "GET", f"{BASE_URL}/api/v1/caseguardian/telegram/status", token)
    print(f"{'✅' if ok else '❌'} Telegram Status: {msg}")
    results.append(("Telegram Status", ok))
    
    ok, msg = test_endpoint("Google Status", "GET", f"{BASE_URL}/api/v1/caseguardian/google/status", token)
    print(f"{'✅' if ok else '❌'} Google Status: {msg}")
    results.append(("Google Status", ok))
    
    # 5. Calendar
    print("\n📅 CALENDAR")
    
    ok, msg = test_endpoint("Calendar Status", "GET", f"{BASE_URL}/api/v1/calendar/status", token)
    print(f"{'✅' if ok else '❌'} Calendar Status: {msg}")
    results.append(("Calendar Status", ok))
    
    ok, msg = test_endpoint("List Events", "GET", f"{BASE_URL}/api/v1/calendar/events", token)
    print(f"{'✅' if ok else '❌'} List Events: {msg}")
    results.append(("List Events", ok))
    
    # Create event
    event_date = (datetime.now() + timedelta(days=3)).strftime("%Y-%m-%dT10:00:00")
    ok, msg = test_endpoint("Create Event", "POST", f"{BASE_URL}/api/v1/calendar/events", token,
        json_data={"title": "Court Hearing", "start_time": event_date, "event_type": "hearing"})
    print(f"{'✅' if ok else '❌'} Create Event: {msg}")
    results.append(("Create Event", ok))
    
    # 6. AI Research
    print("\n🤖 AI RESEARCH")
    
    ok, msg = test_endpoint("AI Research", "POST", f"{BASE_URL}/api/v1/ai/research", token,
        json_data={"question": "What is Section 10 of Indian Contract Act?", "query_type": "general_research"})
    print(f"{'✅' if ok else '❌'} AI Research: {msg}")
    results.append(("AI Research", ok))
    
    # Summary
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    
    passed = sum(1 for _, ok in results if ok)
    total = len(results)
    print(f"\n✅ Passed: {passed}/{total}")
    print(f"❌ Failed: {total - passed}/{total}")
    
    if passed == total:
        print("\n🎉 ALL TESTS PASSED!")
    else:
        print("\n⚠️  Some tests failed:")
        for name, ok in results:
            if not ok:
                print(f"   - {name}")

if __name__ == "__main__":
    main()
