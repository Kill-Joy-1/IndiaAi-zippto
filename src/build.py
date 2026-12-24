"""Run the SQL files in order, print the audit, stop if any check fails.

Usage (from the repo root):  python src/build.py
"""
from pathlib import Path
import os
import sys

import duckdb

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)  # the SQL uses paths relative to the repo root

Path("data").mkdir(exist_ok=True)
con = duckdb.connect("data/zippto.duckdb")
for file in sorted(Path("sql").glob("*.sql")):
    print("running", file)
    con.execute(file.read_text())

for table in ("dq_issues", "dq_waterfall", "checks"):
    print(f"\n=== {table}")
    con.sql(f"SELECT * FROM {table}").show(max_width=160)

failed = con.sql("SELECT check_name, bad FROM checks WHERE bad <> 0").fetchall()
if failed:
    sys.exit(f"CHECKS FAILED: {failed}")

Path("data/clean").mkdir(parents=True, exist_ok=True)
con.execute("COPY (SELECT * FROM order_margin ORDER BY order_id) TO 'data/clean/orders.parquet' (FORMAT parquet, COMPRESSION zstd)")
print("All checks passed. Wrote data/clean/orders.parquet")
