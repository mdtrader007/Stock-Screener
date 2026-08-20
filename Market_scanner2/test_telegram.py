import pandas as pd

from modules.telegram_alert import send_scanner_alert

df = pd.DataFrame({

    "Symbol": [
        "RELIANCE",
        "INFY",
        "GALLANTT",
        "HEG"
    ],

    "1m %": [
        1.25,
        0.82,
        -1.14,
        -0.93
    ]

})

send_scanner_alert(df, 0.50)