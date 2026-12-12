"""Independent checks for the HubSpot 2026 plan project (hubspot-plan.html).

    python3 fpa.py && python3 build_model.py && python3 checks.py

1. Recomputes every headline number straight from data/*.csv in plain Python, with no code
   shared with fpa.py (closed form sums instead of the quarter loop), and compares it with
   fpa.py's outputs, the recalculated Excel model and the page's JavaScript (engine.js in Node).
2. Tests the filings: revenue lines add up, the income statement residual is small, HubSpot's
   reported ARPC matches subscription revenue over average customers.
3. Tests the engine the way the build guide does: scenarios are ordered, P&L identities hold,
   variance signs are right for revenue and cost lines, the rolling forecast uses actuals.
4. Robustness of each finding (printed, used in the write up).
5. Writes the Python values into the Check figures tab, recalculates, confirms every row ties.

Needs LibreOffice (soffice) and Node. Ends with "All checks tie." or exits with an error.
"""
from pathlib import Path
import csv
import json
import shutil
import subprocess
import sys
import tempfile

from openpyxl import load_workbook

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
XLSX = HERE / "hubspot_plan_model.xlsx"
fails = []
n_checks = 0


def rows(name):
    with open(DATA / name) as fh:
        return list(csv.DictReader(fh))


def check(label, ours, theirs, tol=1e-6):
    global n_checks
    n_checks += 1
    ok = abs(ours - theirs) <= tol * max(1.0, abs(theirs))
    if not ok:
        fails.append(label)
        print(f"   FAIL {label}: {ours} vs {theirs}")
    return ok


def truth(label, cond):
    global n_checks
    n_checks += 1
    if not cond:
        fails.append(label)
        print(f"   FAIL {label}")


# ------------------------------------------------------------------ 1. independent recompute
print("1. Independent recompute from the CSVs")
act = {r["quarter"]: r for r in rows("quarterly_actuals.csv")}
num = lambda q, k: float(act[q][k])
FY25 = ["Q1 2025", "Q2 2025", "Q3 2025", "Q4 2025"]
YTD = ["Q1 2026", "Q2 2026", "Q3 2026"]
C0, A0 = num("Q4 2025", "customers_end"), num("Q4 2025", "arpc_reported_usd")
RD0, GA0 = num("Q4 2025", "research_development"), num("Q4 2025", "general_admin")
resid = lambda q: (num(q, "gross_profit") - num(q, "sales_marketing") - num(q, "research_development")
                   - num(q, "general_admin") - num(q, "operating_income"))
OTH = sum(resid(q) for q in FY25) / 4
SVC = sum(num(q, "services_revenue") for q in FY25) / sum(num(q, "subscription_revenue") for q in FY25)
rev25 = sum(num(q, "total_revenue") for q in FY25)
sm25 = sum(num(q, "sales_marketing") for q in FY25) / rev25
trend = (886069 / 1730969 - sm25) / 3
drv = {r["driver"]: r for r in rows("drivers.csv")}
SC = {s: {k: float(drv[k][s.lower()]) for k in drv} for s in ("Worst", "Base", "Best")}
check("Base adds = 2025 average", SC["Base"]["adds"], round((C0 - num("Q4 2024", "customers_end")) / 4), 0)
check("Base gross margin = 2025", SC["Base"]["gm"], round(sum(num(q, "gross_profit") for q in FY25) / rev25, 4), 0)
check("Base S&M = 2025 less one year of trend", SC["Base"]["sm_pct"], round(sm25 - trend, 4), 0)
check("Worst S&M = 2025", SC["Worst"]["sm_pct"], round(sm25, 4), 0)
check("Best S&M = 2025 less two years of trend", SC["Best"]["sm_pct"], round(sm25 - 2 * trend, 4), 0)


def fy(d, n=4):
    """Closed form: quarter q has average customers C0 + adds (q - 1/2)."""
    rev = sum((C0 + d["adds"] * (q - 0.5)) * A0 * (1 + d["arpc_g"]) ** q / 4 / 1000 for q in range(1, n + 1)) * (1 + SVC)
    cost = sum(RD0 * (1 + d["rd_g"]) ** q + GA0 * (1 + d["ga_g"]) ** q + OTH for q in range(1, n + 1))
    return {"revenue": rev, "oi": rev * (d["gm"] - d["sm_pct"]) - cost, "customers": C0 + n * d["adds"]}


