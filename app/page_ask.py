"""Ask the data: a chat that answers with rules, and always shows its SQL."""
import plotly.graph_objects as go
import streamlit as st

from ask import parse
from common import GREY, INK, NIGHT, q, rs, show, style

NAMES = {"city": "City", "week_no": "Week", "hour_ist": "Hour (IST)", "hour_band": "Hour band", "store_id": "Store",
         "experiment_group": "Group", "period": "Period"}
EXAMPLES = ["Which city has the worst night margin?", "Night vs day on-time rate", "Night orders by week in Mumbai",
            "AOV for free delivery vs control at night", "Repeat rate for night orders", "Net GMV by city"]

st.title("Ask the data")
st.markdown("Ask for a number in plain English. This uses fixed rules, not an AI model, so it can't make figures up. "
            "Every answer shows how your question was read.")


def fmt(v, unit):
    if unit == "₹":
        return rs(v, 0 if abs(v) >= 10000 else 2)
    return f"{v:,.1f}%" if unit == "%" else f"{v:,.1f} min" if unit == "min" else f"{v:,.0f}"


def answer(question, i):
    r = parse(question)
    if "error" in r:
        st.markdown(r["error"])
        return
    df = q(r["sql"], r["params"])
    if df.empty or df.value.isna().all():
        st.markdown("No orders match that. Night orders start in week 9.")
        return
    st.markdown(f"**{r['title']}**")
    if r["split"]:
        df["name"] = df.name.replace({"free_delivery": "Free delivery", "control": "Control"})
        df["text"] = [fmt(v, r["unit"]) for v in df.value]
        if r["split"] == "week_no":
            fig = go.Figure(go.Scatter(x=df.name, y=df.value, mode="lines+markers", line=dict(color=NIGHT, width=2), marker=dict(size=8),
                                       customdata=df.text, hovertemplate="Week %{x}: %{customdata}<extra></extra>"))
            fig.update_xaxes(title="Week", dtick=1, showgrid=False)
            fig.update_yaxes(rangemode="tozero")
        else:
            fig = go.Figure(go.Bar(x=df.name.astype(str), y=df.value, marker=dict(color=NIGHT, cornerradius=4), customdata=df.text,
                                   text=df.text if len(df) <= 8 else None, textposition="outside", textfont_color=INK, cliponaxis=False,
                                   hovertemplate="%{x}: %{customdata}<extra></extra>"))
            fig.update_xaxes(type="category", showgrid=False)
            fig.update_yaxes(showticklabels=len(df) > 8)
        show(style(fig, 260), f"ask_{i}")
        st.dataframe(df[["name", "text"]].rename(columns={"name": NAMES[r["split"]], "text": r["title"].split(":")[0]}),
                     hide_index=True, width="stretch", height="content" if len(df) <= 10 else 300)
    else:
        st.subheader(fmt(df.value[0], r["unit"]))
    if r["ignored"]:
        st.warning("I did not understand: " + ", ".join(f"“{w}”" for w in r["ignored"]) + ". The answer ignores it.", icon=":material/help:")
    with st.expander("SQL used"):
        st.code(r["sql"] + (f"\n-- values: {r['params']}" if r["params"] else ""), language="sql")


st.session_state.setdefault("asked", [])
cols = st.columns(3)
for i, e in enumerate(EXAMPLES):
    if cols[i % 3].button(e, width="stretch"):
        st.session_state.asked.append(e)
if new := st.chat_input("For example: night margin in Hyderabad"):
    st.session_state.asked.append(new)
for i, question in enumerate(st.session_state.asked):
    with st.chat_message("user"):
        st.text(question)
    with st.chat_message("assistant", avatar=":material/database:"):
        answer(question, i)
