#!/usr/bin/env python
"""
End-to-End Test - Complete User Flow
Tests the full user journey from registration to AI interaction
"""

import requests
import json
import time
from datetime import datetime

BASE_URL = "http://localhost:8000"

def test_step(name, passed, details=None):
    icon = "✅" if passed else "❌"
    print(f"{icon} {name}")
    if details and not passed:
        print(f"   └── {details}")
    return passed

def main():
    print("=" * 60)
    print("🧪 LawGent End-to-End Test")
    print("=" * 60)
    print()
    
    all_passed = True
    timestamp = int(time.time())
    test_email = f"e2e_test_{timestamp}@example.com"
    test_password = "E2ETestPass123!"
    
    # Step 1: Register
    print("\n📝 Step 1: User Registration")
    r = requests.post(f"{BASE_URL}/api/v1/auth/register", json={
        "email": test_email,
        "password": test_password,
        "full_name": "E2E Test User"
    })
    all_passed &= test_step("Register new user", r.status_code == 200)
    
    # Step 2: Login
    print("\n🔐 Step 2: User Login")
    r = requests.post(f"{BASE_URL}/api/v1/auth/login", data={
        "username": test_email,
        "password": test_password
    })
    all_passed &= test_step("Login successful", r.status_code == 200)
    
    token = r.json().get("access_token") if r.status_code == 200 else None
    if not token:
        print("❌ Cannot proceed without token")
        return False
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # Step 3: Get User Profile
    print("\n👤 Step 3: Get User Profile")
    r = requests.get(f"{BASE_URL}/api/v1/auth/me", headers=headers)
    all_passed &= test_step("Get user profile", r.status_code == 200)
    if r.status_code == 200:
        user_data = r.json()
        all_passed &= test_step("Email matches", user_data.get("email") == test_email)
    
    # Step 4: Create Case
    print("\n📁 Step 4: Create Legal Case")
    r = requests.post(f"{BASE_URL}/api/v1/case-chats", headers=headers, json={
        "title": "E2E Test - Breach of Contract Case",
        "case_type": "civil",
        "client_name": "Test Client",
        "opposite_party": "Test Defendant"
    })
    all_passed &= test_step("Create case", r.status_code == 200)
    
    case_id = r.json().get("id") if r.status_code == 200 else None
    if not case_id:
        print("❌ Cannot proceed without case ID")
        return False
    
    # Step 5: List Cases
    print("\n📋 Step 5: List Cases")
    r = requests.get(f"{BASE_URL}/api/v1/case-chats", headers=headers)
    all_passed &= test_step("List cases", r.status_code == 200)
    if r.status_code == 200:
        cases = r.json()
        all_passed &= test_step("At least one case exists", len(cases) > 0)
    
    # Step 6: Get Case Details
    print("\n🔍 Step 6: Get Case Details")
    r = requests.get(f"{BASE_URL}/api/v1/case-chats/{case_id}", headers=headers)
    all_passed &= test_step("Get case details", r.status_code == 200)
    
    # Step 7: Send Message to AI
    print("\n🤖 Step 7: AI Legal Analysis")
    r = requests.post(f"{BASE_URL}/api/v1/case-chats/{case_id}/messages", 
                     headers=headers, 
                     json={"content": "What are my legal options for breach of contract?"})
    all_passed &= test_step("Send message to AI", r.status_code == 200)
    if r.status_code == 200:
        response = r.json()
        all_passed &= test_step("AI responded", "ai_response" in response)
        if "ai_response" in response:
            ai_content = response["ai_response"].get("content", "")
            all_passed &= test_step("AI response has content", len(ai_content) > 100)
    
    # Step 8: Generate Strategy
    print("\n📊 Step 8: Generate Winning Strategy")
    r = requests.post(f"{BASE_URL}/api/v1/case-chats/{case_id}/strategy", 
                     headers=headers, 
                     json={})
    all_passed &= test_step("Generate strategy", r.status_code == 200)
    if r.status_code == 200:
        strategy = r.json()
        all_passed &= test_step("Strategy has content", len(strategy.get("strategy", "")) > 50)
    
    # Step 9: List Documents
    print("\n📄 Step 9: Documents API")
    r = requests.get(f"{BASE_URL}/api/v1/documents", headers=headers)
    all_passed &= test_step("List documents", r.status_code == 200)
    
    # Step 10: Calendar API
    print("\n📅 Step 10: Calendar API")
    r = requests.get(f"{BASE_URL}/api/v1/calendar/status", headers=headers)
    all_passed &= test_step("Calendar status", r.status_code == 200)
    
    r = requests.get(f"{BASE_URL}/api/v1/calendar/auth", headers=headers)
    all_passed &= test_step("Calendar auth URL", r.status_code == 200)
    if r.status_code == 200:
        auth_url = r.json().get("auth_url", "")
        all_passed &= test_step("Google OAuth URL valid", "google.com" in auth_url)
    
    # Step 11: Security Tests
    print("\n🔒 Step 11: Security Checks")
    r = requests.get(f"{BASE_URL}/health")
    all_passed &= test_step("X-Content-Type-Options header", "X-Content-Type-Options" in r.headers)
    all_passed &= test_step("X-Frame-Options header", "X-Frame-Options" in r.headers)
    
    # Step 12: Rate Limiting
    print("\n⏱️ Step 12: Rate Limiting")
    blocked = False
    for i in range(12):
        r = requests.post(f"{BASE_URL}/api/v1/auth/login", 
                         data={"username": "fake", "password": "fake"})
        if r.status_code == 429:
            blocked = True
            break
    all_passed &= test_step("Rate limiting active", blocked)
    
    # Summary
    print("\n" + "=" * 60)
    if all_passed:
        print("🎉 ALL TESTS PASSED!")
    else:
        print("⚠️ SOME TESTS FAILED - Review above for details")
    print("=" * 60)
    
    return all_passed

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
