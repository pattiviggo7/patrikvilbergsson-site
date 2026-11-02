"""Independent reconciliation and robustness checks for the HubSpot deep dive.

    python3 build.py && python3 checks.py

Part 1 recomputes every headline number straight from data/raw_xbrl_facts.csv and
data/kpi_10k.csv with the csv module (no pandas, no shared code with build.py) and
compares it with data/annual.csv and the Tableau extracts.
Part 2 tests the filings against accounting identities (gross profit minus operating
expenses equals operating income, and so on), so a mis-tagged fact would show up.
Part 3 attacks each finding: does it hold with a different window or cut off?
Writes the checked values into the Check figures tab of hubspot_model.xlsx when it exists.
Ends with "All checks tie." or exits with an error.
"""
from pathlib import Path
import csv
import math
import sys

HERE = Path(__file__).resolve().parent
fails, results = [], {}


def check(label, ours, theirs, tol=0.0005):
    ok = abs(float(ours) - float(theirs)) <= tol * max(1.0, abs(float(theirs)))
    if not ok:
        fails.append(label)
    results[label] = ours
    print(f"{'OK  ' if ok else 'FAIL'} {label:<64} python={ours:<16,.4f} model={float(theirs):,.4f}")


def claim(label, ok, detail=""):
    if not ok:
        fails.append(label)
    print(f"{'OK  ' if ok else 'FAIL'} {label} {detail}")


# ---------------------------------------------------------------- read the raw facts
facts = {}
with open(HERE / "data/raw_xbrl_facts.csv") as fh:
    for r in csv.DictReader(fh):
        facts[(r["key"], r["period_start"], r["period_end"])] = float(r["value"])


def fy(key, y):
    return facts.get((key, f"{y}-01-01", f"{y}-12-31"))


def inst(key, date):
    return facts.get((key, "", date))


def revenue(y):
    v = fy("rev2", y)
    return v if v is not None else fy("rev1", y)


def cfo(y):
    v = fy("cfo", y)
    return v if v is not None else fy("cfo_cont", y)


def fcf(y):
    return cfo(y) - fy("capex", y) - fy("capsw", y)


kpi = {}
with open(HERE / "data/kpi_10k.csv") as fh:
    for r in csv.DictReader(fh):
        kpi[int(r["year"])] = {"cust": float(r["customers"]),
                               "arpc": float(r["avg_subscription_revenue_per_customer_usd"]),
                               "nrr": float(r["net_revenue_retention_pct"])}

model = {}
with open(HERE / "data/annual.csv") as fh:
    for r in csv.DictReader(fh):
        model[int(r["year"])] = {k: (float(v) if v not in ("", None) and k != "retention_metric" else v)
                                 for k, v in r.items()}

# ---------------------------------------------------------------- part 1: headline numbers
print("== Part 1: headline numbers, 2025")
y = 2025
check("Revenue 2025 ($M)", revenue(y) / 1e6, model[y]["revenue"] / 1e6)
check("Revenue growth 2025 (%)", (revenue(y) / revenue(y - 1) - 1) * 100, model[y]["revenue_growth"] * 100)
check("Customers 2025", kpi[y]["cust"], model[y]["customers"])
check("Customer growth 2025 (%)", (kpi[y]["cust"] / kpi[y - 1]["cust"] - 1) * 100, model[y]["customer_growth"] * 100)
check("Revenue per customer 2025 ($)", kpi[y]["arpc"], model[y]["avg_subscription_revenue_per_customer_usd"])
check("Revenue per customer growth 2025 (%)", (kpi[y]["arpc"] / kpi[y - 1]["arpc"] - 1) * 100,
      model[y]["arpc_growth"] * 100)
check("Free cash flow 2025 ($M)", fcf(y) / 1e6, model[y]["free_cash_flow"] / 1e6)
check("Free cash flow margin 2025 (%)", fcf(y) / revenue(y) * 100, model[y]["fcf_margin"] * 100)
check("Stock based pay 2025 ($M)", fy("sbc", y) / 1e6, model[y]["stock_based_comp"] / 1e6)
check("Stock based pay as % of free cash flow 2025", fy("sbc", y) / fcf(y) * 100,
      model[y]["stock_based_comp"] / model[y]["free_cash_flow"] * 100)
check("Free cash flow after stock pay 2025 ($M)", (fcf(y) - fy("sbc", y)) / 1e6, model[y]["fcf_after_sbc"] / 1e6)
check("Free cash flow after stock pay margin 2025 (%)", (fcf(y) - fy("sbc", y)) / revenue(y) * 100,
      model[y]["fcf_after_sbc_margin"] * 100)
