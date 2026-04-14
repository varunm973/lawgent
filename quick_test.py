"""Quick test of hybrid AI and document reprocessing."""
import requests
import time

API = "http://localhost:8000"

# Login
print("1. Logging in...")
login = requests.post(f"{API}/api/v1/auth/login", data={
    "username": "testuser@lawgent.com",
    "password": "Test123!"
})
token = login.json().get("access_token")
headers = {"Authorization": f"Bearer {token}"}
print("   ✅ Logged in")

# Reprocess documents
print("\n2. Reprocessing stuck documents...")
try:
    reprocess = requests.post(f"{API}/api/v1/documents/reprocess-all", headers=headers)
    print(f"   {reprocess.json()}")
except Exception as e:
    print(f"   Error: {e}")

# Get cases
print("\n3. Getting cases...")
cases = requests.get(f"{API}/api/v1/case-chats", headers=headers).json()
if cases:
    case_id = cases[0]["id"]
    print(f"   Using case: {cases[0]['title']}")
    
    # Test chat with knowledge base
    print("\n4. Testing Knowledge Base (limitation period)...")
    start = time.time()
    resp = requests.post(f"{API}/api/v1/case-chats/{case_id}/messages", headers=headers, json={
        "content": "What is the limitation period for filing a civil suit?"
    })
    elapsed = time.time() - start
    if resp.status_code == 200:
        content = resp.json().get("ai_response", {}).get("content", "")[:500]
        model = resp.json().get("ai_response", {}).get("model", "unknown")
        print(f"   ✅ Response in {elapsed:.1f}s (model: {model})")
        print(f"   {content}")
    
    # Test chat with fast model
    print("\n5. Testing Fast Model (gemma2:2b)...")
    start = time.time()
    resp = requests.post(f"{API}/api/v1/case-chats/{case_id}/messages", headers=headers, json={
        "content": "What documents should I prepare for the next hearing?"
    }, timeout=60)
    elapsed = time.time() - start
    if resp.status_code == 200:
        content = resp.json().get("ai_response", {}).get("content", "")[:500]
        model = resp.json().get("ai_response", {}).get("model", "unknown")
        print(f"   ✅ Response in {elapsed:.1f}s (model: {model})")
        print(f"   {content}")
    
    # Test strategy
    print("\n6. Testing Strategy Generation...")
    start = time.time()
    resp = requests.post(f"{API}/api/v1/case-chats/{case_id}/strategy", headers=headers, timeout=120)
    elapsed = time.time() - start
    if resp.status_code == 200:
        content = resp.json().get("strategy", "")[:500]
        print(f"   ✅ Response in {elapsed:.1f}s")
        print(f"   {content}")

print("\n✅ All tests completed!")
