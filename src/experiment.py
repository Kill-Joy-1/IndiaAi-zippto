"""STEP 3: free delivery vs control. Writes docs/experiment.md and results for the dashboard.

Usage:  python src/experiment.py   (after src/build.py)

Method: compare everyone ASSIGNED to each group, whether or not they ordered.
Each customer is one data point. The confidence interval is Welch's
(difference +/- 1.96 standard errors), and a bootstrap double-checks it.
"""
from pathlib import Path
import os

import duckdb
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.formula.api as smf

os.chdir(Path(__file__).resolve().parent.parent)
con = duckdb.connect("data/zippto.duckdb", read_only=True)
users = con.sql("FROM exp_users ORDER BY customer_id").df()
weeks = con.sql("FROM exp_user_weeks").df()
users["free"] = (users.experiment_group == "free_delivery").astype(int)
free, ctrl = users[users.free == 1], users[users.free == 0]


def compare(a, b):
    """Difference in means with a 95% CI and p-value."""
    diff = a.mean() - b.mean()
    se = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    return dict(free=a.mean(), control=b.mean(), diff=diff, low=diff - 1.96 * se, high=diff + 1.96 * se,
                lift_pct=100 * diff / b.mean(), p=2 * stats.norm.sf(abs(diff / se)))


def compare_ratio(num, den):
    """Per-ORDER averages (AOV, margin per order). One customer's orders are related,
    so the standard error is worked out across customers (delta method)."""
    def one(g):
        r = g[num].sum() / g[den].sum()
        return r, ((g[num] - r * g[den]) / g[den].mean()).var(ddof=1) / len(g)
    (a, va), (b, vb) = one(free), one(ctrl)
    diff, se = a - b, np.sqrt(va + vb)
    return dict(free=a, control=b, diff=diff, low=diff - 1.96 * se, high=diff + 1.96 * se,
                lift_pct=100 * diff / b, p=2 * stats.norm.sf(abs(diff / se)))


def ptxt(p):
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def table(d, digits=3):
    out = ["| Measure | Free delivery | Control | Difference | 95% CI | Lift | p |", "|---|---:|---:|---:|---:|---:|---:|"]
    for name, r in d.items():
        f = lambda x: f"{round(x, digits) + 0.0:,.{digits}f}"
        out.append(f"| {name} | {f(r['free'])} | {f(r['control'])} | {f(r['diff'])} | {f(r['low'])} to {f(r['high'])} | {round(r['lift_pct'], 1) + 0.0:+.1f}% | {ptxt(r['p'])} |")
    return "\n".join(out)


# 1. Was the split fair?
srm_p = stats.chisquare([len(free), len(ctrl)]).pvalue
city_p = stats.chi2_contingency(pd.crosstab(users.city, users.free))[1]
balance = {n: compare(free[c], ctrl[c]) for n, c in
           {"Orders before launch": "pre_orders", "GMV before launch (₹)": "pre_gmv", "Days since signup": "tenure_days"}.items()}
adj = smf.ols("night_orders ~ free + tenure_days + pre_orders + C(city)", users).fit(cov_type="HC1")
adj_lift, (adj_lo, adj_hi) = adj.params["free"], adj.conf_int().loc["free"]
tenure_p = adj.pvalues["tenure_days"]

# 2. Effects
has = lambda g: (g.night_orders > 0).astype(float)
buyers = lambda g: g[g.night_orders > 0].night_orders
main = {
    "Night orders per user": compare(free.night_orders, ctrl.night_orders),
    "Conversion (any night order)": compare(has(free), has(ctrl)),
    "Frequency (orders per night buyer)": compare(buyers(free), buyers(ctrl)),
    "Day orders per user": compare(free.day_orders, ctrl.day_orders),
}
money = {
    "Night AOV": compare_ratio("night_gmv", "night_orders"),
    "Night margin per order": compare_ratio("night_margin", "night_orders"),
    "Night margin per user": compare(free.night_margin, ctrl.night_margin),
    "Day + night margin per user": compare(free.total_margin, ctrl.total_margin),
}

rng = np.random.default_rng(42)
a, b = free.night_orders.to_numpy(), ctrl.night_orders.to_numpy()
boot = [100 * (rng.choice(a, len(a)).mean() / rng.choice(b, len(b)).mean() - 1) for _ in range(2000)]
lift_lo, lift_hi = np.percentile(boot, [2.5, 97.5])

# 3. Novelty: weekly effect, plus one trend test (so we are not cherry-picking a week)
wide = weeks.pivot(index="customer_id", columns="week", values="night_orders").loc[users.customer_id]
f = users.free.to_numpy() == 1
weekly = {f"Week {w}": compare(wide[w][f], wide[w][~f]) for w in wide}
slope = (wide * (np.arange(1, 9) - 4.5)).sum(axis=1) / 42   # each customer's own trend per week
trend = compare(slope[f], slope[~f])
first = (wide > 0).idxmax(axis=1).where((wide > 0).any(axis=1))
cum = {w: (100 * (first[f] <= w).mean(), 100 * (first[~f] <= w).mean()) for w in (1, 4, 8)}

# 4. City by city
cities = {c: compare(free[free.city == c].night_orders, ctrl[ctrl.city == c].night_orders) for c in sorted(users.city.unique())}
inter = smf.ols("night_orders ~ free * C(city)", users).fit(cov_type="HC1")
names = [n for n in inter.params.index if n.startswith("free:")]
city_diff_p = float(inter.f_test(np.eye(len(inter.params))[[list(inter.params.index).index(n) for n in names]]).pvalue)

