"""Independent checks for the WHOOP reverse valuation (whoop.html).

    python3 whoop.py && python3 build_model.py && python3 checks.py

1. Recomputes every headline number with its own code: a fresh year by year loop and a
   bisection search for the 2030 member count (no straight line shortcut, nothing imported
   from whoop.py except to compare at the end).
2. Compares it with whoop.py, the page's JavaScript (engine.js run in Node) and the Excel
   model recalculated in LibreOffice.
3. Robustness of each finding (discount rate and churn, plus the modelling choices).
4. Writes the Python values into the Excel Check figures tab, recalculates, and confirms every
   row says TRUE.
5. Confirms each number shown on whoop.html appears in the page.

Needs LibreOffice (soffice) and Node. Ends with "All checks tie." or exits with an error.
"""
from pathlib import Path
import csv
import json
import re
import shutil
import subprocess
import sys
import tempfile

from openpyxl import load_workbook

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
XLSX = HERE / "whoop_model.xlsx"
fails, n_checks = [], 0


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
print("1. Independent recompute")
valuation, new_cash, bookings, members = 10_100.0, 575.0, 1_100.0, 2.5
target = valuation - new_cash
per_member = bookings / members
multiple = valuation / bookings
check("$1.1B / 2.5M = $440 per member", per_member, 440.0)
check("$10.1B / $1.1B = 9.18x", multiple, 9.181818181818)
print(f"   revenue per member ${per_member:.2f}, value to bookings {multiple:.4f}x, target ${target:,.0f}M")

base = dict(price=440.0, churn=0.25, gm=0.65, cac=220.0, opex=0.25, r=0.12)
bear = dict(price=400.0, churn=0.32, gm=0.58, cac=260.0, opex=0.28, r=0.12)
bull = dict(price=480.0, churn=0.18, gm=0.72, cac=160.0, opex=0.20, r=0.12)
growth_after = [0.15, 0.12, 0.09, 0.06, 0.03]


def members_by_year(n, shape="line"):
    """End of year members 2025..2035."""
    out = [members]
    for k in range(1, 6):
        if shape == "line":
            out.append(members + (n - members) * k / 5)
        else:   # constant growth rate to n
            out.append(members * (n / members) ** (k / 5))
    for g in growth_after:
        out.append(out[-1] * (1 + g))
    return out


def business_value(n, a, shape="line", g_term=0.03, mid_year=False, tax_credit=True):
    m = members_by_year(n, shape)
    total = 0.0
    lows = []
    for k in range(1, 11):
        start, end = m[k - 1], m[k]
        won = end - start + a["churn"] * start
        sales = a["price"] * (start + end) / 2
        before_tax = sales * a["gm"] - sales * a["opex"] - a["cac"] * won
        lows.append(before_tax)
        taxed = before_tax * 0.79 if (tax_credit or before_tax > 0) else before_tax
        total += taxed / (1 + a["r"]) ** (k - 0.5 if mid_year else k)
    last = m[10]
    sales36 = a["price"] * last * (2 + g_term) / 2
    fcf36 = (sales36 * (a["gm"] - a["opex"]) - a["cac"] * last * (g_term + a["churn"])) * 0.79
    total += fcf36 / (a["r"] - g_term) / (1 + a["r"]) ** (9.5 if mid_year else 10)
    business_value.lows = lows
    return total


def needed(a, **kw):
    lo, hi = 0.0, 200.0
    if business_value(hi, a, **kw) < target:
        return float("inf")
    for _ in range(200):
        mid = (lo + hi) / 2
        if business_value(mid, a, **kw) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


N = needed(base)
pace = 12 / 7
mbase = members_by_year(N)
flows = []
for k in range(1, 11):
    start, end = mbase[k - 1], mbase[k]
    sales = base["price"] * (start + end) / 2
    won = end - start + base["churn"] * start
    fcf = (sales * (base["gm"] - base["opex"]) - base["cac"] * won) * 0.79
    flows.append((sales, fcf))
