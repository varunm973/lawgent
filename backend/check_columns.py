import sqlite3

conn = sqlite3.connect('dev_lawgent.db')
cursor = conn.cursor()

cursor.execute('PRAGMA table_info(case_documents)')
columns = cursor.fetchall()

print("\nCurrent case_documents table columns:")
for col in columns:
    print(f"  {col[1]:25s} {col[2]:15s}")

conn.close()