# 5. Did the waiver pay?
mpo = money["Night margin per order"]
needed = 100 * (mpo["control"] / mpo["free"] - 1)
extra_orders = main["Night orders per user"]["diff"] * len(free)
lost = -money["Night margin per user"]["diff"] * len(free)

# 6. Bonus: do night users order more in the day?
u = users.assign(night_user=users.night_orders > 0, change=users.day_orders - users.pre_orders)
habit = u.groupby("night_user")[["pre_orders", "day_orders"]].mean()
did = compare(u[u.night_user].change, u[~u.night_user].change)

wk1, wk8 = weekly["Week 1"], weekly["Week 8"]
t, md = balance["Days since signup"], main["Night orders per user"]
doc = f"""# M4: Experiment readout

Generated by `src/experiment.py`. All figures are since launch, 28 September to 22 November 2026.

**Free delivery raised night orders by {md['lift_pct']:.1f}% (95% CI {lift_lo:.1f}% to {lift_hi:.1f}%), but the effect faded to about zero by week 8, and it lost money throughout.**

## 1. Was the split fair?
- Group sizes: {len(free):,} free delivery, {len(ctrl):,} control. Consistent with a 50/50 split (p = {srm_p:.2f}).
- City mix is balanced (p = {city_p:.2f}).
- Delivery was free on every free-delivery night order and ₹25 on every control one.

{table(balance, 2)}

**One imbalance:** the free-delivery group signed up {abs(t['diff']):.1f} days more recently on average. That is small, and there is no clear evidence that tenure affects night orders (p = {tenure_p:.2f}). Adjusting for tenure, past orders and city leaves the effect at {adj_lift:.3f} orders per user ({adj_lo:.3f} to {adj_hi:.3f}), against {md['diff']:.3f} unadjusted.

## 2. What changed?

{table(main)}

Money, in ₹ before the fixed store cost, which the waiver does not change:

{table(money, 2)}

Free delivery did not bring in significantly more night customers. The same share ordered, but they ordered more often. Frequency compares only people who ordered, so it is less clean than the per-user rows. The day-order change is not significant.

## 3. Does the effect last?

{table(weekly, 4)}

The gap shrinks by {abs(trend['diff']):.4f} orders per user each week (95% CI {trend['low']:.4f} to {trend['high']:.4f}, p {ptxt(trend['p'])}). This single trend test uses all 8 weeks, so it does not depend on picking out week 8.

Free delivery brought people in **sooner, not in clearly greater numbers**. Share who had tried night delivery:

| By end of | Free delivery | Control |
|---|---:|---:|
""" + "\n".join(f"| Week {w} | {x:.1f}% | {y:.1f}% |" for w, (x, y) in cum.items()) + f"""

## 4. By city

{table(cities)}

The cities do not differ significantly from each other (p = {city_diff_p:.2f}), so we do not claim the waiver works better in any one of them.

## 5. Did it pay?
A free order earns ₹{mpo['free']:.2f} before store cost, against ₹{mpo['control']:.2f} with the fee. Free delivery therefore needed a **{needed:.0f}% lift in night orders just to match the fee**. It got {md['lift_pct']:.1f}% overall and {wk1['lift_pct']:.1f}% in its best week.

It bought about {extra_orders:,.0f} extra orders and cost ₹{lost/1e5:.2f} lakh in margin: **₹{lost/extra_orders:.0f} lost per extra order**.

## 6. Bonus: do night users order more in the day?
No sign of it.

| Day orders per customer | 8 weeks before launch | 8 weeks since launch |
|---|---:|---:|
| Used night delivery | {habit.loc[True, 'pre_orders']:.2f} | {habit.loc[True, 'day_orders']:.2f} |
| Never used it | {habit.loc[False, 'pre_orders']:.2f} | {habit.loc[False, 'day_orders']:.2f} |

Difference in change: {did['diff']:.3f} orders (95% CI {did['low']:.3f} to {did['high']:.3f}, p = {did['p']:.2f}). Customers chose whether to use nights, so this is a comparison, not an experiment.

## 7. Could this result be wrong?
- **Overall lift:** unlikely to be chance. The interval is well above zero and a bootstrap agrees.
- **Week 8 = zero:** less certain. The true week 8 lift could be anywhere from {100*wk8['low']/wk8['control']:.0f}% to {100*wk8['high']/wk8['control']:.0f}%. The downward trend is solid; exactly zero is not.
- **Habit after the offer ends:** not tested. The fee stayed waived for all 8 weeks, so nobody was observed after losing the offer.
- **Whether night delivery itself is worth having:** not tested. Both groups had it. The experiment covers the fee only.
- **Season:** weeks 1 to 8 include festival season. That affects both groups equally, but the lift may differ at other times.
- **The money conclusion is the safest:** even the top of the overall interval ({lift_hi:.0f}%) is far below the {needed:.0f}% needed.
"""
Path("docs/experiment.md").write_text(doc)

res = pd.concat([pd.DataFrame(d).T.assign(section=s) for s, d in
                 {"balance": balance, "orders": main, "money": money, "weekly": weekly, "city": cities}.items()])
res.rename_axis("measure").to_csv("data/clean/experiment_results.csv")
print(doc)
