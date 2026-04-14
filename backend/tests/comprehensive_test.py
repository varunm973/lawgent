"""
LawGent Comprehensive Issue Finder
==================================
Systematically tests EVERY endpoint, page, and feature.
Logs ALL issues found.
"""

import requests
import json
import time
from datetime import datetime

BASE_URL = "http://localhost:8000"
ISSUES = []
TESTS_RUN = 0
TESTS_PASSED = 0

def log_issue(category, description, details=""):
    """Log an issue found during testing."""
    issue = {
        "id": len(ISSUES) + 1,
        "category": category,
        "description": description,
        "details": details,
        "timestamp": datetime.now().isoformat()
    }
    ISSUES.append(issue)
    print(f"❌ ISSUE #{issue['id']}: [{category}] {description}")
    return issue

def log_pass(test_name):
    """Log a passing test."""
    global TESTS_PASSED
    TESTS_PASSED += 1
    print(f"✅ PASS: {test_name}")

def run_test(test_name, test_func):
    """Run a test and catch exceptions."""
    global TESTS_RUN
    TESTS_RUN += 1
    try:
        test_func()
    except Exception as e:
        log_issue("Test Error", f"{test_name} raised exception", str(e))

# ==================== TESTS ====================

def test_health_endpoint():
    """Test /health endpoint."""
    r = requests.get(f"{BASE_URL}/health")
    if r.status_code != 200:
        log_issue("API", "Health endpoint returns non-200", f"Status: {r.status_code}")
    else:
        data = r.json()
        if "status" not in data:
            log_issue("API", "Health response missing 'status' field")
        if "timestamp" not in data:
            log_issue("API", "Health response missing 'timestamp' field")
        log_pass("Health endpoint")

def test_register_missing_fields():
    """Test registration with missing fields."""
    # Empty request
    r = requests.post(f"{BASE_URL}/api/v1/auth/register", json={})
    if r.status_code == 200:
        log_issue("Validation", "Register accepts empty body - should require fields")
    
    # Missing password
    r = requests.post(f"{BASE_URL}/api/v1/auth/register", json={"email": "test@test.com"})
    if r.status_code == 200:
        log_issue("Validation", "Register accepts missing password")
    
    # Invalid email format
    r = requests.post(f"{BASE_URL}/api/v1/auth/register", json={
        "email": "invalid-email",
        "password": "password123",
        "full_name": "Test"
    })
    if r.status_code == 200:
        log_issue("Validation", "Register accepts invalid email format")
    
    log_pass("Register validation tests")

def test_register_success():
    """Test successful registration."""
    email = f"test_{int(time.time())}@lawfirm.in"
    r = requests.post(f"{BASE_URL}/api/v1/auth/register", json={
        "email": email,
        "password": "SecurePassword123!",
        "full_name": "Test Lawyer"
    })
    if r.status_code != 200:
        log_issue("API", "Register fails with valid data", r.text)
        return None
    
    data = r.json()
    if "user_id" not in data:
        log_issue("API", "Register response missing user_id")
    
    log_pass("Register success")
    return email

def test_register_duplicate():
    """Test duplicate registration."""
    email = f"dup_{int(time.time())}@lawfirm.in"
    
    # First registration
    requests.post(f"{BASE_URL}/api/v1/auth/register", json={
        "email": email,
        "password": "SecurePassword123!",
        "full_name": "Test"
    })
    
    # Duplicate registration
    r = requests.post(f"{BASE_URL}/api/v1/auth/register", json={
        "email": email,
        "password": "SecurePassword123!",
        "full_name": "Test"
    })
    
    if r.status_code == 200:
        log_issue("Security", "Allows duplicate email registration")
    else:
        log_pass("Duplicate registration rejected")

def test_login_invalid_credentials():
    """Test login with invalid credentials."""
    r = requests.post(f"{BASE_URL}/api/v1/auth/login", data={
        "username": "nonexistent@test.com",
        "password": "wrongpassword"
    })
    if r.status_code == 200:
        log_issue("Security", "Login accepts invalid credentials")
    else:
        log_pass("Invalid login rejected")

def test_login_success():
    """Test successful login."""
    # First register
    email = f"login_{int(time.time())}@lawfirm.in"
    requests.post(f"{BASE_URL}/api/v1/auth/register", json={
        "email": email,
        "password": "SecurePassword123!",
        "full_name": "Test"
    })
    
    # Then login
    r = requests.post(f"{BASE_URL}/api/v1/auth/login", data={
        "username": email,
        "password": "SecurePassword123!"
    })
    
    if r.status_code != 200:
        log_issue("API", "Login fails with valid credentials", r.text)
        return None
    
    data = r.json()
    if "access_token" not in data:
        log_issue("API", "Login response missing access_token")
        return None
    
    log_pass("Login success")
    return data["access_token"]

