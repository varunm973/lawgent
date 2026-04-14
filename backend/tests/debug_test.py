import requests

# Login
resp = requests.post("http://localhost:8000/api/v1/auth/login", data={
    "username": "testuser@lawgent.com",
    "password": "Test123!"
})
token = resp.json()["access_token"]
headers = {"Authorization": f"Bearer {token}"}

# Test case creation
payload = {
    "case_data": {"case_title": "Debug Test Case"},
    "deadlines": [],
    "create_new_case": True
}

print("Sending request...")
resp = requests.post("http://localhost:8000/api/v1/caseguardian/confirm-and-create",
                    headers=headers, json=payload)

print(f"Status: {resp.status_code}")
print(f"Response: {resp.text}")