PY = {s: fy(SC[s]) for s in SC}
PY_YTD = {s: fy(SC[s], 3) for s in SC}
out = rows("out_scenarios.csv")
for s in SC:
    fp = [r for r in out if r["scenario"] == s]
    check(f"fpa.py {s} FY revenue", PY[s]["revenue"], sum(float(r["total_revenue"]) for r in fp), 1e-7)
    check(f"fpa.py {s} FY operating income", PY[s]["oi"], sum(float(r["operating_income"]) for r in fp), 1e-6)

# Actual side, YTD
a_rev = sum(num(q, "total_revenue") for q in YTD)
a_oi = sum(num(q, "operating_income") for q in YTD)
a_sm = sum(num(q, "sales_marketing") for q in YTD)
a_gp = sum(num(q, "gross_profit") for q in YTD)
b = SC["Base"]
b_rev = PY_YTD["Base"]["revenue"]
b_sm = b_rev * b["sm_pct"]
b_gp = b_rev * b["gm"]
Q3c = num("Q3 2026", "customers_end")
b_q3c = C0 + 3 * b["adds"]
avgA3 = (num("Q2 2026", "customers_end") + Q3c) / 2
arpcA3 = num("Q3 2026", "subscription_revenue") * 4000 / avgA3
arpcB3 = A0 * (1 + b["arpc_g"]) ** 3
VAR = {r["period"] + "|" + r["line"]: r for r in rows("out_variance.csv")}
check("fpa.py YTD revenue variance", a_rev - b_rev, float(VAR["YTD (Q1 to Q3)|total_revenue"]["variance"]), 1e-5)
check("fpa.py YTD operating income variance", a_oi - PY_YTD["Base"]["oi"], float(VAR["YTD (Q1 to Q3)|operating_income"]["variance"]), 1e-5)
check("fpa.py YTD S&M variance", a_sm - b_sm, float(VAR["YTD (Q1 to Q3)|sales_marketing"]["variance"]), 1e-5)
check("fpa.py Q3 customers variance", Q3c - b_q3c, float(VAR["Q3 2026|customers_end"]["variance"]), 1e-9)
check("fpa.py Q3 ARPC variance %", arpcA3 / arpcB3 - 1, float(VAR["Q3 2026|arpc"]["variance_pct"]), 1e-3)

# Price and volume, Q3, at budget ARPC
avgB3 = C0 + 2.5 * b["adds"]
vol3 = (avgA3 - avgB3) * arpcB3 / 4000
price3 = avgA3 * (arpcA3 - arpcB3) / 4000
pv = {r["quarter"]: r for r in rows("out_price_volume.csv")}
check("fpa.py Q3 volume effect", vol3, float(pv["Q3 2026"]["volume"]), 1e-5)
check("fpa.py Q3 price effect", price3, float(pv["Q3 2026"]["price"]), 1e-5)
check("Price + volume = subscription variance (Q3)", vol3 + price3,
      num("Q3 2026", "subscription_revenue") - avgB3 * arpcB3 / 4000, 1e-9)

# Bridge adds up
br = rows("out_bridge.csv")
check("Operating income bridge adds up", sum(float(r["value"]) for r in br[:-1]), float(br[-1]["value"]), 1e-9)
cost_side = sum(float(r["value"]) for r in br if r["step"] in ("Lower gross margin", "Sales and marketing", "R&D", "G&A", "Restructuring"))
rev_side = sum(float(r["value"]) for r in br if r["step"] in ("Fewer customers", "Higher revenue per customer", "Services revenue"))
check("Bridge: revenue side + cost side = total miss", rev_side + cost_side, a_oi - PY_YTD["Base"]["oi"], 1e-6)  # CSV rounded to 4 dp

# Sensitivity, realistic range and +/- 10%
def swing(k, lo, hi):
    d1, d2 = dict(b), dict(b)
    d1[k], d2[k] = lo, hi
    return abs(fy(d2)["oi"] - fy(d1)["oi"])


