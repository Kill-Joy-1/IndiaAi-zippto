"""STEP 4A: prepare what the "Settle it" simulator needs.

Usage:  python src/simulator_inputs.py   (after src/build.py)

Resamples customers 1,000 times (a bootstrap). Each resample gives a slightly
different demand estimate; the spread becomes the simulator's uncertainty range.
"""
from pathlib import Path
import json
import os

import duckdb
import numpy as np
import pandas as pd

os.chdir(Path(__file__).resolve().parent.parent)
con = duckdb.connect("data/zippto.duckdb", read_only=True)
DRAWS = 1000

users = con.sql("""
    SELECT u.customer_id, u.city, u.experiment_group, u.night_orders,
           COALESCE(sum(o.net_revenue - o.delivery_fee), 0)::DOUBLE AS goods,
           count(o.order_id) FILTER (WHERE o.week_no >= 15)         AS late_orders
    FROM exp_users u LEFT JOIN order_margin o ON o.customer_id = u.customer_id AND o.is_night
    GROUP BY ALL ORDER BY customer_id""").df()

rng = np.random.default_rng(7)
frames, orders, late, size = [], {}, {}, {}
for (city, group), g in users.groupby(["city", "experiment_group"]):
    pick = rng.integers(0, len(g), (DRAWS + 1, len(g)))
    pick[0] = np.arange(len(g))              # draw 0 is the real data
    n = g.night_orders.to_numpy()[pick].sum(axis=1)
    orders[group] = orders.get(group, 0) + n
    late[group] = late.get(group, 0) + g.late_orders.to_numpy()[pick].sum(axis=1)
    size[group] = size.get(group, 0) + len(g)
    goods = g.goods.to_numpy()[pick].sum(axis=1)
    if group == "control":                   # demand when customers pay the 25 fee
        frames.append(pd.DataFrame({"draw": range(DRAWS + 1), "city": city,
                                    "orders_per_user": n / len(g), "goods_per_order": goods / n}))
draws = pd.concat(frames)


def lift(x):
    return (x["free_delivery"] / size["free_delivery"]) / (x["control"] / size["control"]) - 1


draws["lift_all"] = draws.draw.map(dict(enumerate(lift(orders))))
draws["lift_late"] = draws.draw.map(dict(enumerate(lift(late))))
draws.to_parquet("data/clean/simulator_draws.parquet", index=False)

cost = json.loads(Path("data/raw/cost_sheet.json").read_text())
one = lambda q: con.sql(q).fetchall()[0][0]
inputs = {
    "nights": one("SELECT count(DISTINCT night) FROM store_nights"),
    "users": dict(users.groupby("city").size().items()),
    "stores": dict(con.sql("SELECT city, count(DISTINCT store_id) FROM store_nights GROUP BY city").fetchall()),
    "rider_cost": one("SELECT rider_cost_per_order FROM rider_cost WHERE hour = 0"),
    "packaging": cost["packaging_cost_per_order"],
    "store_cost": cost["night_store_cost_per_store_per_night_inr"],
    "fee": 25.0,
    "actual_profit_per_night": float(one("SELECT sum(margin) FROM order_margin WHERE is_night")),
    "refund_per_order": float(one("SELECT avg(refund_amount) FROM order_margin WHERE is_night")),
    "busiest_store_night": one("SELECT max(night_orders) FROM store_nights"),
}
inputs["actual_profit_per_night"] /= inputs["nights"]
inputs["users"] = {k: int(v) for k, v in inputs["users"].items()}
Path("data/clean/simulator_inputs.json").write_text(json.dumps(inputs, indent=1))
print(json.dumps(inputs, indent=1), draws[draws.draw == 0], sep="\n")
