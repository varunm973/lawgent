#!/usr/bin/env python
"""
Deep Issue Finder - Finds ALL issues in the LawGent application
Tests: API, Security, Validation, Edge Cases, Performance, Data Integrity
"""

import requests
import json
import time
import random
import string
from datetime import datetime

BASE_URL = "http://localhost:8000"
ISSUES = []
issue_counter = 0

def log_issue(category, description, severity="Medium", details=None):
    global issue_counter
    issue_counter += 1
    issue = {
        "id": issue_counter,
        "category": category,
        "description": description,
        "severity": severity,
        "details": details,
        "timestamp": datetime.now().isoformat()
    }
    ISSUES.append(issue)
    print(f"❌ ISSUE #{issue_counter}: [{severity}][{category}] {description}")
    return issue

def log_pass(test_name):
    print(f"✅ PASS: {test_name}")

def log_skip(test_name, reason):
    print(f"⏭️ SKIP: {test_name} - {reason}")

# Test user credentials
TEST_USER = f"deeptest_{random.randint(1000,9999)}@example.com"
TEST_PASS = "TestPassword123!"
AUTH_TOKEN = None
CASE_ID = None

def section(name):
    print(f"\n{'='*60}\n📋 {name}\n{'='*60}")

def test_health_endpoints():
    section("HEALTH & ROOT ENDPOINTS")
    
    # Test /health
    try:
        r = requests.get(f"{BASE_URL}/health", timeout=5)
        if r.status_code == 200:
            data = r.json()
            if "status" not in data:
                log_issue("API", "Health endpoint missing 'status' field", "Low")
            else:
                log_pass("Health endpoint returns status")
            
            if "ai_available" not in data:
                log_issue("API", "Health endpoint missing 'ai_available' field", "Low")
            else:
                if not data.get("ai_available"):
                    log_issue("Integration", "AI engine not available", "High", 
                             "Ollama may not be running")
                else:
                    log_pass("AI engine available")
        else:
            log_issue("API", f"Health endpoint returned {r.status_code}", "High")
    except Exception as e:
        log_issue("API", f"Health endpoint failed: {e}", "Critical")

    # Test root
    try:
        r = requests.get(f"{BASE_URL}/", timeout=5)
        if r.status_code == 200:
            log_pass("Root endpoint accessible")
        else:
            log_issue("API", f"Root endpoint returned {r.status_code}", "Medium")
    except Exception as e:
        log_issue("API", f"Root endpoint failed: {e}", "High")

    # Test /docs
    try:
        r = requests.get(f"{BASE_URL}/docs", timeout=5)
        if r.status_code == 200:
            log_pass("API docs accessible")
        else:
            log_issue("API", "API docs not accessible", "Low")
    except:
        log_issue("API", "API docs endpoint failed", "Low")

