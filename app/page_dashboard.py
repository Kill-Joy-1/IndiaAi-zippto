"""Filterable dashboard with city > store > order drill-down."""
import plotly.graph_objects as go
import streamlit as st

from common import DAY, INK, LOSS, NIGHT, PROFIT, big, q, rs, show, style

BANDS = {"1. Night 00-04": "Night 00–04", "2. Morning 06-11": "Morning 06–11", "3. Afternoon 11-17": "Afternoon 11–17",
         "4. Evening 17-22": "Evening 17–22", "5. Late 22-24": "Late 22–24"}
CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
GROUPS = {"free_delivery": "Free delivery", "control": "Control"}

st.title("Dashboard")
c1, c2, c3, c4 = st.columns([1.2, 1.6, 1.2, 1.4])
cities = c1.multiselect("City", CITIES, placeholder="All cities")
bands = c2.multiselect("Hour band", list(BANDS), format_func=BANDS.get, placeholder="All hours")
groups = c3.multiselect("Experiment group", list(GROUPS), format_func=GROUPS.get, placeholder="Both groups")
w1, w2 = c4.slider("Week", 1, 16, (9, 16), help="Night delivery launched in week 9 (28 September 2026).")

where, params = ["week_no BETWEEN ? AND ?"], [w1, w2]
for col, chosen in (("city", cities), ("hour_band", bands), ("experiment_group", groups)):
    if chosen:
        where.append(f"{col} IN ({','.join('?' * len(chosen))})")
        params += chosen
W = " AND ".join(where)
METRICS = """count(*) AS orders, round(sum(gmv))::BIGINT AS gmv, avg(gmv)::DOUBLE AS aov, avg(margin)::DOUBLE AS margin,
             100.0 * avg((delivered_minutes <= promised_minutes)::INT) AS on_time"""

k = q(f"SELECT {METRICS} FROM orders WHERE {W}", params).iloc[0]
if not k.orders:
    st.info("No orders match these filters. Night orders start in week 9.")
    st.stop()
rep = q(f"SELECT 100.0 * avg((n >= 2)::INT) AS r FROM (SELECT count(*) AS n FROM orders WHERE {W} GROUP BY customer_id)", params).r[0]
m = st.columns(6)
m[0].metric("Delivered orders", f"{int(k.orders):,}")
m[1].metric("GMV", big(k.gmv))
m[2].metric("Average order", rs(k.aov))
m[3].metric("Margin per order", rs(k.margin, 2))
m[4].metric("Repeat rate", f"{rep:.1f}%", help="Customers with 2 or more orders inside these filters.")
m[5].metric("On time", f"{k.on_time:.1f}%", help="Promise is 15 minutes at night, 10 by day.")

left, right = st.columns(2, gap="large")
with left:
    st.subheader("By week")
    choice = st.segmented_control("Measure", ["Orders", "Margin per order", "Average order", "On time %"], default="Orders",
                                  label_visibility="collapsed") or "Orders"
    col = {"Orders": "orders", "Margin per order": "margin", "Average order": "aov", "On time %": "on_time"}[choice]
    wk = q(f"SELECT week_no, is_night, {METRICS} FROM orders WHERE {W} GROUP BY ALL ORDER BY week_no", params)
    fig = go.Figure()
    for night, name, colour in ((True, "Night", NIGHT), (False, "Day", DAY)):
        d = wk[wk.is_night == night]
        if len(d):
            fig.add_scatter(x=d.week_no, y=d[col], name=name, mode="lines+markers", line=dict(color=colour, width=2),
                            marker=dict(size=8), hovertemplate="Week %{x}: %{y:,.1f}<extra>" + name + "</extra>")
    fig.update_xaxes(title="Week", dtick=1, showgrid=False)
    fig.update_yaxes(rangemode="tozero", tickformat=",")
    fig.update_layout(hovermode="x unified")
    show(style(fig, 330, legend=wk.is_night.nunique() > 1), "weekly")
