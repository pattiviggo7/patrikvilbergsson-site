"""HubSpot 2026 plan: a driver based FP&A engine on public SEC data.

Budget: a four quarter (12 month) driver forecast for fiscal 2026, set with only what was
public on 11 February 2026 (the fiscal 2025 results). Three scenarios, two sensitivity
views, a variance engine against the actual Q1 to Q3 2026 results with price, volume and
currency effects, and a rolling forecast for Q4. All amounts in USD thousands.

Run: python3 fpa.py   (writes data/out_*.csv and prints the headline numbers)
The same engine is written in JavaScript in engine.js for the page; checks.py runs both
and an independent calculation and compares them.
"""
import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
QUARTERS = ["Q1 2026", "Q2 2026", "Q3 2026", "Q4 2026"]


def load_actuals():
    rows = {}
    with open(os.path.join(DATA, "quarterly_actuals.csv")) as f:
        for r in csv.DictReader(f):
            rows[r["quarter"]] = {k: (float(v) if v not in ("",) and k not in ("quarter", "period_end", "source") else v)
                                  for k, v in r.items()}
    for q, r in rows.items():
        if r["total_revenue"] != "":
            # Other operating expense (restructuring) is the residual of the income statement.
            r["other_opex"] = r["gross_profit"] - r["sales_marketing"] - r["research_development"] - r["general_admin"] - r["operating_income"]
    return rows


A = load_actuals()
ORDER = ["Q4 2024", "Q1 2025", "Q2 2025", "Q3 2025", "Q4 2025", "Q1 2026", "Q2 2026", "Q3 2026"]
FY25 = ORDER[1:5]


def fy25(key):
    return sum(A[q][key] for q in FY25)


# ---- Starting point: facts known on 11 February 2026 -------------------------------------
START = {
    "customers": A["Q4 2025"]["customers_end"],        # 288,706
    "arpc": A["Q4 2025"]["arpc_reported_usd"],         # 11,683, annualised, Q4 2025
    "rd": A["Q4 2025"]["research_development"],        # Q4 2025 quarterly run rate
    "ga": A["Q4 2025"]["general_admin"],
    "other_opex": fy25("other_opex") / 4,              # restructuring, 2025 quarterly average
    "services_pct": fy25("services_revenue") / fy25("subscription_revenue"),
}

# Reference points used to set the scenarios (all from fiscal 2025 or earlier filings).
REF = {
    "adds_2025_avg": (A["Q4 2025"]["customers_end"] - A["Q4 2024"]["customers_end"]) / 4,
    "gm_2025": fy25("gross_profit") / fy25("total_revenue"),
    "sm_2025": fy25("sales_marketing") / fy25("total_revenue"),
    # Sales and marketing was 51.19% of revenue in 2022 (886,069 / 1,730,969, FY2022 10-K).
    "sm_2022": 886069 / 1730969,
}
REF["sm_trend"] = (REF["sm_2022"] - REF["sm_2025"]) / 3   # points a year, 2022 to 2025

DRIVERS = ["adds", "arpc_g", "gm", "sm_pct", "rd_g", "ga_g"]
LABELS = {
    "adds": "Net new customers a quarter",
    "arpc_g": "Revenue per customer growth a quarter",
    "gm": "Gross margin",
    "sm_pct": "Sales and marketing, % of revenue",
    "rd_g": "R&D spend growth a quarter",
    "ga_g": "G&A spend growth a quarter",
}
SCENARIOS = {
    "Worst": {"adds": 7500, "arpc_g": 0.0, "gm": 0.830,
              "sm_pct": round(REF["sm_2025"], 4), "rd_g": 0.04, "ga_g": 0.03},
    "Base": {"adds": round(REF["adds_2025_avg"]), "arpc_g": 0.005, "gm": round(REF["gm_2025"], 4),
             "sm_pct": round(REF["sm_2025"] - REF["sm_trend"], 4), "rd_g": 0.02, "ga_g": 0.01},
    "Best": {"adds": 11500, "arpc_g": 0.010, "gm": 0.845,
             "sm_pct": round(REF["sm_2025"] - 2 * REF["sm_trend"], 4), "rd_g": 0.0, "ga_g": 0.0},
}
LINES = ["customers_end", "arpc", "subscription_revenue", "services_revenue", "total_revenue",
         "gross_profit", "sales_marketing", "research_development", "general_admin", "other_opex",
         "operating_income"]