v_total = business_value(N, base)
pv_flows = sum(f / 1.12 ** k for k, (_, f) in enumerate(flows, start=1))
gp_month = base["price"] * base["gm"] / 12
PY = {
    "Revenue per member a year": per_member,
    "Value to bookings": multiple,
    "Business value to support (USD M)": target,
    "Members needed by 2030 (M)": N,
    "Times today's members": N / members,
    "Net new members needed a year (M)": (N - members) / 5,
    "Today's pace, net new members a year (M)": pace,
    "Today's pace held to 2030 (M)": members + 5 * pace,
    "Model value at the solved N (USD M)": v_total,
    "Share of value from after 2035": 1 - pv_flows / v_total,
    "Free cash flow margin 2026": flows[0][1] / flows[0][0],
    "Free cash flow margin 2030": flows[4][1] / flows[4][0],
    "Gross profit per member a month (USD)": gp_month,
    "Payback, months": base["cac"] / gp_month,
    "LTV to up front cost": base["price"] * base["gm"] / base["churn"] / base["cac"],
    "Bear case members needed (M)": needed(bear),
    "Bull case members needed (M)": needed(bull),
    "Discount rate 2 points lower (M)": needed(dict(base, r=0.10)),
    "Discount rate 2 points higher (M)": needed(dict(base, r=0.14)),
    "Churn low (M)": needed(dict(base, churn=0.18)),
    "Churn high (M)": needed(dict(base, churn=0.32)),
    "Gross margin low (M)": needed(dict(base, gm=0.58)),
    "Gross margin high (M)": needed(dict(base, gm=0.72)),
    "Garmin value to sales": 230.23 * 192.856206 / 7_245.519,
    "Peloton value to sales": 2_100.0 / 2_490.8,
    "Oura value to sales": 11_000.0 / 1_000.0,
    "Valuation step up since 2021": valuation / 3_600.0,
    "Sensitivity: churn 15%, $520 (M)": needed(dict(base, churn=0.15, price=520.0)),
    "Sensitivity: churn 35%, $360 (M)": needed(dict(base, churn=0.35, price=360.0)),
}
# exit cross check by search: 2030 revenue x Garmin multiple, discounted 5 years, equals target
lo, hi = 0.0, 100.0
for _ in range(200):
    mid = (lo + hi) / 2
    m = members_by_year(mid)
    rev30 = base["price"] * (m[4] + m[5]) / 2
    if rev30 * PY["Garmin value to sales"] / 1.12 ** 5 < target:
        lo = mid
    else:
        hi = mid
PY["Exit cross check at Garmin's multiple (M)"] = (lo + hi) / 2
check("Model value at N equals target", v_total, target, 1e-9)
for k, v in PY.items():
    print(f"   {k:44s} {v:,.4f}")

# ------------------------------------------------------------------ 2. against whoop.py, JS and Excel
print("\n2. whoop.py, page JavaScript (Node) and the recalculated Excel model")
sys.path.insert(0, str(HERE))
import whoop as W  # noqa: E402

h = W.headline()
pairs = {
    "Members needed by 2030 (M)": h["members_needed"], "Times today's members": h["times_today"],
    "Net new members needed a year (M)": h["adds_needed"], "Today's pace held to 2030 (M)": h["momentum_2030"],
    "Share of value from after 2035": h["tv_share"], "Free cash flow margin 2026": h["fcf_margin_2026"],
    "Free cash flow margin 2030": h["fcf_margin_2030"], "Payback, months": h["payback"], "LTV to up front cost": h["ltv_cac"],
    "Bear case members needed (M)": h["n_bear"], "Bull case members needed (M)": h["n_bull"],
    "Discount rate 2 points lower (M)": h["n_r_low"], "Discount rate 2 points higher (M)": h["n_r_high"],
    "Churn low (M)": h["n_churn_low"], "Churn high (M)": h["n_churn_high"],
    "Gross margin low (M)": h["n_gm_low"], "Gross margin high (M)": h["n_gm_high"],
    "Exit cross check at Garmin's multiple (M)": h["exit_garmin"],
}
for k, v in pairs.items():
    check(f"whoop.py {k}", v, PY[k], 1e-7)

