"""Build docs/report.pdf and docs/cfo_memo.pdf from the markdown files.

Usage:  python src/report.py   (needs `pip install markdown` and Chrome or Chromium)
"""
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile

import duckdb
import markdown
import pandas as pd
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs

os.chdir(Path(__file__).resolve().parent.parent)
CHROME = os.environ.get("CHROME") or next(filter(None, map(shutil.which, ["chromium", "google-chrome", "chrome"])), "/opt/pw-browsers/chromium")
REPO = "https://github.com/Kill-Joy-1/IndiaAi-zippto/blob/main/"
BLUE, RED, INK, GREY = "#257de0", "#dc3c3d", "#191919", "#666666"
CSS = """
@page { size: A4; margin: 16mm 17mm; }
body { font: 10.3pt/1.45 'Liberation Sans', Arial, sans-serif; color: #191919; margin: 0; }
h1 { font-size: 19pt; line-height: 1.2; margin: 0 0 10px; } h2 { font-size: 12.5pt; margin: 15px 0 5px; }
h3 { font-size: 10.5pt; margin: 12px 0 4px; } h1, h2, h3 { break-after: avoid; }
p, ul, ol { margin: 0 0 7px; } ul, ol { padding-left: 20px; } li { margin-bottom: 3px; } a { color: #1757ac; }
table { border-collapse: collapse; width: 100%; margin: 6px 0 11px; font-size: 9pt; }
th, td { border-bottom: 1px solid #ddd; padding: 4px 7px; text-align: left; vertical-align: top; }
th { border-bottom: 1.5px solid #999; } tr { break-inside: avoid; }
code { font: 8.6pt 'Liberation Mono', monospace; background: #f4f5f7; padding: 0 3px; }
pre { background: #f4f5f7; padding: 7px 9px; white-space: pre-wrap; break-inside: avoid; margin: 0 0 8px; }
pre code { font-size: 7.6pt; padding: 0; } section { break-before: page; } section:first-of-type { break-before: auto; }
figure { margin: 8px 0 12px; break-inside: avoid; } figcaption { font-weight: bold; margin-bottom: 2px; }
"""


def md(name):
    text = Path(f"docs/{name}").read_text()
    text = re.sub(r"\]\(\.\./", f"]({REPO}", text)
    return markdown.markdown(re.sub(r"\n([^\n|-][^\n]*)\n- ", r"\n\1\n\n- ", text), extensions=["tables", "fenced_code"])


def figure(fig, title, height=250):
    fig.update_layout(width=660, height=height, margin=dict(l=8, r=8, t=8, b=8), plot_bgcolor="#fff", showlegend=False,
                      font=dict(family="Liberation Sans, Arial", size=11, color=GREY), bargap=0.45)
    fig.update_xaxes(gridcolor="#e7e7e7", zerolinecolor="#c2c2c2", automargin=True)
    fig.update_yaxes(gridcolor="#e7e7e7", zerolinecolor="#c2c2c2", automargin=True)
    return f"<figure><figcaption>{title}</figcaption>{fig.to_html(full_html=False, include_plotlyjs=False, config={'staticPlot': True})}</figure>"


def volume_chart():
    d = duckdb.sql("""SELECT city, count(*) / (56 * 4.0) AS n FROM 'data/clean/orders.parquet'
                      WHERE is_night GROUP BY city ORDER BY n""").df()
    need = duckdb.sql("SELECT 2300 / avg(margin_before_store)::DOUBLE FROM 'data/clean/orders.parquet' WHERE is_night").fetchall()[0][0]
    fig = go.Figure(go.Bar(x=d.n, y=d.city, orientation="h", marker=dict(color=BLUE, cornerradius=4),
                           text=[f"{v:.1f}" for v in d.n], textposition="inside", textfont_color="#fff"))
    fig.add_vline(x=need, line=dict(color=RED, width=2, dash="dash"), annotation_text=f"Break-even: {need:.0f}", annotation_font_color=INK, annotation_position="top right")
    fig.update_xaxes(title="Orders per store per night, as things are now", range=[0, 56])
    fig.update_yaxes(tickfont_color=INK, showgrid=False)
    return figure(fig, "No city fills its night stores enough to break even", 210)


