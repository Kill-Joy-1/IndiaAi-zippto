"""Ask the 12 questions' figures in plain English and compare with the known answers.
Usage: python tests/test_ask.py"""
from pathlib import Path
import sys

import duckdb

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
from ask import parse

con = duckdb.connect()
con.execute(f"CREATE VIEW orders AS FROM '{ROOT}/data/clean/orders.parquet'")
ask = lambda t: con.execute(parse(t)["sql"], parse(t)["params"]).fetchall()

ONE = {"How many delivered orders in all 16 weeks?": 316981, "What percent of orders are night orders?": 16.89,
       "night AOV": 475.08, "average order value in the day": 575.30, "Night on-time rate": 80.31, "daytime on time": 66.58,
       "margin per order at night": -21.52, "day margin": 97.17, "Repeat rate for night orders": 85.72,
       "refund rate at night": 2.72, "net gmv in bangalore": 32123771.74, "night margin in Hyd": -52.14}
for t, want in ONE.items():
    got = float(ask(t)[0][0])
    assert abs(got - want) < 0.006, (t, got, want)
FIRST = {"Which city has the worst night margin?": ("Hyderabad", -52.14), "Night vs day on-time rate": ("Day", 66.58),
         "Which city has the highest net GMV?": ("Bengaluru", 32123771.74), "night margin mumbai vs bangalore": ("Bengaluru", -1.77),
         "AOV for free delivery vs control at night": ("control", 474.54), "Night orders by week in Mumbai": (9, None)}
for t, (name, v) in FIRST.items():
    got = ask(t)[0]
    assert got[0] == name and (v is None or abs(float(got[1]) - v) < 0.006), (t, got)
for t in ("why do we lose money", "should we close mumbai", "forecast next week", "hello", "what is the weather"):
    assert "error" in parse(t), t
assert parse("night orders on diwali")["ignored"] == ["diwali"]
assert parse("night orders'; DROP TABLE orders; --")["sql"].count(";") == 0
for t in list(ONE) + list(FIRST):
    assert not parse(t)["ignored"], (t, parse(t)["ignored"])
print("all passed")
