import sqlite3
from pathlib import Path

DB_FILE = Path("database/scanner.db")


def init_database():

    DB_FILE.parent.mkdir(exist_ok=True)

    conn = sqlite3.connect(DB_FILE)

    cursor = conn.cursor()

    cursor.execute("""

    CREATE TABLE IF NOT EXISTS candles(

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        symbol TEXT,

        candle_time TEXT,

        open REAL,

        high REAL,

        low REAL,

        close REAL,

        volume INTEGER

    )

    """)

    cursor.execute("""

    CREATE UNIQUE INDEX IF NOT EXISTS

    idx_symbol_time

    ON candles(symbol,candle_time)

    """)

    conn.commit()

    conn.close()


if __name__ == "__main__":

    init_database()

    print("Database Ready.")