import sqlite3
import hashlib

# SHA256 hash for "password123"
password_hash = hashlib.sha256("password123".encode()).hexdigest()

conn = sqlite3.connect("backend/dev_lawgent.db")
cursor = conn.cursor()

# Update password
cursor.execute("""
    UPDATE users 
    SET hashed_password = ?
    WHERE email = 'testuser@lawgent.com'
""", (password_hash,))

conn.commit()

# Verify
cursor.execute("SELECT email, hashed_password FROM users WHERE email = 'testuser@lawgent.com'")
result = cursor.fetchone()

print(f"Email: {result[0]}")
print(f"Password Hash: {result[1]}")
print(f"Expected Hash: {password_hash}")
print(f"Match: {result[1] == password_hash}")

conn.close()
