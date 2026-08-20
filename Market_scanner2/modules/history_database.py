import sqlite3
from pathlib import Path

# --------------------------------------------------
# DATABASE LOCATION
# --------------------------------------------------

ROOT_DIR = Path(__file__).resolve().parent.parent

DB_FOLDER = ROOT_DIR / "database"

DB_FOLDER.mkdir(exist_ok=True)

DB_FILE = DB_FOLDER / "market_history.db"


# --------------------------------------------------
# CREATE DATABASE
# --------------------------------------------------

def create_database():

    conn = sqlite3.connect(DB_FILE)

    cursor = conn.cursor()

    # ----------------------------------------------
    # STOCK MASTER
    # ----------------------------------------------

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS stocks(

        symbol TEXT PRIMARY KEY,

        company_name TEXT,

        industry TEXT,

        exchange TEXT

    )
    """)

    # ----------------------------------------------
    # CANDLES
    # ----------------------------------------------

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS candles(

        symbol TEXT NOT NULL,

        timeframe TEXT NOT NULL,

        datetime TEXT NOT NULL,

        open REAL,

        high REAL,

        low REAL,

        close REAL,

        volume INTEGER,

        PRIMARY KEY(symbol,timeframe,datetime)

    )
    """)

    # ----------------------------------------------
    # INDEXES
    # ----------------------------------------------

    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_symbol
    ON candles(symbol)
    """)

    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_symbol_tf
    ON candles(symbol,timeframe)
    """)

    cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_datetime
    ON candles(datetime)
    """)

    conn.commit()

    conn.close()

    print("======================================")
    print("Market History Database Created")
    print(DB_FILE)
    print("======================================")


# --------------------------------------------------
# MAIN
# --------------------------------------------------

if __name__ == "__main__":

    create_database()