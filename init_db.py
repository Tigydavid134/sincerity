import sqlite3

conn = sqlite3.connect("sincerity.db")
cur = conn.cursor()

cur.execute("""
CREATE TABLE IF NOT EXISTS commitments (
    id TEXT PRIMARY KEY,
    timestamp_created TEXT NOT NULL,
    commitment_text TEXT NOT NULL,
    declared_confidence_pct INTEGER NOT NULL,
    deadline_datetime TEXT NOT NULL,
    category TEXT NOT NULL,

    outcome TEXT DEFAULT 'pending',
    completion_timestamp TEXT,
    delta_minutes INTEGER,

    commitment_hash TEXT,
    zk_receipt TEXT,
    sincerity_score REAL
);
""")

conn.commit()
conn.close()

print("Initialized sincerity.db with commitments table.")
