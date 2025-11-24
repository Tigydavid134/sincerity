import sqlite3
import pandas as pd

conn = sqlite3.connect("sincerity.db")

df = pd.read_sql_query("SELECT * FROM commitments", conn)

print(df)

conn.close()