with right:
    st.subheader("Margin per order by hour band")
    hb = q(f"SELECT hour_band, avg(margin)::DOUBLE AS margin, count(*) AS orders FROM orders WHERE {W} GROUP BY 1 ORDER BY 1", params)
    fig = go.Figure(go.Bar(
        x=hb.margin, y=hb.hour_band.map(BANDS), orientation="h", text=[rs(v, 2) for v in hb.margin], textposition="outside",
        textfont_color=INK, cliponaxis=False, customdata=hb.orders, hovertemplate="%{y}<br>%{text} per order<br>%{customdata:,} orders<extra></extra>",
        marker=dict(color=[PROFIT if v >= 0 else LOSS for v in hb.margin], cornerradius=4)))
    fig.update_yaxes(autorange="reversed", showgrid=False, tickfont_color=INK)
    lo, hi = min(hb.margin.min(), 0), max(hb.margin.max(), 0)
    fig.update_xaxes(title="₹ per order", range=[lo - 0.3 * (hi - lo) if lo < 0 else 0, hi + 0.25 * (hi - lo) if hi > 0 else 0])
    show(style(fig, 372), "bands")

st.subheader("Drill down")
st.caption("Select a city to see its stores, then a store to see its hours and orders.")
CONF = {
    "orders": st.column_config.NumberColumn("Orders", format="localized"),
    "gmv": st.column_config.NumberColumn("GMV (₹)", format="localized"),
    "aov": st.column_config.NumberColumn("Average order (₹)", format="%.2f"),
    "margin": st.column_config.NumberColumn("Margin per order (₹)", format="%.2f"),
    "on_time": st.column_config.NumberColumn("On time (%)", format="%.1f"),
    "night_share": st.column_config.NumberColumn("Night share (%)", format="%.1f"),
    "city": "City", "store_id": "Store", "hour_ist": "Hour (IST)"}
EXTRA = METRICS + ", 100.0 * avg(is_night::INT) AS night_share"


def pick(df, key):
    sel = st.dataframe(df, hide_index=True, width="stretch", column_config=CONF, key=key,
                       on_select="rerun", selection_mode="single-row").selection.rows
    return df.iloc[sel[0], 0] if sel and sel[0] < len(df) else None


city = pick(q(f"SELECT city, {EXTRA} FROM orders WHERE {W} GROUP BY city ORDER BY gmv DESC", params), "dd_city")
if city:
    st.markdown(f"**Stores in {city}**")
    store = pick(q(f"SELECT store_id, {EXTRA} FROM orders WHERE {W} AND city = ? GROUP BY store_id ORDER BY store_id",
                   params + [city]), f"dd_store_{city}")
    if store:
        a, b = st.columns([1, 1.3], gap="large")
        with a:
            st.markdown(f"**{store} by hour**")
            st.dataframe(q(f"SELECT hour_ist, count(*) AS orders, avg(margin)::DOUBLE AS margin FROM orders WHERE {W} AND store_id = ? GROUP BY 1 ORDER BY 1",
                           params + [store]), hide_index=True, width="stretch", column_config=CONF)
        with b:
            st.markdown(f"**{store}: latest 200 orders**")
            st.dataframe(q(f"""SELECT order_id AS "Order", created_ist AS "Placed (IST)", gmv::DOUBLE AS "GMV", discount::DOUBLE AS "Discount",
                               delivery_fee::DOUBLE AS "Fee", rider_cost::DOUBLE AS "Rider", packaging_cost::DOUBLE AS "Packaging",
                               round(store_cost::DOUBLE, 2) AS "Store cost", round(margin::DOUBLE, 2) AS "Margin"
                               FROM orders WHERE {W} AND store_id = ? ORDER BY created_ist DESC LIMIT 200""", params + [store]),
                         hide_index=True, width="stretch")
st.caption("Margin = 22% of (GMV − discount) + delivery fee − rider − packaging − night store cost. "
           "Each store's ₹2,300 a night is shared across that night's orders. Refunds are not deducted.")