COST_LINES = {"sales_marketing", "research_development", "general_admin", "other_opex"}


def forecast(d, start=None, quarters=QUARTERS):
    """Driver forecast. Returns one dict per quarter."""
    s = dict(START if start is None else start)
    out, cust = [], s["customers"]
    for i, q in enumerate(quarters, start=1):
        end = cust + d["adds"]
        avg = (cust + end) / 2
        arpc = s["arpc"] * (1 + d["arpc_g"]) ** i
        sub = avg * arpc / 4 / 1000          # ARPC is in dollars, revenue in USD thousands
        svc = sub * s["services_pct"]
        rev = sub + svc
        gp = rev * d["gm"]
        sm = rev * d["sm_pct"]
        rd = s["rd"] * (1 + d["rd_g"]) ** i
        ga = s["ga"] * (1 + d["ga_g"]) ** i
        oth = s["other_opex"]
        out.append({"quarter": q, "customers_end": end, "avg_customers": avg, "arpc": arpc,
                    "subscription_revenue": sub, "services_revenue": svc, "total_revenue": rev,
                    "gross_profit": gp, "sales_marketing": sm, "research_development": rd,
                    "general_admin": ga, "other_opex": oth, "operating_income": gp - sm - rd - ga - oth})
        cust = end
    return out


def total(fc, key, n=None):
    rows = fc if n is None else fc[:n]
    if key in ("customers_end",):
        return rows[-1][key]
    return sum(r[key] for r in rows)


def summary(fc):
    rev = total(fc, "total_revenue")
    oi = total(fc, "operating_income")
    return {"revenue": rev, "gross_profit": total(fc, "gross_profit"), "operating_income": oi,
            "operating_margin": oi / rev, "customers_end": total(fc, "customers_end"),
            "growth": rev / fy25("total_revenue") - 1}


def run_scenarios():
    return {k: forecast(v) for k, v in SCENARIOS.items()}


def bump(d, key, factor):
    x = dict(d)
    x[key] = d[key] * factor
    return x


def tornado_pct(base=None, pct=0.10):
    """Each driver moved +/- 10% of its own value, alone. Change in FY operating income."""
    base = base or SCENARIOS["Base"]
    b = total(forecast(base), "operating_income")
    rows = []
    for k in DRIVERS:
        lo = total(forecast(bump(base, k, 1 - pct)), "operating_income") - b
        hi = total(forecast(bump(base, k, 1 + pct)), "operating_income") - b
        rows.append({"driver": k, "label": LABELS[k], "low": lo, "high": hi, "swing": abs(hi - lo)})
    return sorted(rows, key=lambda r: -r["swing"])


def tornado_range():
    """Each driver moved alone to its worst and best scenario value."""
    base = SCENARIOS["Base"]
    b = total(forecast(base), "operating_income")
    rows = []
    for k in DRIVERS:
        w = dict(base); w[k] = SCENARIOS["Worst"][k]
        h = dict(base); h[k] = SCENARIOS["Best"][k]
        lo = total(forecast(w), "operating_income") - b
        hi = total(forecast(h), "operating_income") - b
        rows.append({"driver": k, "label": LABELS[k], "low": lo, "high": hi, "swing": abs(hi - lo)})
    return sorted(rows, key=lambda r: -r["swing"])


# ---- Actuals as model rows -----------------------------------------------------------------
def actual_rows(quarters):
    out = []
    for q in quarters:
        i = ORDER.index(q)
        prev = A[ORDER[i - 1]]["customers_end"]
        r = A[q]
        avg = (prev + r["customers_end"]) / 2
        out.append({"quarter": q, "customers_end": r["customers_end"], "avg_customers": avg,
                    "arpc": r["subscription_revenue"] * 4 * 1000 / avg,      # implied, ties to revenue
                    "arpc_reported": r["arpc_reported_usd"],
                    "subscription_revenue": r["subscription_revenue"], "services_revenue": r["services_revenue"],
                    "total_revenue": r["total_revenue"], "gross_profit": r["gross_profit"],
                    "sales_marketing": r["sales_marketing"], "research_development": r["research_development"],
                    "general_admin": r["general_admin"], "other_opex": r["other_opex"],
                    "operating_income": r["operating_income"]})
    return out


