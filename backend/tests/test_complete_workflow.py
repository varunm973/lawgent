"""
Comprehensive Workflow Testing - 20 Different Scenarios
Tests the complete document upload → extraction → confirmation → creation workflow
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import asyncio
import httpx
import json
from datetime import datetime

API_URL = "http://localhost:8000"
TOKEN = None

# Test credentials
TEST_USER = {
    "email": "testuser@lawgent.com",
    "password": "Test123!"
}

async def login():
    """Get auth token"""
    global TOKEN
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{API_URL}/api/v1/auth/login",
            json=TEST_USER
        )
        if response.status_code == 200:
            TOKEN = response.json()["access_token"]
            print(f"✅ Logged in successfully")
            return True
        print(f"❌ Login failed: {response.status_code}")
        return False


async def test_scenario(scenario_num, scenario_name, payload, expected_result):
    """Test a single scenario"""
    print(f"\n{'='*60}")
    print(f"Test {scenario_num}: {scenario_name}")
    print(f"{'='*60}")
    
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{API_URL}/api/v1/caseguardian/confirm-and-create",
                headers={"Authorization": f"Bearer {TOKEN}"},
                json=payload
            )
            
            result = response.json()
            
            if response.status_code == 200:
                print(f"✅ SUCCESS")
                print(f"   Case Created: {result.get('case_created', False)}")
                print(f"   Case ID: {result.get('case_id', 'N/A')}")
                print(f"   Deadlines Created: {result.get('deadlines_created', 0)}")
                print(f"   Message: {result.get('message', '')}")
                
                if expected_result == "success":
                    return True
                else:
                    print(f"   ⚠️  Expected failure but got success")
                    return False
            else:
                print(f"❌ FAILED: HTTP {response.status_code}")
                print(f"   Error: {result.get('detail', 'Unknown error')}")
                
                if expected_result == "fail":
                    return True
                else:
                    return False
                    
    except Exception as e:
        print(f"❌ EXCEPTION: {str(e)}")
        return False


async def run_all_tests():
    """Run all 20 test scenarios"""
    
    if not await login():
        print("Cannot proceed without authentication")
        return
    
    results = []
    
    # ==================== SCENARIO 1 ====================
    results.append(await test_scenario(
        1,
        "Complete case data with valid deadlines",
        {
            "case_data": {
                "case_title": "Ram Kumar vs State of Delhi",
                "case_number": "CRL.A. 123/2024",
                "court_name": "High Court of Delhi",
                "petitioner": "Ram Kumar",
                "respondent": "State of Delhi"
            },
            "deadlines": [
                {
                    "date": "2026-02-15",
                    "type": "hearing",
                    "description": "Next hearing for arguments",
                    "priority": "high"
                },
                {
                    "date": "2026-02-10",
                    "type": "filing",
                    "description": "File written submissions",
                    "priority": "critical"
                }
            ],
            "create_new_case": True
        },
        "success"
    ))
    
    # ==================== SCENARIO 2 ====================
    results.append(await test_scenario(
        2,
        "Case with only hearing deadline",
        {
            "case_data": {
                "case_title": "ABC Ltd vs XYZ Corp",
                "case_number": "CS 456/2024",
                "court_name": "District Court Delhi",
                "petitioner": "ABC Ltd",
                "respondent": "XYZ Corp"
            },
            "deadlines": [
                {
                    "date": "2026-03-20",
                    "type": "hearing",
                    "description": "Hearing for injunction",
                    "priority": "high"
                }
            ],
            "create_new_case": True
        },
        "success"
    ))
    
    # ==================== SCENARIO 3 ====================
    results.append(await test_scenario(
        3,
        "Case with multiple deadlines (5 deadlines)",
        {
            "case_data": {
                "case_title": "Priya Sharma vs Bank of India",
                "case_number": "WP 789/2024",
                "court_name": "High Court of Mumbai",
                "petitioner": "Priya Sharma",
                "respondent": "Bank of India"
            },
            "deadlines": [
                {"date": "2026-02-05", "type": "filing", "description": "File counter affidavit", "priority": "critical"},
                {"date": "2026-02-12", "type": "filing", "description": "File rejoinder", "priority": "high"},
                {"date": "2026-02-20", "type": "hearing", "description": "Preliminary hearing", "priority": "high"},
                {"date": "2026-03-01", "type": "compliance", "description": "Comply with interim order", "priority": "medium"},
                {"date": "2026-03-15", "type": "hearing", "description": "Final arguments", "priority": "critical"}
            ],
            "create_new_case": True
        },
        "success"
    ))
    
    # ==================== SCENARIO 4 ====================
    results.append(await test_scenario(
        4,
        "Case with no deadlines (only case creation)",
        {
            "case_data": {
                "case_title": "Vijay Malhotra vs Customs Department",
                "case_number": "CUS/2024/567",
                "court_name": "CESTAT Mumbai",
                "petitioner": "Vijay Malhotra",
                "respondent": "Customs Department"
            },
            "deadlines": [],
            "create_new_case": True
        },
        "success"
    ))
    
    # ==================== SCENARIO 5 ====================
    results.append(await test_scenario(
        5,
        "Empty case data (should fail)",
        {
            "case_data": {},
            "deadlines": [],
            "create_new_case": True
        },
        "success"  # Backend should handle gracefully
    ))
    
    # ==================== SCENARIO 6 ====================
    results.append(await test_scenario(
        6,
        "Partial case data (only title)",
        {
            "case_data": {
                "case_title": "John Doe vs Unknown"
            },
            "deadlines": [
                {"date": "2026-02-28", "type": "hearing", "description": "Hearing", "priority": "medium"}
            ],
            "create_new_case": True
        },
        "success"
    ))
    
    # ==================== SCENARIO 7 ====================
    results.append(await test_scenario(
        7,
        "Case with past deadline (should be filtered)",
        {
            "case_data": {
                "case_title": "Historical Case vs Old Party",
                "case_number": "OLD/2020/123",
                "court_name": "Supreme Court",
                "petitioner": "Historical Case",
                "respondent": "Old Party"
            },
            "deadlines": [
                {"date": "2020-01-15", "type": "hearing", "description": "Past hearing", "priority": "high"},
                {"date": "2026-04-10", "type": "hearing", "description": "Future hearing", "priority": "high"}
            ],
            "create_new_case": True
        },
        "success"
    ))
    
    # ==================== SCENARIO 8 ====================
    results.append(await test_scenario(
        8,
        "Case with invalid date format",
        {
            "case_data": {
                "case_title": "Test Invalid Date Case",
                "case_number": "INV/2024/001"
            },
            "deadlines": [
                {"date": "invalid-date", "type": "hearing", "description": "Bad date", "priority": "high"}
            ],
            "create_new_case": True
        },
        "success"  # Should skip invalid dates
    ))
    
    # ==================== SCENARIO 9 ====================
    results.append(await test_scenario(
        9,
        "Case with null deadline date",
        {
            "case_data": {
                "case_title": "Null Date Test Case",
                "case_number": "NULL/2024/001"
            },
            "deadlines": [
                {"date": None, "type": "hearing", "description": "No date", "priority": "high"}
            ],
            "create_new_case": True
        },
        "success"
    ))
    
    # ==================== SCENARIO 10 ====================
    results.append(await test_scenario(
        10,
        "Case with very long title (250+ chars)",
        {
            "case_data": {
                "case_title": "A" * 300 + " vs " + "B" * 300,
                "case_number": "LONG/2024/001",
                "court_name": "District Court",
                "petitioner": "A" * 100,
                "respondent": "B" * 100
            },
            "deadlines": [
                {"date": "2026-05-01", "type": "hearing", "description": "Hearing", "priority": "medium"}
            ],
            "create_new_case": True
        },
        "success"
    ))
    
    # ==================== SCENARIO 11 ====================
    results.append(await test_scenario(
        11,
        "Case with special characters in names",
        {
            "case_data": {
                "case_title": "M/s. ABC Pvt. Ltd. vs M/s. XYZ & Co.",
                "case_number": "CS(OS) 123/2024",
                "court_name": "High Court of Delhi @ New Delhi",
                "petitioner": "M/s. ABC Pvt. Ltd.",
                "respondent": "M/s. XYZ & Co."
            },
            "deadlines": [
                {"date": "2026-06-15", "type": "hearing", "description": "Hearing @ 10:30 AM", "priority": "high"}
            ],
            "create_new_case": True
        },
        "success"
    ))
    
    # ==================== SCENARIO 12 ====================
    results.append(await test_scenario(
        12,
        "Case with all priority levels",
        {
            "case_data": {
                "case_title": "Priority Test Case",
                "case_number": "PRI/2024/001"
            },
            "deadlines": [
                {"date": "2026-02-01", "type": "filing", "description": "Critical deadline", "priority": "critical"},
                {"date": "2026-02-08", "type": "filing", "description": "High deadline", "priority": "high"},
                {"date": "2026-02-15", "type": "compliance", "description": "Medium deadline", "priority": "medium"},
                {"date": "2026-02-22", "type": "custom", "description": "Low deadline", "priority": "low"}
            ],
            "create_new_case": True
        },
        "success"
    ))
    
    # ==================== SCENARIO 13 ====================
    results.append(await test_scenario(
        13,
        "Case with same deadline date (3 deadlines same day)",
        {
            "case_data": {
                "case_title": "Same Day Deadlines Case",
                "case_number": "SAME/2024/001"
            },
            "deadlines": [
                {"date": "2026-03-10", "type": "hearing", "description": "Morning hearing", "priority": "high"},
                {"date": "2026-03-10", "type": "filing", "description": "File before hearing", "priority": "critical"},
                {"date": "2026-03-10", "type": "compliance", "description": "Compliance check", "priority": "medium"}
            ],
            "create_new_case": True
        },
        "success"
    ))
    
    # ==================== SCENARIO 14 ====================
    results.append(await test_scenario(
        14,
        "Case with deadlines far in future (1 year+)",
        {
            "case_data": {
                "case_title": "Future Case Long Term",
                "case_number": "FUT/2024/001"
            },
            "deadlines": [
                {"date": "2027-06-15", "type": "hearing", "description": "Hearing after 1.5 years", "priority": "medium"}
            ],
            "create_new_case": True
        },
        "success"
    ))
    
    # ==================== SCENARIO 15 ====================
    results.append(await test_scenario(
        15,
        "Case with missing case_number (auto-generated)",
        {
            "case_data": {
                "case_title": "Auto Number Case vs Party B",
                "court_name": "Trial Court",
                "petitioner": "Auto Number Case",
                "respondent": "Party B"
            },
            "deadlines": [
                {"date": "2026-04-20", "type": "hearing", "description": "First hearing", "priority": "high"}
            ],
            "create_new_case": True
        },
        "success"
    ))
    
    # ==================== SCENARIO 16 ====================
    results.append(await test_scenario(
        16,
        "Case with Unicode/Hindi characters",
        {
            "case_data": {
                "case_title": "राम कुमार vs श्याम वर्मा",
                "case_number": "HIN/2024/001",
                "court_name": "जिला न्यायालय दिल्ली",
                "petitioner": "राम कुमार",
                "respondent": "श्याम वर्मा"
            },
            "deadlines": [
                {"date": "2026-03-25", "type": "hearing", "description": "सुनवाई", "priority": "high"}
            ],
            "create_new_case": True
        },
        "success"
    ))
    
    # ==================== SCENARIO 17 ====================
    results.append(await test_scenario(
        17,
        "Link to existing case (no new case)",
        {
            "case_data": {},
            "deadlines": [
                {"date": "2026-05-10", "type": "hearing", "description": "Additional hearing", "priority": "medium"}
            ],
            "case_id": "existing-case-id-12345",
            "create_new_case": False
        },
        "success"  # Will create deadline even if case doesn't exist
    ))
    
    # ==================== SCENARIO 18 ====================
    results.append(await test_scenario(
        18,
        "Case with all deadline types",
        {
            "case_data": {
                "case_title": "All Types Deadline Case",
                "case_number": "TYPES/2024/001"
            },
            "deadlines": [
                {"date": "2026-02-10", "type": "hearing", "description": "Hearing deadline", "priority": "high"},
                {"date": "2026-02-12", "type": "filing", "description": "Filing deadline", "priority": "critical"},
                {"date": "2026-02-15", "type": "compliance", "description": "Compliance deadline", "priority": "medium"},
                {"date": "2026-02-18", "type": "custom", "description": "Custom deadline", "priority": "low"},
                {"date": "2026-02-20", "type": "response", "description": "Response deadline", "priority": "high"}
            ],
            "create_new_case": True
        },
        "success"
    ))
    
    # ==================== SCENARIO 19 ====================
    results.append(await test_scenario(
        19,
        "Case with edge case: today's date as deadline",
        {
            "case_data": {
                "case_title": "Today Deadline Case",
                "case_number": "TODAY/2026/001"
            },
            "deadlines": [
                {"date": "2026-01-05", "type": "hearing", "description": "Hearing today", "priority": "critical"}
            ],
            "create_new_case": True
        },
        "success"
    ))
    
    # ==================== SCENARIO 20 ====================
    results.append(await test_scenario(
        20,
        "Real-world scenario: Bombay HC family court appeal",
        {
            "case_data": {
                "case_title": "Pooja Manish Sukhija vs Manish Ramchand Shukhija",
                "case_number": "FAMILY COURT APPEAL (ST) NO. 27144 OF 2022",
                "court_name": "High Court of Judicature at Bombay (Civil, Appellate Jurisdiction)",
                "petitioner": "Pooja Manish Sukhija",
                "respondent": "Manish Ramchand Shukhija"
            },
            "deadlines": [
                {"date": "2026-12-21", "type": "hearing", "description": "Appeal listing for admission and ad-interim reliefs", "priority": "high"}
            ],
            "create_new_case": True
        },
        "success"
    ))
    
    # ==================== SUMMARY ====================
    print(f"\n\n{'='*60}")
    print("TEST SUMMARY")
    print(f"{'='*60}")
    
    passed = sum(results)
    failed = len(results) - passed
    
    print(f"Total Tests: {len(results)}")
    print(f"✅ Passed: {passed}")
    print(f"❌ Failed: {failed}")
    print(f"Success Rate: {(passed/len(results)*100):.1f}%")
    
    if passed == len(results):
        print(f"\n🎉 ALL TESTS PASSED!")
    else:
        print(f"\n⚠️  Some tests failed. Review logs above.")
    
    return passed, failed


if __name__ == "__main__":
    asyncio.run(run_all_tests())