def test_protected_endpoint_no_auth():
    """Test protected endpoints without auth."""
    endpoints = [
        ("GET", "/api/v1/case-chats"),
        ("POST", "/api/v1/case-chats"),
        ("GET", "/api/v1/documents"),
        ("GET", "/api/v1/calendar/events"),
    ]
    
    for method, endpoint in endpoints:
        if method == "GET":
            r = requests.get(f"{BASE_URL}{endpoint}")
        else:
            r = requests.post(f"{BASE_URL}{endpoint}", json={})
        
        if r.status_code == 200:
            log_issue("Security", f"{endpoint} accessible without auth")
        elif r.status_code not in [401, 403, 422]:
            log_issue("API", f"{endpoint} returns unexpected status without auth", f"Status: {r.status_code}")
    
    log_pass("Protected endpoints require auth")

def test_case_crud(token):
    """Test Case CRUD operations."""
    headers = {"Authorization": f"Bearer {token}"}
    
    # CREATE - missing title
    r = requests.post(f"{BASE_URL}/api/v1/case-chats", headers=headers, json={})
    if r.status_code == 200:
        log_issue("Validation", "Case creation accepts empty body")
    
    # CREATE - valid
    r = requests.post(f"{BASE_URL}/api/v1/case-chats", headers=headers, json={
        "title": "Test Case - Murder Trial",
        "case_type": "criminal",
        "court_type": "High Court",
        "court_name": "Delhi High Court",
        "client_name": "John Doe",
        "opposite_party": "State of Delhi"
    })
    
    if r.status_code != 200:
        log_issue("API", "Case creation fails with valid data", r.text)
        return None
    
    case_data = r.json()
    case_id = case_data.get("id")
    
    if not case_id:
        log_issue("API", "Case creation response missing 'id'")
        return None
    
    # Verify all fields returned
    required_fields = ["id", "title", "case_type", "status", "created_at"]
    for field in required_fields:
        if field not in case_data:
            log_issue("API", f"Case response missing '{field}' field")
    
    log_pass("Case creation")
    
    # LIST
    r = requests.get(f"{BASE_URL}/api/v1/case-chats", headers=headers)
    if r.status_code != 200:
        log_issue("API", "Case list fails", r.text)
    else:
        cases = r.json()
        if not isinstance(cases, list):
            log_issue("API", "Case list should return array", f"Got: {type(cases)}")
        log_pass("Case list")
    
    # GET single
    r = requests.get(f"{BASE_URL}/api/v1/case-chats/{case_id}", headers=headers)
    if r.status_code != 200:
        log_issue("API", "Get single case fails", r.text)
    else:
        log_pass("Get single case")
    
    # GET non-existent
    r = requests.get(f"{BASE_URL}/api/v1/case-chats/non-existent-id", headers=headers)
    if r.status_code == 200:
        log_issue("API", "Returns 200 for non-existent case")
    
    return case_id

def test_case_messages(token, case_id):
    """Test case messaging."""
    headers = {"Authorization": f"Bearer {token}"}
    
    # Send message - empty
    r = requests.post(f"{BASE_URL}/api/v1/case-chats/{case_id}/messages", headers=headers, json={})
    if r.status_code == 200:
        log_issue("Validation", "Message accepts empty body")
    
    # Send message - valid
    r = requests.post(f"{BASE_URL}/api/v1/case-chats/{case_id}/messages", headers=headers, json={
        "content": "What are my options for bail?"
    })
    
    if r.status_code != 200:
        log_issue("API", "Send message fails", r.text)
        return
    
    data = r.json()
    
    # Check response structure
    if "user_message" not in data:
        log_issue("API", "Message response missing 'user_message'")
    if "ai_response" not in data:
        log_issue("API", "Message response missing 'ai_response'")
    else:
        ai_resp = data["ai_response"]
        if "content" not in ai_resp:
            log_issue("API", "AI response missing 'content'")
        if not ai_resp.get("content"):
            log_issue("AI", "AI response content is empty")
    
    log_pass("Case messaging")

def test_case_strategy(token, case_id):
    """Test strategy generation."""
    headers = {"Authorization": f"Bearer {token}"}
    
    r = requests.post(f"{BASE_URL}/api/v1/case-chats/{case_id}/strategy", headers=headers, json={})
    
    if r.status_code != 200:
        log_issue("API", "Strategy generation fails", r.text)
        return
    
    data = r.json()
    
    if "strategy" not in data:
        log_issue("API", "Strategy response missing 'strategy' field")
    if "strength_score" not in data:
        log_issue("API", "Strategy response missing 'strength_score'")
    
    log_pass("Strategy generation")

