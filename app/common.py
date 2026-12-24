"""Data loading, number formats and chart styling shared by every page."""
from pathlib import Path
import json

import duckdb
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
CLEAN = ROOT / "data/clean"
NIGHT, DAY, PROFIT, LOSS, INK, GREY = "#257de0", "#f47230", "#257de0", "#dc3c3d", "#191919", "#666666"


@st.cache_resource
def _con():
    con = duckdb.connect()
    con.execute(f"CREATE VIEW orders AS FROM '{CLEAN / 'orders.parquet'}'")
    return con


@st.cache_data(max_entries=200)
def q(sql, params=()):
    return _con().cursor().execute(sql, list(params)).df()


@st.cache_data
def sim_data():
    return (pd.read_parquet(CLEAN / "simulator_draws.parquet"),
            json.loads((CLEAN / "simulator_inputs.json").read_text()))


@st.cache_data
def experiment():
    return pd.read_csv(CLEAN / "experiment_results.csv")


def rs(x, digits=0):
    """-1234.5 -> '−₹1,235'"""
    if pd.isna(x):
        return "–"
    x = round(float(x), digits)
    return f"{'−' if x < 0 else ''}₹{abs(x):,.{digits}f}"


def big(x):
    """Rupees in crore or lakh."""
    a, sign = abs(x), "−" if x < 0 else ""
    if a >= 1e7:
        return f"{sign}₹{a/1e7:.2f} cr"
    return f"{sign}₹{a/1e5:.2f} lakh" if a >= 1e5 else rs(x)


def style(fig, height=320, legend=False):
    fig.update_layout(
        height=height, margin=dict(l=8, r=8, t=8, b=8), plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
        font=dict(color=GREY, size=13), showlegend=legend, bargap=0.45,
        legend=dict(orientation="h", y=1.12, x=0, title=None), hoverlabel=dict(bgcolor="#ffffff", font_color=INK))
    fig.update_xaxes(gridcolor="#e7e7e7", zerolinecolor="#c2c2c2", title_font_size=13, automargin=True)
    fig.update_yaxes(gridcolor="#e7e7e7", zerolinecolor="#c2c2c2", title_font_size=13, automargin=True)
    return fig


def show(fig, key):
    st.plotly_chart(fig, key=key, config={"displayModeBar": False}, width="stretch")