def lift_chart():
    r = pd.read_csv("data/clean/experiment_results.csv").set_index("measure")
    w, m = r[r.section == "weekly"], r.loc["Night margin per order"]
    need, pct = 100 * (m.control / m.free - 1), lambda v: 100 * v / w.control
    fig = go.Figure(go.Scatter(x=list(range(1, 9)), y=w.lift_pct, mode="lines+markers", line=dict(color=BLUE, width=2), marker=dict(size=8),
                               error_y=dict(type="data", symmetric=False, array=pct(w.high) - w.lift_pct, arrayminus=w.lift_pct - pct(w.low), color=GREY, thickness=1.3, width=4)))
    fig.add_hline(y=need, line=dict(color=RED, width=2, dash="dash"), annotation_text=f"Needed to match the fee: {need:.0f}%", annotation_font_color=INK, annotation_position="bottom right")
    fig.update_xaxes(title="Weeks since launch (bars show 95% CI)", dtick=1, showgrid=False)
    fig.update_yaxes(title="Lift in night orders", ticksuffix="%")
    return figure(fig, "The free-delivery effect faded, and never came close to paying for itself")


def pdf(body, out, title):
    html = f"<!DOCTYPE html><html lang='en'><meta charset='utf-8'><title>{title}</title><style>{CSS}</style><script>{get_plotlyjs()}</script><body>{body}</body></html>"
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "page.html"
        page.write_text(html)
        subprocess.run([CHROME, "--headless", "--no-sandbox", "--no-pdf-header-footer", "--virtual-time-budget=8000",
                        f"--print-to-pdf={Path(out).resolve()}", page.as_uri()], check=True, capture_output=True, timeout=90)
    print("wrote", out)


dashboard = """<h1>M5: Dashboard</h1>
<p>Live at <a href="https://zippto-night.streamlit.app">zippto-night.streamlit.app</a>. If it says the app is asleep, press the button to wake it.</p>
<table><tr><th>Page</th><th>What it answers</th></tr>
<tr><td>Settle it</td><td>What would each night earn if we changed the fee or closed stores? Shows a likely range, and a stress test.</td></tr>
<tr><td>Dashboard</td><td>Orders, GMV, average order, margin per order, repeat rate and on-time %, filtered by city, hour band, week and experiment group. Drills from city to store to single orders.</td></tr>
<tr><td>Experiment</td><td>Did free delivery work, and did it last?</td></tr>
<tr><td>Forecast</td><td>Night demand for the next 4 weeks.</td></tr>
<tr><td>Ask the data</td><td>Plain-English questions, answered with rules and visible SQL.</td></tr>
<tr><td>Answers and data</td><td>The 12 answers with queries, data quality and margins.</td></tr></table>
<h2>How the simulator works</h2>
<p>Profit per night = orders &times; (goods margin + fee &minus; rider &minus; packaging) &minus; stores &times; &#8377;2,300.</p>
<ul><li>Orders at &#8377;0 and &#8377;25 come from the experiment. Any other fee assumes a straight line between them.</li>
<li>The range comes from redrawing customers at random 1,000 times. It covers chance, not wrong assumptions.</li>
<li>With the fee on and all stores open, it gives &minus;&#8377;6,572 a night. Working it out directly from the orders gives &minus;&#8377;6,576.</li></ul>"""

memo = md("cfo_memo.md")
experiment = md("experiment.md").replace("<h2>4. By city</h2>", lift_chart() + "<h2>4. By city</h2>")
economics = md("unit_economics.md").replace("<h2>Assumptions</h2>", volume_chart() + "<h2>Assumptions</h2>")
answers, queries = md("answers.md").split("<h2>Queries</h2>")
parts = [memo, md("data_quality.md"), economics, answers, experiment, dashboard, md("ai_log.md"), md("forecast.md"), "<h1>Appendix: queries for the 12 answers</h1>" + queries]
pdf("".join(f"<section>{p}</section>" for p in parts), "docs/report.pdf", "Zippto Night Owl: report")
pdf(memo, "docs/cfo_memo.pdf", "Zippto Night Owl: CFO memo")
