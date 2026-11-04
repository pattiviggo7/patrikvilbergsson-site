"""Independent checks for the break even and leverage calculator (break-even.html).

    python3 checks.py

Recomputes every example with a full income statement at two volumes (no shared code with the
page), compares with the page's own JavaScript run in Node, and checks the textbook identities:
DOL = 1 / margin of safety when there is no interest, DTL = DOL x DFL, and that the leverage
ratios predict the change in profit exactly in this linear model.
Ends with "All checks tie." or exits with an error.
"""
from pathlib import Path
import json
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
fails = []


def check(label, ours, theirs, tol=1e-6):
    ok = abs(ours - theirs) <= tol * max(1.0, abs(theirs))
    if not ok:
        fails.append(label)
    print(f"{'OK  ' if ok else 'FAIL'} {label:<52} python={ours:>16,.4f} page={theirs:>16,.4f}")


def statement(price, var, fixed, units, interest):
    sales = price * units
    variable = var * units
    ebit = sales - variable - fixed
    return {"sales": sales, "cm": sales - variable, "ebit": ebit, "ebt": ebit - interest}


node = shutil.which("node")
if not node:
    sys.exit("node is needed to run the page's JavaScript")
script = ("global.window=global;global.document={getElementById:()=>null,querySelectorAll:()=>[]};"
          f"require({json.dumps(str(HERE / 'calculator.js'))});const o={{}};"
          "for(const [k,s] of Object.entries(BreakEven.SCENARIOS)){o[k]={s:s,r:BreakEven.compute(s)}};"
          "console.log(JSON.stringify(o));")
page = json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, check=True).stdout)

for name, d in page.items():
    s, r = d["s"], d["r"]
    print(f"\n== {name}")
    now = statement(s["p"], s["v"], s["f"], s["q"], s["i"])
    # Break even by search on the income statement, not by formula.
    lo, hi = 0.0, 1e12
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if statement(s["p"], s["v"], s["f"], mid, 0)["ebit"] < 0 else (lo, mid)
    check("Break even units", hi, r["beUnits"])
    check("Break even sales ($)", hi * s["p"], r["beSales"])
    check("Margin of safety", (now["sales"] - hi * s["p"]) / now["sales"], r["mos"])
    check("Operating income ($)", now["ebit"], r["ebit"])
    check("Profit before tax ($)", now["ebt"], r["ebt"])
    # Leverage from a small change in volume (arc elasticity), which equals the point value here.
    up = statement(s["p"], s["v"], s["f"], s["q"] * 1.01, s["i"])
    dol = (up["ebit"] / now["ebit"] - 1) / 0.01
    dtl = (up["ebt"] / now["ebt"] - 1) / 0.01
    check("Degree of operating leverage", dol, r["dol"])
    check("Degree of total leverage", dtl, r["dtl"])
    check("Degree of financial leverage = DTL / DOL", dtl / dol, r["dfl"])
    later = statement(s["p"], s["v"], s["f"], s["q"] * (1 + s["c"] / 100), s["i"])
    check(f"EBIT change for a {s['c']}% sales change (%)", (later["ebit"] / now["ebit"] - 1) * 100,
          r["ebitChange"] * 100)
    check("...equals DOL x sales change (%)", dol * s["c"], r["ebitChange"] * 100)
    if s["i"] == 0:
        check("No interest: DOL = 1 / margin of safety", 1 / ((now["sales"] - hi * s["p"]) / now["sales"]), r["dol"])
    target = (s["f"] + s["t"]) / (s["p"] - s["v"])
    check("Units for the target operating profit", statement(s["p"], s["v"], s["f"], target, 0)["ebit"], s["t"])

print("\n== The claims on the page")
cafe, edge = page["cafe"]["r"], page["edge"]["r"]
check("Cafe: margin of safety 28.6%", round(cafe["mos"] * 100, 1), 28.6, 0)
check("Cafe: 10% sales change moves operating profit 35%", round(cafe["ebitChange"] * 100, 1), 35.0, 0)
check("Cafe near break even: margin of safety 9.1%", round(edge["mos"] * 100, 1), 9.1, 0)
check("Cafe near break even: 10% moves operating profit 110%", round(edge["ebitChange"] * 100, 1), 110.0, 0)
check("Cafe DOL 3.5x", round(cafe["dol"], 2), 3.5, 0)
check("Cafe near break even DOL 11x", round(edge["dol"], 2), 11.0, 0)

print("\nAll checks tie." if not fails else f"\n{len(fails)} checks failed: {fails}")
sys.exit(1 if fails else 0)