ACT = actual_rows(QUARTERS[:3])


def variance(budget, actual, threshold=0.05):
    """Actual minus budget per line, Q1 to Q3 and year to date, with favourable logic."""
    rows = []
    periods = [(a["quarter"], [b], [a]) for b, a in zip(budget, actual)]
    periods.append(("YTD (Q1 to Q3)", budget[:len(actual)], actual))
    for name, bs, as_ in periods:
        for line in LINES:
            if line == "customers_end":
                bv, av = bs[-1][line], as_[-1][line]
            elif line == "arpc":
                # YTD revenue per customer: subscription revenue over average customers, annualised.
                bv = sum(x["subscription_revenue"] for x in bs) * 4 * 1000 / sum(x["avg_customers"] for x in bs)
                av = sum(x["subscription_revenue"] for x in as_) * 4 * 1000 / sum(x["avg_customers"] for x in as_)
            else:
                bv, av = sum(x[line] for x in bs), sum(x[line] for x in as_)
            v = av - bv
            pct = v / abs(bv) if bv else 0.0
            fav = (v <= 0) if line in COST_LINES else (v >= 0)
            rows.append({"period": name, "line": line, "budget": bv, "actual": av, "variance": v,
                         "variance_pct": pct, "favourable": fav,
                         "flag": (not fav) and abs(pct) > threshold})
    return rows


def price_volume(budget, actual):
    """Split the subscription revenue variance into volume (customers) and price (ARPC)."""
    out = []
    for b, a in zip(budget, actual):
        vol = (a["avg_customers"] - b["avg_customers"]) * b["arpc"] / 4 / 1000
        price = a["avg_customers"] * (a["arpc"] - b["arpc"]) / 4 / 1000
        out.append({"quarter": a["quarter"], "budget": b["subscription_revenue"],
                    "actual": a["subscription_revenue"], "volume": vol, "price": price,
                    "total": a["subscription_revenue"] - b["subscription_revenue"]})
    return out


def oi_bridge(budget, actual):
    """Operating income, budget to actual, year to date. The steps add up exactly:
    revenue variance at budget gross margin (split into customers, price and services),
    then the gross margin rate, then each cost line."""
    pv = price_volume(budget, actual)
    n = len(actual)
    gm_b = sum(b["gross_profit"] for b in budget[:n]) / sum(b["total_revenue"] for b in budget[:n])
    rev_a = sum(a["total_revenue"] for a in actual)
    gm_a = sum(a["gross_profit"] for a in actual) / rev_a
    svc = sum(a["services_revenue"] for a in actual) - sum(b["services_revenue"] for b in budget[:n])
    steps = [
        ("Budget", sum(b["operating_income"] for b in budget[:n])),
        ("Fewer customers", sum(r["volume"] for r in pv) * gm_b),
        ("Higher revenue per customer", sum(r["price"] for r in pv) * gm_b),
        ("Services revenue", svc * gm_b),
        ("Lower gross margin", rev_a * (gm_a - gm_b)),
    ]
    for line, label in (("sales_marketing", "Sales and marketing"), ("research_development", "R&D"),
                        ("general_admin", "G&A"), ("other_opex", "Restructuring")):
        steps.append((label, -(sum(a[line] for a in actual) - sum(b[line] for b in budget[:n]))))
    steps.append(("Actual", sum(a["operating_income"] for a in actual)))
    return steps


def opening_book_share(d=None):
    """Share of fiscal 2026 subscription revenue that comes from the customers on the books on
    1 January 2026 (assuming they all stay, as the net adds driver does)."""
    fc = forecast(d or SCENARIOS["Base"])
    opening = sum(START["customers"] * r["arpc"] / 4 / 1000 for r in fc)
    return opening / total(fc, "subscription_revenue")


