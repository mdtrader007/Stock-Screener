import yfinance as yf


def get_price(symbol):
    try:
        ticker = yf.Ticker(f"{symbol}.NS")

        price = ticker.fast_info.get("lastPrice")

        if price:
            return round(float(price), 2)

        return None

    except Exception as e:
        print(f"Error fetching {symbol}: {e}")
        return None


if __name__ == "__main__":
    price = get_price("RELIANCE")

    print(f"RELIANCE Price: {price:.2f}")