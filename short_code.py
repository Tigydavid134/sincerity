import sqlite3

DB_PATH = "sincerity.db"

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

# Add the new column if it doesn't exist yet
try:
    cur.execute("ALTER TABLE Commitments ADD COLUMN short_code TEXT;")
    print("short_code column added.")
except sqlite3.OperationalError as e:
    print("Could not add column (it may already exist):", e)

conn.commit()
conn.close()