def test_documents_api(token):
    """Test documents API."""
    headers = {"Authorization": f"Bearer {token}"}
    
    # List documents
    r = requests.get(f"{BASE_URL}/api/v1/documents", headers=headers)
    if r.status_code != 200:
        log_issue("API", "Document list fails", r.text)
    else:
        log_pass("Document list")

def test_calendar_api(token):
    """Test calendar API."""
    headers = {"Authorization": f"Bearer {token}"}
    
    # Check status
    r = requests.get(f"{BASE_URL}/api/v1/calendar/status", headers=headers)
    if r.status_code != 200:
        log_issue("API", "Calendar status fails", r.text)
    else:
        data = r.json()
        if "connected" not in data:
            log_issue("API", "Calendar status missing 'connected' field")
        log_pass("Calendar status")
    
    # Get auth URL
    r = requests.get(f"{BASE_URL}/api/v1/calendar/auth-url", headers=headers)
    if r.status_code != 200:
        log_issue("API", "Calendar auth-url fails", r.text)
    else:
        data = r.json()
        if "auth_url" not in data:
            log_issue("API", "Calendar auth-url missing 'auth_url' field")
        elif "google" not in data["auth_url"].lower():
            log_issue("API", "Calendar auth-url doesn't contain Google URL")
        log_pass("Calendar auth URL")
    
    # List events
    r = requests.get(f"{BASE_URL}/api/v1/calendar/events", headers=headers)
    if r.status_code != 200:
        log_issue("API", "Calendar events list fails", r.text)
    else:
        log_pass("Calendar events list")
    
    # Create event
    r = requests.post(f"{BASE_URL}/api/v1/calendar/events", headers=headers, json={
        "title": "Test Hearing",
        "event_type": "hearing",
        "start_time": "2026-01-15T10:00:00Z",
        "end_time": "2026-01-15T11:00:00Z",
        "location": "Delhi High Court"
    })
    if r.status_code != 200:
        log_issue("API", "Calendar event creation fails", r.text)
    else:
        log_pass("Calendar event creation")

def test_sql_injection(token):
    """Test for SQL injection vulnerabilities."""
    headers = {"Authorization": f"Bearer {token}"}
    
    # Test in case title
    payloads = [
        "'; DROP TABLE users; --",
        "1' OR '1'='1",
        "1; SELECT * FROM users",
    ]
    
    for payload in payloads:
        r = requests.post(f"{BASE_URL}/api/v1/case-chats", headers=headers, json={
            "title": payload
        })
        # Should either fail validation or escape the input
        if r.status_code == 500:
            log_issue("Security", "Possible SQL injection vulnerability", f"Payload: {payload}")
    
    log_pass("SQL injection tests")

def test_xss_prevention():
    """Test for XSS vulnerabilities."""
    # Register with XSS payload
    payload = "<script>alert('xss')</script>"
    r = requests.post(f"{BASE_URL}/api/v1/auth/register", json={
        "email": f"xss_{int(time.time())}@test.com",
        "password": "password123",
        "full_name": payload
    })
    
    # Should either sanitize or escape the input
    if r.status_code == 200:
        data = r.json()
        # This is stored - frontend should escape it
        log_pass("XSS in registration (backend stores, frontend should escape)")

def test_rate_limiting():
    """Test rate limiting."""
    # Make many rapid requests
    statuses = []
    for i in range(20):
        r = requests.get(f"{BASE_URL}/health")
        statuses.append(r.status_code)
    
    # If no 429 responses, rate limiting may not be enabled
    if 429 not in statuses:
        log_issue("Security", "No rate limiting detected on health endpoint")
    else:
        log_pass("Rate limiting")

def test_cors_headers():
    """Test CORS configuration."""
    r = requests.options(f"{BASE_URL}/health", headers={
        "Origin": "http://localhost:3000",
        "Access-Control-Request-Method": "GET"
    })
    
    cors_header = r.headers.get("Access-Control-Allow-Origin")
    if not cors_header:
        log_issue("Config", "CORS headers not set")
    else:
        log_pass("CORS headers present")

def test_error_responses():
    """Test error response format."""
    # 404 error
    r = requests.get(f"{BASE_URL}/api/v1/nonexistent")
    if r.status_code == 404:
        try:
            data = r.json()
            if "detail" not in data:
                log_issue("API", "404 response missing 'detail' field")
        except:
            log_issue("API", "404 response not JSON")
    
    log_pass("Error response format")

