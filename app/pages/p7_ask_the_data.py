"""Page 7 — Ask the Data."""

from __future__ import annotations

import streamlit as st

from app.components.filters import FilterState
from app.components.data_loader import PUBLIC, load_output_csv
from src.ask_data import ALLOWED_VIEWS, answer_question

SUGGESTED_QUESTIONS = [
    "Are night orders profitable?",
    "Which city has the worst night margin?",
    "What is the night repeat rate?",
    "How much does night store operation cost?",
    "Did free delivery increase orders?",
    "What is the forecast for next week?",
    "Which stores should management investigate?",
]


def render(state: FilterState) -> None:
    reader = load_output_csv if PUBLIC else None
    st.caption("Ask a business question using the full study. Answers use predefined calculations." if PUBLIC else
        "**Mode Disclosure:** Natural-language questions use a deterministic metric router backed by verified SQL/CSV outputs. "
        "You may also prefix a query with `SQL:` (e.g. `SQL: SELECT city, SUM(delivered_orders) AS orders FROM delivered_orders_summary_safe WHERE is_night GROUP BY city`) "
        "to query allowlisted aggregate views. Order-level and customer-level records are not exposed."
    )

    if "ask_history" not in st.session_state:
        st.session_state["ask_history"] = []

    st.markdown("**Suggested Questions**")
    cols = st.columns(4)
    for idx, q_text in enumerate(SUGGESTED_QUESTIONS):
        with cols[idx % 4]:
            if st.button(q_text, key=f"sug_{idx}", use_container_width=True):
                resp = answer_question(q_text, table_reader=reader)
                st.session_state["ask_history"].append({"question": q_text, **resp})

    with st.form("ask_data_form", clear_on_submit=True):
        user_q = st.text_input(
            "Ask a business question" if PUBLIC else "Ask a business question or enter `SQL: SELECT ...`",
            placeholder="Are night orders profitable?" if PUBLIC else "e.g., Are night orders profitable? or SQL: SELECT city, SUM(gross_gmv_inr) / SUM(delivered_orders) AS aov FROM delivered_orders_summary_safe GROUP BY city",
        )
        submitted = st.form_submit_button("Run Query")
        if submitted and user_q.strip():
            try:
                resp = answer_question(user_q.strip(), table_reader=reader)
                st.session_state["ask_history"].append({"question": user_q.strip(), **resp})
            except Exception as exc:
                st.error(f"Query rejected or failed validation: {exc}")

    if not PUBLIC:
        with st.expander("Allowed Read-Only SQL Views"):
            st.write(", ".join(sorted(ALLOWED_VIEWS)))

    for item in reversed(st.session_state["ask_history"]):
        st.markdown("---")
        st.markdown(f"**Question:** {item['question']}  \n*Engine:* `{item['mode']}`")
        st.markdown(item["answer"])
        if item.get("evidence_sql"):
            st.code(item["evidence_sql"], language="sql")
        if item.get("data") is not None and not item["data"].empty:
            st.dataframe(item["data"], hide_index=True, use_container_width=True)
