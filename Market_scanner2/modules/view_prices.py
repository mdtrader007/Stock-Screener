import sys
from pathlib import Path
import sqlite3

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT_DIR))

from config import DB_FILE


conn = sqlite3.connect(DB_FILE)

cursor = conn.cursor()

cursor.execute("""
SELECT symbol,
       price,
       timestamp
FROM prices
ORDER BY id DESC
LIMIT 20
""")

rows = cursor.fetchall()

print("\nLatest Records\n")

for row in rows:
    print(row)

conn.close()