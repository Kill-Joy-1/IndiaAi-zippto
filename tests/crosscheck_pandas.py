"""Recalculate all 12 answers from the raw CSVs in pandas, sharing no code with
the SQL, and compare. A bug would have to be made twice, in two languages, to pass.

Usage:  python tests/crosscheck_pandas.py   (after src/build.py)
"""
from pathlib import Path
import json
import os
import sys

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
RAW = Path("data/raw")

raw = pd.read_csv(RAW / "orders.csv", keep_default_na=False, na_values={"delivered_minutes": [""]})
utc = raw.created_at.str.endswith("Z")
raw["ist"] = pd.to_datetime(raw.created_at.str.replace("T", " ").str.rstrip("Z"))
raw.loc[utc, "ist"] += pd.Timedelta(hours=5, minutes=30)
prefix = {"be": "Bengaluru", "bl": "Bengaluru", "ba": "Bengaluru", "mu": "Mumbai", "bo": "Mumbai", "gu": "Gurugram", "hy": "Hyderabad"}
raw["city"] = raw.city.str.strip().str.lower().str[:2].map(prefix)  # different method from the SQL on purpose

o = raw.drop_duplicates("order_id")
refunds = o[o.status == "REFUNDED"]
refunds = (-refunds.gmv).groupby(refunds.order_id.str.removesuffix("-R")).sum()
d = o[(o.status == "DELIVERED") & (o.customer_id != "C_TEST_QA")].copy()
d["refund"] = d.order_id.map(refunds).fillna(0)

cost = json.loads((RAW / "cost_sheet.json").read_text())
rider = pd.read_csv(RAW / "cost_rider_by_hour.csv").set_index("hour").rider_cost_per_order
d["cm"] = (cost["gross_margin_on_goods"] * (d.gmv - d.discount) + d.delivery_fee
           - d.ist.dt.hour.map(rider) - cost["packaging_cost_per_order"])
p = d[d.ist >= "2026-09-28"]
night, day = p[p.ist.dt.hour < 4], p[p.ist.dt.hour >= 4]
stores = pd.read_csv(RAW / "stores.csv").query("night_enabled")
per_store = cost["night_store_cost_per_store_per_night_inr"] * p.ist.dt.date.nunique()

city_cm = (night.groupby("city").cm.sum() - stores.groupby("city").size() * per_store) / night.groupby("city").size()
per_cust = night.groupby("customer_id").size()
exp = pd.read_csv(RAW / "experiment_assignment.csv").set_index("customer_id").experiment_group
rate = night.customer_id.map(exp).value_counts() / exp.value_counts()
net = (p.gmv - p.refund).groupby(p.city).sum().sort_values(ascending=False)
ontime = lambda x: 100 * (x.delivered_minutes <= x.promised_minutes).mean()
refund_rate = lambda x: 100 * x.refund.sum() / x.gmv.sum()

pandas_answers = {
    "q01": [len(d)],
    "q02": list(net),
    "q03": [100 * len(night) / len(p)],
    "q04": [night.gmv.mean(), day.gmv.mean()],
    "q05": [ontime(night), ontime(day)],
    "q06": [(night.cm.sum() - len(stores) * per_store) / len(night), day.cm.mean()],
    "q07": list(city_cm.sort_values()),
    "q08": [100 * (per_cust >= 2).mean()],
    "q09": [refund_rate(night), refund_rate(day)],
    "q10": [len(raw) - len(o)],
    "q11": [int(utc.sum())],
    "q12": [rate.free_delivery, rate.control, 100 * (rate.free_delivery / rate.control - 1)],
}

con = duckdb.connect("data/zippto.duckdb", read_only=True)
bad = 0
for q, mine in pandas_answers.items():
    rows = con.sql(Path(f"sql/questions/{q}.sql").read_text()).fetchall()
    sql = [float(v) for v in (rows[0] if len(rows) == 1 else [r[-1] for r in rows])]
    ok = len(sql) == len(mine) and all(abs(a - b) < 0.006 for a, b in zip(sql, mine))
    bad += not ok
    print(q, "match" if ok else f"DIFFERENT sql={sql} pandas={mine}")
sys.exit(f"{bad} answers differ" if bad else 0)
