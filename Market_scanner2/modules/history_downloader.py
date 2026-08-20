import sys
import time
import sqlite3
from pathlib import Path

import pandas as pd
import yfinance as yf


# ============================================================
# PROJECT PATHS
# ============================================================

ROOT_DIR = Path(__file__).resolve().parent.parent

if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

from config import CSV_FILE, DB_FILE


# ============================================================
# SETTINGS
# ============================================================

HISTORY_PERIOD = "5y"
INTERVAL = "1d"

BATCH_SIZE = 50
PAUSE_SECONDS = 2


# ============================================================
# DATABASE INITIALIZATION
# ============================================================

def init_database():

    db_path = Path(DB_FILE)

    db_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    conn = sqlite3.connect(
        DB_FILE
    )

    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS daily_prices (

            symbol TEXT NOT NULL,

            date TEXT NOT NULL,

            open REAL NOT NULL,

            high REAL NOT NULL,

            low REAL NOT NULL,

            close REAL NOT NULL,

            volume REAL,

            PRIMARY KEY (symbol, date)

        )
    """)

    conn.commit()
    conn.close()


# ============================================================
# LOAD NIFTY 500 SYMBOLS
# ============================================================

def load_symbols():

    df = pd.read_csv(
        CSV_FILE
    )

    df.columns = (
        df.columns
        .str.strip()
        .str.lower()
    )

    if "symbol" not in df.columns:

        raise ValueError(
            "CSV file does not contain "
            "'symbol' column."
        )

    symbols = (
        df["symbol"]
        .astype(str)
        .str.strip()
        .str.upper()
        .str.replace(
            ".NS",
            "",
            regex=False
        )
        .drop_duplicates()
        .tolist()
    )

    return symbols


# ============================================================
# SPLIT SYMBOLS INTO BATCHES
# ============================================================

def split_batches(
    items,
    size
):

    for i in range(
        0,
        len(items),
        size
    ):

        yield items[
            i:i + size
        ]


# ============================================================
# NORMALIZE SINGLE STOCK DATA
# ============================================================

def normalize_dataframe(
    data
):

    if data is None:

        return pd.DataFrame()

    if data.empty:

        return pd.DataFrame()

    data = data.copy()

    # --------------------------------------------------------
    # Normalize MultiIndex
    # --------------------------------------------------------

    if isinstance(
        data.columns,
        pd.MultiIndex
    ):

        # If only one ticker exists,
        # remove ticker level.

        if len(
            data.columns.levels
        ) > 1:

            try:

                data.columns = (
                    data.columns
                    .get_level_values(0)
                )

            except Exception:

                pass

    # --------------------------------------------------------
    # Normalize column names
    # --------------------------------------------------------

    data.columns = [
        str(column)
        .strip()
        .title()
        for column in data.columns
    ]

    required_columns = [
        "Open",
        "High",
        "Low",
        "Close"
    ]

    for column in required_columns:

        if column not in data.columns:

            return pd.DataFrame()

    columns = [
        "Open",
        "High",
        "Low",
        "Close"
    ]

    if "Volume" in data.columns:

        columns.append(
            "Volume"
        )

    data = data[
        columns
    ].copy()

    data = data.dropna(
        subset=required_columns
    )

    if data.empty:

        return pd.DataFrame()

    # --------------------------------------------------------
    # Normalize dates
    # --------------------------------------------------------

    dates = pd.to_datetime(
        data.index
    )

    try:

        if dates.tz is not None:

            dates = dates.tz_localize(
                None
            )

    except Exception:

        pass

    data.index = dates.normalize()

    # --------------------------------------------------------
    # Remove duplicate dates
    # --------------------------------------------------------

    data = (
        data[
            ~data.index.duplicated(
                keep="last"
            )
        ]
        .sort_index()
    )

    return data


# ============================================================
# EXTRACT STOCK FROM BATCH DATA
# ============================================================

def extract_stock_data(
    raw,
    yahoo_symbol
):

    if raw is None:

        return pd.DataFrame()

    if raw.empty:

        return pd.DataFrame()

    # --------------------------------------------------------
    # MultiIndex data
    # --------------------------------------------------------

    if isinstance(
        raw.columns,
        pd.MultiIndex
    ):

        level_0 = list(
            raw.columns
            .get_level_values(0)
        )

        level_1 = list(
            raw.columns
            .get_level_values(1)
        )

        # Format:
        #
        # Ticker | Price
        #
        if yahoo_symbol in level_0:

            try:

                stock_data = raw[
                    yahoo_symbol
                ]

                return normalize_dataframe(
                    stock_data
                )

            except Exception:

                pass

        # Format:
        #
        # Price | Ticker
        #
        if yahoo_symbol in level_1:

            try:

                stock_data = raw.xs(
                    yahoo_symbol,
                    axis=1,
                    level=1
                )

                return normalize_dataframe(
                    stock_data
                )

            except Exception:

                pass

    # --------------------------------------------------------
    # Single-level data
    # --------------------------------------------------------

    return normalize_dataframe(
        raw
    )


# ============================================================
# SAVE STOCK DATA
# ============================================================

def save_stock_data(
    conn,
    symbol,
    data
):

    if data.empty:

        return 0

    rows = []

    for date, row in data.iterrows():

        volume = row.get(
            "Volume",
            None
        )

        if pd.isna(
            volume
        ):

            volume = None

        rows.append(
            (
                symbol,
                date.strftime(
                    "%Y-%m-%d"
                ),
                float(
                    row["Open"]
                ),
                float(
                    row["High"]
                ),
                float(
                    row["Low"]
                ),
                float(
                    row["Close"]
                ),
                (
                    float(volume)
                    if volume is not None
                    else None
                )
            )
        )

    cursor = conn.cursor()

    cursor.executemany(
        """
        INSERT OR REPLACE INTO daily_prices
        (
            symbol,
            date,
            open,
            high,
            low,
            close,
            volume
        )
        VALUES
        (?, ?, ?, ?, ?, ?, ?)
        """,
        rows
    )

    return len(rows)


# ============================================================
# DOWNLOAD BATCH
# ============================================================

def download_batch(
    symbols
):

    yahoo_symbols = [
        f"{symbol}.NS"
        for symbol in symbols
    ]

    print()
    print(
        f"Downloading "
        f"{len(symbols)} stocks..."
    )

    try:

        raw = yf.download(

            tickers=yahoo_symbols,

            period=HISTORY_PERIOD,

            interval=INTERVAL,

            group_by="ticker",

            auto_adjust=False,

            actions=False,

            prepost=False,

            threads=True,

            progress=False

        )

        return raw

    except Exception as e:

        print()
        print(
            "DOWNLOAD ERROR:"
        )

        print(e)

        return None


# ============================================================
# PROCESS BATCH
# ============================================================

def process_batch(
    conn,
    symbols
):

    raw = download_batch(
        symbols
    )

    if raw is None:

        return 0, 0

    successful = 0
    records_saved = 0

    for symbol in symbols:

        yahoo_symbol = (
            f"{symbol}.NS"
        )

        try:

            stock_data = (
                extract_stock_data(
                    raw,
                    yahoo_symbol
                )
            )

            if stock_data.empty:

                print(
                    f"  FAILED   {symbol}"
                )

                continue

            count = save_stock_data(
                conn,
                symbol,
                stock_data
            )

            successful += 1
            records_saved += count

            print(
                f"  OK       "
                f"{symbol:<15} "
                f"{count:,} records"
            )

        except Exception as e:

            print(
                f"  FAILED   "
                f"{symbol:<15} "
                f"{e}"
            )

    conn.commit()

    return (
        successful,
        records_saved
    )


# ============================================================
# DATABASE SUMMARY
# ============================================================

def show_database_summary():

    conn = sqlite3.connect(
        DB_FILE
    )

    cursor = conn.cursor()

    # --------------------------------------------------------
    # Number of stocks
    # --------------------------------------------------------

    cursor.execute("""
        SELECT COUNT(
            DISTINCT symbol
        )
        FROM daily_prices
    """)

    stocks = cursor.fetchone()[0]

    # --------------------------------------------------------
    # Number of records
    # --------------------------------------------------------

    cursor.execute("""
        SELECT COUNT(*)
        FROM daily_prices
    """)

    records = cursor.fetchone()[0]

    # --------------------------------------------------------
    # Date range
    # --------------------------------------------------------

    cursor.execute("""
        SELECT
            MIN(date),
            MAX(date)
        FROM daily_prices
    """)

    first_date, last_date = (
        cursor.fetchone()
    )

    conn.close()

    print()
    print("=" * 60)
    print("DATABASE SUMMARY")
    print("=" * 60)

    print(
        f"Stocks stored : "
        f"{stocks:,}"
    )

    print(
        f"Daily records : "
        f"{records:,}"
    )

    print(
        f"First date    : "
        f"{first_date}"
    )

    print(
        f"Last date     : "
        f"{last_date}"
    )

    print("=" * 60)


# ============================================================
# MAIN
# ============================================================

def main():

    print()
    print("=" * 60)
    print(
        "NIFTY 500 - "
        "5 YEAR DAILY HISTORY DOWNLOADER"
    )
    print("=" * 60)

    print(
        f"Period       : "
        f"{HISTORY_PERIOD}"
    )

    print(
        f"Interval     : "
        f"{INTERVAL}"
    )

    print(
        f"Batch size   : "
        f"{BATCH_SIZE}"
    )

    print(
        f"Database     : "
        f"{DB_FILE}"
    )

    print("=" * 60)

    # --------------------------------------------------------
    # Initialize database
    # --------------------------------------------------------

    init_database()

    # --------------------------------------------------------
    # Load symbols
    # --------------------------------------------------------

    symbols = load_symbols()

    print()
    print(
        f"Nifty 500 symbols loaded: "
        f"{len(symbols)}"
    )

    if not symbols:

        print(
            "ERROR: No symbols found."
        )

        return

    # --------------------------------------------------------
    # Open database
    # --------------------------------------------------------

    conn = sqlite3.connect(
        DB_FILE
    )

    total_successful = 0
    total_records = 0

    total_batches = (
        (
            len(symbols)
            + BATCH_SIZE
            - 1
        )
        // BATCH_SIZE
    )

    # --------------------------------------------------------
    # Process batches
    # --------------------------------------------------------

    for batch_number, batch in enumerate(

        split_batches(
            symbols,
            BATCH_SIZE
        ),

        start=1

    ):

        print()
        print(
            "=" * 60
        )

        print(
            f"BATCH "
            f"{batch_number}/"
            f"{total_batches}"
        )

        print(
            "=" * 60
        )

        successful, records = (
            process_batch(
                conn,
                batch
            )
        )

        total_successful += (
            successful
        )

        total_records += (
            records
        )

        print()
        print(
            f"Batch completed: "
            f"{successful}/"
            f"{len(batch)} stocks"
        )

        print(
            f"Records saved: "
            f"{records:,}"
        )

        # ----------------------------------------------------
        # Pause
        # ----------------------------------------------------

        if (
            batch_number
            < total_batches
        ):

            print()
            print(
                f"Waiting "
                f"{PAUSE_SECONDS} "
                f"seconds..."
            )

            time.sleep(
                PAUSE_SECONDS
            )

    # --------------------------------------------------------
    # Close database
    # --------------------------------------------------------

    conn.close()

    # --------------------------------------------------------
    # Final result
    # --------------------------------------------------------

    print()
    print("=" * 60)
    print("DOWNLOAD COMPLETED")
    print("=" * 60)

    print(
        f"Successful stocks : "
        f"{total_successful:,}"
    )

    print(
        f"Records processed : "
        f"{total_records:,}"
    )

    print("=" * 60)

    show_database_summary()


# ============================================================
# START
# ============================================================

if __name__ == "__main__":

    main()