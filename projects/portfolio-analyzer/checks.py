"""Independent checks for the portfolio analyzer.

    python3 checks.py

1. data.js matches the raw French file to the cent of a percent.
2. Treasury returns: build.py reprices a par bond; here they are recomputed with the duration and
   convexity approximation of Swinkels (2019). The two methods share no code.
3. Every statistic the page shows is recomputed with pandas and numpy for each example portfolio,
   two periods and three rebalancing rules, and compared with analyzer.js run in Node.
4. Identities: risk shares add to 100%, the correlation matrix has ones on the diagonal, and with
   monthly rebalancing the volatility from the covariance matrix equals the realised volatility.
5. The optimiser, risk measures, Monte Carlo, backtest and Excel workbook: validate.py, counted here.
"""
import json
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
fails, n_checks = [], 0


def check(name, a, b, tol=1e-9):
    global n_checks
    n_checks += 1
    ok = (a is None and b is None) or (a is not None and b is not None and abs(a - b) <= tol)
    if not ok:
        fails.append(f"{name}: page {a} vs python {b}")


# ---------- 1. data.js against the raw file ----------
payload = json.loads((HERE / "data.js").read_text().split("= ", 1)[1].rstrip(";\n"))
raw = pd.read_csv(HERE / "data/raw_french_monthly_returns.csv", dtype={"month": str})
idx = pd.period_range(payload["first"], payload["last"], freq="M")
assert len(idx) == payload["n"] == len(raw)
for col in raw.columns[1:]:
    check(f"data.js {col}", float(np.abs(np.array(payload["r"][col]) - raw[col].values).max()), 0.0, 1e-9)

# ---------- 2. Treasury returns, Swinkels (2019) approximation ----------
y = pd.read_csv(HERE / "data/raw_fred_treasury_yields.csv", dtype={"month": str}).set_index("month")
for col, key, mat in [("gs10", "bonds_10y", 10), ("gs2", "bonds_2y", 2)]:
    yy = y[col] / 100
    y0, y1 = yy.shift(1).loc[raw.month].values, yy.loc[raw.month].values
    z = (1 + y0 / 2) ** (-2 * mat)
    dur = (1 - z) / y0
    conv = 2 / y0 ** 2 * (1 - z) - 2 * mat / (y0 * (1 + y0 / 2) ** (2 * mat + 1))
    dy = y1 - y0
    approx = 100 * (y0 / 12 - dur * dy + 0.5 * conv * dy ** 2)
    diff = np.abs(np.array(payload["r"][key]) - approx)
    print(f"{key}: repricing vs duration and convexity, mean gap {diff.mean():.3f} and largest gap "
          f"{diff.max():.3f} percentage points a month")
    check(f"{key} mean gap", float(diff.mean()) < 0.05, True, 0)
    check(f"{key} max gap", float(diff.max()) < 0.25, True, 0)

R = pd.DataFrame({k: v for k, v in payload["r"].items()}, index=idx) / 100


# ---------- 3. Statistics: pandas against analyzer.js ----------
def py_stats(holdings, start, end, rebalance):
    keys = [k for k, _ in holdings]
    w = np.array([wt for _, wt in holdings], float)
    w = w / w.sum()
    r = R.loc[pd.Period(f"{start}-01", "M"):pd.Period(f"{end}-12", "M")]
    if rebalance == "m":
        port = r[keys].values @ w
    else:
        vals, out = w.copy(), []
        for t, (per, row) in enumerate(r[keys].iterrows()):
            before = vals.sum()
            vals = vals * (1 + row.values)
            out.append(vals.sum() / before - 1)
            if rebalance == "y" and per.month == 12:
                vals = w * vals.sum()
        port = np.array(out)
    port = pd.Series(port, index=r.index)
    mkt, rf = r["us_market"], r["cash"]

    def one(s):
        wealth = (1 + s).cumprod()
        dd = wealth / np.maximum(wealth.cummax(), 1.0) - 1
        yearly = (1 + s).groupby(s.index.year).agg(["prod", "count"])
        full = yearly[yearly["count"] == 12]["prod"] - 1
        ex = s - rf
        return {
            "growth": wealth.iloc[-1], "cagr": wealth.iloc[-1] ** (12 / len(s)) - 1,
            "vol": s.std(ddof=1) * np.sqrt(12),
            "sharpe": ex.mean() * 12 / (ex.std(ddof=1) * np.sqrt(12)),
            "beta": np.cov(s, mkt, ddof=1)[0, 1] / mkt.var(ddof=1),
            "maxdd": dd.min(), "worst": full.min(), "worst_year": int(full.idxmin()),
            "best": full.max(), "best_year": int(full.idxmax()), "neg": (s < 0).mean(),
        }

    cov = r[keys].cov().values
    risk = w * (cov @ w) / (w @ cov @ w)
    return {"p": one(port), "b": one(mkt), "risk": risk, "corr": r[keys].corr().values,
            "exante": np.sqrt(w @ cov @ w * 12), "n": len(r)}