SW_R = {k: swing(k, SC["Worst"][k], SC["Best"][k]) for k in b}
SW_P = {k: swing(k, b[k] * 0.9, b[k] * 1.1) for k in b}
for name, sw in (("out_tornado_range.csv", SW_R), ("out_tornado_10pct.csv", SW_P)):
    t = rows(name)
    for r in t:
        check(f"fpa.py {name} {r['driver']}", sw[r["driver"]], float(r["swing"]), 1e-6)
    truth(f"{name} sorted the same way", [r["driver"] for r in t] == sorted(sw, key=lambda k: -sw[k]))

# Rolling forecast
adds4 = Q3c - num("Q2 2026", "customers_end")
avg4 = Q3c + adds4 / 2
svc3 = num("Q3 2026", "services_revenue") / num("Q3 2026", "subscription_revenue")
rev4 = avg4 * arpcA3 / 4000 * (1 + svc3)
g = {(r["issued"], r["period"]): (float(r["revenue_low"]) + float(r["revenue_high"])) / 2 for r in rows("guidance.csv")}
q4mid = g[("2026-11-04", "Q4 2026")]
imp = q4mid / (1 + svc3) * 4000 / avg4
imp0 = q4mid / (1 + svc3) * 4000 / Q3c
beats = [num(q, "total_revenue") / g[(iss, q)] - 1 for iss, q in
         (("2026-02-11", "Q1 2026"), ("2026-05-07", "Q2 2026"), ("2026-08-05", "Q3 2026"))]

# ------------------------------------------------------------------ 2. filings
print("2. Filing identities")
for q in FY25 + YTD:
    check(f"Subscription + services = total revenue {q}", num(q, "subscription_revenue") + num(q, "services_revenue"), num(q, "total_revenue"), 0)
    truth(f"Restructuring residual {q} is between 0 and USD 1.2M", 0 <= resid(q) < 1200)
order = ["Q4 2024"] + FY25 + YTD
for i, q in enumerate(order[1:], start=1):
    avg = (num(order[i - 1], "customers_end") + num(q, "customers_end")) / 2
    implied = num(q, "subscription_revenue") * 4000 / avg
    check(f"Reported ARPC matches subscription revenue / average customers {q} (within 0.1%)", implied, num(q, "arpc_reported_usd"), 1e-3)
check("Q3 2026 reported growth 17% (947.6 / 809.5)", round((num("Q3 2026", "total_revenue") / num("Q3 2025", "total_revenue") - 1) * 100), 17, 0)
check("Q4 guide is 12% growth on Q4 2025", round((q4mid / num("Q4 2025", "total_revenue") - 1) * 100), 12, 0)
check("FY2025 quarters sum to the 10-K's 3,131,266 (within USD 1K of rounding)", rev25, 3131266, 1.5 / 3131266)

# ------------------------------------------------------------------ 3. engine tests (from the build guide)
print("3. Engine tests")
truth("Scenarios ordered on revenue", PY["Worst"]["revenue"] < PY["Base"]["revenue"] < PY["Best"]["revenue"])
truth("Scenarios ordered on operating income", PY["Worst"]["oi"] < PY["Base"]["oi"] < PY["Best"]["oi"])
for r in rows("out_scenarios.csv"):
    gp, sm, rd, ga, oth, oi = (float(r[k]) for k in ("gross_profit", "sales_marketing", "research_development", "general_admin", "other_opex", "operating_income"))
    check(f"P&L identity {r['scenario']} {r['quarter']}", gp - sm - rd - ga - oth, oi, 1e-3 / max(1.0, abs(oi)))  # CSV rounded to 4 dp
for r in rows("out_variance.csv"):
    cost = r["line"] in ("sales_marketing", "research_development", "general_admin", "other_opex")
    v = float(r["variance"])
    truth(f"Variance sign {r['period']} {r['line']}", (r["favourable"] == "True") == ((v <= 0) if cost else (v >= 0)))
truth("Rolling forecast uses Q3 actual customers as its start", avg4 > Q3c)

# ------------------------------------------------------------------ 1b. Node and Excel
print("1b. Page JavaScript in Node and the recalculated Excel model")
node = shutil.which("node")
if not node:
    sys.exit("node is needed to run the page's JavaScript")
