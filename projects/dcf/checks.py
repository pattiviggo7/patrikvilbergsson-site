"""Independent checks for the DCF valuation tool (dcf.html).

    python3 checks.py

1. Rebuilds every example in Python (no shared code with the page) and compares with the
   page's own JavaScript run in Node.
2. Values the Gordon growth terminal value a second way, by discounting the growing cash
   flows for 600 years, and checks the implied multiple and implied growth cross checks.
3. Rebuilds the sensitivity table cell by cell.
4. Ties the 2025 starting figures to the SEC XBRL data already in projects/hubspot/data/annual.csv
   and recomputes the default ratios (D&A, capex, working capital, net cash).
5. Checks every number quoted in the page's opening paragraph.
Ends with "All checks tie." or exits with an error.
"""
from pathlib import Path
import csv
import json
import re
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
fails = []


def check(label, ours, theirs, tol=1e-6):
    ok = abs(ours - theirs) <= tol * max(1.0, abs(theirs))
    if not ok:
        fails.append(label)
    print(f"{'OK  ' if ok else 'FAIL'} {label:<60} python={ours:>16,.4f} page={theirs:>16,.4f}")


def dcf(p):
    """Plain re-implementation: build the income statement line by line."""
    w, t, tg = p["wacc"] / 100, p["tax"] / 100, p["tg"] / 100
    revenue, flows, ebitdas = p["rev"], [], []
    for year in range(5):
        revenue = revenue * (1 + p["g"][year] / 100)
        ebit = revenue * p["m"][year] / 100
        taxes = ebit * t if ebit > 0 else 0.0
        fcf = (ebit - taxes) + revenue * p["da"] / 100 - revenue * p["capex"] / 100 - revenue * p["nwc"] / 100
        flows.append(fcf)
        ebitdas.append(ebit + revenue * p["da"] / 100)
    pv = sum(f / (1 + w) ** (k + 1) for k, f in enumerate(flows))
    if p["method"] == "multiple":
        tv = p["mult"] * ebitdas[-1]
    else:
        tv = flows[-1] * (1 + tg) / (w - tg)
    pv_tv = tv / (1 + w) ** 5
    ev = pv + pv_tv
    equity = ev - p["debt"]
    return {"pv": pv, "tv": tv, "pv_tv": pv_tv, "ev": ev, "equity": equity, "per_share": equity / p["sh"],
            "tv_share": pv_tv / ev, "fcf5": flows[-1], "ebitda5": ebitdas[-1], "flows": flows}


node = shutil.which("node")
if not node:
    sys.exit("node is needed to run the page's JavaScript")
script = ("global.window=global;"
          f"require({json.dumps(str(HERE / 'calculator.js'))});const o={{}};"
          "for(const [k,s] of Object.entries(Dcf.SCENARIOS)){o[k]={s:s,r:Dcf.compute(s),sens:Dcf.sensitivity(s)}};"
          "o._base=Dcf.HUBSPOT_2025;o._nd=Dcf.NET_DEBT;console.log(JSON.stringify(o));")
page = json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, check=True).stdout)
base_2025, net_debt_js = page.pop("_base"), page.pop("_nd")

for name, d in page.items():
    s, r = d["s"], d["r"]
    ours = dcf(s)
    print(f"\n== {name} ({'exit multiple' if s['method'] == 'multiple' else 'terminal growth'})")
    for k in range(5):
        check(f"Free cash flow {2026 + k}", ours["flows"][k], r["rows"][k]["fcf"])
    check("PV of free cash flow", ours["pv"], r["pvFcf"])
    check("Terminal value", ours["tv"], r["tv"])
    check("Enterprise value", ours["ev"], r["ev"])
    check("Equity value", ours["equity"], r["equity"])
    check("Value per share", ours["per_share"], r["perShare"])
    check("Share of EV from terminal value", ours["tv_share"], r["tvShare"])
    w = s["wacc"] / 100
    if s["method"] == "growth":
        # The perpetuity, summed explicitly for 600 years after 2030 instead of using the formula.
        g = s["tg"] / 100
        long_sum = sum(ours["fcf5"] * (1 + g) ** n / (1 + w) ** n for n in range(1, 601))
        check("Gordon terminal value = 600 year explicit sum", long_sum, r["tv"], 1e-4)
        check("Implied exit multiple = TV / 2030 EBITDA", ours["tv"] / ours["ebitda5"], r["impliedMultiple"])
    else:
        # Growth that makes the perpetuity equal the exit value: TV = FCF(1+g)/(w-g).
        lo, hi = -0.5, w - 1e-12
        for _ in range(200):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if ours["fcf5"] * (1 + mid) / (w - mid) < ours["tv"] else (lo, mid)
        check("Implied perpetual growth (by search)", lo, r["impliedGrowth"], 1e-6)
    # Sensitivity grid: every cell recomputed, and the centre cell is the case itself.
    sens = d["sens"]
    for i, wv in enumerate(sens["waccs"]):
        for j, cv in enumerate(sens["cols"]):
            q = dict(s, wacc=wv, **({"mult": cv} if s["method"] == "multiple" else {"tg": cv}))
            check(f"Sensitivity WACC {wv:.1f}% / {cv}", dcf(q)["per_share"], sens["grid"][i][j])
    check("Sensitivity centre = value per share", sens["grid"][2][2], r["perShare"])

