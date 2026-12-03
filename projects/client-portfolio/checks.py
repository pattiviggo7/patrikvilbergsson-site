"""Independent checks for the client portfolio review (SQL, Excel and Tableau).

Recomputes every number quoted on client-portfolio.html from data/ in pandas and
compares it with the figures produced by the SQL queries in sql/ and shown in the
Tableau dashboard. Standard deviations use the population formula (ddof=0), the
same as MySQL's STDDEV. Ends with "All checks tie." or exits with an error.
"""
from pathlib import Path
import sys
import numpy as np
import pandas as pd

HERE = Path(__file__).parent
h = pd.read_csv(HERE / "data/holdings_snapshot.csv")
p = pd.read_csv(HERE / "data/prices_daily.csv")
P = p.pivot(index="date", columns="ticker", values="adj_price").sort_index()
q = h.groupby("ticker").quantity.sum()
fails = []


def tie(label, expected, got, tol):
    ok = abs(expected - got) <= tol
    print(f"{'TIES' if ok else 'FAIL'}  {label:<64} expected {expected:>14,.4f}  python {got:>14,.4f}")
    if not ok:
        fails.append(label)


# Note: the course database spells the minor class "aggriculture"; kept as is.
print("== Snapshot, 9 September 2022 (SQL step 1 and the Asset Classes and ETF sheets)")
h["aum"] = h.price * h.quantity  # recompute, do not trust the rounded column
total = h.aum.sum()
tie("Total AUM ($)", 1225775.86, round(total, 2), 0.005)
tie("Positions (rows)", 29, len(h), 0)
tie("Securities", 27, h.ticker.nunique(), 0)
share = h.groupby("major_asset_class").aum.sum() / total * 100
for k, v in {"equity": 75.0, "commodities": 8.9, "fixed income": 8.4, "alternatives": 7.7}.items():
    tie(f"{k} share of AUM (%)", v, round(share[k], 1), 0.05)
for k, v in {"large_cap": 756663, "small_cap": 162794, "precious_metals": 83945, "oil": 23121, "aggriculture": 2315, "corporate": 14041}.items():
    tie(f"Minor class {k} AUM ($, dashboard label)", v, round(h[h.minor_asset_class == k].aum.sum()), 0.5)
st = h.groupby("sec_type").aum.sum()
tie("Individual stocks AUM ($)", 919457, round(st["common_share"]), 0.5)
tie("ETFs AUM ($)", 306319, round(st["etf"]), 0.5)
by = h.groupby("ticker").aum.sum().sort_values(ascending=False)
top4 = by.head(4)
print("  top four:", list(top4.index))
tie("Top four holdings share (%)", 61.1, round(top4.sum() / total * 100, 1), 0.05)
tie("Largest holding ROK share (%)", 20.6, round(by["ROK"] / total * 100, 1), 0.05)
tie("Recommended trim to 60% equity ($, rounded to thousands)", 184000, round((share["equity"] - 60) / 100 * total, -3), 0)

print("\n== Returns over 252, 504 and 756 trading days (SQL Q1, LAG on each ticker)")
def ret(lag):
    rows = {t: P[t].dropna() for t in q.index}
    rows = {t: s for t, s in rows.items() if len(s) > lag}
    v1 = sum(q[t] * s.iloc[-1] for t, s in rows.items())
    v0 = sum(q[t] * s.iloc[-1 - lag] for t, s in rows.items())
    sec = pd.Series({t: s.iloc[-1] / s.iloc[-1 - lag] - 1 for t, s in rows.items()})
    return (v1 / v0 - 1) * 100, sec * 100, len(rows)
for lag, exp in [(252, -8.63), (504, 24.75), (756, 50.62)]:
    r, sec, n = ret(lag)
    tie(f"Portfolio return, {lag} trading days (%)", exp, round(r, 2), 0.005)
    print(f"  based on {n} of 27 securities with that much history")
r12, s12, _ = ret(252)
for t, v in {"UNG": 59.5, "DBC": 32.9, "DIS": -38.0, "GOOGL": -22.9, "ROK": -17.5, "BIDU": -15.4}.items():
    tie(f"{t} 12 month return (%)", v, round(s12[t], 1), 0.05)

