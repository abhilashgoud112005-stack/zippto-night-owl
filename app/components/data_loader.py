"""Cached Parquet and output artifact loaders for the Streamlit dashboard."""

from __future__ import annotations

import os
import re

import duckdb
import pandas as pd
import streamlit as st

from src.build_database import DATABASE_PATH
from src.config import load_cost_sheet

# Set only by the server operator, never by a visitor.
def setting(key):
    if key in os.environ:
        return os.environ[key]
    try:
        return str(st.secrets.get(key, ""))
    except FileNotFoundError:
        return ""


PUBLIC = setting("ZIPPTO_PUBLIC_DEMO") == "1"
if PUBLIC:
    DATABASE_PATH = DATABASE_PATH.with_name("competition.duckdb")



def _read_table(table_name: str) -> pd.DataFrame:
    """Read a known materialized DuckDB table using a short-lived connection."""
    if not re.fullmatch(r"[a-z][a-z0-9_]*", table_name):
        raise ValueError("Invalid analytics table name.")
    con = duckdb.connect(str(DATABASE_PATH), read_only=True)
    try:
        return con.execute(f"SELECT * FROM {table_name}").df()
    finally:
        con.close()


@st.cache_data(show_spinner=False)
def load_delivered_orders() -> pd.DataFrame:
    return _read_table("delivered_orders")


@st.cache_data(show_spinner=False)
def load_store_night_calendar() -> pd.DataFrame:
    return _read_table("store_night_calendar")


@st.cache_data(show_spinner=False)
def load_stores() -> pd.DataFrame:
    return _read_table("stores")


@st.cache_data(show_spinner=False)
def load_output_csv(filename: str) -> pd.DataFrame:
    table_name = filename.removesuffix(".csv").lower()
    return _read_table(table_name)


@st.cache_data(show_spinner=False)
def get_cost_params() -> dict[str, float]:
    if PUBLIC:
        return _read_table("cost_parameters").iloc[0].to_dict()
    cs = load_cost_sheet()
    return {
        "gross_margin_on_goods": cs.gross_margin_on_goods,
        "packaging_cost_per_order": cs.packaging_cost_per_order,
        "night_store_cost_per_store_per_night_inr": cs.night_store_cost_per_store_per_night_inr,
    }
