import sys
from pathlib import Path
import pandas as pd
import yfinance as yf

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT_DIR))

from config import CSV_FILE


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


if __name__ == "__main__":

    symbols = load_symbols()

    print(f"\nLoading {len(symbols)} stocks...\n")

    for symbol in symbols:

        price = get_price(symbol)

        print(f"{symbol:<15} {price}")