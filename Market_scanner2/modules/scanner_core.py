import sys
from pathlib import Path
import sqlite3
from datetime import timedelta

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT_DIR))

from config import DB_FILE, CSV_FILE


# --------------------------------------------------
# PERCENT CALCULATION
# --------------------------------------------------

def calculate_pct(current_price, old_price):

    if old_price is None or old_price == 0:
        return None

    return round(
        ((current_price - old_price) / old_price) * 100,
        2
    )


# --------------------------------------------------
# FIND NEAREST HISTORICAL PRICE
# --------------------------------------------------

def find_price_before_time(
    stock_df,
    target_time
):

    rows = stock_df[
        stock_df["timestamp"] <= target_time
    ]

    if rows.empty:
        return None

    return rows.iloc[0]["price"]


# --------------------------------------------------
# MAIN SCANNER
# --------------------------------------------------

def get_scanner_data():

    # ----------------------------------
    # Load sectors
    # ----------------------------------

    sectors_df = pd.read_csv(CSV_FILE)

    sectors_df.columns = (
        sectors_df.columns
        .str.strip()
        .str.lower()
    )

    sector_map = dict(
        zip(
            sectors_df["symbol"],
            sectors_df["industry"]
        )
    )

    # ----------------------------------
    # Load prices
    # ----------------------------------

    conn = sqlite3.connect(DB_FILE)

    query = """
    SELECT
        symbol,
        price,
        timestamp
    FROM prices
    ORDER BY timestamp DESC
    """

    df = pd.read_sql_query(
        query,
        conn
    )

    conn.close()

    if df.empty:
        return pd.DataFrame()

    df["timestamp"] = pd.to_datetime(
        df["timestamp"]
    )

    results = []

    # ----------------------------------
    # Process each stock
    # ----------------------------------

    for symbol in df["symbol"].unique():

        stock_df = (
            df[df["symbol"] == symbol]
            .sort_values(
                "timestamp",
                ascending=False
            )
            .reset_index(drop=True)
        )

        if len(stock_df) < 2:
            continue

        current_price = stock_df.iloc[0]["price"]

        current_time = stock_df.iloc[0]["timestamp"]

        # Target times

        target_1m = (
            current_time -
            timedelta(minutes=1)
        )

        target_3m = (
            current_time -
            timedelta(minutes=3)
        )

        target_5m = (
            current_time -
            timedelta(minutes=5)
        )

        # Historical prices

        price_1m = find_price_before_time(
            stock_df,
            target_1m
        )

        price_3m = find_price_before_time(
            stock_df,
            target_3m
        )

        price_5m = find_price_before_time(
            stock_df,
            target_5m
        )

        results.append({

            "Symbol":
                symbol,

            "Sector":
                sector_map.get(
                    symbol,
                    "Unknown"
                ),

            "Current":
                current_price,

            "1m %":
                calculate_pct(
                    current_price,
                    price_1m
                ),

            "3m %":
                calculate_pct(
                    current_price,
                    price_3m
                ),

            "5m %":
                calculate_pct(
                    current_price,
                    price_5m
                ),

            "Last Update":
                current_time

        })

    # ----------------------------------
    # Create DataFrame
    # ----------------------------------

    scanner_df = pd.DataFrame(results)

    if scanner_df.empty:
        return pd.DataFrame()

    # Require only 1-minute momentum
    scanner_df = scanner_df.dropna(
        subset=["1m %"]
    )

    return scanner_df


# --------------------------------------------------
# TEST
# --------------------------------------------------

if __name__ == "__main__":

    df = get_scanner_data()

    print(df.head())