js = json.loads(subprocess.run(["node", "-e", """
const e = require(%s);
const B = e.BASE, s = (o) => e.solve(Object.assign({}, B, o));
const u = e.unit(B);
const grid = [];
for (const c of [0.15,0.2,0.25,0.3,0.35]) for (const p of [360,400,440,480,520]) grid.push([c,p,s({churn:c,price:p})]);
console.log(JSON.stringify({n: e.solve(B), rlo: s({r:0.10}), rhi: s({r:0.14}), clo: s({churn:0.18}), chi: s({churn:0.32}),
  bear: s({price:400,churn:0.32,gm:0.58,cac:260,opex:0.28}), bull: s({price:480,churn:0.18,gm:0.72,cac:160,opex:0.20}),
  payback: u.payback, ltvCac: u.ltvCac, gpm: u.gpMonth, pace: e.PACE, grid: grid,
  dead: e.solve(Object.assign({}, B, {gm:0.40, churn:0.45}))}));
""" % json.dumps(str(HERE / "engine.js"))], capture_output=True, text=True, check=True).stdout)
check("JS base members needed", js["n"], PY["Members needed by 2030 (M)"], 1e-7)
check("JS discount rate -2", js["rlo"], PY["Discount rate 2 points lower (M)"], 1e-7)
check("JS discount rate +2", js["rhi"], PY["Discount rate 2 points higher (M)"], 1e-7)
check("JS churn low", js["clo"], PY["Churn low (M)"], 1e-7)
check("JS churn high", js["chi"], PY["Churn high (M)"], 1e-7)
check("JS bear", js["bear"], PY["Bear case members needed (M)"], 1e-7)
check("JS bull", js["bull"], PY["Bull case members needed (M)"], 1e-7)
check("JS payback", js["payback"], PY["Payback, months"])
check("JS LTV to cost", js["ltvCac"], PY["LTV to up front cost"])
check("JS monthly gross profit", js["gpm"], PY["Gross profit per member a month (USD)"])
check("JS pace", js["pace"], pace)
truth("JS says out of reach when members destroy value", js["dead"] is None or js["dead"] == float("inf"))
for c, p, v in js["grid"]:
    check(f"JS grid churn {c} price {p}", v, needed(dict(base, churn=c, price=p)), 1e-7)
print(f"   JavaScript at the base case: {js['n']:.6f}M vs Python {N:.6f}M")


def recalc():
    tmp = Path(tempfile.mkdtemp())
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    subprocess.run([soffice, "--headless", "--calc", "--convert-to", "xlsx", "--outdir", str(tmp), str(XLSX)],
                   check=True, capture_output=True)
    return load_workbook(tmp / XLSX.name, data_only=True)


wb = recalc()
cf = wb["Check figures"]
excel = {cf.cell(r, 1).value: cf.cell(r, 3).value for r in range(5, cf.max_row + 1) if cf.cell(r, 1).value}
for k, v in PY.items():
    check(f"Excel {k}", excel[k], v, 1e-7)
truth("Excel Model tab: value equals target", wb["Model"]["B30"].value is True)
sens = wb["Sensitivity"]
for i, c in enumerate((0.15, 0.20, 0.25, 0.30, 0.35)):
    for j, p in enumerate((360, 400, 440, 480, 520)):
        check(f"Excel grid churn {c} price {p}", sens.cell(5 + i, 2 + j).value, needed(dict(base, churn=c, price=p)), 1e-7)
with open(HERE / "data" / "sensitivity.csv") as fh:
    for r in csv.DictReader(fh):
        check(f"CSV grid {r['churn']} {r['price']}", float(r["members_needed"]),
              needed(dict(base, churn=float(r["churn"]), price=float(r["price"]))), 1e-5)

