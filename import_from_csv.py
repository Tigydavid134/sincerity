import sqlite3
import pandas as pd
from datetime import datetime
import hashlib

DB_PATH = "sincerity.db"
CSV_PATH = "parsed_commitments.csv"

df = pd.read_csv(CSV_PATH)

# Use the 'confidence' column from parsed_commitments.csv
df['declared_confidence_pct'] = df['confidence'].fillna(0).astype(int)

now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

def make_id(row, idx):
    # Simple id based on current date + index
    return f"{datetime.now().strftime('%Y%m%d')}-{idx}"

def make_deadline(row):
    val = str(row.get("deadline_raw", "")).strip()
    return val or now_str

def make_timestamp_created(row):
    # If you later add a created timestamp, use that here
    return now_str

def make_hash(row, id_):
    payload = f"{id_}|{row.get('commitment','')}|{row['declared_confidence_pct']}|{row.get('deadline_raw','')}|{row.get('category','')}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()

rows_to_insert = []

for idx, row in df.iterrows():
    commitment_text = str(row.get("commitment", "")).strip()
    if not commitment_text:
        continue  # skip blank commitment rows

    id_ = make_id(row, idx)
    timestamp_created = make_timestamp_created(row)
    declared_confidence_pct = int(row["declared_confidence_pct"])
    deadline_datetime = make_deadline(row)
    category = row.get("category", "uncategorized")

    outcome = str(row.get("outcome", "pending")).lower() or "pending"
    completion_timestamp = str(row.get("completion_raw", "")).strip() or None
    delta_minutes = None  # compute later in analysis

    commitment_hash = make_hash(row, id_)
    zk_receipt = None
    sincerity_score = None

    rows_to_insert.append(
        (id_, timestamp_created, commitment_text, declared_confidence_pct,
         deadline_datetime, category, outcome, completion_timestamp,
         delta_minutes, commitment_hash, zk_receipt, sincerity_score)
    )

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

cur.executemany("""
INSERT OR REPLACE INTO commitments (
    id,
    timestamp_created,
    commitment_text,
    declared_confidence_pct,
    deadline_datetime,
    category,
    outcome,
    completion_timestamp,
    delta_minutes,
    commitment_hash,
    zk_receipt,
    sincerity_score
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
""", rows_to_insert)

conn.commit()
conn.close()

print(f"Imported {len(rows_to_insert)} rows into sincerity.db")
