"""4-week night demand forecast."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from common import CLEAN, DAY, GREY, NIGHT, ROOT, q, show, style

st.title("Night demand is steady, not growing")
past = q("SELECT created_ist::DATE AS day, count(*) AS n FROM orders WHERE is_night GROUP BY 1 ORDER BY 1")
f = pd.read_csv(CLEAN / "forecast.csv", parse_dates=["day"])
a, b, c = st.columns(3)
a.metric("Night orders per night, next 4 weeks", f"{f.no_change.mean():.0f}")
b.metric("Range", f"{f.low.mean():.0f} to {f.high.mean():.0f}")
c.metric("With our plan, in 8 stores", f"{f.plan.mean():.0f}", help="Everyone pays ₹25. Bengaluru and Mumbai only.")
fig = go.Figure()
fig.add_scatter(x=past.day, y=past.n, name="Actual", mode="lines", line=dict(color=GREY, width=2), hovertemplate="%{x|%d %b}: %{y}<extra>Actual</extra>")
fig.add_scatter(x=list(f.day) + list(f.day[::-1]), y=list(f.high) + list(f.low[::-1]), fill="toself", fillcolor="rgba(37,125,224,0.15)",
                line=dict(width=0), name="Range if nothing changes", hoverinfo="skip")
fig.add_scatter(x=f.day, y=f.no_change, name="If nothing changes", mode="lines", line=dict(color=NIGHT, width=2), hovertemplate="%{x|%d %b}: %{y:.0f}<extra>No change</extra>")
fig.add_scatter(x=f.day, y=f.plan, name="With our plan", mode="lines", line=dict(color=DAY, width=2, dash="dash"), hovertemplate="%{x|%d %b}: %{y:.0f}<extra>Our plan</extra>")
fig.update_yaxes(title="Night orders, all stores", rangemode="tozero")
fig.update_xaxes(showgrid=False)
show(style(fig, 380, legend=True), "forecast")
st.markdown((ROOT / "docs/forecast.md").read_text().split("\n", 4)[4].replace("\n## ", "\n#### "))
