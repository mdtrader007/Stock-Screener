from winotify import Notification
from datetime import datetime

from config import (
    BUY_ALERT_THRESHOLD,
    SELL_ALERT_THRESHOLD,
    ENABLE_WINDOWS_ALERT
)

APP_ID = "Nifty Momentum Scanner"


# ----------------------------------------
# Windows Notification
# ----------------------------------------

def show_notification(message):

    if not ENABLE_WINDOWS_ALERT:
        return

    toast = Notification(
        app_id=APP_ID,
        title="🚀 NIFTY MOMENTUM SCANNER",
        msg=message,
        duration="short"
    )

    toast.show()


# ----------------------------------------
# Main Alert Function
# ----------------------------------------

def check_alerts(df):

    if df.empty:
        return

    buy_df = (
        df[df["1m %"] >= BUY_ALERT_THRESHOLD]
        .sort_values("1m %", ascending=False)
    )

    sell_df = (
        df[df["1m %"] <= SELL_ALERT_THRESHOLD]
        .sort_values("1m %")
    )

    # No alerts
    if buy_df.empty and sell_df.empty:
        return

    message = ""

    message += f"Time : {datetime.now().strftime('%H:%M:%S')}\n\n"

    message += f"BUY : {len(buy_df)}\n"
    message += f"SELL : {len(sell_df)}\n\n"

    # ---------------- BUY ----------------

    if not buy_df.empty:

        message += "TOP BUY\n"

        for _, row in buy_df.head(5).iterrows():

            message += (
                f"{row['Symbol']:<12}"
                f"{row['1m %']:+.2f}%\n"
            )

        message += "\n"

    # ---------------- SELL ----------------

    if not sell_df.empty:

        message += "TOP SELL\n"

        for _, row in sell_df.head(5).iterrows():

            message += (
                f"{row['Symbol']:<12}"
                f"{row['1m %']:+.2f}%\n"
            )

    show_notification(message)