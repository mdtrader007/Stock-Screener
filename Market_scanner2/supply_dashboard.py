"""Streamlit dashboard for the Daily Supply Zone short-selling screener."""

import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st


ROOT_DIR = Path(__file__).resolve().parent
DB_FILE = ROOT_DIR / "database" / "scanner.db"


st.set_page_config(
    page_title="Daily Supply Zone Screener",
    page_icon="📉",
    layout="wide",
    initial_sidebar_state="collapsed",
)


@st.cache_data(ttl=60)
def load_supply_setups():
    with sqlite3.connect(DB_FILE) as conn:
        zones = pd.read_sql_query(
            """
            SELECT
                zone_id,
                symbol,
                proximal_price,
                distal_price,
                zone_width_pct,
                departure_strength,
                departure_class,
                departure_move_pct,
                creation_date,
                test_count,
                freshness,
                status,
                quality_score,
                quality_class,
                quality_reasons,
                latest_close
            FROM supply_zones
            WHERE zone_id LIKE '%|SUPPLY|%'
              AND freshness = 'FRESH'
              AND status = 'FRESH'
              AND invalidated = 0
              AND proximal_price > latest_close
            """,
            conn,
        )

        latest_date = pd.read_sql_query(
            "SELECT MAX(date) AS latest_date FROM daily_prices",
            conn,
        ).iloc[0, 0]

    if zones.empty:
        return zones, latest_date

    zones["distance_pct"] = (
        (zones["proximal_price"] - zones["latest_close"])
        / zones["latest_close"]
        * 100
    )

    zones = zones.sort_values(
        ["symbol", "distance_pct", "quality_score", "departure_move_pct"],
        ascending=[True, True, False, False],
    )
    zones = zones.groupby("symbol", as_index=False).first()
    return zones.sort_values("distance_pct").reset_index(drop=True), latest_date


@st.cache_data(ttl=60)
def load_price_history(symbol):
    with sqlite3.connect(DB_FILE) as conn:
        prices = pd.read_sql_query(
            """
            SELECT date, close
            FROM daily_prices
            WHERE symbol = ?
            ORDER BY date DESC
            LIMIT 90
            """,
            conn,
            params=(symbol,),
        )

    prices["date"] = pd.to_datetime(prices["date"])
    return prices.sort_values("date").set_index("date")


def price(value):
    return f"₹{value:,.2f}"


def percent(value):
    return f"{value:.2f}%"


st.title("📉 Daily Supply Zone Screener")
st.caption("Nearest fresh Daily Supply zones above the latest daily close")

zones, as_of_date = load_supply_setups()

if zones.empty:
    st.warning("No Fresh Supply zones are available. Run the Daily Supply Zone engine first.")
    st.stop()

max_distance = st.slider(
    "Maximum distance from current price",
    min_value=0.5,
    max_value=3.0,
    value=3.0,
    step=0.1,
    format="%.1f%%",
)
quality_options = ["A+", "A", "B", "WEAK"]
quality_filter = st.multiselect(
    "Quality", quality_options, default=quality_options
)

display = zones[
    (zones["distance_pct"] <= max_distance)
    & zones["quality_class"].isin(quality_filter)
].copy()

first, second, third = st.columns(3)
first.metric("Fresh Supply setups", len(display))
second.metric("Nearest setup", percent(display.iloc[0]["distance_pct"]) if not display.empty else "—")
third.metric("Daily data as of", as_of_date or "—")

st.divider()
st.subheader("Nearest qualifying Supply zone per stock")

if display.empty:
    st.info("No zones match the selected dashboard filters.")
    st.stop()

table = display.assign(
    **{
        "Current close": display["latest_close"].map(price),
        "Supply zone": display.apply(
            lambda row: f"{price(row['proximal_price'])} – {price(row['distal_price'])}",
            axis=1,
        ),
        "Distance": display["distance_pct"].map(percent),
        "Departure": display.apply(
            lambda row: f"{row['departure_class']} ({row['departure_move_pct']:.2f}%)",
            axis=1,
        ),
        "Quality": display.apply(
            lambda row: f"{row['quality_class']} ({row['quality_score']}/10)", axis=1
        ),
        "Created": display["creation_date"],
    }
)[
    ["symbol", "Current close", "Supply zone", "Distance", "Departure", "Quality", "Created"]
].rename(columns={"symbol": "Symbol"})

st.dataframe(table, width="stretch", hide_index=True)

st.divider()
selected_symbol = st.selectbox("Inspect a setup", display["symbol"].tolist())
selected = display.loc[display["symbol"] == selected_symbol].iloc[0]

left, right = st.columns([2, 1])
with left:
    history = load_price_history(selected_symbol)
    chart_data = pd.DataFrame(
        {
            "Daily close": history["close"],
            "Supply proximal": selected["proximal_price"],
            "Supply distal": selected["distal_price"],
        },
        index=history.index,
    )
    st.line_chart(chart_data, width="stretch", height=360)

with right:
    st.subheader(selected_symbol)
    st.metric("Distance to Supply", percent(selected["distance_pct"]))
    st.metric("Current close", price(selected["latest_close"]))
    st.metric(
        "Supply range",
        f"{price(selected['proximal_price'])} – {price(selected['distal_price'])}",
    )
    st.write(f"**Quality:** {selected['quality_class']} ({selected['quality_score']}/10)")
    st.write(f"**Departure:** {selected['departure_class']} ({selected['departure_move_pct']:.2f}%)")
    st.write(f"**Created:** {selected['creation_date']}")
    st.write(f"**Zone width:** {selected['zone_width_pct']:.2f}%")
    st.link_button(
        "Open in TradingView",
        f"https://www.tradingview.com/chart/?symbol=NSE:{selected_symbol}",
    )
