"""Test AI with case that has documents."""
import requests
import time

API = 'http://localhost:8000'
token = requests.post(f'{API}/api/v1/auth/login', data={
    'username': 'testuser@lawgent.com', 'password': 'Test123!'
}).json().get('access_token')
headers = {'Authorization': f'Bearer {token}'}

case_id = '0fa407f1-ae9c-4b34-8624-e8b8f730eeb8'

print('Testing AI on Annapurna case (has 2 documents):')
print('='*60)

# Test 1: Analyze documents
start = time.time()
resp = requests.post(f'{API}/api/v1/case-chats/{case_id}/messages', headers=headers, json={
    'content': 'Analyze the case based on the uploaded documents'
}, timeout=60)
elapsed = time.time() - start
ai_resp = resp.json().get('ai_response', {})
model = ai_resp.get('model', 'unknown')
content = ai_resp.get('content', '')
print(f'Time: {elapsed:.1f}s | Model: {model}')
print(content[:800])
print()

# Test 2: Strategy with documents
print('='*60)
print('Testing Strategy Generation:')
print('='*60)
start = time.time()
resp = requests.post(f'{API}/api/v1/case-chats/{case_id}/strategy', headers=headers, timeout=120)
elapsed = time.time() - start
strategy = resp.json().get('strategy', '')
print(f'Time: {elapsed:.1f}s')
print(strategy[:800])
