"""
Test document upload functionality
"""

import httpx
import asyncio
from pathlib import Path

BASE_URL = "http://localhost:8000"
EMAIL = "testuser@lawgent.com"
PASSWORD = "Test123!"

async def test_upload():
    """Test document upload"""
    
    # Login
    print("Logging in...")
    async with httpx.AsyncClient(timeout=30) as client:
        # Use form data for login
        response = await client.post(
            f"{BASE_URL}/api/v1/auth/login",
            data={"username": EMAIL, "password": PASSWORD}
        )
        if response.status_code != 200:
            print(f"[FAIL] Login failed: {response.status_code}")
            return
        
        data = response.json()
        access_token = data.get("access_token")
        print("[OK] Logged in\n")
        
        # Get case
        print("Fetching cases...")
        response = await client.get(
            f"{BASE_URL}/api/v1/case-chats",
            headers={"Authorization": f"Bearer {access_token}"}
        )
        if response.status_code != 200:
            print(f"[FAIL] Cases API failed: {response.status_code}")
            print(f"Response: {response.text}")
            return
            
        cases_data = response.json()
        print(f"DEBUG: Cases response: {cases_data}")
        
        if not cases_data or len(cases_data) == 0:
            print(f"[FAIL] No cases found")
            return
        
        # Handle both list and dict responses
        if isinstance(cases_data, list):
            case_id = cases_data[0].get("id")
            case_title = cases_data[0].get("title", "Unknown")
        else:
            # Might be wrapped in a data key
            case_list = cases_data.get("cases", cases_data.get("data", []))
            if not case_list:
                print(f"[FAIL] No cases in response")
                return
            case_id = case_list[0].get("id")
            case_title = case_list[0].get("title", "Unknown")
            
        print(f"[OK] Using case: {case_title} (ID: {case_id})\n")
        
        # Create a test file
        test_file_path = Path(__file__).parent / "test_document.txt"
        with open(test_file_path, "w") as f:
            f.write("Test legal document content for upload testing.\n")
            f.write("This is a sample document to verify document upload functionality.\n")
        
        print("Uploading document...")
        
        # Upload document
        with open(test_file_path, "rb") as f:
            files = {"file": ("test_document.txt", f, "text/plain")}
            data_form = {
                "document_type": "petition",
                "document_date": "2024-01-01"
            }
            
            response = await client.post(
                f"{BASE_URL}/api/v1/case-chats/{case_id}/documents",
                headers={"Authorization": f"Bearer {access_token}"},
                files=files,
                data=data_form
            )
        
        if response.status_code == 200:
            result = response.json()
            print(f"[OK] Document uploaded successfully!")
            print(f"    Document ID: {result.get('id')}")
            print(f"    File name: {result.get('file_name')}")
            print(f"    File size: {result.get('file_size')} bytes")
            print(f"    Status: {result.get('processing_status')}\n")
            
            # Get documents list
            print("Fetching documents list...")
            response = await client.get(
                f"{BASE_URL}/api/v1/case-chats/{case_id}/documents",
                headers={"Authorization": f"Bearer {access_token}"}
            )
            if response.status_code == 200:
                docs = response.json()
                print(f"[OK] Found {len(docs)} document(s) in case")
                for doc in docs[:5]:  # Show first 5
                    print(f"    - {doc.get('file_name', 'Unknown')} ({doc.get('document_type', 'unknown')})")
            else:
                print(f"[FAIL] Failed to fetch documents: {response.status_code}")
                
        else:
            print(f"[FAIL] Upload failed: {response.status_code}")
            print(f"Response: {response.text}")
        
        # Clean up
        if test_file_path.exists():
            test_file_path.unlink()

if __name__ == "__main__":
    asyncio.run(test_upload())
