"""Combined Forecast & Ask Data page."""

from __future__ import annotations

import streamlit as st

from app.components.filters import FilterState
from app.pages import p6_demand_forecast, p7_ask_the_data


def render(state: FilterState) -> None:
    forecast, ask = st.tabs(["Demand Forecast", "Ask the Data"])
    with forecast:
        p6_demand_forecast.render(state)
    with ask:
        p7_ask_the_data.render(state)
