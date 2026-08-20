import streamlit as st
from datetime import datetime


def draw_header():

    current_time = datetime.now().strftime("%H:%M")

    left, right = st.columns([9, 2])

    with left:
        st.markdown(
            """
# 📈 NIFTY MOMENTUM SCANNER
"""
        )

    with right:
        st.markdown(
            f"""
### 🟢 LIVE | {current_time}
"""
        )

    st.divider()