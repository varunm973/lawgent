#!/usr/bin/env python
"""Test real AI document extraction - NOT mock data"""
import httpx
import json

BASE_URL = "http://localhost:8000"
CREDENTIALS = {
    "username": "testuser@lawgent.com",
    "password": "Test123!"
}

def main():
    print("=" * 60)
    print("TESTING REAL AI DOCUMENT EXTRACTION")
    print("=" * 60)
    
    # Step 1: Login
    print("\n📝 Step 1: Login")
    print(f"   Using: {CREDENTIALS['username']}")
    
    try:
        login_resp = httpx.post(
            f"{BASE_URL}/api/v1/auth/login",
            data=CREDENTIALS
        )
    except Exception as e:
        print(f"❌ Cannot connect to server: {e}")
        print("   Make sure backend is running: python dev_server.py")
        return
    
    if login_resp.status_code != 200:
        print(f"❌ Login failed: {login_resp.status_code}")
        print(f"   {login_resp.text}")
        return
    
    token = login_resp.json()["access_token"]
    print("✅ Login successful")
    
    # Step 2: Upload court order
    print("\n📤 Step 2: Upload Court Order")
    print("   File: C:/Users/kiran/Downloads/court_order.webp")
    print("   Using REAL AI (moondream vision model)...")
    
    with open("C:/Users/kiran/Downloads/court_order.webp", "rb") as f:
        upload_resp = httpx.post(
            f"{BASE_URL}/api/v1/caseguardian/upload-document",
            files={"file": ("court_order.webp", f, "image/webp")},
            data={"auto_create_deadlines": "true"},
            headers={"Authorization": f"Bearer {token}"},
            timeout=180
        )
    
    print(f"   Status: {upload_resp.status_code}")
    
    if upload_resp.status_code != 200:
        print(f"❌ Upload failed: {upload_resp.text}")
        return
    
    result = upload_resp.json()
    
    print("\n📊 AI EXTRACTION RESULTS:")
    print(json.dumps(result, indent=2))
    
    # Check if AI actually worked
    if result.get("warnings") and "Could not extract text" in str(result.get("warnings", [])):
        print("\n⚠️  WARNING: AI extraction failed!")
    elif result.get("extracted_dates", {}).get("deadlines"):
        print("\n✅ AI SUCCESSFULLY extracted deadlines!")
    elif result.get("extracted_dates", {}).get("order_date"):
        print(f"\n✅ AI SUCCESSFULLY extracted order info!")
        print(f"   Case: {result.get('extracted_dates', {}).get('case_number')}")
        print(f"   Court: {result.get('extracted_dates', {}).get('court_name')}")
        print(f"   Order Date: {result.get('extracted_dates', {}).get('order_date')}")
        print(f"   (No future deadlines found in this document)")
    else:
        print("\n⚠️  AI ran but found no dates in document")
    
    # Step 3: Get deadlines
    print("\n📋 Step 3: Check All Deadlines")
    deadlines_resp = httpx.get(
        f"{BASE_URL}/api/v1/caseguardian/deadlines",
        headers={"Authorization": f"Bearer {token}"},
        timeout=30
    )
    
    deadlines = deadlines_resp.json().get("deadlines", [])
    print(f"   Total deadlines: {len(deadlines)}")
    
    for dl in deadlines[:5]:
        print(f"   - {dl.get('title')}: {dl.get('deadline_date')} ({dl.get('status')})")

if __name__ == "__main__":
    main()
