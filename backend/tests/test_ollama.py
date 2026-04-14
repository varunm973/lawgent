import httpx

r = httpx.post(
    'http://localhost:11434/api/generate',
    json={
        'model': 'llama3.1:8b',
        'prompt': 'You are a legal AI. What is Section 302 IPC? Answer in 2 sentences.',
        'stream': False
    },
    timeout=60
)
print('Status:', r.status_code)
print('Full:', r.json())