def implied_q4_arpc(adds):
    """Revenue per customer that the Q4 2026 guidance midpoint implies, for a given number of
    net new customers in Q4, holding the Q3 services share."""
    g = [x for x in guidance() if x["period"] == "Q4 2026"][0]
    avg = A["Q3 2026"]["customers_end"] + adds / 2
    return g["mid"] / (1 + START_Q3_SVC()) * 4 * 1000 / avg


def rolling_q4():
    """Q4 2026 reforecast: Q3 2026 actual drivers carried forward one quarter."""
    q3, q2 = A["Q3 2026"], A["Q2 2026"]
    a3 = ACT[2]
    d = {"adds": q3["customers_end"] - q2["customers_end"], "arpc_g": 0.0,
         "gm": q3["gross_profit"] / q3["total_revenue"],
         "sm_pct": q3["sales_marketing"] / q3["total_revenue"], "rd_g": 0.0, "ga_g": 0.0}
    start = {"customers": q3["customers_end"], "arpc": a3["arpc"], "rd": q3["research_development"],
             "ga": q3["general_admin"], "other_opex": q3["other_opex"],
             "services_pct": q3["services_revenue"] / q3["subscription_revenue"]}
    return d, forecast(d, start=start, quarters=["Q4 2026"])[0]


def guidance():
    with open(os.path.join(DATA, "guidance.csv")) as f:
        return [dict(r, mid=(float(r["revenue_low"]) + float(r["revenue_high"])) / 2) for r in csv.DictReader(f)]


def guidance_beats():
    out = []
    for g in guidance():
        if g["period"] in QUARTERS[:3]:
            act = A[g["period"]]["total_revenue"]
            out.append({"quarter": g["period"], "guide_mid": g["mid"], "actual": act, "beat_pct": act / g["mid"] - 1})
    return out


def results():
    sc = run_scenarios()
    budget = sc["Base"]
    d4, q4 = rolling_q4()
    ytd_rev = sum(a["total_revenue"] for a in ACT)
    ytd_oi = sum(a["operating_income"] for a in ACT)
    g = guidance()
    q4_guide = [x for x in g if x["period"] == "Q4 2026"][0]
    fy_guides = [x for x in g if x["period"] == "FY 2026"]
    beats = guidance_beats()
    implied_arpc_q4 = implied_q4_arpc(d4["adds"])
    return {
        "scenarios": {k: summary(v) for k, v in sc.items()},
        "scenario_ytd_revenue": {k: total(v, "total_revenue", 3) for k, v in sc.items()},
        "budget": budget, "actual": ACT,
        "variance": variance(budget, ACT), "price_volume": price_volume(budget, ACT),
        "bridge": oi_bridge(budget, ACT), "opening_share": opening_book_share(),
        "tornado_pct": tornado_pct(), "tornado_range": tornado_range(),
        "rolling_drivers": d4, "rolling_q4": q4,
        "rolling_fy_revenue": ytd_rev + q4["total_revenue"], "rolling_fy_oi": ytd_oi + q4["operating_income"],
        "q4_guide": q4_guide, "fy_guides": fy_guides, "beats": beats,
        "implied_arpc_q4": implied_arpc_q4,
        "ytd_actual_revenue": ytd_rev, "ytd_actual_oi": ytd_oi,
    }


def START_Q3_SVC():
    return A["Q3 2026"]["services_revenue"] / A["Q3 2026"]["subscription_revenue"]


