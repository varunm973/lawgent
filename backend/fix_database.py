import sqlite3
import sys

db_path = r"d:\lawgent\backend\dev_lawgent.db"

try:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Check current schema
    print("Current case_documents schema:")
    cursor.execute("PRAGMA table_info(case_documents)")
    columns = cursor.fetchall()
    for col in columns:
        print(f"  {col[1]} - {col[2]}")
    
    # Check required columns
    col_names = [col[1] for col in columns]
    
    required_columns = {
        "user_id": "VARCHAR(36)",
        "mime_type": "VARCHAR(100)",
        "document_type": "VARCHAR(50)",
        "uploaded_via": "VARCHAR(20)",
        "updated_at": "DATETIME"
    }
    
    added = []
    for col_name, col_type in required_columns.items():
        if col_name not in col_names:
            print(f"\n❌ {col_name} column is MISSING")
            print(f"Adding {col_name} column...")
            cursor.execute(f"ALTER TABLE case_documents ADD COLUMN {col_name} {col_type}")
            conn.commit()
            print(f"✅ {col_name} column added successfully")
            added.append(col_name)
        else:
            print(f"✅ {col_name} column already exists")
    
    # Also add client_phone to case_chats table for SMS notifications
    print("\n\nChecking case_chats table...")
    cursor.execute("PRAGMA table_info(case_chats)")
    case_columns = cursor.fetchall()
    case_col_names = [col[1] for col in case_columns]
    
    print("Current case_chats columns:")
    for col in case_columns:
        print(f"  {col[1]:25s} {col[2]:15s}")
    
    if "client_phone" not in case_col_names:
        print("\n❌ client_phone column is MISSING in case_chats")
        print("Adding client_phone column...")
        cursor.execute("ALTER TABLE case_chats ADD COLUMN client_phone VARCHAR(15)")
        conn.commit()
        print("✅ client_phone column added successfully to case_chats")
        added.append("client_phone (case_chats)")
    else:
        print("✅ client_phone column already exists in case_chats")
    
    conn.close()
    if added:
        print(f"\n✅ Database fixed - Added: {', '.join(added)}")
    else:
        print("\n✅ All required columns already exist")
    
except Exception as e:
    print(f"\n❌ Error: {e}")
    sys.exit(1)