presets = json.loads(subprocess.run(
    ["node", "-e", """
const fs=require('fs'),vm=require('vm');const ctx={window:{}};vm.createContext(ctx);
vm.runInContext(fs.readFileSync('data.js','utf8'),ctx);vm.runInContext(fs.readFileSync('analyzer.js','utf8'),ctx);
const P=ctx.window.PortfolioAnalyzer.PRESETS;console.log(JSON.stringify(Object.fromEntries(Object.entries(P).map(([k,v])=>[k,v.h]))));
"""], cwd=HERE, capture_output=True, text=True, check=True).stdout)
cases = []
for name, h in presets.items():
    for (s, e) in [(1990, 2026), (2007, 2026)]:
        for rb in ["m", "y", "n"]:
            cases.append({"name": name, "h": h, "s": s, "e": e, "rb": rb})
cases.append({"name": "single", "h": [["energy", 100]], "s": 2000, "e": 2010, "rb": "m"})

js = json.loads(subprocess.run(
    ["node", "-e", """
const fs=require('fs'),vm=require('vm');const ctx={window:{}};vm.createContext(ctx);
vm.runInContext(fs.readFileSync('data.js','utf8'),ctx);vm.runInContext(fs.readFileSync('analyzer.js','utf8'),ctx);
const A=ctx.window.PortfolioAnalyzer, D=ctx.window.PA_DATA;
const cases=JSON.parse(process.argv[1]);
const out=cases.map(c=>{const r=A.compute(c.h.map(([key,weight])=>({key,weight})),{start:Math.max(0,A.indexOf(c.s,0)),end:Math.min(D.n-1,A.indexOf(c.e,11)),rebalance:c.rb});
 const f=s=>({growth:s.growth,cagr:s.cagr,vol:s.vol,sharpe:s.sharpe,beta:s.beta,maxdd:s.maxdd,worst:s.worst.r,worst_year:s.worst.year,best:s.best.r,best_year:s.best.year,neg:s.negShare});
 return {p:f(r.p),b:f(r.b),risk:r.risk.map(x=>x.riskShare),corr:r.corr,exante:r.exAnteVol,n:r.months.length};});
console.log(JSON.stringify(out));
""", json.dumps(cases)], cwd=HERE, capture_output=True, text=True, check=True).stdout)

summary = []
for c, j in zip(cases, js):
    p = py_stats(c["h"], c["s"], c["e"], c["rb"])
    tag = f"{c['name']} {c['s']}-{c['e']} {c['rb']}"
    check(f"{tag} months", j["n"], p["n"], 0)
    for side in ["p", "b"]:
        for k, v in p[side].items():
            check(f"{tag} {side} {k}", j[side][k], v, 1e-9 if "year" not in k else 0)
    for i, v in enumerate(p["risk"]):
        check(f"{tag} risk share {i}", j["risk"][i], v)
    check(f"{tag} risk shares add to 1", sum(j["risk"]), 1.0)
    check(f"{tag} correlations", float(np.abs(np.array(j["corr"]) - p["corr"]).max()), 0.0, 1e-9)
    check(f"{tag} correlation diagonal", float(np.abs(np.diag(np.array(j["corr"])) - 1).max()), 0.0, 1e-12)
    if c["rb"] == "m":
        check(f"{tag} covariance vol equals realised vol", j["exante"], p["p"]["vol"])
    if c["rb"] == "m" and c["s"] == 1990:
        summary.append((c["name"], p["p"], p["b"], dict(zip([k for k, _ in c["h"]], p["risk"]))))

# ---------- 5. The optimiser: validate.py (SciPy, SQL, Monte Carlo, backtest, Excel) ----------
import re, sys  # noqa: E401
v = subprocess.run([sys.executable, str(HERE / "validate.py")], capture_output=True, text=True)
mv = re.search(r"^(\d+) checks, (\d+) failures", v.stdout, re.M)
if not mv or v.returncode != 0:
    fails.append("validate.py: " + (v.stdout + v.stderr)[-800:])
else:
    n_checks += int(mv.group(1))
    print(f"Optimiser (validate.py): {mv.group(1)} checks, {mv.group(2)} failures")

print(f"\n{n_checks} checks, {len(fails)} failures")
for f in fails[:20]:
    print("FAIL", f)

print("\nExample portfolios, July 1990 to September 2026, rebalanced monthly")
for name, ps, bs, risk in summary:
    print(f"  {name:10s} $10k to ${10000 * ps['growth']:,.0f}  return {ps['cagr']:.2%}  vol {ps['vol']:.2%}  "
          f"Sharpe {ps['sharpe']:.2f}  beta {ps['beta']:.2f}  max drawdown {ps['maxdd']:.1%}  "
          f"worst year {ps['worst']:.1%} ({ps['worst_year']})")
    print("             risk shares " + ", ".join(f"{k} {v:.0%}" for k, v in risk.items()))
bs = summary[0][2]
print(f"  US market  $10k to ${10000 * bs['growth']:,.0f}  return {bs['cagr']:.2%}  vol {bs['vol']:.2%}  "
      f"Sharpe {bs['sharpe']:.2f}  max drawdown {bs['maxdd']:.1%}  worst year {bs['worst']:.1%} ({bs['worst_year']})")
raise SystemExit(1 if fails else 0)