def test_authentication():
    global AUTH_TOKEN
    section("AUTHENTICATION TESTS")
    
    # Test 1: Empty registration
    try:
        r = requests.post(f"{BASE_URL}/api/v1/auth/register", data={})
        if r.status_code == 422:
            log_pass("Empty registration rejected")
        else:
            log_issue("Validation", "Empty registration not properly rejected", "Medium",
                     f"Status: {r.status_code}")
    except Exception as e:
        log_issue("API", f"Registration endpoint error: {e}", "High")

    # Test 2: Invalid email formats
    invalid_emails = [
        "notanemail",
        "missing@domain",
        "@nodomain.com",
        "spaces in@email.com",
        "double@@at.com",
        "",
        "a" * 256 + "@test.com",  # Very long email
    ]
    
    for email in invalid_emails:
        try:
            r = requests.post(f"{BASE_URL}/api/v1/auth/register", 
                            data={"email": email, "password": "ValidPass123!", "full_name": "Test"})
            if r.status_code in [200, 201]:
                log_issue("Validation", f"Invalid email accepted: '{email}'", "Medium")
            else:
                log_pass(f"Invalid email rejected: '{email[:20]}...' if len>20 else '{email}'")
        except:
            pass

    # Test 3: Weak passwords
    weak_passwords = [
        "123",
        "password",
        "12345678",
        "",
        " ",
    ]
    
    for pwd in weak_passwords:
        try:
            r = requests.post(f"{BASE_URL}/api/v1/auth/register", 
                            data={"email": f"weak{random.randint(1,9999)}@test.com", 
                                 "password": pwd, "full_name": "Test"})
            if r.status_code in [200, 201]:
                log_issue("Security", f"Weak password accepted: '{pwd}'", "High")
            else:
                log_pass(f"Weak password rejected: '{pwd}'")
        except:
            pass

    # Test 4: SQL injection in login
    sql_injections = [
        "' OR '1'='1",
        "'; DROP TABLE users; --",
        "admin'--",
        "1' OR '1'='1' /*",
    ]
    
    for injection in sql_injections:
        try:
            r = requests.post(f"{BASE_URL}/api/v1/auth/login", 
                            data={"username": injection, "password": injection})
            if r.status_code in [200, 201]:
                log_issue("Security", f"SQL injection may have succeeded", "Critical",
                         f"Payload: {injection}")
            else:
                log_pass(f"SQL injection rejected")
        except:
            pass

    # Test 5: Successful registration
    try:
        r = requests.post(f"{BASE_URL}/api/v1/auth/register", 
                        json={"email": TEST_USER, "password": TEST_PASS, "full_name": "Deep Tester"})
        if r.status_code in [200, 201]:
            log_pass("User registration successful")
        else:
            log_issue("API", f"Registration failed: {r.status_code}", "High", r.text)
    except Exception as e:
        log_issue("API", f"Registration error: {e}", "High")

    # Test 6: Duplicate registration
    try:
        r = requests.post(f"{BASE_URL}/api/v1/auth/register", 
                        json={"email": TEST_USER, "password": TEST_PASS, "full_name": "Deep Tester"})
        if r.status_code in [200, 201]:
            log_issue("Security", "Duplicate registration allowed", "High")
        else:
            log_pass("Duplicate registration rejected")
    except:
        pass

    # Test 7: Login with wrong password
    try:
        r = requests.post(f"{BASE_URL}/api/v1/auth/login", 
                        data={"username": TEST_USER, "password": "WrongPassword123!"})
        if r.status_code in [200, 201]:
            log_issue("Security", "Login succeeded with wrong password", "Critical")
        else:
            log_pass("Wrong password rejected")
    except:
        pass

    # Test 8: Successful login
    try:
        r = requests.post(f"{BASE_URL}/api/v1/auth/login", 
                        data={"username": TEST_USER, "password": TEST_PASS})
        if r.status_code == 200:
            data = r.json()
            if "access_token" in data:
                AUTH_TOKEN = data["access_token"]
                log_pass("Login successful, token received")
            else:
                log_issue("API", "Login response missing access_token", "High")
        else:
            log_issue("API", f"Login failed: {r.status_code}", "High", r.text)
    except Exception as e:
        log_issue("API", f"Login error: {e}", "High")

    # Test 9: Token format
    if AUTH_TOKEN:
        # Check if it's a valid looking JWT
        parts = AUTH_TOKEN.split('.')
        if len(parts) != 3:
            log_issue("Security", "Token is not in JWT format", "Medium", 
                     f"Token has {len(parts)} parts instead of 3")
        else:
            log_pass("Token appears to be valid JWT format")

    # Test 10: Get current user
    if AUTH_TOKEN:
        try:
            r = requests.get(f"{BASE_URL}/api/v1/auth/me", 
                           headers={"Authorization": f"Bearer {AUTH_TOKEN}"})
            if r.status_code == 200:
                user_data = r.json()
                if "email" in user_data and user_data["email"] == TEST_USER:
                    log_pass("Get current user returns correct data")
                else:
                    log_issue("API", "Get user returns wrong data", "Medium")
            else:
                log_issue("API", f"Get user failed: {r.status_code}", "Medium")
        except Exception as e:
            log_issue("API", f"Get user error: {e}", "Medium")

