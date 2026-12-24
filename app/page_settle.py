"""Decision simulator: change the plan, see nightly profit with an honest range."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from common import GREY, INK, LOSS, PROFIT, rs, show, sim_data, style
from model import CITIES, best_stores, by_city, simulate, summary

draws, inp = sim_data()
ALL = {c: inp["stores"][c] for c in CITIES}
PICK = {"Bengaluru": 4, "Mumbai": 4, "Gurugram": 0, "Hyderabad": 0}
PLANS = {
    "Recommended": (25, PICK),
    "Charge everyone, keep all stores": (25, ALL),
    "Free for everyone, keep all stores": (0, ALL),
}

st.title("Should Zippto keep delivering at night?")
st.markdown("Nights lose money because stores sit too empty and free delivery makes it worse. "
            "Pick a plan to see what each night would earn or lose.")
st.markdown("**We recommend:** charge everyone ₹25, keep Bengaluru, run Mumbai as a 4-week trial, and stop nights in Gurugram and Hyderabad.")


def apply_plan():
    fee, stores = PLANS[st.session_state.plan]
    st.session_state.fee = fee
    for c in CITIES:
        st.session_state[f"n_{c}"] = stores[c]


if "fee" not in st.session_state:
    st.session_state.plan = "Recommended"
    apply_plan()

left, right = st.columns([1, 2], gap="large")
with left:
    st.selectbox("Start from a plan", list(PLANS), key="plan", on_change=apply_plan)
    fee = st.slider("Night delivery fee (₹)", 0, 50, step=5, key="fee")
    if fee not in (0, 25):
        st.caption("Only ₹0 and ₹25 were tested. This fee is an estimate along a straight line.")
    st.markdown("**Night stores open**")
    cols = st.columns(2)
    stores = {c: cols[i % 2].number_input(c, 0, ALL[c], key=f"n_{c}") for i, c in enumerate(CITIES)}
    with st.expander("Assumptions you can change"):
        transfer = st.slider("Customers of a closed store who switch to an open one (%)", 0, 100, 0, 5,
                             help="Not in the data. 0% is the cautious choice.") / 100
        lift = st.radio("Effect of free delivery", ["lift_all", "lift_late"],
                        format_func={"lift_all": f"All 8 weeks (+{draws.lift_all.iloc[0]:.0%})",
                                     "lift_late": f"Last 2 weeks (+{draws.lift_late.iloc[0]:.0%})"}.get)
        rider = st.slider("Rider cost per night order (₹)", 30, 90, int(inp["rider_cost"]))
        store_cost = st.slider("Cost of one store for one night (₹)", 1000, 4000, int(inp["store_cost"]), 100)
        basket = 1 + st.slider("Change in basket size (%)", -30, 30, 0, 5) / 100
        capacity = st.slider("Most orders one store can serve in a night", 40, 120, inp["busiest_store_night"],
                             help="The busiest store-night on record had 66 orders.")

args = dict(fee=fee, transfer=transfer, lift=lift, rider=rider, store_cost=store_cost, basket=basket, capacity=capacity)
sim = simulate(draws, inp, stores=stores, **args)
total, city = summary(sim), by_city(sim, store_cost)

with right:
    if not any(stores.values()):
        verdict = "All night stores are closed, so nights earn and lose nothing."
    elif total["low"] > 0:
        verdict = "This plan makes money."
    elif total["high"] < 0:
        verdict = "This plan loses money."
    else:
        verdict = "This plan is too close to call."
    st.subheader(verdict)
    a, b, c = st.columns([1, 1.5, 1])
    a.metric("Profit per night", rs(total["profit"]), f"{rs(total['profit'] - inp['actual_profit_per_night'])} vs now")
    b.metric("Likely range", f"{rs(total['low'])} to {rs(total['high'])}")
    c.metric("Now", rs(inp["actual_profit_per_night"]), help="Actual average per night since launch, with half of customers getting free delivery.")

    fig = go.Figure(go.Bar(
        x=city["Profit per night"], y=city["City"], orientation="h",
        marker=dict(color=[PROFIT if v >= 0 else LOSS for v in city["Profit per night"]], cornerradius=4),
        error_x=dict(type="data", symmetric=False, array=city["High"] - city["Profit per night"],
                     arrayminus=city["Profit per night"] - city["Low"], color=INK, thickness=1.5, width=5),
        customdata=city[["Low", "High"]].map(rs), hovertemplate="%{y}<br>%{customdata[0]} to %{customdata[1]}<extra></extra>"))
    fig.update_yaxes(autorange="reversed", showgrid=False, tickfont=dict(color=INK))
    fig.update_xaxes(title="Profit per night (₹), with likely range", tickformat=",", rangemode="tozero")
    show(style(fig, 250), "city_profit")

    t = city.assign(**{"Profit per night": city["Profit per night"].map(rs)}).drop(columns=["Low", "High"])
    for c in ("Orders per store", "Orders to break even"):
        t[c] = t[c].map(lambda v: "–" if pd.isna(v) else f"{v:.1f}")
    st.dataframe(t, hide_index=True, width="stretch")
    best = best_stores(draws, inp, **args)
    st.caption("Most profitable number of stores under these settings: " + ", ".join(f"{c} {n}" for c, n in best.items()) + ".")

st.divider()
st.header("What if we're wrong?")
st.markdown("The first row is our best estimate. Each row below changes one thing against us.\n\n"
            "**The profit is thin.** A 10% to 15% setback pushes the recommended plan into a small loss. "
            "What holds in every row is the ranking: charging the fee in fewer stores beats keeping them all open, "
            "and free delivery for everyone is always worst. Bengaluru is the safest city; Mumbai is a bet on slightly more orders.")
base = dict(transfer=0.0)
tests = {
    "As measured": {},
    "10% fewer orders": dict(demand=0.9),
    "10% smaller baskets": dict(basket=0.9),
    "Riders cost 15% more": dict(rider=inp["rider_cost"] * 1.15),
    "Stores cost 15% more": dict(store_cost=inp["store_cost"] * 1.15),
    "Every refund is a full loss": dict(refund=inp["refund_per_order"]),
}
plans = dict(PLANS) | {"Bengaluru only": (25, {**dict.fromkeys(CITIES, 0), "Bengaluru": 4})}
order = ["Recommended", "Bengaluru only", "Charge everyone, keep all stores", "Free for everyone, keep all stores"]
grid = pd.DataFrame({p: {n: summary(simulate(draws, inp, fee=plans[p][0], stores=plans[p][1], **base, **k))["profit"]
                         for n, k in tests.items()} for p in order})
st.dataframe(grid.style.format(rs).map(lambda v: f"color: {LOSS}" if v < 0 else f"color: {INK}"), width="stretch")
st.caption("Profit per night. These assume nobody switches to another store when theirs closes.")

with st.expander("What is measured and what is assumed"):
    st.markdown("""
| Input | Status |
|---|---|
| Orders at ₹0 and ₹25 fees | Measured in the experiment |
| Basket size, discounts, rider, packaging and store cost | From the orders and cost sheet |
| Orders at any other fee | **Assumed**: a straight line through the two tested fees |
| Where a closed store's customers go | **Assumed**: starts at 0% switching |
| Most orders a store can serve | **Assumed**: the busiest night on record, 66 |

The range covers chance variation between customers. It does not cover wrong assumptions, which is why you can change them.
""")
