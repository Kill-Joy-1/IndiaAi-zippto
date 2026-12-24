"""Check the simulator against real totals.  Usage: python tests/test_model.py"""
from pathlib import Path
import json
import sys

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
from model import CITIES, best_stores, simulate, summary

draws = pd.read_parquet(ROOT / "data/clean/simulator_draws.parquet")
inp = json.loads((ROOT / "data/clean/simulator_inputs.json").read_text())
ALL = dict(inp["stores"])
run = lambda **k: summary(simulate(draws, inp, **({"fee": 25, "stores": ALL, "transfer": 0.5} | k)))

# Work out "everyone pays" and "everyone free" straight from the orders file.
truth = dict(duckdb.sql(f"""
    SELECT experiment_group, sum(margin_before_store) / 56 FROM '{ROOT}/data/clean/orders.parquet'
    WHERE is_night GROUP BY 1""").fetchall())
n = pd.read_csv(ROOT / "data/raw/experiment_assignment.csv").experiment_group.value_counts()
fixed = 16 * inp["store_cost"]
paid, free = (truth[g] * 42000 / n[g] - fixed for g in ("control", "free_delivery"))
print("fee 25: model", round(run()["profit"]), "orders file", round(paid))
print("fee 0:  model", round(run(fee=0)["profit"]), "orders file", round(free))
# Small gaps are expected: the model scales each city separately and uses one lift for all cities.
assert abs(run()["profit"] - paid) < 150
assert abs(run(fee=0)["profit"] - free) < 300
assert run(stores={c: 0 for c in CITIES})["profit"] == 0
assert run(rider=70)["profit"] < run()["profit"] < run(basket=1.1)["profit"]
one = simulate(draws, inp, fee=25, stores={c: 1 for c in CITIES}, transfer=1)
assert one.orders.max() <= inp["busiest_store_night"]  # a store cannot serve unlimited orders
r = run(); assert r["low"] < r["profit"] < r["high"]
for t in (0, 0.5, 0.78, 1):
    print("transfer", t, "best stores", best_stores(draws, inp, fee=25, transfer=t))
print("recommended", run(stores={"Bengaluru": 4, "Mumbai": 4, "Gurugram": 0, "Hyderabad": 0}))
print("Bengaluru only", run(stores={"Bengaluru": 4, "Mumbai": 0, "Gurugram": 0, "Hyderabad": 0}))
print("all, fee", run(), "all, free", run(fee=0))
print("all passed")