def test_authorization():
    section("AUTHORIZATION TESTS")
    
    protected_endpoints = [
        ("GET", "/api/v1/auth/me"),
        ("GET", "/api/v1/case-chats"),
        ("POST", "/api/v1/case-chats"),
        ("GET", "/api/v1/documents"),
        ("GET", "/api/v1/calendar/events"),
    ]
    
    for method, endpoint in protected_endpoints:
        try:
            if method == "GET":
                r = requests.get(f"{BASE_URL}{endpoint}", timeout=5)
            else:
                r = requests.post(f"{BASE_URL}{endpoint}", json={}, timeout=5)
            
            if r.status_code in [200, 201]:
                log_issue("Security", f"Endpoint {endpoint} accessible without auth", "Critical")
            elif r.status_code in [401, 403]:
                log_pass(f"Endpoint {endpoint} requires auth")
            else:
                log_issue("API", f"Unexpected status {r.status_code} for {endpoint}", "Low")
        except Exception as e:
            log_issue("API", f"Error testing {endpoint}: {e}", "Medium")

    # Test with invalid token
    try:
        r = requests.get(f"{BASE_URL}/api/v1/auth/me", 
                        headers={"Authorization": "Bearer invalid_token_here"})
        if r.status_code in [200, 201]:
            log_issue("Security", "Invalid token accepted", "Critical")
        else:
            log_pass("Invalid token rejected")
    except:
        pass

    # Test with expired-looking token
    try:
        r = requests.get(f"{BASE_URL}/api/v1/auth/me", 
                        headers={"Authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwiZXhwIjoxfQ.fake"})
        if r.status_code in [200, 201]:
            log_issue("Security", "Malformed JWT accepted", "Critical")
        else:
            log_pass("Malformed JWT rejected")
    except:
        pass

def test_case_management():
    global CASE_ID
    section("CASE MANAGEMENT TESTS")
    
    if not AUTH_TOKEN:
        log_skip("Case tests", "No auth token available")
        return
    
    headers = {"Authorization": f"Bearer {AUTH_TOKEN}"}
    
    # Test 1: Create case without title
    try:
        r = requests.post(f"{BASE_URL}/api/v1/case-chats", 
                        json={}, headers=headers)
        if r.status_code in [200, 201]:
            log_issue("Validation", "Case created without title", "Medium")
        else:
            log_pass("Case without title rejected")
    except:
        pass

    # Test 2: Create case with empty title
    try:
        r = requests.post(f"{BASE_URL}/api/v1/case-chats", 
                        json={"title": ""}, headers=headers)
        if r.status_code in [200, 201]:
            log_issue("Validation", "Case created with empty title", "Medium")
        else:
            log_pass("Case with empty title rejected")
    except:
        pass

    # Test 3: Create case with extremely long title
    try:
        long_title = "A" * 10000
        r = requests.post(f"{BASE_URL}/api/v1/case-chats", 
                        json={"title": long_title}, headers=headers)
        if r.status_code in [200, 201]:
            log_issue("Validation", "Case created with 10000 char title", "Medium",
                     "No max length validation")
        else:
            log_pass("Extremely long title rejected")
    except:
        pass

    # Test 4: Create case with XSS in title
    try:
        xss_title = "<script>alert('xss')</script>"
        r = requests.post(f"{BASE_URL}/api/v1/case-chats", 
                        json={"title": xss_title}, headers=headers)
        if r.status_code in [200, 201]:
            # Check if it was stored as-is
            data = r.json()
            if "<script>" in data.get("title", ""):
                log_issue("Security", "XSS payload stored in case title", "High",
                         "Frontend must escape this")
            else:
                log_pass("XSS sanitized in case title")
        else:
            log_pass("XSS case creation rejected")
    except:
        pass

    # Test 5: Create valid case
    try:
        r = requests.post(f"{BASE_URL}/api/v1/case-chats", 
                        json={"title": "Deep Test Case - Contract Review"}, 
                        headers=headers)
        if r.status_code in [200, 201]:
            data = r.json()
            CASE_ID = data.get("id")
            if CASE_ID:
                log_pass(f"Valid case created with ID: {CASE_ID}")
            else:
                log_issue("API", "Case created but no ID returned", "High")
        else:
            log_issue("API", f"Case creation failed: {r.status_code}", "High", r.text)
    except Exception as e:
        log_issue("API", f"Case creation error: {e}", "High")

    # Test 6: List cases
    try:
        r = requests.get(f"{BASE_URL}/api/v1/case-chats", headers=headers)
        if r.status_code == 200:
            data = r.json()
            if isinstance(data, list):
                log_pass(f"Case list returned {len(data)} cases")
            elif isinstance(data, dict) and "items" in data:
                log_pass(f"Case list returned {len(data['items'])} cases")
            else:
                log_issue("API", "Unexpected case list format", "Low")
        else:
            log_issue("API", f"Case list failed: {r.status_code}", "Medium")
    except Exception as e:
        log_issue("API", f"Case list error: {e}", "Medium")

    # Test 7: Get non-existent case
    try:
        r = requests.get(f"{BASE_URL}/api/v1/case-chats/nonexistent-id-12345", 
                        headers=headers)
        if r.status_code == 404:
            log_pass("Non-existent case returns 404")
        elif r.status_code == 200:
            log_issue("API", "Non-existent case returns 200", "Medium")
        else:
            log_pass(f"Non-existent case returns {r.status_code}")
    except:
        pass

    # Test 8: Get case by ID
    if CASE_ID:
        try:
            r = requests.get(f"{BASE_URL}/api/v1/case-chats/{CASE_ID}", 
                           headers=headers)
            if r.status_code == 200:
                log_pass("Get case by ID successful")
            else:
                log_issue("API", f"Get case failed: {r.status_code}", "Medium")
        except Exception as e:
            log_issue("API", f"Get case error: {e}", "Medium")

