"""Experiment readout."""
import plotly.graph_objects as go
import streamlit as st

from common import GREY, INK, LOSS, NIGHT, ROOT, experiment, rs, show, style

r = experiment().set_index("measure")
night, mpo = r.loc["Night orders per user"], r.loc["Night margin per order"]
need = 100 * (mpo.control / mpo.free - 1)
st.title("Free delivery got more orders, but not enough")
st.markdown("From launch, a random half of customers got free night delivery. The other half paid ₹25.")
a, b, c = st.columns(3)
a.metric("Extra night orders per user", f"+{night.lift_pct:.1f}%", help="Compares everyone assigned, including people who never ordered.")
b.metric("Lift needed to match the fee", f"+{need:.0f}%", help="A free order earns less, so more orders are needed for the same margin.")
c.metric("Night margin per user", f"{r.loc['Night margin per user'].lift_pct:.0f}%".replace("-", "−"), help="Before the fixed store cost.")

st.subheader("The effect faded, and never came close to paying for itself")
w = r[r.section == "weekly"]
pct = lambda x: 100 * x / w.control
x = [int(i.split()[1]) for i in w.index]
fig = go.Figure(go.Scatter(
    x=x, y=w.lift_pct, mode="lines+markers", line=dict(color=NIGHT, width=2), marker=dict(size=9),
    error_y=dict(type="data", symmetric=False, array=pct(w.high) - w.lift_pct, arrayminus=w.lift_pct - pct(w.low), color=GREY, thickness=1.5, width=5),
    customdata=[[f"{l:.0f}% to {h:.0f}%"] for l, h in zip(pct(w.low), pct(w.high))],
    hovertemplate="Week %{x}<br>Lift %{y:.1f}%<br>Likely range %{customdata[0]}<extra></extra>"))
fig.add_hline(y=need, line=dict(color=LOSS, width=2, dash="dash"), annotation_text=f"Needed to match the fee: {need:.0f}%",
              annotation_font_color=INK, annotation_position="bottom right")
fig.add_hline(y=0, line=dict(color="#c2c2c2", width=1))
fig.update_xaxes(title="Weeks since launch", dtick=1, showgrid=False)
fig.update_yaxes(title="Lift in night orders", ticksuffix="%")
show(style(fig, 380), "novelty")
st.caption("Bars show the 95% confidence interval for each week.")
st.divider()
st.markdown((ROOT / "docs/experiment.md").read_text().split("\n", 4)[4].replace("\n## ", "\n#### "))
