import sys
from pathlib import Path
import sqlite3
import pandas as pd
import yfinance as yf
from datetime import datetime

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT_DIR))

from config import CSV_FILE, DB_FILE


def load_symbols():
    df = pd.read_csv(CSV_FILE)
    return df["symbol"].tolist()


def get_price(symbol):
    try:
        ticker = yf.Ticker(f"{symbol}.NS")

        price = ticker.fast_info.get("lastPrice")

        if price is None:
            return None

        return round(float(price), 2)

    except Exception:
        return None


def save_price(symbol, price):
    conn = sqlite3.connect(DB_FILE)

    cursor = conn.cursor()

    cursor.execute(
        """
        INSERT INTO prices(symbol, price)
        VALUES (?, ?)
        """,
        (symbol, price)
    )

    conn.commit()
    conn.close()


if __name__ == "__main__":

    symbols = load_symbols()

    print(f"\nFetching {len(symbols)} stocks...\n")

    success = 0

    for symbol in symbols:

        price = get_price(symbol)

        if price is not None:

            save_price(symbol, price)

            print(f"Saved {symbol} = {price}")

            success += 1

    print(f"\nCompleted. Saved {success} prices.")