def test_case_messaging():
    section("CASE MESSAGING TESTS")
    
    if not AUTH_TOKEN or not CASE_ID:
        log_skip("Messaging tests", "No auth token or case ID")
        return
    
    headers = {"Authorization": f"Bearer {AUTH_TOKEN}"}
    
    # Test 1: Send empty message
    try:
        r = requests.post(f"{BASE_URL}/api/v1/case-chats/{CASE_ID}/message", 
                        json={"content": ""}, headers=headers)
        if r.status_code in [200, 201]:
            log_issue("Validation", "Empty message accepted", "Medium")
        else:
            log_pass("Empty message rejected")
    except:
        pass

    # Test 2: Send very long message
    try:
        long_msg = "A" * 50000
        r = requests.post(f"{BASE_URL}/api/v1/case-chats/{CASE_ID}/message", 
                        json={"content": long_msg}, headers=headers, timeout=30)
        if r.status_code in [200, 201]:
            log_issue("Validation", "50000 char message accepted", "Medium",
                     "No max length limit")
        else:
            log_pass("Very long message rejected")
    except requests.exceptions.Timeout:
        log_issue("Performance", "Long message caused timeout", "Medium")
    except:
        pass

    # Test 3: Send valid message
    try:
        r = requests.post(f"{BASE_URL}/api/v1/case-chats/{CASE_ID}/message", 
                        json={"content": "What are my legal options for breach of contract?"}, 
                        headers=headers, timeout=60)
        if r.status_code in [200, 201]:
            data = r.json()
            if data.get("ai_response"):
                log_pass("Message sent and AI responded")
            else:
                log_issue("AI", "Message sent but no AI response", "High")
        else:
            log_issue("API", f"Message send failed: {r.status_code}", "High", r.text)
    except requests.exceptions.Timeout:
        log_issue("Performance", "AI response timed out (>60s)", "High")
    except Exception as e:
        log_issue("API", f"Message error: {e}", "High")

    # Test 4: Test strategy generation
    try:
        r = requests.post(f"{BASE_URL}/api/v1/case-chats/{CASE_ID}/strategy", 
                        json={}, headers=headers, timeout=60)
        if r.status_code in [200, 201]:
            data = r.json()
            if data.get("strategy"):
                log_pass("Strategy generation works")
            else:
                log_issue("AI", "Strategy endpoint returned empty", "Medium")
        else:
            log_issue("API", f"Strategy generation failed: {r.status_code}", "Medium")
    except requests.exceptions.Timeout:
        log_issue("Performance", "Strategy generation timed out", "High")
    except:
        pass

