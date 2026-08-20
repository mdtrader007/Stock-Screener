import sys
import time
import sqlite3
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd
import yfinance as yf

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT_DIR))

from config import CSV_FILE, DB_FILE

# --------------------------------------------------
# SETTINGS
# --------------------------------------------------

MAX_WORKERS = 10

# --------------------------------------------------
# LOAD SYMBOLS
# --------------------------------------------------

df_symbols = pd.read_csv(CSV_FILE)

df_symbols.columns = (
    df_symbols.columns
    .str.strip()
    .str.lower()
)

SYMBOLS = (
    df_symbols["symbol"]
    .astype(str)
    .str.strip()
    .tolist()
)

print(f"Loaded {len(SYMBOLS)} Symbols")

# --------------------------------------------------
# FETCH LIVE PRICE
# --------------------------------------------------

def get_price(symbol):

    try:

        ticker = yf.Ticker(f"{symbol}.NS")

        price = ticker.fast_info.get("lastPrice")

        if price is None:
            return None

        return (
            symbol,
            round(float(price), 2)
        )

    except Exception:

        return None


# --------------------------------------------------
# FETCH ALL STOCKS
# --------------------------------------------------

def fetch_all_prices():

    prices = []

    with ThreadPoolExecutor(
        max_workers=MAX_WORKERS
    ) as executor:

        futures = [
            executor.submit(
                get_price,
                symbol
            )
            for symbol in SYMBOLS
        ]

        for future in as_completed(futures):

            try:

                result = future.result()

                if result:

                    prices.append(result)

            except Exception:

                pass

    return prices


# --------------------------------------------------
# SAVE TO DATABASE
# --------------------------------------------------

def save_prices_bulk(prices):

    conn = sqlite3.connect(DB_FILE)

    cursor = conn.cursor()

    cursor.executemany(

        """
        INSERT INTO prices(symbol,price)

        VALUES(?,?)

        """,

        prices

    )

    conn.commit()

    conn.close()


# --------------------------------------------------
# DELETE DATA OLDER THAN 30 MINUTES
# --------------------------------------------------

def cleanup_old_data():

    conn = sqlite3.connect(DB_FILE)

    cursor = conn.cursor()

    cursor.execute(

        """

        DELETE FROM prices

        WHERE timestamp <

        datetime('now','-30 minutes')

        """

    )

    deleted = cursor.rowcount

    conn.commit()

    conn.close()

    return deleted


# --------------------------------------------------
# RUN ONE SCAN
# --------------------------------------------------

def run_scan():

    prices = fetch_all_prices()

    if prices:

        save_prices_bulk(prices)

    return len(prices)


# --------------------------------------------------
# WAIT FOR NEXT FULL MINUTE
# --------------------------------------------------

def wait_for_next_minute():

    while True:

        now = datetime.now()

        if now.second == 0:

            break

        remaining = 60 - now.second

        print(

            f"Waiting {remaining} sec "

            f"({now.strftime('%H:%M:%S')})"

        )

        time.sleep(1)


# --------------------------------------------------
# MAIN
# --------------------------------------------------

if __name__ == "__main__":

    print("\n====================================")
    print("NIFTY MOMENTUM COLLECTOR STARTED")
    print("====================================\n")

    print(f"Symbols : {len(SYMBOLS)}")

    print(f"Workers : {MAX_WORKERS}\n")

    while True:

        # Wait until HH:MM:00

        wait_for_next_minute()

        start = time.time()

        try:

            saved = run_scan()

            deleted = cleanup_old_data()

            duration = round(

                time.time() - start,

                2

            )

            print(

                f"[{datetime.now().strftime('%H:%M:%S')}] "

                f"Saved={saved} | "

                f"Deleted={deleted} | "

                f"Time={duration}s"

            )

        except Exception as e:

            print("ERROR :", e)