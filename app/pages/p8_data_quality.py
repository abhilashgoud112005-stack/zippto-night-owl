"""Page 8 — Data Quality and Methodology."""

from __future__ import annotations

import streamlit as st

from app.components.data_loader import get_cost_params, load_output_csv
from app.components.filters import FilterState
from app.components.theme import render_kpi_card


def render(state: FilterState) -> None:
    audit_df = load_output_csv("cleaning_audit.csv")
    dq_df = load_output_csv("data_quality_issues.csv")
    city_map = load_output_csv("city_normalization_mapping.csv")
    ts_df = load_output_csv("timestamp_profile.csv")
    ref_df = load_output_csv("refund_profile.csv")
    cost = get_cost_params()

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Raw Orders Rows", f"{audit_df.iloc[0].records_in:,}", "Immutable data/raw/orders.csv")
    with c2:
        render_kpi_card("Delivered Orders Retained", f"{audit_df.iloc[-1].records_out:,}", "16 weeks (2026-08-03 to 2026-11-22)")
    with c3:
        render_kpi_card("Duplicates Removed", f"{audit_df.iloc[2:4].records_removed_or_split.sum():,}", "Order and refund duplicates")
    with c4:
        render_kpi_card("UTC Rows Normalized", f"{ts_df.endswith_z_count.sum():,}", "100% of legacy_pos converted to IST")

    st.markdown('<div class="section-title">Sequential Cleaning Audit</div>', unsafe_allow_html=True)
    st.dataframe(audit_df, hide_index=True, use_container_width=True)
    st.download_button(
        "Download Cleaning Audit (CSV)",
        data=audit_df.to_csv(index=False).encode("utf-8"),
        file_name="zippto_cleaning_audit.csv",
        mime="text/csv",
    )

    st.markdown('<div class="section-title">Data Quality Issue Register</div>', unsafe_allow_html=True)
    st.dataframe(dq_df, hide_index=True, use_container_width=True)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown('<div class="section-title">City Normalization (13 Variants -> 4 Cities)</div>', unsafe_allow_html=True)
        st.dataframe(city_map, hide_index=True, use_container_width=True)
    with col2:
        st.markdown('<div class="section-title">Timezone Verification & Refund Linkage</div>', unsafe_allow_html=True)
        st.dataframe(ts_df, hide_index=True, use_container_width=True)
        st.dataframe(ref_df, hide_index=True, use_container_width=True)

    st.markdown('<div class="section-title">Official Cost Assumptions & Definitions</div>', unsafe_allow_html=True)
    st.markdown(
        f"""
        - **Night Window:** `00:00` inclusive to `04:00` exclusive IST (`Asia/Kolkata`).
        - **Launch Boundary:** `28 September 2026, 00:00 IST` (Week 9).
        - **Net GMV:** Delivered GMV minus linked refunded GMV (`Oxxxxxxx-R` attributed to original order's city and time window).
        - **Net Revenue:** `{cost['gross_margin_on_goods']:.0%} * (GMV - discount) + delivery_fee`.
        - **Packaging Cost:** `₹{cost['packaging_cost_per_order']:.2f}` per delivered order.
        - **Night Store Operating Cost:** `₹{cost['night_store_cost_per_store_per_night_inr']:,.2f}` per eligible night-enabled store-night across all 896 store-nights (`16 stores × 56 nights`).
        - **Rider Cost:** Read from `cost_rider_by_hour.csv` (`₹58` for 00–03 IST, `₹42` for 04–05 & 22–23 IST, `₹34` for 06–21 IST).
        """
    )