def test_input_length_limits(token):
    """Test input length validation."""
    headers = {"Authorization": f"Bearer {token}"}
    
    # Very long title
    long_title = "A" * 10000
    r = requests.post(f"{BASE_URL}/api/v1/case-chats", headers=headers, json={
        "title": long_title
    })
    
    if r.status_code == 200:
        log_issue("Validation", "Accepts extremely long input (10000 chars)")
    else:
        log_pass("Long input validation")

def test_special_characters(token):
    """Test special character handling."""
    headers = {"Authorization": f"Bearer {token}"}
    
    special_chars = "Test Case with émojis 🔥 and ünïcödé and symbols !@#$%^&*()"
    r = requests.post(f"{BASE_URL}/api/v1/case-chats", headers=headers, json={
        "title": special_chars
    })
    
    if r.status_code != 200:
        log_issue("API", "Fails with special characters/unicode", r.text)
    else:
        log_pass("Special character handling")

def test_concurrent_requests(token):
    """Test concurrent request handling."""
    import concurrent.futures
    headers = {"Authorization": f"Bearer {token}"}
    
    def make_request():
        return requests.get(f"{BASE_URL}/api/v1/case-chats", headers=headers)
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        futures = [executor.submit(make_request) for _ in range(10)]
        results = [f.result() for f in futures]
    
    failures = sum(1 for r in results if r.status_code != 200)
    if failures > 0:
        log_issue("Performance", f"{failures}/10 concurrent requests failed")
    else:
        log_pass("Concurrent requests")

# ==================== MAIN ====================

def main():
    print("=" * 60)
    print("🔍 LawGent Comprehensive Issue Finder")
    print("=" * 60)
    print()
    
    # Basic tests
    print("\n--- Basic API Tests ---")
    run_test("Health endpoint", test_health_endpoint)
    
    # Auth tests
    print("\n--- Authentication Tests ---")
    run_test("Register validation", test_register_missing_fields)
    email = test_register_success()
    run_test("Duplicate registration", test_register_duplicate)
    run_test("Invalid login", test_login_invalid_credentials)
    token = test_login_success()
    
    if not token:
        print("❌ CRITICAL: Cannot get auth token, aborting further tests")
        return
    
    # Security tests
    print("\n--- Security Tests ---")
    run_test("Protected endpoints", test_protected_endpoint_no_auth)
    run_test("SQL injection", lambda: test_sql_injection(token))
    run_test("XSS prevention", test_xss_prevention)
    run_test("Rate limiting", test_rate_limiting)
    run_test("CORS headers", test_cors_headers)
    
    # Case tests
    print("\n--- Case Management Tests ---")
    case_id = test_case_crud(token)
    if case_id:
        run_test("Case messages", lambda: test_case_messages(token, case_id))
        run_test("Strategy generation", lambda: test_case_strategy(token, case_id))
    
    # Other API tests
    print("\n--- Other API Tests ---")
    run_test("Documents API", lambda: test_documents_api(token))
    run_test("Calendar API", lambda: test_calendar_api(token))
    
    # Validation tests
    print("\n--- Validation Tests ---")
    run_test("Input length limits", lambda: test_input_length_limits(token))
    run_test("Special characters", lambda: test_special_characters(token))
    run_test("Error responses", test_error_responses)
    
    # Performance tests
    print("\n--- Performance Tests ---")
    run_test("Concurrent requests", lambda: test_concurrent_requests(token))
    
    # Summary
    print("\n" + "=" * 60)
    print("📊 SUMMARY")
    print("=" * 60)
    print(f"Tests Run: {TESTS_RUN}")
    print(f"Tests Passed: {TESTS_PASSED}")
    print(f"Issues Found: {len(ISSUES)}")
    print()
    
    if ISSUES:
        print("🔴 ISSUES FOUND:")
        for issue in ISSUES:
            print(f"  #{issue['id']}: [{issue['category']}] {issue['description']}")
            if issue['details']:
                print(f"      Details: {issue['details'][:100]}")
    
    # Save to file
    with open("test_issues.json", "w") as f:
        json.dump({
            "timestamp": datetime.now().isoformat(),
            "tests_run": TESTS_RUN,
            "tests_passed": TESTS_PASSED,
            "issues_count": len(ISSUES),
            "issues": ISSUES
        }, f, indent=2)
    
    print(f"\n📁 Results saved to test_issues.json")

if __name__ == "__main__":
    main()
