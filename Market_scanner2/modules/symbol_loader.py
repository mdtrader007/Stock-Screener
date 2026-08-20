import sys
from pathlib import Path
import pandas as pd

# Add project root folder to Python path
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT_DIR))

from config import CSV_FILE


def load_symbols():
    df = pd.read_csv(CSV_FILE)

    symbols = df["symbol"].tolist()

    return df, symbols


if __name__ == "__main__":
    df, symbols = load_symbols()

    print(f"Loaded {len(symbols)} symbols")
    print("\nSymbols:")
    
    for symbol in symbols:
        print(symbol)