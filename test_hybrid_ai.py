"""Test the new Hybrid AI system."""
import requests
import time

API = 'http://localhost:8000'

# Login
print("Logging in...")
token = requests.post(f'{API}/api/v1/auth/login', data={
    'username': 'testuser@lawgent.com',
    'password': 'Test123!'
}).json().get('access_token')
headers = {'Authorization': f'Bearer {token}'}

# Get case
cases = requests.get(f'{API}/api/v1/case-chats', headers=headers).json()
case_id = cases[0]['id']
print(f"Using case: {cases[0]['title']}\n")

# Test 1: Knowledge Base - Limitation
print("=" * 60)
print("TEST 1: KNOWLEDGE BASE (Limitation Period)")
print("=" * 60)
start = time.time()
resp = requests.post(f'{API}/api/v1/case-chats/{case_id}/messages', headers=headers, json={
    'content': 'What is the limitation period for property disputes?'
}, timeout=60)
elapsed = time.time() - start
ai_resp = resp.json().get('ai_response', {})
print(f"Time: {elapsed:.1f}s | Model: {ai_resp.get('model')}")
print(ai_resp.get('content', '')[:500])
print()

# Test 2: Knowledge Base - Injunction
print("=" * 60)
print("TEST 2: KNOWLEDGE BASE (Order 39 Injunction)")
print("=" * 60)
start = time.time()
resp = requests.post(f'{API}/api/v1/case-chats/{case_id}/messages', headers=headers, json={
    'content': 'How to get injunction under Order 39 CPC?'
}, timeout=60)
elapsed = time.time() - start
ai_resp = resp.json().get('ai_response', {})
print(f"Time: {elapsed:.1f}s | Model: {ai_resp.get('model')}")
print(ai_resp.get('content', '')[:500])
print()

# Test 3: Knowledge Base - Bail
print("=" * 60)
print("TEST 3: KNOWLEDGE BASE (Bail)")
print("=" * 60)
start = time.time()
resp = requests.post(f'{API}/api/v1/case-chats/{case_id}/messages', headers=headers, json={
    'content': 'What is the procedure for anticipatory bail under Section 438?'
}, timeout=60)
elapsed = time.time() - start
ai_resp = resp.json().get('ai_response', {})
print(f"Time: {elapsed:.1f}s | Model: {ai_resp.get('model')}")
print(ai_resp.get('content', '')[:500])
print()

# Test 4: Fast Model
print("=" * 60)
print("TEST 4: FAST AI MODEL (gemma2:2b)")
print("=" * 60)
start = time.time()
resp = requests.post(f'{API}/api/v1/case-chats/{case_id}/messages', headers=headers, json={
    'content': 'What are the grounds for quashing of FIR in cheque bounce case?'
}, timeout=60)
elapsed = time.time() - start
ai_resp = resp.json().get('ai_response', {})
print(f"Time: {elapsed:.1f}s | Model: {ai_resp.get('model')}")
print(ai_resp.get('content', '')[:600])
print()

# Test 5: Quick Context - Next Date
print("=" * 60)
print("TEST 5: QUICK CONTEXT (Next Hearing)")
print("=" * 60)
start = time.time()
resp = requests.post(f'{API}/api/v1/case-chats/{case_id}/messages', headers=headers, json={
    'content': 'When is the next hearing date?'
}, timeout=60)
elapsed = time.time() - start
ai_resp = resp.json().get('ai_response', {})
print(f"Time: {elapsed:.1f}s | Model: {ai_resp.get('model')}")
print(ai_resp.get('content', ''))
print()

print("=" * 60)
print("ALL TESTS COMPLETED!")
print("=" * 60)
