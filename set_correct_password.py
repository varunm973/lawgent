import sqlite3
import hashlib

# SET PERMANENT PASSWORD: Test123!
password_hash = hashlib.sha256("Test123!".encode()).hexdigest()

conn = sqlite3.connect("backend/dev_lawgent.db")
cursor = conn.cursor()

# Update to the password you're using
cursor.execute("""
    UPDATE users 
    SET hashed_password = ?
    WHERE email = 'testuser@lawgent.com'
""", (password_hash,))

conn.commit()

# Verify
cursor.execute("SELECT email, hashed_password FROM users WHERE email = 'testuser@lawgent.com'")
result = cursor.fetchone()

print("FIXED CREDENTIALS:")
print(f"Email: testuser@lawgent.com")
print(f"Password: Test123!")
print(f"Hash set: {password_hash}")
print(f"\nLogin should now work!")

conn.close()
