import sys
sys.path.insert(0, r'D:\lawgent\backend')

from app.core.security import hash_password
import sqlite3

# Hash the password
hashed = hash_password("Test@123")
print(f"Hashed: {hashed[:50]}...")

# Update database
conn = sqlite3.connect(r'D:\lawgent\backend\dev_lawgent.db')
conn.execute('UPDATE users SET password_hash = ? WHERE email = ?', (hashed, 'testuser@lawgent.com'))
conn.commit()
print("✅ Password reset to: Test@123")
conn.close()