print("\n== 2025 starting figures against SEC XBRL data (projects/hubspot/data/annual.csv)")
row = next(x for x in csv.DictReader(open(ROOT / "projects/hubspot/data/annual.csv")) if x["year"] == "2025")
check("Revenue ($M)", float(row["revenue"]) / 1e6, base_2025["revenue"])
check("Income from operations ($M)", float(row["operating_income"]) / 1e6, base_2025["ebit"])
check("Capex + capitalized software ($M)", (float(row["capex"]) + float(row["capitalised_software"])) / 1e6, base_2025["capex"])
check("Cash ($M)", float(row["cash"]) / 1e6, base_2025["cash"])
check("Shares at year end within 0.5% of cover page", float(row["shares_outstanding"]) / 1e6 / base_2025["shares"], 1.0, 0.005)
# Working capital lines as printed in the 10-K cash flow statement ($ thousands).
wc_lines = [-64003, -34060, -117032, 25894, 18999, 117971, -36124, 183875]
check("Working capital inflow = sum of 8 cash flow lines ($M)", sum(wc_lines) / 1e3, base_2025["nwcInflow"])
check("Net debt = debt - cash - investments ($M)", 0 - 882.242 - 821.552 - 136.7, net_debt_js)

print("\n== Default ratios against the 2025 actuals")
b = page["base"]["s"]
rev = base_2025["revenue"]
check("D&A 4.4% of revenue (2025 rounded)", round(base_2025["da"] / rev * 100, 1), b["da"], 0)
check("Capex 5.9% of revenue (2025 rounded)", round(base_2025["capex"] / rev * 100, 1), b["capex"], 0)
check("Working capital -3.1% of revenue (2025 rounded)", round(-base_2025["nwcInflow"] / rev * 100, 1), b["nwc"], 0)
check("Net debt input = net cash rounded to $0.1M", round(net_debt_js, 1), b["debt"], 0)
check("Shares input = cover page rounded", round(base_2025["shares"], 2), b["sh"], 0)

print("\n== The claims in the opening paragraph of dcf.html")
html = open(ROOT / "dcf.html", encoding="utf-8").read()
lede = re.search(r'<p class="lede">(.*?)</p>', html, re.S).group(1)
r = page["base"]["r"]
grid = page["base"]["sens"]["grid"]
claims = {
    "$13.0B": round(r["equity"] / 1000, 1) == 13.0,
    "$246.47 a share": f"{r['perShare']:.2f}" == "246.47",
    "84% of that value": round(r["tvShare"] * 100) == 84,
    "$213": round(grid[4][2]) == 213,
    "$293": round(grid[0][2]) == 293,
    "18% to 10%": b["g"][0] == 18 and b["g"][-1] == 10,
    "4% to 16%": b["m"][0] == 4 and b["m"][-1] == 16,
    "9.5% WACC": b["wacc"] == 9.5,
    "3.5% terminal growth": b["tg"] == 3.5,
}
for text, ok in claims.items():
    present = text in lede
    if not (ok and present):
        fails.append("lede: " + text)
    print(f"{'OK  ' if ok and present else 'FAIL'} Opening paragraph says {text!r}")

print("\nAll checks tie." if not fails else f"\n{len(fails)} checks failed: {fails}")
sys.exit(1 if fails else 0)