def test_documents():
    section("DOCUMENT TESTS")
    
    if not AUTH_TOKEN:
        log_skip("Document tests", "No auth token")
        return
    
    headers = {"Authorization": f"Bearer {AUTH_TOKEN}"}
    
    # Test 1: List documents
    try:
        r = requests.get(f"{BASE_URL}/api/v1/documents", headers=headers)
        if r.status_code == 200:
            log_pass("Document list accessible")
        else:
            log_issue("API", f"Document list failed: {r.status_code}", "Medium")
    except Exception as e:
        log_issue("API", f"Document list error: {e}", "Medium")

    # Test 2: Get non-existent document
    try:
        r = requests.get(f"{BASE_URL}/api/v1/documents/fake-doc-id", headers=headers)
        if r.status_code == 404:
            log_pass("Non-existent document returns 404")
        elif r.status_code == 200:
            log_issue("API", "Non-existent document returns 200", "Medium")
    except:
        pass

    # Test 3: Upload endpoint exists
    try:
        r = requests.post(f"{BASE_URL}/api/v1/documents/upload", 
                        headers=headers, files={})
        # We expect 422 (missing file) or 400, not 404 or 500
        if r.status_code in [400, 422]:
            log_pass("Upload endpoint exists and validates input")
        elif r.status_code == 404:
            log_issue("API", "Document upload endpoint not found", "High")
        elif r.status_code == 500:
            log_issue("API", "Document upload causes server error", "High", r.text)
    except Exception as e:
        log_issue("API", f"Upload endpoint error: {e}", "Medium")

def test_calendar():
    section("CALENDAR TESTS")
    
    if not AUTH_TOKEN:
        log_skip("Calendar tests", "No auth token")
        return
    
    headers = {"Authorization": f"Bearer {AUTH_TOKEN}"}
    
    # Test 1: Calendar status
    try:
        r = requests.get(f"{BASE_URL}/api/v1/calendar/status", headers=headers)
        if r.status_code == 200:
            data = r.json()
            if "connected" in data:
                log_pass("Calendar status endpoint works")
            else:
                log_issue("API", "Calendar status missing 'connected' field", "Low")
        else:
            log_issue("API", f"Calendar status failed: {r.status_code}", "Medium")
    except Exception as e:
        log_issue("API", f"Calendar status error: {e}", "Medium")

    # Test 2: Auth URL generation
    try:
        r = requests.get(f"{BASE_URL}/api/v1/calendar/auth", headers=headers)
        if r.status_code == 200:
            data = r.json()
            if "auth_url" in data and "google.com" in data.get("auth_url", ""):
                log_pass("Calendar auth URL generated")
            else:
                log_issue("API", "Calendar auth URL invalid or missing", "Medium")
        else:
            log_issue("API", f"Calendar auth failed: {r.status_code}", "Medium")
    except Exception as e:
        log_issue("API", f"Calendar auth error: {e}", "Medium")

    # Test 3: Events list (without auth, should return empty)
    try:
        r = requests.get(f"{BASE_URL}/api/v1/calendar/events", headers=headers)
        if r.status_code == 200:
            log_pass("Calendar events endpoint accessible")
        else:
            log_issue("API", f"Calendar events failed: {r.status_code}", "Medium")
    except Exception as e:
        log_issue("API", f"Calendar events error: {e}", "Medium")

    # Test 4: Create event (without OAuth)
    try:
        r = requests.post(f"{BASE_URL}/api/v1/calendar/events", 
                        json={"summary": "Test Event", "start": "2024-01-05T10:00:00Z"},
                        headers=headers)
        # Should fail gracefully without OAuth
        if r.status_code in [200, 201]:
            log_issue("API", "Calendar event created without OAuth", "High",
                     "Should require Google OAuth first")
        elif r.status_code in [400, 401, 403]:
            log_pass("Calendar event requires OAuth")
    except:
        pass

