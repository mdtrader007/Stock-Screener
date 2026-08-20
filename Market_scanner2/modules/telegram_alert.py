import sys
from pathlib import Path
import requests

# --------------------------------------------------
# PROJECT ROOT
# --------------------------------------------------

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT_DIR))

from config_telegram import BOT_TOKEN, CHAT_ID


# --------------------------------------------------
# SEND TELEGRAM MESSAGE
# --------------------------------------------------

def send_message(message):

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    payload = {
        "chat_id": CHAT_ID,
        "text": message
    }

    try:

        response = requests.post(
            url,
            data=payload,
            timeout=10
        )

        if response.status_code == 200:
            print("✅ Telegram Alert Sent")

        else:
            print("Telegram Error")
            print(response.text)

    except Exception as e:

        print("Telegram Exception")
        print(e)


# --------------------------------------------------
# SEND SCANNER ALERT
# --------------------------------------------------

def send_scanner_alert(df, threshold):

    if df.empty:
        return

    buys = df[df["1m %"] >= threshold].copy()

    sells = df[df["1m %"] <= -threshold].copy()

    if buys.empty and sells.empty:
        return

    message = ""

    # ==============================================
    # SELL SECTION
    # ==============================================

    if not sells.empty:

        sells = sells.sort_values(
            "1m %",
            ascending=True
        )

        message += f"🔴 SELL ({len(sells)})\n\n"

        for _, row in sells.iterrows():

            symbol = str(row["Symbol"]).ljust(12)

            pct = f"{row['1m %']:.2f}%"

            message += f"{symbol}{pct}\n"

    # Divider only if both sections exist

    if (not sells.empty) and (not buys.empty):

        message += "\n----------------------\n\n"

    # ==============================================
    # BUY SECTION
    # ==============================================

    if not buys.empty:

        buys = buys.sort_values(
            "1m %",
            ascending=False
        )

        message += f"🟢 BUY ({len(buys)})\n\n"

        for _, row in buys.iterrows():

            symbol = str(row["Symbol"]).ljust(12)

            pct = f"+{row['1m %']:.2f}%"

            message += f"{symbol}{pct}\n"

    send_message(message)


# --------------------------------------------------
# TEST
# --------------------------------------------------

if __name__ == "__main__":

    import pandas as pd

    test_df = pd.DataFrame({

        "Symbol": [
            "RELIANCE",
            "INFY",
            "GALLANTT",
            "HEG"
        ],

        "1m %": [
            1.25,
            0.82,
            -1.18,
            -0.94
        ]

    })

    send_scanner_alert(
        test_df,
        0.50
    )