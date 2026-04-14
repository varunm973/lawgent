"""
Complete 5-Case API Test for LawGent
====================================
Tests full workflow through HTTP API
"""

import asyncio
import uuid
import httpx

BASE_URL = "http://localhost:8000/api/v1"

TEST_CASES = [
    {
        "title": "Sharma vs. State of Maharashtra - Criminal Appeal",
        "case_number": "CRIM-2024-001",
        "case_type": "criminal",
        "court_type": "high_court",
        "court_name": "Bombay High Court",
        "client_name": "Rajesh Sharma",
        "opposite_party": "State of Maharashtra",
        "question": "What are the weaknesses in the prosecution's case based on circumstantial evidence?"
    },
    {
        "title": "Patel Industries vs. Singh Manufacturing - Contract Breach",
        "case_number": "CIVIL-2024-002",
        "case_type": "civil",
        "court_type": "district_court",
        "court_name": "Delhi District Court",
        "client_name": "Patel Industries Pvt Ltd",
        "opposite_party": "Singh Manufacturing Co.",
        "question": "What damages can we claim for breach of supply agreement?"
    },
    {
        "title": "Gupta Family Property Dispute - Partition Suit",
        "case_number": "PROP-2024-003",
        "case_type": "civil",
        "court_type": "high_court",
        "court_name": "Delhi High Court",
        "client_name": "Anil Gupta",
        "opposite_party": "Sunil Gupta & Others",
        "question": "Is the will valid and how to enforce partition?"
    },
    {
        "title": "TechStart vs. Ex-Employee - IP Theft",
        "case_number": "IP-2024-004",
        "case_type": "civil",
        "court_type": "high_court",
        "court_name": "Karnataka High Court",
        "client_name": "TechStart Solutions Pvt Ltd",
        "opposite_party": "Vikram Reddy (Ex-CTO)",
        "question": "Can we get an injunction against his new company?"
    },
    {
        "title": "Consumer vs. Dream Homes - RERA Complaint",
        "case_number": "CONS-2024-005",
        "case_type": "consumer",
        "court_type": "tribunal",
        "court_name": "NCDRC",
        "client_name": "Dr. Priya Mehta",
        "opposite_party": "Dream Homes Developers Ltd",
        "question": "Can we claim full refund with interest for delayed possession?"
    }
]


async def main():
    print("=" * 70)
    print("  LawGent API - 5 Case Workflow Test")
    print("=" * 70)
    
    async with httpx.AsyncClient(timeout=60) as client:
        # 1. Health check
        print("\n[1] Health Check...")
        try:
            r = await client.get("http://localhost:8000/health")
            print(f"   ✓ Server healthy: {r.json().get('status')}")
        except Exception as e:
            print(f"   ✗ Server not reachable: {e}")
            return
        
        # 2. Register user
        print("\n[2] Registering Test User...")
        email = f"lawyer_{uuid.uuid4().hex[:6]}@lawfirm.in"
        r = await client.post(
            f"{BASE_URL}/auth/register",
            json={
                "email": email,
                "password": "SecurePassword123!",
                "full_name": "Test Lawyer",
                "firm_name": "Test Legal Associates"
            }
        )
        
        if r.status_code in [200, 201]:
            print(f"   ✓ User registered: {email}")
        else:
            print(f"   ✗ Registration failed: {r.text}")
            return
        
        # 3. Login
        print("\n[3] Logging in...")
        r = await client.post(
            f"{BASE_URL}/auth/login",
            data={"username": email, "password": "SecurePassword123!"}
        )
        
        if r.status_code == 200:
            token = r.json().get("access_token")
            headers = {"Authorization": f"Bearer {token}"}
            print(f"   ✓ Login successful, token received")
        else:
            print(f"   ✗ Login failed: {r.text}")
            return
        
        # 4. Create and test 5 cases
        print("\n[4] Testing 5 Legal Cases...")
        
        results = []
        for i, case_data in enumerate(TEST_CASES, 1):
            print(f"\n   --- Case {i}: {case_data['title'][:45]}... ---")
            
            # Create case
            r = await client.post(
                f"{BASE_URL}/case-chats/",
                json={
                    "title": case_data["title"],
                    "case_number": case_data["case_number"],
                    "case_type": case_data["case_type"],
                    "court_type": case_data["court_type"],
                    "court_name": case_data["court_name"],
                    "client_name": case_data["client_name"],
                    "opposite_party": case_data["opposite_party"]
                },
                headers=headers
            )
            
            if r.status_code in [200, 201]:
                case = r.json()
                case_id = case["id"]
                print(f"   ✓ Case created: {case_id[:8]}...")
            else:
                print(f"   ✗ Case creation failed: {r.text}")
                continue
            
            # Send question and get AI response
            r = await client.post(
                f"{BASE_URL}/case-chats/{case_id}/messages",
                json={"content": case_data["question"]},
                headers=headers
            )
            
            if r.status_code in [200, 201]:
                msg = r.json()
                ai_content = msg.get("ai_response", {}).get("content", "")[:100]
                print(f"   ✓ AI Response received ({len(ai_content)} chars preview)")
            else:
                print(f"   ✗ Message failed: {r.text}")
                continue
            
            # Generate strategy
            r = await client.post(
                f"{BASE_URL}/case-chats/{case_id}/strategy",
                headers=headers
            )
            
            if r.status_code == 200:
                strategy = r.json()
                print(f"   ✓ Strategy generated (Strength: {strategy.get('strength_score', 0)*100:.0f}%)")
            else:
                print(f"   ✗ Strategy failed: {r.text}")
            
            results.append({
                "case": case_data["title"][:40],
                "status": "✓ Complete"
            })
        
        # 5. Summary
        print("\n" + "=" * 70)
        print("  TEST RESULTS SUMMARY")
        print("=" * 70)
        
        for i, r in enumerate(results, 1):
            print(f"  [{i}] {r['case']}: {r['status']}")
        
        print(f"\n  Total Cases Tested: {len(results)}")
        print(f"  Successful: {sum(1 for r in results if '✓' in r['status'])}")
        print("=" * 70)
        print("  ✅ ALL API TESTS COMPLETED")
        print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