def test_input_validation():
    section("INPUT VALIDATION TESTS")
    
    if not AUTH_TOKEN:
        log_skip("Validation tests", "No auth token")
        return
    
    headers = {"Authorization": f"Bearer {AUTH_TOKEN}"}
    
    # Test special characters
    special_chars = [
        "Test\x00Null",  # Null byte
        "Test\nNewline\rCarriage",  # Control chars
        "Test<>\"'&",  # HTML special
        "Test;DROP TABLE;",  # SQL-like
        "Test$(whoami)",  # Command injection
        "Test`id`",  # Backtick
        "../../../../etc/passwd",  # Path traversal
    ]
    
    for payload in special_chars:
        try:
            r = requests.post(f"{BASE_URL}/api/v1/case-chats", 
                            json={"title": payload}, headers=headers)
            # Just checking it doesn't crash
            if r.status_code == 500:
                log_issue("Validation", f"Server crash on input: {repr(payload)}", "High")
            else:
                log_pass(f"Handles special input: {repr(payload[:20])}")
        except:
            pass

    # Test Unicode
    unicode_tests = [
        "测试中文",
        "テスト日本語",
        "🎉🚀💻",
        "مرحبا عربي",
        "שלום עברית",
    ]
    
    for text in unicode_tests:
        try:
            r = requests.post(f"{BASE_URL}/api/v1/case-chats", 
                            json={"title": f"Unicode Test: {text}"}, headers=headers)
            if r.status_code in [200, 201]:
                log_pass(f"Unicode handled: {text}")
            else:
                log_issue("i18n", f"Unicode rejected: {text}", "Low")
        except:
            log_issue("i18n", f"Unicode error: {text}", "Low")

def test_error_handling():
    section("ERROR HANDLING TESTS")
    
    # Test malformed JSON
    try:
        r = requests.post(f"{BASE_URL}/api/v1/auth/register", 
                        data="not json at all",
                        headers={"Content-Type": "application/json"})
        if r.status_code == 500:
            log_issue("Error Handling", "Server error on malformed JSON", "Medium")
        else:
            log_pass("Malformed JSON handled gracefully")
    except:
        pass

    # Test wrong content type
    try:
        r = requests.post(f"{BASE_URL}/api/v1/case-chats", 
                        data="title=test",
                        headers={"Content-Type": "text/plain",
                                "Authorization": f"Bearer {AUTH_TOKEN}"})
        if r.status_code == 500:
            log_issue("Error Handling", "Server error on wrong content type", "Medium")
        else:
            log_pass("Wrong content type handled")
    except:
        pass

    # Test extremely large payload
    try:
        huge_data = {"data": "A" * 10000000}  # 10MB
        r = requests.post(f"{BASE_URL}/api/v1/case-chats", 
                        json=huge_data,
                        headers={"Authorization": f"Bearer {AUTH_TOKEN}"},
                        timeout=10)
        if r.status_code in [200, 201]:
            log_issue("Security", "10MB payload accepted", "High", 
                     "No request size limit")
        else:
            log_pass("Large payload rejected")
    except requests.exceptions.Timeout:
        log_issue("Performance", "10MB payload caused timeout", "Medium")
    except:
        log_pass("Large payload handling")

