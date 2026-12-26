"""Combined Profitability page with unit economics and city/store drill-downs."""

from __future__ import annotations

import streamlit as st

from app.components.filters import FilterState
from app.pages import p2_unit_economics, p3_city_store_performance


def render(state: FilterState) -> None:
    unit_economics, city_store = st.tabs(["Unit Economics", "City & Store Performance"])
    with unit_economics:
        p2_unit_economics.render(state)
    with city_store:
        p3_city_store_performance.render(state)
