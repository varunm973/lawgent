"""
LawGent API Endpoint Test
=========================

Tests all case-chat API endpoints with real HTTP requests.
"""

import asyncio
import uuid
import os
import sys
from datetime import datetime
from pathlib import Path

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import httpx


BASE_URL = "http://localhost:8000/api/v1"


async def run_api_tests():
    """Run API endpoint tests."""
    
    print("=" * 70)
    print("  LawGent API Endpoint Tests")
    print("=" * 70)
    
    async with httpx.AsyncClient(timeout=30) as client:
        
        # Test 1: Health Check
        print("\n[1] Testing Health Endpoint...")
        try:
            response = await client.get("http://localhost:8000/health")
            if response.status_code == 200:
                print(f"   ✓ Health check passed: {response.json()}")
            else:
                print(f"   ✗ Health check failed: {response.status_code}")
        except Exception as e:
            print(f"   ✗ Connection failed: {e}")
            print("\n   ERROR: Server not running. Start with: uvicorn app.main:app --reload")
            return False
        
        # Test 2: Create Case Chat (without auth - should fail or succeed based on config)
        print("\n[2] Testing Create Case Chat...")
        case_data = {
            "title": "API Test - Sharma vs State",
            "case_number": "API-TEST-001",
            "case_type": "criminal",
            "court_type": "high_court",
            "court_name": "Delhi High Court",
            "client_name": "Test Client",
            "opposite_party": "State of Delhi"
        }
        
        try:
            response = await client.post(
                f"{BASE_URL}/case-chats/",
                json=case_data
            )
            print(f"   Response: {response.status_code}")
            if response.status_code in [200, 201]:
                result = response.json()
                print(f"   ✓ Case created: {result.get('id', 'N/A')}")
            elif response.status_code == 401:
                print("   ℹ Auth required (expected in production mode)")
            else:
                print(f"   Response: {response.text[:200]}")
        except Exception as e:
            print(f"   ✗ Error: {e}")
        
        # Test 3: List Case Chats
        print("\n[3] Testing List Case Chats...")
        try:
            response = await client.get(f"{BASE_URL}/case-chats/")
            print(f"   Response: {response.status_code}")
            if response.status_code == 200:
                result = response.json()
                print(f"   ✓ Cases found: {len(result.get('items', []))}")
            elif response.status_code == 401:
                print("   ℹ Auth required")
        except Exception as e:
            print(f"   ✗ Error: {e}")
        
        # Test 4: Auth Endpoints
        print("\n[4] Testing Auth Endpoints...")
        
        # Register
        register_data = {
            "email": f"test_{uuid.uuid4().hex[:8]}@test.com",
            "password": "TestPassword123!",
            "full_name": "Test User",
            "firm_name": "Test Law Firm"
        }
        
        try:
            response = await client.post(
                f"{BASE_URL}/auth/register",
                json=register_data
            )
            print(f"   Register: {response.status_code}")
            
            if response.status_code in [200, 201]:
                print("   ✓ Registration successful")
                
                # Login
                login_data = {
                    "username": register_data["email"],
                    "password": register_data["password"]
                }
                response = await client.post(
                    f"{BASE_URL}/auth/login",
                    data=login_data
                )
                print(f"   Login: {response.status_code}")
                
                if response.status_code == 200:
                    tokens = response.json()
                    access_token = tokens.get("access_token")
                    print(f"   ✓ Login successful, token received")
                    
                    # Test authenticated endpoint
                    headers = {"Authorization": f"Bearer {access_token}"}
                    
                    # Create case with auth
                    print("\n[5] Testing Authenticated Case Creation...")
                    response = await client.post(
                        f"{BASE_URL}/case-chats/",
                        json=case_data,
                        headers=headers
                    )
                    print(f"   Response: {response.status_code}")
                    
                    if response.status_code in [200, 201]:
                        case = response.json()
                        case_id = case.get("id")
                        print(f"   ✓ Case created: {case_id}")
                        
                        # Test sending message
                        print("\n[6] Testing Send Message...")
                        message_data = {
                            "content": "What are the key legal issues in this case?"
                        }
                        response = await client.post(
                            f"{BASE_URL}/case-chats/{case_id}/messages",
                            json=message_data,
                            headers=headers
                        )
                        print(f"   Response: {response.status_code}")
                        
                        if response.status_code in [200, 201]:
                            msg = response.json()
                            print(f"   ✓ Message sent, AI response received")
                            print(f"   AI Preview: {msg.get('ai_response', {}).get('content', '')[:100]}...")
                        
                        # Test get case
                        print("\n[7] Testing Get Case...")
                        response = await client.get(
                            f"{BASE_URL}/case-chats/{case_id}",
                            headers=headers
                        )
                        print(f"   Response: {response.status_code}")
                        
                        if response.status_code == 200:
                            case = response.json()
                            print(f"   ✓ Case retrieved: {case.get('title')}")
                        
                        # Test strategy generation
                        print("\n[8] Testing Strategy Generation...")
                        response = await client.post(
                            f"{BASE_URL}/case-chats/{case_id}/strategy",
                            headers=headers
                        )
                        print(f"   Response: {response.status_code}")
                        
                        if response.status_code == 200:
                            strategy = response.json()
                            print(f"   ✓ Strategy generated")
                            print(f"   Strength Score: {strategy.get('strength_score', 'N/A')}")
                    else:
                        print(f"   Response: {response.text[:200]}")
                        
        except Exception as e:
            print(f"   ✗ Error: {e}")
            import traceback
            traceback.print_exc()
    
    print("\n" + "=" * 70)
    print("  API Tests Completed")
    print("=" * 70)
    
    return True


if __name__ == "__main__":
    asyncio.run(run_api_tests())