# ------------------------------------------------------------------ 3. robustness
print("\n3. Robustness (printed, used in the write up)")
business_value(N, base)
truth("Base case profit before tax is positive every year (tax credit never used)", min(business_value.lows) > 0)
print(f"   lowest yearly profit before tax in the base case: ${min(business_value.lows):,.0f}M")
print(f"   discount rate 10% / 12% / 14%: {PY['Discount rate 2 points lower (M)']:.2f} / {N:.2f} / {PY['Discount rate 2 points higher (M)']:.2f}M")
print(f"   churn 18% / 25% / 32%: {PY['Churn low (M)']:.2f} / {N:.2f} / {PY['Churn high (M)']:.2f}M")
print(f"   gross margin 58% / 65% / 72%: {PY['Gross margin low (M)']:.2f} / {N:.2f} / {PY['Gross margin high (M)']:.2f}M")
alt = {
    "constant growth rate path instead of a straight line": needed(base, shape="rate"),
    "cash flows in the middle of each year": needed(base, mid_year=True),
    "growth after 2035 of 2%": needed(base, g_term=0.02),
    "growth after 2035 of 4%": needed(base, g_term=0.04),
    "no tax credit on losses": needed(base, tax_credit=False),
}
for k, v in alt.items():
    print(f"   {k}: {v:.2f}M ({v / N - 1:+.1%})")
print(f"   today's pace held: {members + 5 * pace:.2f}M by 2030; needed {N:.2f}M ({N / (members + 5 * pace) - 1:+.1%})")
print(f"   needed beats today's pace under: " + ", ".join(k for k, v in {**alt, 'r 10%': PY['Discount rate 2 points lower (M)'], 'churn 18%': PY['Churn low (M)']}.items() if v < members + 5 * pace))
print(f"   value from after 2035: {PY['Share of value from after 2035']:.1%}")
print("   small sample note: WHOOP is one company with two public member counts; the estimates are the finding's main risk.")

# ------------------------------------------------------------------ 4. write Python values into the Check figures tab
print("\n4. Check figures tab")
wbw = load_workbook(XLSX)
ws = wbw["Check figures"]
for r in range(5, ws.max_row + 1):
    k = ws.cell(r, 1).value
    if k in PY:
        ws.cell(r, 4, float(PY[k]))
wbw.save(XLSX)
cf = recalc()["Check figures"]
flags = [cf.cell(r, 5).value for r in range(5, cf.max_row + 1) if cf.cell(r, 1).value and cf.cell(r, 1).value in PY]
truth("Every Check figures row is TRUE", all(f is True for f in flags))
truth("All rows match cell is TRUE", cf.cell(cf.max_row, 5).value is True)
print(f"   {sum(f is True for f in flags)} of {len(flags)} rows TRUE")

# ------------------------------------------------------------------ 5. page
page = ROOT / "whoop.html"
if page.exists():
    print("\n5. Numbers on whoop.html")
    html = page.read_text()
    shown = {
        "11.4M": N, "4.5x": N / members, "1.77M": (N - members) / 5, "1.71M": pace, "11.1M": members + 5 * pace,
        "$440": per_member, "9.2x": multiple, "61%": PY["Share of value from after 2035"],
        "8.1M": PY["Discount rate 2 points lower (M)"], "15.2M": PY["Discount rate 2 points higher (M)"],
        "9.8M": PY["Churn low (M)"], "13.4M": PY["Churn high (M)"], "16.7M": PY["Gross margin low (M)"],
        "8.6M": PY["Gross margin high (M)"], "5.3M": PY["Bull case members needed (M)"],
        "6.1x": PY["Garmin value to sales"], "0.8x": PY["Peloton value to sales"], "11.0x": PY["Oura value to sales"],
        "6.6M": PY["Exit cross check at Garmin's multiple (M)"], "2.8x": PY["Valuation step up since 2021"],
        "month 10": base["cac"] / gp_month, "5.2x": PY["LTV to up front cost"],
    }
    for text, v in shown.items():
        truth(f"page shows {text}", text in html)
        num = float(re.sub(r"[^0-9.]", "", text))
        dec = len(text.split(".")[1].rstrip("Mx%")) if "." in text else 0
        if text.endswith("%"):
            v = v * 100
        if text.startswith("month"):
            truth("payback month is the ceiling", int(num) == -(-v // 1))
        else:
            truth(f"{text} rounds from {v:.4f}", abs(round(v, dec) - num) < 1e-9)

print(f"\n{n_checks} checks.")
if fails:
    sys.exit(f"{len(fails)} checks failed")
print("All checks tie.")
