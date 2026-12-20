"""Model validation for the portfolio optimiser: an independent Python engine against optimizer.js.

    python3 validate.py            # all checks, prints a summary, exits 1 on any failure
    python3 validate.py --report   # also writes docs/validation-results.json and the matplotlib charts

The Python side shares no code with the page. It reads prices from the SQLite store through SQL
(sql/prices.sqlite, view monthly_returns), estimates inputs with pandas, optimises with SciPy (SLSQP,
several starting points), measures tail risk with NumPy, and rebuilds the backtest with pandas.

Checks
  A  SQL store: returns derived in SQL equal the data the page uses.
  B  Inputs: expected returns, covariance matrix and risk free rate.
  C  Optimiser: minimum volatility, maximum Sharpe, target volatility and maximum Sharpe within holding
     limits, against SciPy, for 10 universes, 3 periods and 2 return estimates. The page must match or
     beat SciPy's objective. Every page frontier point must sit on SciPy's frontier.
  D  Optimality (KKT): for each page solution, the first order conditions hold holding by holding.
  E  Closed form: the unconstrained minimum variance portfolio equals inverse(S) 1 / 1' inverse(S) 1.
  F  Tail risk: historical and normal VaR and CVaR at 95% and 99%.
  G  Monte Carlo: an independent replica of the random number generator and block bootstrap gives the
     same percentiles, and the simulated median growth agrees with history.
  H  Stress tests, rebalancing trades and the walk forward backtest (rebuilt in pandas with SciPy weights).
  I  Robustness of the headline finding (printed, not pass or fail).
"""
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm

HERE = Path(__file__).resolve().parent
fails, n_checks = [], 0
results = {}


def check(name, ok, detail=""):
    global n_checks
    n_checks += 1
    if not ok:
        fails.append(f"{name} {detail}")


def close(name, a, b, tol):
    check(name, a is not None and b is not None and abs(a - b) <= tol, f"page {a} python {b}")


# ---------- A. SQL store ----------
con = sqlite3.connect(HERE / "sql" / "prices.sqlite")
long = pd.read_sql("""
    SELECT r.month, r.asset_key, r.return_pct
    FROM monthly_returns r JOIN assets a USING (asset_key)
    WHERE r.return_pct IS NOT NULL
    ORDER BY r.month, a.rowid""", con)
R_ALL = long.pivot(index="month", columns="asset_key", values="return_pct") / 100
R_ALL.index = pd.PeriodIndex(R_ALL.index, freq="M")
payload = json.loads((HERE / "data.js").read_text().split("= ", 1)[1].rstrip(";\n"))
for k, v in payload["r"].items():
    close(f"SQL vs data.js {k}", float(np.abs(R_ALL[k].values * 100 - np.array(v)).max()), 0.0, 1e-9)
annual = pd.read_sql("SELECT year, return_pct FROM annual_returns WHERE asset_key = 'us_market' AND year = '2008'", con)
close("SQL annual view 2008", float(annual.return_pct.iloc[0]) / 100,
      float((1 + R_ALL.loc["2008", "us_market"]).prod() - 1), 1e-12)
RF = R_ALL["cash"]


# ---------- Independent engine ----------
def inputs(keys, start, end, shrink=0.0):
    r = R_ALL.loc[start:end, keys]
    mu, S, rf = r.mean().values * 12, r.cov().values * 12, RF.loc[start:end].mean() * 12
    return shrink_mu(mu, S, rf, shrink), S, rf


def shrink_mu(mu, S, rf, shrink):
    """Pull expected returns toward rf + (average Sharpe ratio) x volatility."""
    if not shrink:
        return mu
    vol = np.sqrt(np.diag(S))
    sr = ((mu - rf) / vol).mean()
    return (1 - shrink) * mu + shrink * (rf + sr * vol)


def slsqp(fun, n, lo, hi, cons=(), starts=8):
    best = None
    rng = np.random.default_rng(7)
    eq = [{"type": "eq", "fun": lambda w: w.sum() - 1, "jac": lambda w: np.ones_like(w)}]
    for s in range(starts):
        x0 = np.full(n, 1 / n) if s == 0 else rng.dirichlet(np.ones(n))
        x0 = np.clip(x0, lo, hi)
        r = minimize(fun, x0, bounds=list(zip(lo, hi)), constraints=eq + list(cons), method="SLSQP",
                     options={"ftol": 1e-15, "maxiter": 2000})
        feasible = abs(r.x.sum() - 1) < 1e-8 and all(c["fun"](r.x) >= -1e-10 for c in cons)
        key = (not (r.success or feasible), r.fun)
        if best is None or key < best[0]:
            best = (key, r)
    return best[1].x