script = (f"const m=require({json.dumps(str(HERE / 'engine.js'))});const o={{}};"
          "for(const k of ['Worst','Base','Best']){o[k]=m.summary(m.forecast(m.SCENARIOS[k]));}"
          "o.tr=m.tornado(m.SCENARIOS.Base,'range');o.tp=m.tornado(m.SCENARIOS.Base,'pct');console.log(JSON.stringify(o));")
js = json.loads(subprocess.run([node, "-e", script], check=True, capture_output=True, text=True).stdout)
for s in SC:
    check(f"Page {s} revenue", js[s]["revenue"], PY[s]["revenue"], 1e-9)
    check(f"Page {s} operating income", js[s]["operating_income"], PY[s]["oi"], 1e-9)
for key, sw in (("tr", SW_R), ("tp", SW_P)):
    for r in js[key]:
        check(f"Page tornado {key} {r['driver']}", r["swing"], sw[r["driver"]], 1e-9)


def recalc():
    tmp = Path(tempfile.mkdtemp())
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    subprocess.run([soffice, "--headless", "--calc", "--convert-to", "xlsx", "--outdir", str(tmp), str(XLSX)],
                   check=True, capture_output=True)
    return load_workbook(tmp / XLSX.name, data_only=True)


PYVALS = {
    "Worst FY revenue": PY["Worst"]["revenue"], "Base FY revenue": PY["Base"]["revenue"], "Best FY revenue": PY["Best"]["revenue"],
    "Worst FY operating income": PY["Worst"]["oi"], "Base FY operating income": PY["Base"]["oi"], "Best FY operating income": PY["Best"]["oi"],
    "Budget FY revenue (Forecast tab)": PY["Base"]["revenue"], "Budget FY operating income (Forecast tab)": PY["Base"]["oi"],
    "Budget customers at year end": PY["Base"]["customers"],
    "YTD budget revenue": b_rev, "YTD actual revenue": a_rev, "YTD revenue variance %": a_rev / b_rev - 1,
    "YTD budget operating income": PY_YTD["Base"]["oi"], "YTD actual operating income": a_oi,
    "YTD sales and marketing variance": a_sm - b_sm, "YTD gross profit variance": a_gp - b_gp,
    "Q3 customers variance": Q3c - b_q3c, "Q3 ARPC variance %": arpcA3 / arpcB3 - 1,
    "Swing, S&M % (realistic range)": SW_R["sm_pct"], "Swing, net new customers (realistic range)": SW_R["adds"],
    "Swing, gross margin (+/- 10%)": SW_P["gm"],
    "Q4 reforecast revenue": rev4, "FY 2026 rolling revenue": a_rev + rev4, "ARPC implied by Q4 guidance": imp,
}
wb = recalc()
ws = wb["Check figures"]
model = {ws.cell(r, 1).value: ws.cell(r, 2).value for r in range(5, ws.max_row + 1)}
for k, v in PYVALS.items():
    check(f"Excel: {k}", model[k], v, 1e-6)

# ------------------------------------------------------------------ 4. robustness
print("\n4. Robustness (printed, used in the write up)")
print(f"   Budget YTD revenue {b_rev / 1000:,.1f}M vs actual {a_rev / 1000:,.1f}M ({a_rev / b_rev - 1:+.2%})")
for label, d in (("Base with Q4 2025 adds (9,826)", dict(b, adds=num("Q4 2025", "customers_end") - num("Q3 2025", "customers_end"))),
                 ("Base with flat ARPC", dict(b, arpc_g=0.0)), ("Base with 1% ARPC growth", dict(b, arpc_g=0.01)),
                 ("Worst", SC["Worst"]), ("Best", SC["Best"])):
    r3 = fy(d, 3)["revenue"]
    print(f"   {label}: YTD revenue {r3 / 1000:,.1f}M, actual vs it {a_rev / r3 - 1:+.2%}")
