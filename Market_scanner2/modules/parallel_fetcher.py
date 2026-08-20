import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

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

        return {
            "symbol": symbol,
            "price": round(float(price), 2)
        }

    except Exception:

        return None


def fetch_all_prices(symbols):

    results = []

    with ThreadPoolExecutor(max_workers=20) as executor:

        futures = {
            executor.submit(get_price, symbol): symbol
            for symbol in symbols
        }

        for future in as_completed(futures):

            result = future.result()

            if result:
                results.append(result)

    return results


if __name__ == "__main__":

    symbols = load_symbols()

    prices = fetch_all_prices(symbols)

    print(f"\nFetched {len(prices)} stocks\n")

    for item in sorted(prices, key=lambda x: x["symbol"]):

        print(
            f"{item['symbol']:<15} {item['price']}"
        )