def write_outputs(R):
    def dump(name, rows):
        with open(os.path.join(DATA, name), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            for r in rows:
                w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})
    rows = []
    for name, fc in run_scenarios().items():
        for r in fc:
            rows.append(dict({"scenario": name}, **r))
    dump("out_scenarios.csv", rows)
    dump("out_variance.csv", R["variance"])
    dump("out_price_volume.csv", R["price_volume"])
    dump("out_tornado_10pct.csv", R["tornado_pct"])
    dump("out_tornado_range.csv", R["tornado_range"])
    dump("out_bridge.csv", [{"step": k, "value": v} for k, v in R["bridge"]])
    with open(os.path.join(DATA, "drivers.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["driver", "label", "worst", "base", "best"])
        for k in DRIVERS:
            w.writerow([k, LABELS[k]] + [SCENARIOS[s][k] for s in ("Worst", "Base", "Best")])


def m(x):
    return f"{x / 1000:,.1f}"


if __name__ == "__main__":
    R = results()
    write_outputs(R)
    print("START", {k: round(v, 4) for k, v in START.items()})
    print("REF", {k: round(v, 5) for k, v in REF.items()})
    print("SCENARIOS", SCENARIOS)
    for k, s in R["scenarios"].items():
        print(f"{k:5} FY26 revenue {m(s['revenue'])}M growth {s['growth']:.2%}  OI {m(s['operating_income'])}M margin {s['operating_margin']:.2%}  customers {s['customers_end']:,.0f}  YTD rev {m(R['scenario_ytd_revenue'][k])}")
    print("YTD actual revenue", m(R["ytd_actual_revenue"]), "OI", m(R["ytd_actual_oi"]))
    print("\nBudget vs actual")
    for r in R["variance"]:
        if r["line"] == "arpc" or r["line"] == "customers_end":
            print(f"{r['period']:15} {r['line']:22} B {r['budget']:>12,.0f} A {r['actual']:>12,.0f} V {r['variance']:>10,.0f} {r['variance_pct']:+.2%} {'fav' if r['favourable'] else 'UNFAV'}{' FLAG' if r['flag'] else ''}")
        else:
            print(f"{r['period']:15} {r['line']:22} B {m(r['budget']):>10} A {m(r['actual']):>10} V {m(r['variance']):>8} {r['variance_pct']:+.2%} {'fav' if r['favourable'] else 'UNFAV'}{' FLAG' if r['flag'] else ''}")
    print("\nPrice volume")
    for r in R["price_volume"]:
        print(r["quarter"], "vol", m(r["volume"]), "price", m(r["price"]), "total", m(r["total"]))
    print("Bridge", [(k, m(v)) for k, v in R["bridge"]], "sum check", m(sum(v for k, v in R["bridge"][:-1]) - R["bridge"][-1][1]))
    print("Opening book share", f"{R['opening_share']:.2%}")
    print("Implied Q4 ARPC at adds 5258/4000/0", [round(implied_q4_arpc(a)) for a in (5258, 4000, 0)])
    print("\nTornado 10%")
    for r in R["tornado_pct"]:
        print(f"  {r['label']:42} {m(r['low']):>8} {m(r['high']):>8} swing {m(r['swing'])}")
    print("Tornado range")
    for r in R["tornado_range"]:
        print(f"  {r['label']:42} {m(r['low']):>8} {m(r['high']):>8} swing {m(r['swing'])}")
    q4 = R["rolling_q4"]
    print("\nRolling Q4 drivers", {k: round(v, 4) for k, v in R["rolling_drivers"].items()})
    print("Rolling Q4 revenue", m(q4["total_revenue"]), "OI", m(q4["operating_income"]), "customers", round(q4["customers_end"]))
    print("Rolling FY revenue", m(R["rolling_fy_revenue"]), "OI", m(R["rolling_fy_oi"]))
    print("Q4 guide", R["q4_guide"]["revenue_low"], R["q4_guide"]["revenue_high"], "implied ARPC", round(R["implied_arpc_q4"]), "vs Q3 implied", round(ACT[2]["arpc"]))
    print("Beats", [(b["quarter"], f"{b['beat_pct']:.2%}") for b in R["beats"]])
    print("FY guides", [(g["issued"], g["revenue_low"], g["revenue_high"]) for g in R["fy_guides"]])
    print("Actual adds", [ACT[i]["customers_end"] - (START["customers"] if i == 0 else ACT[i-1]["customers_end"]) for i in range(3)])
    print("Actual implied ARPC", [round(a["arpc"]) for a in ACT], "reported", [a["arpc_reported"] for a in ACT])
    print("Actual ratios", [(a["quarter"], round(a["gross_profit"]/a["total_revenue"], 4), round(a["sales_marketing"]/a["total_revenue"], 4)) for a in ACT])