opening = sum(C0 * A0 * (1 + b["arpc_g"]) ** q / 4000 for q in range(1, 5)) / (PY["Base"]["revenue"] / (1 + SVC))
print(f"   Share of FY2026 base subscription revenue from customers on the books on 1 Jan: {opening:.1%}")
worst_q3c = C0 + 3 * SC["Worst"]["adds"]
best_arpc3 = A0 * 1.01 ** 3
print(f"   Q3 customers {Q3c:,.0f} vs worst path {worst_q3c:,.0f} ({Q3c - worst_q3c:+,.0f}); Q3 ARPC {arpcA3:,.0f} vs best path {best_arpc3:,.0f}")
print(f"   Net adds by quarter: {[int(num(YTD[i], 'customers_end') - (C0 if i == 0 else num(YTD[i - 1], 'customers_end'))) for i in range(3)]}")
a_sm_pct = a_sm / a_rev
print(f"   S&M % of revenue YTD {a_sm_pct:.2%} vs 2025 {sm25:.2%} (fall {sm25 - a_sm_pct:.2%} vs trend {trend:.2%} a year)")
print(f"   If the budget had kept S&M at the 2025 ratio, YTD S&M variance would be {(a_sm - b_rev * SC['Worst']['sm_pct']) / 1000:+,.1f}M")
alt = dict(b, sm_pct=SC["Worst"]["sm_pct"])
print(f"   With S&M flat at the 2025 ratio in the budget: YTD budget OI {fy(alt, 3)['oi'] / 1000:,.1f}M, miss {(a_oi - fy(alt, 3)['oi']) / 1000:+,.1f}M")
print(f"   Gross margin YTD {a_gp / a_rev:.2%} vs 2025 {SC['Base']['gm']:.2%} vs Q4 2025 {num('Q4 2025', 'gross_profit') / num('Q4 2025', 'total_revenue'):.2%}")
print(f"   Bridge: revenue side {rev_side / 1000:+,.1f}M, cost and margin side {cost_side / 1000:+,.1f}M, cost share {cost_side / (rev_side + cost_side):.1%}")
print(f"   Sensitivity ranking, realistic: {sorted(SW_R, key=lambda k: -SW_R[k])}  ({SW_R['sm_pct'] / SW_R['adds']:.1f}x S&M over adds)")
print(f"   Sensitivity ranking, +/-10%:   {sorted(SW_P, key=lambda k: -SW_P[k])}")
print(f"   S&M swing in revenue-equivalent: {SW_R['sm_pct'] / 1000:,.1f}M; adds swing {SW_R['adds'] / 1000:,.1f}M")
print(f"   Q4 reforecast {rev4 / 1000:,.1f}M vs guidance midpoint {q4mid / 1000:,.1f}M ({rev4 / q4mid - 1:+.2%}); FY {(a_rev + rev4) / 1000:,.1f}M")
print(f"   ARPC the Q4 guide implies: {imp:,.0f} at Q3 pace ({imp / arpcA3 - 1:+.2%}), {imp0:,.0f} with no adds ({imp0 / arpcA3 - 1:+.2%}); Q3 {arpcA3:,.0f}")
print(f"   Beats of the quarterly guidance midpoint: {[f'{x:.2%}' for x in beats]} -> Q4 {q4mid * (1 + min(beats)) / 1000:,.1f}M to {q4mid * (1 + max(beats)) / 1000:,.1f}M")
seq = [num(q, "arpc_reported_usd") for q in FY25 + YTD]
print(f"   Reported ARPC by quarter: {seq} (every quarter up: {all(b2 > a2 for a2, b2 in zip(seq, seq[1:]))})")
print("   Sample note: three quarters of actuals. The variance pattern is a read on 2026 so far, not a trend.")

# ------------------------------------------------------------------ 5. write Python values and confirm
print("\n5. Check figures tab")
wbw = load_workbook(XLSX)
wsw = wbw["Check figures"]
for r in range(5, wsw.max_row + 1):
    k = wsw.cell(r, 1).value
    if k in PYVALS:
        wsw.cell(r, 3, float(PYVALS[k]))
wbw.save(XLSX)
ws = recalc()["Check figures"]
status = [ws.cell(r, 4).value for r in range(5, ws.max_row + 1)]
truth("Every Check figures row says Ties", all(s == "Ties" for s in status))
print(f"   {status.count('Ties')} of {len(status)} rows tie")

print(f"\n{n_checks} checks.")
if fails:
    sys.exit(f"{len(fails)} checks failed")
print("All checks tie.")
