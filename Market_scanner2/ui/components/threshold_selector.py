import streamlit as st


def draw_threshold_selector():

    st.markdown("### 🎯 Momentum Threshold")

    options = [
        0.25,
        0.50,
        0.75,
        1.00,
        2.00
    ]

    threshold = st.segmented_control(
        label="Momentum",
        options=options,
        default=0.50,
        format_func=lambda x: f"{x:.2f}%",
        label_visibility="collapsed"
    )

    if threshold is None:
        threshold = 0.50

    return threshold