"""The simulator's arithmetic. No Streamlit in here, so it can be tested alone.

profit per night, per city = orders x (goods margin + fee - rider - packaging) - stores x store cost
"""
import numpy as np
import pandas as pd

CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]


def simulate(draws, inp, *, fee, stores, transfer, lift="lift_all",
             rider=None, store_cost=None, basket=1.0, demand=1.0, refund=0.0,
             capacity=None):
    """Profit per night by city. Draw 0 is the best estimate, the rest give the range.

    fee       25 and 0 were measured in the experiment. Other fees assume a straight line.
    stores    {city: night stores open}
    transfer  share of a closed store's customers who use another open store (assumption)
    capacity  most orders one store can serve in a night; default is the busiest night on record
    """
    rider = inp["rider_cost"] if rider is None else rider
    store_cost = inp["store_cost"] if store_cost is None else store_cost
    capacity = inp["busiest_store_night"] if capacity is None else capacity
    out = []
    for city in CITIES:
        d = draws[draws.city == city].sort_values("draw")
        total, n = inp["stores"][city], stores[city]
        kept = 0.0 if n == 0 else n / total + (1 - n / total) * transfer
        fee_effect = np.maximum(1 + d[lift].to_numpy() * (1 - fee / inp["fee"]), 0)
        orders = d.orders_per_user.to_numpy() * inp["users"][city] / inp["nights"] * kept * fee_effect * demand
        orders = np.minimum(orders, n * capacity)
        per_order = d.goods_per_order.to_numpy() * basket + fee - rider - inp["packaging"] - refund
        out.append(pd.DataFrame({"draw": d.draw.to_numpy(), "city": city, "stores": n, "orders": orders,
                                 "per_order": per_order, "profit": orders * per_order - n * store_cost}))
    return pd.concat(out)


def summary(sim):
    """Best estimate, 95% range and chance of profit for the total."""
    t = sim.groupby("draw").profit.sum()
    lo, hi = np.percentile(t[t.index > 0], [2.5, 97.5])
    return {"profit": t.loc[0], "low": lo, "high": hi, "chance": float((t[t.index > 0] > 0).mean())}


def by_city(sim, store_cost):
    rows = []
    for city, g in sim.groupby("city", sort=False):
        best, rest = g[g.draw == 0].iloc[0], g[g.draw > 0].profit
        n = best.stores
        rows.append({"City": city, "Stores open": int(n),
                     "Orders per store": best.orders / n if n else np.nan,
                     "Orders to break even": store_cost / best.per_order if best.per_order > 0 else np.nan,
                     "Profit per night": best.profit,
                     "Low": np.percentile(rest, 2.5), "High": np.percentile(rest, 97.5)})
    return pd.DataFrame(rows)


def best_stores(draws, inp, **kw):
    """The most profitable number of stores in each city, trying 0 to all of them."""
    best = {}
    for n in range(max(inp["stores"].values()) + 1):
        sim = simulate(draws, inp, stores={c: min(n, inp["stores"][c]) for c in CITIES}, **kw)
        for r in sim[sim.draw == 0].itertuples():
            if r.city not in best or r.profit > best[r.city][1]:
                best[r.city] = (r.stores, r.profit)
    return {c: int(v[0]) for c, v in best.items()}
