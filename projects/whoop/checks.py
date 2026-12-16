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

base = dict(price=360.0, churn=0.25, gm=0.65, cac=220.0, opex=0.25, r=0.12)
bear = dict(price=300.0, churn=0.32, gm=0.58, cac=260.0, opex=0.28, r=0.12)
bull = dict(price=440.0, churn=0.18, gm=0.72, cac=160.0, opex=0.20, r=0.12)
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
pace = 1.0 / (232 / 365.25)   # 2.5M on 31 Mar 2026 to 3.5M on 18 Nov 2026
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


def payback_with_churn(a):
    """First month the expected cash from one new member is back above zero, month by month."""
    stay, cash, month = 1.0, -a["cac"], 0
    while cash < 0:
        month += 1
        cash += a["price"] * a["gm"] / 12 * stay
        stay *= (1 - a["churn"]) ** (1 / 12)
    return month


PY = {
    "Bookings per member (high case)": per_member,
    "Revenue per member a year, base": base["price"],
    "Value to bookings": multiple,
    "Business value to support (USD M)": target,
    "Members needed by 2030 (M)": N,
    "Times today's members": N / members,
    "Net new members needed a year (M)": (N - members) / 5,
    "Today's pace, net new members a year (M)": pace,
    "Needed pace to today's pace": (N - members) / 5 / pace,
    "Today's pace held to 2030 (M)": members + 5 * pace,
    "Model value at the solved N (USD M)": v_total,
    "Share of value from after 2035": 1 - pv_flows / v_total,
    "Free cash flow 2026 (USD M)": flows[0][1],
    "Free cash flow margin 2030": flows[4][1] / flows[4][0],
    "Gross profit per member a month (USD)": gp_month,
    "Gross new members needed in 2030 (M)": mbase[5] - mbase[4] + base["churn"] * mbase[4],
    "Gross new members a year today (M)": pace + base["churn"] * members,
    "Payback, months, if the member stays": base["cac"] / gp_month,
    "Payback month counting members who leave": payback_with_churn(base),
    "LTV to up front cost": base["price"] * base["gm"] / base["churn"] / base["cac"],
    "Bull case members needed (M)": needed(bull),
    "Discount rate 2 points lower (M)": needed(dict(base, r=0.10)),
    "Discount rate 2 points higher (M)": needed(dict(base, r=0.14)),
    "Churn low (M)": needed(dict(base, churn=0.18)),
    "Churn high (M)": needed(dict(base, churn=0.32)),
    "Gross margin low (M)": needed(dict(base, gm=0.58)),
    "Gross margin high (M)": needed(dict(base, gm=0.72)),
    "Members needed at the $440 bookings ceiling (M)": needed(dict(base, price=440.0)),
    "Garmin value to sales": 230.23 * 192.856206 / 7_245.519,
    "Peloton value to sales": 2_100.0 / 2_490.8,
    "Oura value to sales": 11_000.0 / 1_000.0,
    "Valuation step up since 2021": valuation / 3_600.0,
    "Sensitivity: churn 15%, $440 (M)": needed(dict(base, churn=0.15, price=440.0)),
    "Sensitivity: churn 35%, $300 (M)": needed(dict(base, churn=0.35, price=300.0)),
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
    "Share of value from after 2035": h["tv_share"], "Free cash flow 2026 (USD M)": h["cash_burn_2026"],
    "Free cash flow margin 2030": h["fcf_margin_2030"], "Payback, months, if the member stays": h["payback"],
    "Payback month counting members who leave": h["payback_churn_month"], "LTV to up front cost": h["ltv_cac"],
    "Gross new members needed in 2030 (M)": h["gross_adds_2030"], "Gross new members a year today (M)": h["gross_adds_now"],
    "Bull case members needed (M)": h["n_bull"],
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
for (const c of [0.15,0.2,0.25,0.3,0.35]) for (const p of [300,330,360,400,440]) grid.push([c,p,s({churn:c,price:p})]);
console.log(JSON.stringify({n: e.solve(B), rlo: s({r:0.10}), rhi: s({r:0.14}), clo: s({churn:0.18}), chi: s({churn:0.32}),
  bear: s({price:300,churn:0.32,gm:0.58,cac:260,opex:0.28}), bull: s({price:440,churn:0.18,gm:0.72,cac:160,opex:0.20}),
  payback: u.payback, paybackMonth: u.paybackMonth, ltvCac: u.ltvCac, gpm: u.gpMonth, pace: e.PACE, grid: grid,
  dead: e.solve(Object.assign({}, B, {gm:0.40, churn:0.45}))}));
""" % json.dumps(str(HERE / "engine.js"))], capture_output=True, text=True, check=True).stdout)
check("JS base members needed", js["n"], PY["Members needed by 2030 (M)"], 1e-7)
check("JS discount rate -2", js["rlo"], PY["Discount rate 2 points lower (M)"], 1e-7)
check("JS discount rate +2", js["rhi"], PY["Discount rate 2 points higher (M)"], 1e-7)
check("JS churn low", js["clo"], PY["Churn low (M)"], 1e-7)
check("JS churn high", js["chi"], PY["Churn high (M)"], 1e-7)
truth("JS bear case is out of reach", js["bear"] is None)
truth("Python bear case is out of reach", needed(bear) == float("inf") and W.solve(W.SCEN["Bear"]) == float("inf"))
check("JS bull", js["bull"], PY["Bull case members needed (M)"], 1e-7)
check("JS payback", js["payback"], PY["Payback, months, if the member stays"])
check("JS payback month counting churn", js["paybackMonth"], PY["Payback month counting members who leave"])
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
    for j, p in enumerate((300, 330, 360, 400, 440)):
        check(f"Excel grid churn {c} price {p}", sens.cell(5 + i, 2 + j).value, needed(dict(base, churn=c, price=p)), 1e-7)
with open(HERE / "data" / "sensitivity.csv") as fh:
    for r in csv.DictReader(fh):
        check(f"CSV grid {r['churn']} {r['price']}", float(r["members_needed"]),
              needed(dict(base, churn=float(r["churn"]), price=float(r["price"]))), 1e-5)

# ------------------------------------------------------------------ 3. robustness
print("\n3. Robustness (printed, used in the write up)")
business_value(N, base)
print(f"   lowest yearly profit before tax in the base case: ${min(business_value.lows):,.0f}M (2026: the growth needs cash)")
truth("Dropping the tax credit on losses moves the answer by less than 1%", abs(needed(base, tax_credit=False) / N - 1) < 0.01)
cum, low = 0.0, 0.0
for _, f in flows:
    cum += f
    low = min(low, cum)
truth("Cumulative cash burn stays inside the $575M just raised", -low < new_cash)
print(f"   deepest cumulative free cash flow: ${low:,.0f}M against $575M raised")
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
friendly = {"price $440": needed(dict(base, price=440.0)), "r 10%": PY["Discount rate 2 points lower (M)"],
            "gm 72%": PY["Gross margin high (M)"], "churn 18%": PY["Churn low (M)"], "cost $160": needed(dict(base, cac=160.0)),
            "opex 20%": needed(dict(base, opex=0.20))}
truth("Each single friendly input still needs more than today's pace", min(friendly.values()) > members + 5 * pace)
print("   one friendly input at a time: " + ", ".join(f"{k} {v:.1f}M" for k, v in friendly.items()))
print(f"   value from after 2035: {PY['Share of value from after 2035']:.1%}")
print("   small sample note: WHOOP is one company with three public member counts; the estimates are the finding's main risk.")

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
        "17.0M": N, "6.8x": N / members, "2.90M": (N - members) / 5, "1.57M": pace, "10.4M": members + 5 * pace,
        "1.8x": PY["Needed pace to today's pace"], "$440": per_member, "$360": base["price"], "$19.50": gp_month,
        "11.3 months": PY["Payback, months, if the member stays"], "9.2x": multiple, "65%": PY["Share of value from after 2035"],
        "11.9M": PY["Discount rate 2 points lower (M)"], "13.9M": PY["Churn low (M)"], "12.2M": PY["Gross margin high (M)"],
        "27.5M": PY["Gross margin low (M)"], "11.4M": PY["Members needed at the $440 bookings ceiling (M)"],
        "6.0M": PY["Bull case members needed (M)"], "6.4M": PY["Gross new members needed in 2030 (M)"],
        "2.2M": PY["Gross new members a year today (M)"], "$164M": -PY["Free cash flow 2026 (USD M)"],
        "6.1x": PY["Garmin value to sales"], "0.8x": PY["Peloton value to sales"], "11.0x": PY["Oura value to sales"],
        "8.2M": PY["Exit cross check at Garmin's multiple (M)"], "2.8x": PY["Valuation step up since 2021"],
        "4.3x": PY["LTV to up front cost"],
    }
    truth("page shows payback month 13", f"month {PY['Payback month counting members who leave']}" in html)
    for text, v in shown.items():
        truth(f"page shows {text}", text in html)
        num = float(re.sub(r"[^0-9.]", "", text))
        dec = len(text.split(".")[1].split(" ")[0].rstrip("Mx%")) if "." in text else 0
        if text.endswith("%"):
            v = v * 100
        truth(f"{text} rounds from {v:.4f}", abs(round(v, dec) - num) < 1e-9)

print(f"\n{n_checks} checks.")
if fails:
    sys.exit(f"{len(fails)} checks failed")
print("All checks tie.")