check("Operating income 2025 ($M)", fy("oi", y) / 1e6, model[y]["operating_income"] / 1e6)
check("Sales and marketing % of revenue 2022", fy("sm", 2022) / revenue(2022) * 100, model[2022]["sm_pct_revenue"] * 100)
check("Sales and marketing % of revenue 2025", fy("sm", y) / revenue(y) * 100, model[y]["sm_pct_revenue"] * 100)
check("Net revenue retention 2021 (%)", kpi[2021]["nrr"], model[2021]["net_revenue_retention_pct"])
check("Net revenue retention 2025 (%)", kpi[y]["nrr"], model[y]["net_revenue_retention_pct"])
check("Share buybacks 2025 ($M)", fy("buyback", y) / 1e6, model[y]["share_buybacks"] / 1e6)
check("Rule of 40, 2025", (revenue(y) / revenue(y - 1) - 1 + fcf(y) / revenue(y)) * 100, model[y]["rule_of_40"] * 100)
check("Rule of 40 after stock pay, 2025", (revenue(y) / revenue(y - 1) - 1 + (fcf(y) - fy("sbc", y)) / revenue(y)) * 100,
      model[y]["rule_of_40_after_sbc"] * 100)
h1 = {yy: sum(facts[(k, f"{yy}-{a}", f"{yy}-{b}")] for a, b in (("01-01", "03-31"), ("04-01", "06-30")))
      for yy in (2025, 2026) for k in ["rev2"]}
oi26 = facts[("oi", "2026-01-01", "2026-03-31")] + facts[("oi", "2026-04-01", "2026-06-30")]
with open(HERE / "data/half_year.csv") as fh:
    half = {r["period"]: r for r in csv.DictReader(fh)}
check("Revenue H1 2026 ($M)", h1[2026] / 1e6, float(half["H1 2026"]["revenue"]) / 1e6)
check("Revenue growth H1 2026 (%)", (h1[2026] / h1[2025] - 1) * 100,
      (float(half["H1 2026"]["revenue"]) / float(half["H1 2025"]["revenue"]) - 1) * 100)
check("Operating income H1 2026 ($M)", oi26 / 1e6, float(half["H1 2026"]["operating_income"]) / 1e6)

print("\n== Part 1b: every year in the Tableau extracts")
with open(HERE / "extracts/growth_drivers.csv") as fh:
    for r in csv.DictReader(fh):
        yy = int(r["year"])
        ours = {"Revenue": revenue(yy) / revenue(yy - 1) - 1,
                "Customers": kpi[yy]["cust"] / kpi[yy - 1]["cust"] - 1,
                "Revenue per customer": kpi[yy]["arpc"] / kpi[yy - 1]["arpc"] - 1}[r["driver"]]
        check(f"Growth extract: {r['driver']}, {yy} (%)", ours * 100, float(r["growth"]) * 100)
with open(HERE / "extracts/kpi.csv") as fh:
    ours = {"Revenue 2025": revenue(2025) / 1e6, "Customers": kpi[2025]["cust"],
            "Revenue per customer": kpi[2025]["arpc"], "Free cash flow margin": fcf(2025) / revenue(2025),
            "FCF margin after stock pay": (fcf(2025) - fy("sbc", 2025)) / revenue(2025)}
    for r in csv.DictReader(fh):
        check(f"KPI card: {r['kpi']} ({r['display']})", ours[r["kpi"]], float(r["value"]), 1e-6)
with open(HERE / "extracts/margins.csv") as fh:
    for r in csv.DictReader(fh):
        yy, counted = int(r["year"]), r["basis"] == "Stock pay counted"
        if r["metric"] == "Free cash flow margin":
            ours = (fcf(yy) - (fy("sbc", yy) if counted else 0)) / revenue(yy)
        else:
            ours = (fy("oi", yy) + (0 if counted else fy("sbc", yy))) / revenue(yy)
        check(f"Margin extract: {r['metric']}, {yy}, {r['basis'].lower()} (%)", ours * 100, float(r["margin"]) * 100)
with open(HERE / "extracts/cost_lines.csv") as fh:
    keys = {"Sales and marketing": "sm", "Research and development": "rd", "General and administrative": "ga",
            "Stock based pay": "sbc"}
    for r in csv.DictReader(fh):
        yy = int(r["year"])
        check(f"Cost extract: {r['cost_line']}, {yy} (%)", fy(keys[r["cost_line"]], yy) / revenue(yy) * 100,
              float(r["pct_of_revenue"]) * 100)

# ---------------------------------------------------------------- part 2: accounting identities
print("\n== Part 2: the filings add up (2023 other items are restructuring charges)")
for yy in range(2013, 2026):
    gp, opex, oi = fy("gp", yy), fy("opex", yy), fy("oi", yy)
    claim(f"{yy}: gross profit minus operating expenses equals operating income",
          abs(gp - opex - oi) < 1e3, f"(difference {gp - opex - oi:,.0f})")
    lines = fy("sm", yy) + fy("rd", yy) + fy("ga", yy)
    # Operating expenses also hold restructuring and acquisition items in some years.
    claim(f"{yy}: S&M + R&D + G&A within 5% of operating expenses", 0 <= opex - lines <= 0.05 * opex,
          f"(other items {(opex - lines) / 1e6:,.1f}M)")
for yy in range(2013, 2018):
    claim(f"{yy}: revenue minus cost of revenue equals gross profit",
          abs(revenue(yy) - fy("cor", yy) - fy("gp", yy)) < 1e3)

