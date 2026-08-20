from pathlib import Path

import streamlit as st
from streamlit_autorefresh import st_autorefresh

from modules.scanner_core import get_scanner_data
from modules.telegram_alert import send_scanner_alert

from ui.components.header import draw_header
from ui.components.threshold_selector import draw_threshold_selector
from ui.components.top_movers import draw_top_movers


# --------------------------------------------------
# PAGE CONFIG
# --------------------------------------------------

st.set_page_config(
    page_title="Nifty Momentum Scanner",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# --------------------------------------------------
# LOAD CSS
# --------------------------------------------------

from pathlib import Path

# Try to load CSS file (works on both local and cloud)
try:
    script_dir = Path(__file__).parent
    css_path = script_dir / "ui" / "styles" / "theme.css"
    css = css_path.read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
except FileNotFoundError:
    # CSS file not found – run without styling (no error)
    pass

#css = Path("ui/styles/theme.css").read_text(encoding="utf-8")

#st.markdown(
#    f"<style>{css}</style>",
#    unsafe_allow_html=True
#)

# --------------------------------------------------
# AUTO REFRESH
# --------------------------------------------------

from streamlit_autorefresh import st_autorefresh

st_autorefresh(
    interval=60000,   # Refresh every 60 seconds
    key="scanner_refresh"
)
# --------------------------------------------------
# HEADER
# --------------------------------------------------

draw_header()

# --------------------------------------------------
# LOAD LIVE DATA
# --------------------------------------------------

df = get_scanner_data()

if df.empty:
    st.warning("No scanner data available")
    st.stop()

# --------------------------------------------------
# MOMENTUM FILTER
# --------------------------------------------------

threshold = draw_threshold_selector()

# --------------------------------------------------
# FILTER DATA
# --------------------------------------------------

filtered_df = df[
    abs(df["1m %"]) >= threshold
].copy()

# --------------------------------------------------
# TELEGRAM ALERTS
# --------------------------------------------------

send_scanner_alert(
    filtered_df,
    threshold
)

# --------------------------------------------------
# SORT RESULTS
# --------------------------------------------------

if not filtered_df.empty:

    filtered_df["Sort"] = abs(filtered_df["1m %"])

    filtered_df = filtered_df.sort_values(
        "Sort",
        ascending=False
    )

# --------------------------------------------------
# TOP MOVERS
# --------------------------------------------------

draw_top_movers(
    df,
    threshold
)

# --------------------------------------------------
# SCANNER RESULTS
# --------------------------------------------------

st.subheader("📋 Scanner Results")

if filtered_df.empty:

    st.warning(
        f"No stocks found above {threshold:.2f}%"
    )

else:

    display_df = filtered_df[
        [
            "Symbol",
            "Sector",
            "Current",
            "1m %",
            "3m %",
            "5m %"
        ]
    ]

    st.dataframe(
        display_df,
        width="stretch",
        hide_index=True
    )