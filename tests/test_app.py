"""Open every page, use the filters, and compare the KPIs with the answer table.
Usage: python tests/test_app.py"""
from pathlib import Path
import os

import duckdb
from streamlit.testing.v1 import AppTest

os.chdir(Path(__file__).resolve().parent.parent)
P = "data/clean/orders.parquet"


def open_page(name):
    at = AppTest.from_file("../app/streamlit_app.py", default_timeout=60).run()
    if name:
        at.switch_page(name).run()
    assert not at.exception, at.exception
    return at


kpi = lambda at: {m.label: m.value for m in at.metric}

for page in ("page_experiment.py", "page_answers.py", "page_forecast.py"):
    open_page(page)
    print("ok", page)

at = open_page("page_dashboard.py")
box = {m.label: m for m in at.multiselect}
box["Hour band"].set_value(["1. Night 00-04"]).run()
k = kpi(at)
assert (k["Delivered orders"], k["Margin per order"], k["Average order"], k["Repeat rate"], k["On time"]) == \
       ("29,343", "−₹21.52", "₹475", "85.7%", "80.3%"), k
print("ok night filter matches Q4-Q8")
{m.label: m for m in at.multiselect}["City"].set_value(["Hyderabad"]).run()
assert kpi(at)["Margin per order"] == "−₹52.14"
{m.label: m for m in at.multiselect}["Experiment group"].set_value(["control"]).run()
want = duckdb.sql(f"SELECT count(*) FROM '{P}' WHERE is_night AND city='Hyderabad' AND experiment_group='control'").fetchall()[0][0]
assert kpi(at)["Delivered orders"] == f"{want:,}"
at.slider[0].set_value((1, 8)).run()
assert at.info and not at.exception
print("ok city, group and empty filters")
at = open_page("page_dashboard.py"); at.slider[0].set_value((1, 16)).run()
assert kpi(at)["Delivered orders"] == "316,981"
print("ok all weeks matches Q1")

at = open_page("page_ask.py")
for b in range(6):
    at.button[b].click().run()
    assert not at.exception, at.exception
at.chat_input[0].set_value("night orders on diwali").run()
assert "diwali" in at.warning[0].value
print("ok data chat")

at = open_page(None)
assert at.subheader[0].value == "This plan makes money."
for plan, start in (("Free for everyone, keep all stores", "−₹16"), ("Charge everyone, keep all stores", "−₹6,57")):
    at.selectbox[0].set_value(plan).run()
    assert kpi(at)["Profit per night"].startswith(start), kpi(at)
    assert at.subheader[0].value == "This plan loses money."
for n in at.number_input:
    n.set_value(0)
at.run()
assert "closed" in at.subheader[0].value and not at.exception
print("ok simulator plans\nall passed")