def py_min_vol(mu, S, lo, hi):
    return slsqp(lambda w: w @ S @ w, len(mu), lo, hi)


def py_max_sharpe(mu, S, rf, lo, hi):
    return slsqp(lambda w: -(w @ mu - rf) / np.sqrt(w @ S @ w), len(mu), lo, hi)


def py_target(mu, S, tv, lo, hi):
    return slsqp(lambda w: -(w @ mu), len(mu), lo, hi,
                 cons=[{"type": "ineq", "fun": lambda w: tv ** 2 - w @ S @ w}])


def py_min_vol_at(mu, S, target_ret, lo, hi):
    return slsqp(lambda w: w @ S @ w, len(mu), lo, hi,
                 cons=[{"type": "eq", "fun": lambda w: w @ mu - target_ret}], starts=3)


def sharpe(w, mu, S, rf):
    return (w @ mu - rf) / np.sqrt(w @ S @ w)


def run_js(cases):
    out = subprocess.run(["node", str(HERE / "run_optimizer.js")], input=json.dumps(cases),
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


UNIVERSES = {
    "eight": ["us_large", "us_small", "dev_ex_us", "emerging", "bonds_10y", "bonds_2y", "utilities", "energy"],
    "sixty": ["us_market", "bonds_10y"],
    "three": ["us_market", "dev_ex_us", "bonds_10y"],
    "styles": ["us_large", "us_small", "us_value", "us_growth", "bonds_10y"],
    "sectors": ["tech", "health", "financials", "energy", "staples", "utilities", "retail", "industrials", "telecom"],
    "regions": ["us_market", "europe", "japan", "asia_pac", "emerging", "bonds_10y", "bonds_2y"],
    "defensive": ["staples", "utilities", "health", "bonds_10y"],
    "tech": ["tech", "us_growth", "us_market"],
    "near_twins": ["us_market", "us_large", "bonds_10y", "bonds_2y"],
    "ten": ["us_large", "us_small", "us_value", "us_growth", "dev_ex_us", "emerging", "bonds_10y", "bonds_2y",
            "utilities", "energy"],
}
PERIODS = [("1990-07", "2026-09"), ("2007-01", "2026-09"), ("1995-01", "2009-12")]
DEFAULT = dict(keys=UNIVERSES["eight"], **{"from": "1990-07", "to": "2026-09"})
CURRENT = [0.30, 0.10, 0.15, 0.05, 0.20, 0.10, 0.05, 0.05]

# ---------- B to E. Optimiser ----------
cases = []
for uname, keys in UNIVERSES.items():
    for (a, b) in PERIODS:
        for shrink in [0.0, 0.5]:
            n = len(keys)
            cap = max(0.25, round(1.5 / n, 2)) if n > 2 else 0.7
            cases.append({"u": uname, "keys": keys, "from": a, "to": b, "shrink": shrink, "optimise": True,
                          "targetVol": 0.10, "cap": cap, "floor": 0.02 if n >= 5 else 0.0, "unconstrained": True})
js = run_js(cases)
worst = {"w": 0.0, "sharpe": 0.0, "front": 0.0, "kkt": 0.0}
for c, j in zip(cases, js):
    tag = f"{c['u']} {c['from']}-{c['to']} shrink {c['shrink']}"
    n = len(c["keys"])
    mu, S, rf = inputs(c["keys"], c["from"], c["to"], c["shrink"])
    close(f"{tag} rf", j["rf"], rf, 1e-14)
    close(f"{tag} mu", float(np.abs(np.array(j["mu"]) - mu).max()), 0.0, 1e-13)
    close(f"{tag} cov", float(np.abs(np.array(j["S"]) - S).max()), 0.0, 1e-13)
    lo, hi = np.zeros(n), np.ones(n)
    # minimum volatility
    wj = np.array(j["minVol"]["w"]); wp = py_min_vol(mu, S, lo, hi)
    check(f"{tag} min vol sums to 1", abs(wj.sum() - 1) < 1e-12 and wj.min() >= -1e-12)
    vj, vp = np.sqrt(wj @ S @ wj), np.sqrt(wp @ S @ wp)
    check(f"{tag} min vol no worse than SciPy", vj <= vp + 1e-9, f"page {vj} scipy {vp}")
    worst["w"] = max(worst["w"], float(np.abs(wj - wp).max()))
    close(f"{tag} min vol reported", j["minVol"]["vol"], vj, 1e-12)
    # maximum Sharpe
    wj = np.array(j["maxSharpe"]["w"]); wp = py_max_sharpe(mu, S, rf, lo, hi)
    sj, sp = sharpe(wj, mu, S, rf), sharpe(wp, mu, S, rf)
    check(f"{tag} max Sharpe no worse than SciPy", sj >= sp - 1e-9, f"page {sj} scipy {sp}")
    worst["sharpe"] = max(worst["sharpe"], abs(sj - sp))
    worst["w"] = max(worst["w"], float(np.abs(wj - wp).max()))
    # target volatility
    t = j["target"]
    wj = np.array(t["w"]); vj = np.sqrt(wj @ S @ wj)
    if t["note"] is None:
        wp = py_target(mu, S, c["targetVol"], lo, hi)
        close(f"{tag} target vol hit", vj, c["targetVol"], 1e-9)
        check(f"{tag} target return no worse than SciPy", wj @ mu >= wp @ mu - 1e-9, f"page {wj @ mu} scipy {wp @ mu}")
    elif t["note"] == "below":
        check(f"{tag} target below min vol", c["targetVol"] <= np.sqrt(py_min_vol(mu, S, lo, hi) @ S @ py_min_vol(mu, S, lo, hi)) + 1e-9)
    else:
        check(f"{tag} target above max return vol", c["targetVol"] >= vj - 1e-9)
    # maximum Sharpe within holding limits
    llo, lhi = np.full(n, c["floor"]), np.full(n, c["cap"])
    if j.get("limited"):
        wj = np.array(j["limited"]["w"]); wp = py_max_sharpe(mu, S, rf, llo, lhi)
        check(f"{tag} limits respected", wj.min() >= c["floor"] - 1e-12 and wj.max() <= c["cap"] + 1e-12)
        sj, sp = sharpe(wj, mu, S, rf), sharpe(wp, mu, S, rf)
        check(f"{tag} limited Sharpe no worse than SciPy", sj >= sp - 1e-9, f"page {sj} scipy {sp}")
        worst["sharpe"] = max(worst["sharpe"], abs(sj - sp))
    # frontier: every page point on SciPy's frontier (sample every 6th point to keep it quick)
    for p in j["frontier"][1:-1:6]:
        wp = py_min_vol_at(mu, S, p["ret"], lo, hi)
        gap = p["vol"] - np.sqrt(wp @ S @ wp)
        worst["front"] = max(worst["front"], abs(gap))
        check(f"{tag} frontier point efficient", gap <= 1e-8, f"gap {gap}")
    # D. KKT conditions, holding by holding, on the page solutions
    for name, key, b_lo, b_hi in [("min vol", "minVol", lo, hi), ("max Sharpe", "maxSharpe", lo, hi),
                                  ("limited", "limited", llo, lhi)]:
        if not j.get(key):
            continue
        w = np.array(j[key]["w"])
        if key == "minVol":
            g = 2 * S @ w            # gradient of variance
        else:                        # gradient of minus Sharpe
            v = w @ S @ w
            g = -((mu - rf) * np.sqrt(v) - (w @ mu - rf) * (S @ w) / np.sqrt(v)) / v
        free = (w > b_lo + 1e-9) & (w < b_hi - 1e-9)
        at_lo, at_hi = (w <= b_lo + 1e-9) & ~free, (w >= b_hi - 1e-9) & ~free
        if free.any():
            nu = -g[free].mean()
        else:  # every holding on a limit: any nu between the two bounds proves optimality
            nu_min = (-g[at_lo]).max() if at_lo.any() else -np.inf
            nu_max = (-g[at_hi]).min() if at_hi.any() else np.inf
            nu = nu_min if np.isfinite(nu_min) else nu_max
            if np.isfinite(nu_min) and np.isfinite(nu_max) and nu_min <= nu_max:
                nu = (nu_min + nu_max) / 2
        viol = np.where(free, np.abs(g + nu), 0.0)
        viol = np.maximum(viol, np.where(at_lo, -(g + nu), 0.0))
        viol = np.maximum(viol, np.where(at_hi, g + nu, 0.0))
        worst["kkt"] = max(worst["kkt"], float(viol.max()))
        check(f"{tag} KKT {name}", viol.max() < 1e-6, f"violation {viol.max()}")
    # E. closed form unconstrained minimum variance
    ones = np.ones(n)
    gmv = np.linalg.solve(S, ones); gmv /= gmv.sum()
    if np.abs(gmv).max() < 9.9:
        close(f"{tag} unconstrained min variance", float(np.abs(np.array(j["gmv"]) - gmv).max()), 0.0, 1e-9)
for f in fails[:15]:
    print("FAIL so far", f)
print(f"Optimiser: {len(cases)} cases. Largest weight gap to SciPy {worst['w']:.1e}, largest Sharpe gap "
      f"{worst['sharpe']:.1e}, largest frontier gap {worst['front']:.1e}, largest KKT violation {worst['kkt']:.1e}")
results["optimiser"] = {"cases": len(cases), **{k: float(v) for k, v in worst.items()}}

# ---------- C2. Fuzz: random universes, periods, caps and floors ----------
rng = np.random.default_rng(2026)
all_keys = [a["key"] for a in payload["assets"] if a["key"] != "cash"]
months = [str(p) for p in R_ALL.index]
fcases = []
for i in range(60):
    n = int(rng.integers(2, 11))
    keys = list(rng.choice(all_keys, n, replace=False))
    a = int(rng.integers(0, len(months) - 60)); b = int(rng.integers(a + 36, len(months)))
    cap = float(np.clip(rng.uniform(1 / n + 0.02, 1), 0, 1)); floor = float(rng.uniform(0, min(0.05, 0.9 / n)))
    fcases.append({"keys": keys, "from": months[a], "to": months[b], "shrink": float(rng.choice([0, 0.5])), "optimise": True,
                   "targetVol": float(rng.uniform(0.03, 0.2)), "cap": round(cap, 3), "floor": round(floor, 3)})
fworst = 0.0
for c, j in zip(fcases, run_js(fcases)):
    mu, S, rf = inputs(c["keys"], c["from"], c["to"], c["shrink"])
    n = len(c["keys"])
    for key, lo, hi in [("maxSharpe", np.zeros(n), np.ones(n)), ("limited", np.full(n, c["floor"]), np.full(n, c["cap"]))]:
        wj = np.array(j[key]["w"]); wp = py_max_sharpe(mu, S, rf, lo, hi)
        gap = sharpe(wp, mu, S, rf) - sharpe(wj, mu, S, rf)
        fworst = max(fworst, gap)
        check(f"fuzz {i} {key} {c['keys']} {c['from']}-{c['to']}", gap <= 1e-9 and wj.min() >= lo.min() - 1e-12 and wj.max() <= hi.max() + 1e-12, f"gap {gap}")
    wj = np.array(j["minVol"]["w"]); wp = py_min_vol(mu, S, np.zeros(n), np.ones(n))
    check(f"fuzz min vol {c['keys']}", wj @ S @ wj <= wp @ S @ wp + 1e-12)
print(f"Fuzz: {len(fcases)} random cases, largest shortfall of the page's Sharpe ratio against SciPy {max(fworst, 0):.1e}")
results["fuzz"] = {"cases": len(fcases), "worst_gap": float(max(fworst, 0))}

# ---------- Default case for the page and the write up ----------
mu, S, rf = inputs(DEFAULT["keys"], "1990-07", "2026-09")
d = run_js([dict(DEFAULT, optimise=True, targetVol=0.10, cap=0.25)])[0]
W = {"Your portfolio": np.array(CURRENT), "Lowest volatility": np.array(d["minVol"]["w"]),
     "Best risk adjusted": np.array(d["maxSharpe"]["w"]), "Target 10% volatility": np.array(d["target"]["w"]),
     "Best within 25% limits": np.array(d["limited"]["w"])}

# ---------- F to H. Risk, Monte Carlo, stress, trades ----------
wl = [list(map(float, w)) for w in W.values()]
seed = 20261220
jr = run_js([dict(DEFAULT, weights=wl, sims=5000, years=10, seed=seed)])[0]
R8 = R_ALL.loc["1990-07":"2026-09", DEFAULT["keys"]]
for (name, w), t in zip(W.items(), jr["tail"]):
    p = R8.values @ w
    for conf, key in [(0.95, "p95"), (0.99, "p99")]:
        q = np.percentile(p, 100 * (1 - conf))          # linear interpolation, as Excel PERCENTILE.INC
        close(f"{name} hist VaR {conf}", t[key]["hVaR"], -q, 1e-12)
        close(f"{name} hist CVaR {conf}", t[key]["hCVaR"], -p[p <= q].mean(), 1e-12)
        m_, s_ = p.mean(), p.std(ddof=1)
        close(f"{name} normal VaR {conf}", t[key]["pVaR"], -norm.ppf(1 - conf, m_, s_), 1e-12)
        close(f"{name} normal CVaR {conf}", t[key]["pCVaR"], -(m_ - s_ * norm.pdf(norm.ppf(conf)) / (1 - conf)), 1e-12)


def mulberry32(seed):
    a = seed & 0xFFFFFFFF

    def imul(x, y):
        return ((x & 0xFFFFFFFF) * (y & 0xFFFFFFFF)) & 0xFFFFFFFF

    def nxt():
        nonlocal a
        a = (a + 0x6D2B79F5) & 0xFFFFFFFF
        t = a
        t = imul(t ^ (t >> 15), t | 1)
        t ^= (t + imul(t ^ (t >> 7), t | 61)) & 0xFFFFFFFF
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296
    return nxt


rand, n_m, H = mulberry32(seed), len(R8), 120
idx = np.empty((5000, H), int)
for s in range(5000):
    row = []
    while len(row) < H:
        st = int(rand() * (n_m - 12 + 1))
        row += [st + b for b in range(12)]
    idx[s] = row[:H]
mc_py = {}
for (name, w), m in zip(W.items(), jr["mc"]):
    p = R8.values @ w
    wealth = np.cumprod(1 + p[idx], axis=1)[:, 11::12]
    wealth = np.hstack([np.ones((5000, 1)), wealth])
    bands = np.percentile(wealth, [5, 25, 50, 75, 95], axis=0).T
    close(f"{name} Monte Carlo bands", float(np.abs(bands - np.array(m["bands"])).max()), 0.0, 1e-9)
    y1 = wealth[:, 1] - 1
    q5 = np.percentile(y1, 5)
    close(f"{name} Monte Carlo 1y VaR 95", m["var95"], -q5, 1e-12)
    close(f"{name} Monte Carlo 1y CVaR 95", m["cvar95"], -y1[y1 <= q5].mean(), 1e-12)
    close(f"{name} Monte Carlo loss probability", m["lossProb"], float((wealth[:, -1] < 1).mean()), 1e-12)
    # sanity: median simulated growth near the historical compound rate (block bootstrap keeps the mean)
    hist = (1 + p).prod() ** (12 / len(p)) - 1
    sim = bands[-1][2] ** (1 / 10) - 1
    check(f"{name} Monte Carlo median near history", abs(sim - hist) < 0.01, f"sim {sim} hist {hist}")
    mc_py[name] = {"p5": bands[-1][0], "p50": bands[-1][2], "p95": bands[-1][4], "loss": float((wealth[:, -1] < 1).mean()),
                   "var95": -q5, "cvar95": -y1[y1 <= q5].mean(), "hist_cagr": hist, "sim_median_cagr": sim}

STRESS = {"dotcom": ("2000-09", "2002-09"), "gfc": ("2007-11", "2009-02"), "covid": ("2020-02", "2020-03"),
          "rates": ("2022-01", "2022-12"), "bonds94": ("1994-02", "1994-11")}
stress_py = {}
for s in jr["stress"]:
    a, b = STRESS[s["key"]]
    for (name, w), v in zip(W.items(), s["r"]):
        py = float((1 + R_ALL.loc[a:b, DEFAULT["keys"]].values @ w).prod() - 1)
        close(f"stress {s['key']} {name}", v, py, 1e-12)
        stress_py.setdefault(s["key"], {})[name] = py
tr = jr["trades"]
close("trades turnover", tr["turnover"], float(np.abs(W["Lowest volatility"] - W["Your portfolio"]).sum() / 2), 1e-12)
close("trades cost", tr["cost"], float(np.abs(W["Lowest volatility"] - W["Your portfolio"]).sum() * 100000 * 0.001), 1e-9)


# ---------- H. Walk forward backtest, rebuilt in pandas with SciPy weights ----------
def py_backtest(keys, start, end, lookback, cost_bps, cap, tv, shrink=0.0, current=None):
    r = R_ALL.loc[start:end, keys]
    rf = RF.loc[start:end]
    n = len(keys)
    first = next(t for t in range(lookback, len(r)) if r.index[t].month == 1)
    strategies = ["current", "equal", "minVol", "maxSharpe", "target", "limited"]
    held = {s: None for s in strategies}
    rets = {s: [] for s in strategies}
    gross = {s: [] for s in strategies}
    turn = {s: [] for s in strategies}
    promised = {s: [] for s in strategies}
    cost_now = {s: 0.0 for s in strategies}
    for t in range(first, len(r)):
        if r.index[t].month == 1:
            est = r.iloc[t - lookback:t]
            s_ = est.cov().values * 12
            rr = rf.iloc[t - lookback:t].mean() * 12
            m = shrink_mu(est.mean().values * 12, s_, rr, shrink)
            lo, hi = np.zeros(n), np.ones(n)
            tw = {"current": np.array(current) if current is not None else np.full(n, 1 / n),
                  "equal": np.full(n, 1 / n), "minVol": py_min_vol(m, s_, lo, hi),
                  "maxSharpe": py_max_sharpe(m, s_, rr, lo, hi)}
            mv = np.sqrt(tw["minVol"] @ s_ @ tw["minVol"])
            top = np.zeros(n); top[np.argmax(m)] = 1
            if tv <= mv:
                tw["target"] = tw["minVol"]
            elif tv >= np.sqrt(top @ s_ @ top):
                tw["target"] = top
            else:
                tw["target"] = py_target(m, s_, tv, lo, hi)
            tw["limited"] = py_max_sharpe(m, s_, rr, lo, np.full(n, cap))
            for s in strategies:
                if held[s] is not None:
                    turn[s].append(np.abs(tw[s] - held[s]).sum() / 2)
                    cost_now[s] = np.abs(tw[s] - held[s]).sum() * cost_bps / 1e4
                promised[s].append(sharpe(tw[s], m, s_, rr))
                held[s] = tw[s].copy()
        x = r.iloc[t].values
        for s in strategies:
            g = held[s] @ x
            gross[s].append(g)
            rets[s].append((1 - cost_now[s]) * (1 + g) - 1)
            cost_now[s] = 0.0
            held[s] = held[s] * (1 + x) / (1 + g)
    out = {}
    rfo = rf.iloc[first:].values
    for s in strategies:
        p = np.array(rets[s]); gp = np.array(gross[s])
        wealth = np.cumprod(1 + p)
        ex = p - rfo
        out[s] = {"cagr": wealth[-1] ** (12 / len(p)) - 1, "vol": p.std(ddof=1) * np.sqrt(12),
                  "sharpe": ex.mean() * 12 / (ex.std(ddof=1) * np.sqrt(12)),
                  "maxdd": float((wealth / np.maximum.accumulate(np.maximum(wealth, 1)) - 1).min()),
                  "turnover": float(np.mean(turn[s])) if turn[s] else 0.0,
                  "costDrag": (np.prod(1 + gp) ** (12 / len(gp)) - 1) - (wealth[-1] ** (12 / len(p)) - 1),
                  "promised": float(np.mean(promised[s])), "series": p, "index": r.index[first:]}
    return out


bt_cfg = {"lookback": 60, "costBps": 10, "targetVol": 0.10, "cap": 0.25}
jb = run_js([dict(DEFAULT, backtest=dict(bt_cfg, current=CURRENT),
                  strategies=["current", "equal", "minVol", "maxSharpe", "target", "limited"])])[0]["backtest"]
pb = py_backtest(DEFAULT["keys"], "1990-07", "2026-09", 60, 10, 0.25, 0.10, current=CURRENT)
for s in jb["out"]:
    p = pb[s["key"]]
    for k, tol in [("cagr", 2e-4), ("vol", 2e-4), ("sharpe", 2e-3), ("maxdd", 1e-3), ("turnover", 2e-3),
                   ("costDrag", 2e-5), ("promised", 2e-3)]:
        close(f"backtest {s['key']} {k}", s[k], p[k], tol)


# ---------- H2. Excel workbook, recalculated by LibreOffice ----------
def excel_checks():
    import shutil, tempfile
    from openpyxl import load_workbook
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        check("LibreOffice available to recalculate the Excel workbook", False)
        return
    tmp = Path(tempfile.mkdtemp())
    src = HERE / "docs" / "portfolio-optimizer-validation.xlsx"
    subprocess.run([soffice, "--headless", "--calc", "--convert-to", "xlsx", "--outdir", str(tmp), str(src)], check=True, capture_output=True)
    wb = load_workbook(tmp / src.name, data_only=True)
    I, P, O, C, B = (wb[n] for n in ["Inputs", "Portfolios", "Optimality", "Closed form", "Backtest"])
    for name, cell in [("inputs tie", I["C22"]), ("portfolio figures tie", P["C39"]), ("target hit", P["C41"]),
                       ("limits respected", P["C42"]), ("optimality conditions", O["G44"]), ("closed form", C["C14"])]:
        check(f"Excel {name}", cell.value is True, f"cell {cell.coordinate} = {cell.value}")
    xmu = np.array([I.cell(4, 3 + j).value for j in range(8)])
    close("Excel expected returns against pandas", float(np.abs(xmu - mu).max()), 0.0, 1e-12)
    xS = np.array([[I.cell(10 + i, 3 + j).value for j in range(8)] for i in range(8)])
    close("Excel covariance against pandas", float(np.abs(xS - S).max()), 0.0, 1e-14)
    for p, (name, w) in enumerate(W.items()):
        close(f"Excel Sharpe {name}", P.cell(17, 3 + p).value, sharpe(w, mu, S, rf), 1e-10)
        pr = R8.values @ w
        q = np.percentile(pr, 5)
        close(f"Excel VaR 95 {name}", P.cell(19, 3 + p).value, -q, 1e-12)
        close(f"Excel CVaR 95 {name}", P.cell(20, 3 + p).value, -pr[pr <= q].mean(), 1e-12)
    # backtest: Excel's yearly accounting against the pandas rebuild (which used SciPy weights)
    got = {}
    for r in range(1, B.max_row + 1):
        if B.cell(r, 1).value == "Return a year (CAGR)":
            got[len(got)] = B.cell(r, 14).value
    for k, key in enumerate(["current", "maxSharpe", "limited"]):
        close(f"Excel backtest CAGR {key} against pandas", got.get(k), pb[key]["cagr"], 2e-4)
    print(f"Excel: workbook recalculated by LibreOffice; all TRUE cells hold and figures tie to Python")


excel_checks()


# ---------- I. Robustness of the headline finding ----------
def summarise(o):
    return {k: {m: round(float(v[m]), 4) for m in ["cagr", "vol", "sharpe", "maxdd", "turnover", "costDrag", "promised"]}
            for k, v in o.items()}


robust = []
variants = [("Base: 60 month window, 10 bps, 25% cap", {}),
            ("36 month window", {"lookback": 36}), ("120 month window", {"lookback": 120}),
            ("No trading costs", {"costBps": 0}), ("50 bps trading costs", {"costBps": 50}),
            ("Cap 20%", {"cap": 0.20}), ("Cap 35%", {"cap": 0.35}),
            ("Returns shrunk halfway to a common Sharpe ratio", {"shrink": 0.5}),
            ("Start 2007", {"from": "2007-01"}), ("Stop 2009", {"to": "2009-12"})]
rcases = []
for label, v in variants:
    cfg = dict(bt_cfg, current=CURRENT)
    cfg.update({k: v[k] for k in v if k in ("lookback", "costBps", "cap")})
    c = dict(DEFAULT, backtest=cfg, strategies=["current", "equal", "minVol", "maxSharpe", "target", "limited"],
             shrink=v.get("shrink", 0))
    c["backtest"]["shrink"] = v.get("shrink", 0)
    c["from"] = v.get("from", c["from"]); c["to"] = v.get("to", c["to"])
    rcases.append(c)
for uname in ["ten", "regions", "styles", "sectors"]:
    keys = UNIVERSES[uname]
    rcases.append({"keys": keys, "from": "1990-07", "to": "2026-09", "strategies": ["current", "equal", "minVol", "maxSharpe", "target", "limited"],
                   "backtest": dict(bt_cfg, current=[1 / len(keys)] * len(keys))})
    variants.append((f"Universe: {uname}", {}))
rj = run_js(rcases)
print("\nRobustness: realised Sharpe ratio out of sample (promised in brackets)")
print(f"  {'variant':42s} {'equal':>7s} {'yours':>7s} {'min vol':>8s} {'max Sh':>13s} {'target':>13s} {'limits':>13s}")
for (label, _), j in zip(variants, rj):
    o = {s["key"]: s for s in j["backtest"]["out"]}
    robust.append({"variant": label, **{k: {"sharpe": o[k]["sharpe"], "promised": o[k]["promised"], "cagr": o[k]["cagr"],
                                            "maxdd": o[k]["maxdd"], "turnover": o[k]["turnover"]} for k in o}})
    print(f"  {label:42s} {o['equal']['sharpe']:7.2f} {o['current']['sharpe']:7.2f} {o['minVol']['sharpe']:8.2f} "
          f"{o['maxSharpe']['sharpe']:6.2f} ({o['maxSharpe']['promised']:4.2f}) {o['target']['sharpe']:6.2f} ({o['target']['promised']:4.2f}) "
          f"{o['limited']['sharpe']:6.2f} ({o['limited']['promised']:4.2f})")
lim_beats = sum(r["limited"]["sharpe"] > r["maxSharpe"]["sharpe"] for r in robust)
shrink_gap = [r["maxSharpe"]["promised"] - r["maxSharpe"]["sharpe"] for r in robust]
print(f"  Limits beat unconstrained max Sharpe in {lim_beats} of {len(robust)} variants; "
      f"max Sharpe's promise exceeded delivery in {sum(g > 0 for g in shrink_gap)} of {len(robust)}.")

print(f"\n{n_checks} checks, {len(fails)} failures")
for f in fails[:25]:
    print("FAIL", f)

# ---------- Summary for the write up ----------
print("\nDefault universe, July 1990 to September 2026 inputs")
for name, w in W.items():
    print(f"  {name:24s} return {w @ mu:6.2%}  vol {np.sqrt(w @ S @ w):6.2%}  Sharpe {sharpe(w, mu, S, rf):.2f}  "
          + " ".join(f"{k}:{x:.0%}" for k, x in zip(DEFAULT["keys"], w) if x > 0.005))
for name in W:
    t = jr["tail"][list(W).index(name)]
    print(f"  {name:24s} monthly VaR95 {t['p95']['hVaR']:.2%} CVaR95 {t['p95']['hCVaR']:.2%} normal CVaR95 "
          f"{t['p95']['pCVaR']:.2%} | 10y MC median x{mc_py[name]['p50']:.2f} p5 x{mc_py[name]['p5']:.2f} "
          f"loss {mc_py[name]['loss']:.1%} 1y VaR95 {mc_py[name]['var95']:.1%}")
print("Backtest (pandas and SciPy)", {k: (round(v['sharpe'], 2), round(v['promised'], 2), f"{v['cagr']:.2%}") for k, v in pb.items()})

if "--report" in sys.argv:
    results.update({
        "checks": n_checks, "failures": len(fails),
        "default": {name: {"w": dict(zip(DEFAULT["keys"], map(float, w))), "ret": float(w @ mu),
                           "vol": float(np.sqrt(w @ S @ w)), "sharpe": float(sharpe(w, mu, S, rf))} for name, w in W.items()},
        "rf": float(rf), "tail": dict(zip(W, jr["tail"])), "monte_carlo": mc_py, "stress": stress_py,
        "backtest_python": {k: {m: float(v[m]) for m in ["cagr", "vol", "sharpe", "maxdd", "turnover", "costDrag", "promised"]} for k, v in pb.items()},
        "backtest_page": {s["key"]: {m: s[m] for m in ["cagr", "vol", "sharpe", "maxdd", "turnover", "costDrag", "promised"]} for s in jb["out"]},
        "robustness": robust, "frontier": d["frontier"],
    })
    (HERE / "docs").mkdir(exist_ok=True)
    (HERE / "docs" / "validation-results.json").write_text(json.dumps(results, indent=1, default=float))
    sys.path.insert(0, str(HERE))
    import charts
    charts.make(dict(R=R_ALL, keys=DEFAULT["keys"], labels={a["key"]: a["label"] for a in payload["assets"]}, mu=mu, S=S, rf=rf,
                     d=d, W=W, pb=pb, jr=jr, jb=jb, robust=robust), HERE / "docs" / "img", HERE.parent.parent / "portfolio.html")
    print("Wrote docs/validation-results.json and docs/img/*.png")

raise SystemExit(1 if fails else 0)