print("\n== Daily risk and risk adjusted return, last 12 months (SQL Q2 and Q4)")
last = P.index[-1]
L = P[P.index > "2021-09-09"][q.index]
R = L.pct_change(fill_method=None)
stats = pd.DataFrame({"mu": R.mean(), "sigma": R.std(ddof=0), "days": R.count()})
stats["ratio"] = stats.mu / stats.sigma
stats["rank"] = stats.ratio.rank(ascending=False).astype(int)
tie("Trading days in window", 251, int(stats.days.max()), 0)
tie("UNG daily sigma (%), highest", 4.69, round(stats.sigma["UNG"] * 100, 2), 0.005)
tie("Securities with positive mu/sigma", 17, int((stats.ratio > 0).sum()), 0)
for t, rk in {"CDNS": 15, "TSCO": 16, "BIDU": 17, "ROK": 21}.items():
    tie(f"{t} rank on mu/sigma (of 27)", rk, int(stats.loc[t, "rank"]), 0)
tie("BIL mu/sigma, best with a full year", 0.129, round(stats.ratio["BIL"], 3), 0.0005)
for t in ["CEG", "CTA"]:
    print(f"  SHORT HISTORY: {t} has only {int(stats.days[t])} days in the window; ranked but not used for a finding")
tie("Weight of CEG, CTA and LBAY, the best non cash ratios (%)", 3.95, round(by[["CEG", "CTA", "LBAY"]].sum() / total * 100, 2), 0.005)

print("\n== Adding Consolidated Edison (ED) at 10% (SQL Q3)")
qq = q.drop(["CEG", "CTA"])  # no full year of prices
V = (L[qq.index] * qq).sum(axis=1)
rp = V.pct_change().dropna()
red = P.loc[rp.index, "ED"].pct_change().reindex(rp.index)
red = P["ED"][P.index > "2021-09-09"].pct_change().dropna()
s_p, s_ed = rp.std(ddof=0), red.std(ddof=0)
blend = 0.9 * rp + 0.1 * red
tie("Portfolio daily sigma (%)", 1.378, round(s_p * 100, 3), 0.0005)
tie("ED daily sigma (%)", 1.221, round(s_ed * 100, 3), 0.0005)
tie("ED average daily return (%)", 0.141, round(red.mean() * 100, 3), 0.0005)
tie("Blended daily sigma with 10% ED (%)", 1.262, round(blend.std(ddof=0) * 100, 3), 0.0005)
tie("Weighted average of the two sigmas (%), the wrong shortcut", 1.362, round((0.9 * s_p + 0.1 * s_ed) * 100, 3), 0.0005)
tie("Correlation of ED with the portfolio", 0.13, round(rp.corr(red), 2), 0.005)
tie("10% of the portfolio in ED ($, thousands)", 123000, round(0.1 * total, -3), 0)

print("\n== Robustness")
for w in [0.05, 0.15, 0.20]:
    b = ((1 - w) * rp + w * red).std(ddof=0) * 100
    print(f"  {int(w*100)}% in ED: daily sigma {b:.3f}%")
    if not b < s_p * 100:
        fails.append(f"ED at {w} does not lower risk")
rp2 = (P[P.index > "2020-09-09"][qq.index] * qq).sum(axis=1).pct_change().dropna()
red2 = P["ED"][P.index > "2020-09-09"].pct_change().dropna()
b2 = (0.9 * rp2 + 0.1 * red2).std(ddof=0)
print(f"  Two year window: portfolio {rp2.std(ddof=0)*100:.3f}%, with 10% ED {b2*100:.3f}%")
if not b2 < rp2.std(ddof=0):
    fails.append("ED effect does not hold over two years")
eq_ex = h[(h.major_asset_class == "equity") & ~h.ticker.isin(top4.index)].aum.sum() / total * 100
print(f"  Equity outside the top four: {eq_ex:.1f}% of AUM, so concentration is about four names, not equity as a whole")

if fails:
    print("\nFAILED:", fails)
    sys.exit(1)
print("\nAll checks tie.")
