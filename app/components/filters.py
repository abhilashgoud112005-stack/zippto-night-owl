"""Global sidebar filters and consistent fixed-cost filtering semantics."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
import streamlit as st

ALL_CITIES = ["Bengaluru", "Gurugram", "Hyderabad", "Mumbai"]
ALL_HOUR_BANDS = [
    "00:00-04:00 (Night)",
    "04:00-06:00 (Early Morning)",
    "06:00-12:00 (Morning)",
    "12:00-18:00 (Afternoon)",
    "18:00-22:00 (Evening)",
    "22:00-24:00 (Late Evening)",
]
ALL_EXP_GROUPS = ["free_delivery", "control"]


@dataclass
class FilterState:
    cities: list[str]
    hour_bands: list[str]
    week_range: tuple[int, int]
    exp_groups: list[str]
    period_label: str
    is_full_exp_selected: bool
    includes_night_band: bool


def _reset_filters() -> None:
    # Empty multiselects mean All, keeping the toolbar compact like the reference.
    st.session_state["f_cities"] = []
    st.session_state["f_hour_bands"] = []
    st.session_state["f_week_range"] = (9, 16)
    st.session_state["f_exp_groups"] = []


def render_global_filters() -> FilterState:
    """Render compact persistent filters above the selected dashboard page."""
    if "f_cities" not in st.session_state:
        _reset_filters()

    st.markdown("<div class='filter-label'>FILTERS</div>", unsafe_allow_html=True)
    city_col, week_col, hour_col, reset_col = st.columns([1.0, 0.8, 1.45, 0.45])
    with city_col:
        cities = st.multiselect("City", options=ALL_CITIES, key="f_cities", placeholder="All cities")
    with week_col:
        week_range = st.slider("Week", min_value=1, max_value=16, key="f_week_range")
    with hour_col:
        hour_bands = st.multiselect("Hour band (IST)", options=ALL_HOUR_BANDS, key="f_hour_bands", placeholder="All hours")
    with reset_col:
        st.markdown("<div class='reset-spacer'></div>", unsafe_allow_html=True)
        st.button("Reset", on_click=_reset_filters, use_container_width=True)
    with st.expander("More filters"):
        exp_groups = st.multiselect(
            "Experiment group", options=ALL_EXP_GROUPS,
            key="f_exp_groups", placeholder="All groups",
        )

    w_start, w_end = week_range
    start_dt = pd.Timestamp("2026-08-03") + pd.Timedelta(days=(w_start - 1) * 7)
    end_dt = pd.Timestamp("2026-08-03") + pd.Timedelta(days=w_end * 7 - 1)
    period_label = (
        f"Weeks {w_start}-{w_end} ({start_dt.strftime('%d %b %Y')} to {end_dt.strftime('%d %b %Y')} IST) | "
        f"Cities: {len(cities) if cities else len(ALL_CITIES)}/4 | "
        f"Hour Bands: {len(hour_bands) if hour_bands else len(ALL_HOUR_BANDS)}/6 | "
        f"Exp Groups: {len(exp_groups) if exp_groups else len(ALL_EXP_GROUPS)}/2"
    )

    return FilterState(
        cities=cities,
        hour_bands=hour_bands,
        week_range=week_range,
        exp_groups=exp_groups,
        period_label=period_label,
        is_full_exp_selected=not exp_groups or set(exp_groups) == set(ALL_EXP_GROUPS),
        includes_night_band=not hour_bands or "00:00-04:00 (Night)" in hour_bands,
    )


def apply_order_filters(df: pd.DataFrame, state: FilterState) -> pd.DataFrame:
    """Apply global sidebar filters to delivered_orders."""
    w_start, w_end = state.week_range
    mask = (
        df["city"].isin(state.cities or ALL_CITIES)
        & df["hour_band"].isin(state.hour_bands or ALL_HOUR_BANDS)
        & (df["week"] >= w_start)
        & (df["week"] <= w_end)
        & df["experiment_group"].isin(state.exp_groups or ALL_EXP_GROUPS)
    )
    return df.loc[mask]


def compute_applicable_night_store_cost(
    store_cal: pd.DataFrame, state: FilterState
) -> tuple[float, str]:
    """Return fixed night store cost for the active slice without double-counting across experiment groups."""
    if not state.includes_night_band:
        return 0.0, "Night hour band deselected (₹0 fixed store cost applied)."
    w_start, w_end = state.week_range
    if w_end < 9:
        return 0.0, "Pre-launch weeks only (night delivery launched in Week 9; ₹0 store cost)."
    if not state.is_full_exp_selected:
        return (
            0.0,
            "Single experiment group selected: store fixed costs are shared platform expenses and are not attributed to one arm (showing Variable CM).",
        )
    sub_cal = store_cal[
        store_cal["city"].isin(state.cities or ALL_CITIES)
        & (store_cal["week"] >= max(9, w_start))
        & (store_cal["week"] <= w_end)
    ]
    cost = float(sub_cal["night_store_cost_inr"].sum())
    return (
        cost,
        f"Includes ₹2,300/store-night across {len(sub_cal):,} eligible store-nights ({int(sub_cal['has_zero_orders'].sum())} zero-order store-nights).",
    )