print("\n== Part 3: attacking the findings")
# Finding 1: growth now comes from adding customers, not from more revenue per customer.
ratio = [(yy, (kpi[yy]["cust"] + kpi[yy - 1]["cust"]) / 2 * kpi[yy]["arpc"] / revenue(yy)) for yy in range(2018, 2026)]
claim("Average customers x revenue per customer rebuilds 94% to 100% of revenue each year (the split is valid)",
      all(0.94 <= r <= 1.0 for _, r in ratio), " ".join(f"{yy}:{r:.3f}" for yy, r in ratio))
for start in (2022, 2023):
    arpc = kpi[2025]["arpc"] / kpi[start]["arpc"] - 1
    cust = kpi[2025]["cust"] / kpi[start]["cust"] - 1
    claim(f"From {start} to 2025, revenue per customer rose less than 3% while customers rose over 40%",
          arpc < 0.03 and cust > 0.40, f"(per customer {arpc:+.1%}, customers {cust:+.1%})")
shares = []
for yy in range(2023, 2026):
    c_avg = (kpi[yy]["cust"] + kpi[yy - 1]["cust"]) / (kpi[yy - 1]["cust"] + kpi[yy - 2]["cust"])
    p = kpi[yy]["arpc"] / kpi[yy - 1]["arpc"]
    shares.append(math.log(c_avg) / math.log(c_avg * p))
claim("Average customer growth explains at least 90% of rebuilt subscription growth in 2023 to 2025",
      all(s >= 0.9 for s in shares), " ".join(f"{s:.0%}" for s in shares))
print("NOTE Customer definition: 2019 onward is on one basis (business entities); 2017 and 2018 use the older "
      "'Total Customers' basis, so the page draws no conclusion from 2018 alone")
claim("Net revenue retention fell from 115.2% (2021) to between 101.8% and 103.5% in 2023 to 2025",
      kpi[2021]["nrr"] == 115.2 and all(101.8 <= kpi[yy]["nrr"] <= 103.5 for yy in (2023, 2024, 2025)))

# Finding 2: stock pay absorbs nearly all free cash flow.
after = {yy: (fcf(yy) - fy("sbc", yy)) / revenue(yy) for yy in range(2013, 2026)}
claim("Free cash flow after stock pay never exceeds 2% of revenue in any year 2013 to 2025",
      max(after.values()) < 0.02, f"(best year {max(after, key=after.get)}: {max(after.values()):.1%})")
ratio_sbc = {yy: fy("sbc", yy) / fcf(yy) for yy in range(2021, 2026)}
claim("Stock pay is at least 90% of free cash flow in every year 2021 to 2025",
      min(ratio_sbc.values()) >= 0.9, " ".join(f"{yy}:{r:.0%}" for yy, r in ratio_sbc.items()))
claim("Share count still rose in 2025 despite $500M of buybacks",
      inst("shares_out", "2025-12-31") > inst("shares_out", "2024-12-31"),
      f"({inst('shares_out', '2025-12-31') / inst('shares_out', '2024-12-31') - 1:+.1%})")

# Finding 3: the first GAAP operating profit came from sales and marketing leverage.
claim("2025 is the first full year of positive GAAP operating income in the data (2013 to 2025)",
      fy("oi", 2025) > 0 and all(fy("oi", yy) < 0 for yy in range(2013, 2025)))
sm = [fy("sm", yy) / revenue(yy) for yy in range(2022, 2026)]
claim("Sales and marketing share of revenue fell every year 2022 to 2025", all(b < a for a, b in zip(sm, sm[1:])),
      " ".join(f"{s:.1%}" for s in sm))
d_sm = sm[0] - sm[-1]
d_om = fy("oi", 2025) / revenue(2025) - fy("oi", 2022) / revenue(2022)
claim("The fall in sales and marketing share is larger than the whole operating margin gain, 2022 to 2025",
      d_sm > d_om, f"(S&M {d_sm:+.1%} of revenue saved, operating margin {d_om:+.1%})")
claim("Operating margin of 0.2% in 2025 is break even, not a profit story: the page says 'break even'",
      0 < fy("oi", 2025) / revenue(2025) < 0.01)
print(f"NOTE First half 2026 is only six months: shown as a pointer, not a trend "
      f"(H1 operating margin {oi26 / h1[2026]:.1%})")

# ---------------------------------------------------------------- write checked values into Excel
try:
    from openpyxl import load_workbook
    path = HERE / "hubspot_model.xlsx"
    if path.exists():
        wb = load_workbook(path)
        ws = wb["Check figures"]
        for row in ws.iter_rows(min_row=5):
            if row[0].value in results:
                row[2].value = round(float(results[row[0].value]), 4)
        wb.save(path)
except Exception as e:
    print(f"(Excel tab not updated: {e})")

print("\nAll checks tie." if not fails else f"\n{len(fails)} checks failed: {fails}")
sys.exit(1 if fails else 0)
