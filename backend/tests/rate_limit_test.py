import requests

print("Testing rate limiting on login endpoint...")
for i in range(15):
    r = requests.post(
        "http://localhost:8000/api/v1/auth/login", 
        data={"username": "x", "password": "x"}
    )
    print(f"Request {i+1}: Status {r.status_code}")
    if r.status_code == 429:
        print(f"✅ RATE LIMITED after {i+1} requests!")
        break
else:
    print("❌ No rate limiting detected after 15 requests")
