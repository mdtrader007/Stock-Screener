import streamlit as st


GREEN = "#00E676"
RED = "#FF5252"


def draw_side(title, rows, positive=True):

    st.subheader(title)

    if rows.empty:
        st.info("No stocks")
        return

    with st.container(border=True):

        for _, row in rows.iterrows():

            col1, col2 = st.columns([5,1])

            symbol = row["Symbol"]
            pct = row["1m %"]

            url = f"https://www.tradingview.com/chart/?symbol=NSE:{symbol}"

            with col1:

                st.markdown(
                    f"""
<a href="{url}"
target="_blank"
style="
color:white;
text-decoration:none;
font-size:20px;
font-weight:600;">
{symbol}
</a>
""",
                    unsafe_allow_html=True,
                )

            with col2:

                color = GREEN if positive else RED
                sign = "+" if positive else ""

                st.markdown(
                    f"""
<div style="
color:{color};
font-size:20px;
font-weight:700;
text-align:right;">
{sign}{pct:.2f}%
</div>
""",
                    unsafe_allow_html=True,
                )


def draw_top_movers(df, threshold):

    left, right = st.columns(2)

    gainers = (
        df[df["1m %"] >= threshold]
        .sort_values("1m %", ascending=False)
        .head(5)
    )

    losers = (
        df[df["1m %"] <= -threshold]
        .sort_values("1m %")
        .head(5)
    )

    with left:
        draw_side("🟢 Top Gainers", gainers, True)

    with right:
        draw_side("🔴 Top Losers", losers, False)