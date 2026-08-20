import sys
from pathlib import Path
import sqlite3
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT_DIR))

from config import DB_FILE


def calculate_pct(current_price, old_price):

    if old_price is None or old_price == 0:
        return None

    return round(
        ((current_price - old_price) / old_price) * 100,
        2
    )


def get_stock_momentum(symbol):

    conn = sqlite3.connect(DB_FILE)

    query = f"""
    SELECT price, timestamp
    FROM prices
    WHERE symbol = '{symbol}'
    ORDER BY timestamp DESC
    LIMIT 12
    """

    df = pd.read_sql_query(query, conn)

    conn.close()

    if len(df) < 11:
        return None

    current_price = df.iloc[0]["price"]

    price_1m = df.iloc[2]["price"]
    price_3m = df.iloc[6]["price"]
    price_5m = df.iloc[10]["price"]

    return {
        "symbol": symbol,
        "current": current_price,
        "change_1m": calculate_pct(current_price, price_1m),
        "change_3m": calculate_pct(current_price, price_3m),
        "change_5m": calculate_pct(current_price, price_5m),
    }


if __name__ == "__main__":

    symbols = [
        "RELIANCE",
        "TCS",
        "INFY",
        "HDFCBANK",
        "ICICIBANK",
        "SBIN",
        "LT",
        "BHARTIARTL",
        "ITC",
        "HINDUNILVR"
    ]

    print("\nMomentum Results\n")

    for symbol in symbols:

        result = get_stock_momentum(symbol)

        if result:

            print(
                f"{result['symbol']:12} "
                f"1m={result['change_1m']:>7}% "
                f"3m={result['change_3m']:>7}% "
                f"5m={result['change_5m']:>7}%"
            )