def test_security_headers():
    section("SECURITY HEADER TESTS")
    
    r = requests.get(f"{BASE_URL}/health")
    
    security_headers = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "X-XSS-Protection": "1; mode=block",
        "Strict-Transport-Security": None,  # May not be present in dev
        "Content-Security-Policy": None,
    }
    
    for header, expected in security_headers.items():
        if header in r.headers:
            log_pass(f"Security header present: {header}")
        else:
            severity = "Low" if expected is None else "Medium"
            log_issue("Security", f"Missing security header: {header}", severity)

    # Check CORS
    if "Access-Control-Allow-Origin" in r.headers:
        origin = r.headers["Access-Control-Allow-Origin"]
        if origin == "*":
            log_issue("Security", "CORS allows all origins (*)", "Medium",
                     "Should restrict to specific origins in production")
        else:
            log_pass(f"CORS restricted to: {origin}")

def test_rate_limiting():
    section("RATE LIMITING TESTS")
    
    # Rapid fire requests
    endpoint = f"{BASE_URL}/health"
    request_count = 50
    blocked = False
    
    for i in range(request_count):
        try:
            r = requests.get(endpoint)
            if r.status_code == 429:
                blocked = True
                log_pass(f"Rate limited after {i+1} requests")
                break
        except:
            pass
    
    if not blocked:
        log_issue("Security", f"No rate limiting after {request_count} rapid requests", "High",
                 "Should implement rate limiting")

    # Test auth endpoint rate limiting
    endpoint = f"{BASE_URL}/api/v1/auth/login"
    blocked = False
    
    for i in range(20):
        try:
            r = requests.post(endpoint, data={"username": "fake@test.com", "password": "wrong"})
            if r.status_code == 429:
                blocked = True
                log_pass(f"Login rate limited after {i+1} attempts")
                break
        except:
            pass
    
    if not blocked:
        log_issue("Security", "No rate limiting on login endpoint", "Critical",
                 "Allows brute force attacks")

def test_api_versioning():
    section("API VERSIONING TESTS")
    
    # Test if v1 prefix is required
    try:
        r = requests.get(f"{BASE_URL}/api/auth/me")
        if r.status_code == 404:
            log_pass("API versioning enforced (requires /v1/)")
        else:
            log_issue("API", "API accessible without version prefix", "Low")
    except:
        pass

def print_summary():
    section("FINAL SUMMARY")
    
    critical = [i for i in ISSUES if i["severity"] == "Critical"]
    high = [i for i in ISSUES if i["severity"] == "High"]
    medium = [i for i in ISSUES if i["severity"] == "Medium"]
    low = [i for i in ISSUES if i["severity"] == "Low"]
    
    print(f"\n📊 TOTAL ISSUES FOUND: {len(ISSUES)}")
    print(f"   🔴 Critical: {len(critical)}")
    print(f"   🟠 High: {len(high)}")
    print(f"   🟡 Medium: {len(medium)}")
    print(f"   🟢 Low: {len(low)}")
    
    print("\n📋 ALL ISSUES:")
    for issue in ISSUES:
        icon = {"Critical": "🔴", "High": "🟠", "Medium": "🟡", "Low": "🟢"}[issue["severity"]]
        print(f"   {icon} #{issue['id']}: [{issue['category']}] {issue['description']}")
        if issue.get("details"):
            print(f"      └── {issue['details']}")
    
    # Save to file
    with open("deep_test_results.json", "w") as f:
        json.dump({
            "timestamp": datetime.now().isoformat(),
            "total_issues": len(ISSUES),
            "by_severity": {
                "critical": len(critical),
                "high": len(high),
                "medium": len(medium),
                "low": len(low)
            },
            "issues": ISSUES
        }, f, indent=2)
    
    print(f"\n📁 Full results saved to deep_test_results.json")

if __name__ == "__main__":
    print("🔍 LawGent Deep Issue Finder")
    print("=" * 60)
    print("Finding ALL issues in the application...\n")
    
    test_health_endpoints()
    test_authentication()
    test_authorization()
    test_case_management()
    test_case_messaging()
    test_documents()
    test_calendar()
    test_input_validation()
    test_error_handling()
    test_security_headers()
    test_rate_limiting()
    test_api_versioning()
    
    print_summary()
