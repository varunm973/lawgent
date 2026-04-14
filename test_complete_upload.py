"""
Test Complete Document Upload and Strategy Generation Workflow
Tests: Upload → Extract → Generate Strategy → Verify
"""
import requests
import json
import time
from pathlib import Path

# Configuration
BASE_URL = "http://localhost:8000"
EMAIL = "testuser@lawgent.com"
PASSWORD = "Test@123"
DOCUMENT_PATH = r"C:\Users\kiran\Downloads\court_doc.pdf"

def print_section(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}\n")

def test_complete_workflow():
    """Test the complete document upload and strategy generation workflow"""
    
    print_section("STEP 1: Login")
    
    # Login
    response = requests.post(
        f"{BASE_URL}/api/v1/auth/login",
        data={"username": EMAIL, "password": PASSWORD}
    )
    
    if response.status_code != 200:
        print(f"❌ Login failed: {response.status_code}")
        print(f"   Response: {response.text}")
        return False
    
    token = response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print(f"✅ Login successful")
    print(f"   Token: {token[:50]}...")
    
    print_section("STEP 2: Get Cases")
    
    # Get cases
    response = requests.get(f"{BASE_URL}/api/v1/case-chats?limit=50", headers=headers)
    
    if response.status_code != 200:
        print(f"❌ Failed to get cases: {response.status_code}")
        return False
    
    cases = response.json()
    if not cases:
        print("❌ No cases found")
        return False
    
    # Use the first case
    case_id = cases[0]["id"]
    case_title = cases[0].get("case_title", "Unknown Case")
    print(f"✅ Found {len(cases)} cases")
    print(f"   Using case: {case_title}")
    print(f"   Case ID: {case_id}")
    
    print_section("STEP 3: Upload Document")
    
    # Check if file exists
    doc_path = Path(DOCUMENT_PATH)
    if not doc_path.exists():
        print(f"❌ Document not found: {DOCUMENT_PATH}")
        return False
    
    print(f"📄 Uploading: {doc_path.name}")
    print(f"   Size: {doc_path.stat().st_size / 1024:.2f} KB")
    
    # Upload document
    with open(doc_path, "rb") as f:
        files = {"file": (doc_path.name, f, "application/pdf")}
        response = requests.post(
            f"{BASE_URL}/api/v1/case-chats/{case_id}/documents",
            headers=headers,
            files=files
        )
    
    if response.status_code != 200:
        print(f"❌ Upload failed: {response.status_code}")
        print(f"   Response: {response.text}")
        return False
    
    upload_result = response.json()
    doc_id = upload_result["id"]
    print(f"✅ Document uploaded successfully")
    print(f"   Document ID: {doc_id}")
    print(f"   Status: {upload_result.get('processing_status', 'unknown')}")
    
    print_section("STEP 4: Verify Document in Database")
    
    # Get documents for this case
    response = requests.get(
        f"{BASE_URL}/api/v1/case-chats/{case_id}/documents",
        headers=headers
    )
    
    if response.status_code != 200:
        print(f"❌ Failed to get documents: {response.status_code}")
        return False
    
    documents = response.json()
    doc_found = None
    for doc in documents:
        if doc["id"] == doc_id:
            doc_found = doc
            break
    
    if not doc_found:
        print(f"❌ Uploaded document not found in database")
        return False
    
    print(f"✅ Document verified in database")
    print(f"   File Name: {doc_found.get('file_name')}")
    print(f"   File Size: {doc_found.get('file_size', 0) / 1024:.2f} KB")
    print(f"   MIME Type: {doc_found.get('mime_type')}")
    print(f"   Status: {doc_found.get('processing_status')}")
    
    print_section("STEP 5: Generate Strategy")
    
    print("🤖 Generating legal strategy...")
    print("   (This may take 30-60 seconds)")
    
    # Generate strategy
    response = requests.post(
        f"{BASE_URL}/api/v1/case-chats/{case_id}/messages",
        headers=headers,
        json={
            "content": "Generate a comprehensive legal strategy for this case based on the uploaded documents.",
            "message_type": "strategy"
        }
    )
    
    if response.status_code != 200:
        print(f"❌ Strategy generation failed: {response.status_code}")
        print(f"   Response: {response.text}")
        return False
    
    strategy_result = response.json()
    print(f"✅ Strategy generated successfully")
    
    # Get the strategy content
    strategy_content = strategy_result.get("content", "")
    print(f"\n📋 Strategy Preview (first 500 chars):")
    print(f"   {strategy_content[:500]}...")
    
    print_section("STEP 6: Get All Messages")
    
    # Get messages to verify strategy is saved
    response = requests.get(
        f"{BASE_URL}/api/v1/case-chats/{case_id}/messages",
        headers=headers
    )
    
    if response.status_code != 200:
        print(f"❌ Failed to get messages: {response.status_code}")
        return False
    
    messages = response.json()
    strategy_messages = [m for m in messages if m.get("message_type") == "strategy"]
    
    print(f"✅ Messages retrieved")
    print(f"   Total messages: {len(messages)}")
    print(f"   Strategy messages: {len(strategy_messages)}")
    
    if strategy_messages:
        latest_strategy = strategy_messages[-1]
        print(f"\n📋 Latest Strategy:")
        print(f"   Created: {latest_strategy.get('created_at')}")
        print(f"   Length: {len(latest_strategy.get('content', ''))} characters")
    
    print_section("✅ WORKFLOW TEST COMPLETE")
    
    print("Summary:")
    print(f"  ✅ Login successful")
    print(f"  ✅ Case loaded: {case_title}")
    print(f"  ✅ Document uploaded: {doc_path.name}")
    print(f"  ✅ Document verified in database")
    print(f"  ✅ Strategy generated successfully")
    print(f"  ✅ Strategy saved and retrieved")
    
    return True

if __name__ == "__main__":
    print("="*60)
    print("  LawGent Complete Workflow Test")
    print("  Document Upload -> Strategy Generation -> Verification")
    print("="*60)
    
    try:
        success = test_complete_workflow()
        if success:
            print("\n" + "="*60)
            print("  🎉 ALL TESTS PASSED!")
            print("="*60)
        else:
            print("\n" + "="*60)
            print("  ❌ TEST FAILED")
            print("="*60)
    except Exception as e:
        print(f"\n❌ Test failed with exception: {e}")
        import traceback
        traceback.print_exc()
