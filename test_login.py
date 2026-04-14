import requests

# Test login
print("Testing login API...")
response = requests.post(
    "http://localhost:8000/api/v1/auth/login",
    data={"username": "testuser@lawgent.com", "password": "Test@123"},
    headers={"Content-Type": "application/x-www-form-urlencoded"}
)

print(f"Status: {response.status_code}")
print(f"Response: {response.text}")

if response.status_code == 200:
    print("\n✅ Login successful!")
    token = response.json()["access_token"]
    print(f"Token: {token[:50]}...")
else:
    print("\n❌ Login failed")
    
    # Try to check if user exists
    import sqlite3
    conn = sqlite3.connect(r'D:\lawgent\backend\dev_lawgent.db')
    cursor = conn.cursor()
    user = cursor.execute("SELECT id, email, hashed_password FROM users WHERE email = 'testuser@lawgent.com'").fetchone()
    
    if user:
        print(f"\n✅ User found in database:")
        print(f"   Email: {user[1]}")
        print(f"   Hash: {user[2][:50]}...")
        
        # Test password hash
        import bcrypt
        test_pwd = "Test@123".encode('utf-8')
        stored_hash = user[2].encode('utf-8')
        
        if bcrypt.checkpw(test_pwd, stored_hash):
            print("   ✅ Password hash is correct!")
        else:
            print("   ❌ Password hash does NOT match!")
    else:
        print("\n❌ User NOT found in database")
    
    conn.close()
